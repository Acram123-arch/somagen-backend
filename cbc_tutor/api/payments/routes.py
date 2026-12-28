import uuid
import traceback
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, HTTPException, status, Depends, Request
from .pesapal import pesapal_client
from .schemas import OrderData, PaymentFrequency, PaymentRequest, UserID,CustomerData
from ...agent.services import db
import asyncio
from fastapi.responses import RedirectResponse
from ..security import get_current_user
from typing import Annotated
import os
from urllib.parse import urlencode

router = APIRouter(tags=["Payments"])

APP_BASE_URL=os.environ.get("APP_BASE_URL")
PESAPAL_IPN_ID=os.environ.get("PESAPAL_IPN_ID") 
FRONTEND_PAYMENT_RESULT_URL=os.environ.get('FRONTEND_PAYMENT_RESULT_URL')


# messages allowed per plan
MESSAGE_LIMITS = {
    PaymentFrequency.WEEKLY.value:20,
    PaymentFrequency.MONTHLY.value:80,
    PaymentFrequency.TERMLY.value:200
}


def _to_float(value):
    """Pesapal amounts can arrive as numbers or strings. Returns None if unusable."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@router.post("/product/payment/initiate")
async def initiate_payment(
    uid:Annotated[UserID,Depends(get_current_user)],
    payload:PaymentRequest):

    merchant_reference = str(uuid.uuid4())

    user_id = uid.uid

    # Fetch user data to populate Pesapal parameters securely
    user_doc = await asyncio.to_thread(db.collection("users").document(user_id).get)
    if not user_doc.exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User Profile not found"
        )

    user_data = user_doc.to_dict()

    ipn_id = PESAPAL_IPN_ID
    if not ipn_id:
        """webhook_url = f'{APP_BASE_URL}/product/payment/ipn'
        ipn_id = await pesapal_client.register_ipn(webhook_url=webhook_url)"""
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Pesapal IPN ID is not configured"
        )

    # save pending transaction to firestore
    order_doc_ref = db.collection("orders").document(merchant_reference)
    await asyncio.to_thread(order_doc_ref.set,{
        "merchant_reference":merchant_reference,
        "uid":user_id,
        "amount":payload.amount,
        "currency":"UGX",
        "frequency":payload.frequency.value,
        "status":"PENDING",
        "created_at":datetime.now(timezone.utc),
    })

    try:
        order_info = OrderData(
            merchant_reference=merchant_reference,
            currency="UGX",
            amount=payload.amount,  
            description=payload.description,
            billing_address=CustomerData(
                phone_number=payload.phone_number,
                first_name=user_data.get("first_name"),
                last_name=user_data.get("last_name")
            )
        )

        callback_url = f"{APP_BASE_URL}/product/payment/callback"
        pesapal_response = await pesapal_client.submit_order(order_data=order_info, ipn_id=ipn_id, callback_url=callback_url)

        await asyncio.to_thread(order_doc_ref.update,{
            "order_tracking_id":pesapal_response.order_tracking_id
        })

        return {
            "merchant_reference":pesapal_response.merchant_reference,
            "redirect_url":pesapal_response.redirect_url
        }

    except Exception as e:
        await asyncio.to_thread(order_doc_ref.update,{"status":"FAILED"})
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# Accepts GET and POST: Pesapal calls the method the IPN was REGISTERED with, and your
# register_ipn() uses GET, but an IPN id registered some other way may be POST.
@router.api_route("/product/payment/ipn", methods=["GET", "POST"])
async def payment_ipn(request: Request):
    """Webhook triggered by Pesapal when the payment status changes."""
    # --- read the parameters from the query string (GET) or JSON body (POST) ---
    params = dict(request.query_params)
    if request.method == "POST":
        try:
            body = await request.json()
            if isinstance(body, dict):
                params.update(body)
        except Exception:
            pass

    OrderTrackingId = params.get("OrderTrackingId")
    OrderMerchantReference = params.get("OrderMerchantReference")
    OrderNotificationType = params.get("OrderNotificationType", "IPNCHANGE")

    # TEMPORARY diagnostics: remove these prints once payments update correctly
    print(f"[IPN] {request.method} received tracking={OrderTrackingId} ref={OrderMerchantReference}")

    if not OrderTrackingId or not OrderMerchantReference:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OrderTrackingId and OrderMerchantReference are required"
        )

    try:
        # Get actual truth from pesapal
        status_data = await pesapal_client.get_transaction_status(order_tracking_id=OrderTrackingId)
        payment_status = (status_data.payment_status_description or "").upper()
        print(f"[IPN] pesapal says status={payment_status} amount={getattr(status_data, 'amount', None)}")

        # If your TransactionStatus schema has merchant_reference, make sure it matches the URL.
        # getattr is used so a missing field can't crash the whole IPN (that was breaking it).
        # The stored-tracking-id check below also ties this payment to our order.
        pesapal_ref = getattr(status_data, "merchant_reference", None)
        if pesapal_ref and pesapal_ref != OrderMerchantReference:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='Merchant reference mismatch'
            )

        order_ref = db.collection("orders").document(OrderMerchantReference)
        order_doc = await asyncio.to_thread(order_ref.get)

        if not order_doc.exists:
            print(f"[IPN] no order found for ref={OrderMerchantReference}")
        else:
            order_data = order_doc.to_dict()
            stored_tracking_id = order_data.get('order_tracking_id')

            # IPN arrived before initiate_payment saved the tracking id: 500 so pesapal retries
            if not stored_tracking_id:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail='Order tracking id not saved yet, retry'
                )
            # tracking id must match the one stored on the order
            if stored_tracking_id != OrderTrackingId:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail='Order tracking id mismatch'
                )

            # skip orders already completed (pesapal can send the IPN more than once)
            if order_data.get("status") == "COMPLETED":
                print("[IPN] order already completed, skipping")
            else:
                # update the order status
                order_update = {
                    "status":payment_status,
                    "updated_at":datetime.now(timezone.utc)
                }

                # IF SUCCESSFUL: Update the user's profile with their new active dates
                if payment_status == "COMPLETED":
                    paid_amount = _to_float(getattr(status_data, "amount", None))
                    order_amount = _to_float(order_data.get("amount"))

                    if paid_amount is None or order_amount is None or abs(paid_amount - order_amount) > 0.01:
                        # paid amount differs from the order, don't activate
                        print(f"[IPN] amount mismatch paid={paid_amount} order={order_amount}")
                        order_update['status'] = 'AMOUNT_MISMATCH'
                    else:
                        user_id = order_data["uid"]
                        user_ref = db.collection('users').document(user_id)

                        # SUBSCRIPTION LOGIC
                        user_doc = await asyncio.to_thread(user_ref.get)
                        user_data = user_doc.to_dict() or {}

                        now = datetime.now(timezone.utc)
                        current_paid_until = user_data.get("paid_until")

                        # check if user has an active subscription in the future
                        if current_paid_until and current_paid_until > now:
                            base_date = current_paid_until
                        else:
                            base_date = now

                        # calculate the next billing cycle (stored frequency is the enum's string value)
                        if order_data['frequency'] == PaymentFrequency.WEEKLY.value:
                            next_due = base_date + timedelta(days=7)
                        elif order_data['frequency'] == PaymentFrequency.MONTHLY.value:
                            next_due = base_date + timedelta(days=30)
                        else:
                            # Approximately three months as 120 days
                            next_due = base_date + timedelta(days=120)

                        # --- MESSAGE LIMIT FOR THIS PLAN ---
                        # unused messages carry over only if the user renews while still
                        # inside their paid period
                        plan_limit = MESSAGE_LIMITS.get(order_data["frequency"])
                        old_limit = user_data.get("sub_message_limit") or 0
                        old_used = user_data.get("sub_messages_used", 0)
                        still_in_window = bool(current_paid_until and current_paid_until > now)
                        carry_over = max(old_limit - old_used, 0) if still_in_window else 0
                        new_limit = plan_limit + carry_over if plan_limit is not None else None
                        # -------------------------------------------------------------------

                        # activate the user first so a failure here lets pesapal's retry succeed
                        await asyncio.to_thread(user_ref.update, {
                            "subscription_status":"ACTIVE",
                            "paid_until":next_due,
                            "sub_message_limit":new_limit,
                            "sub_messages_used":0
                        })
                        order_update['covers_until'] = next_due
                        print(f"[IPN] user {user_id} activated until {next_due}")

                # write the ORDER document (this used to be written to the user document)
                await asyncio.to_thread(order_ref.update, order_update)
                print(f"[IPN] order {OrderMerchantReference} updated to {order_update['status']}")

        # response format Pesapal expects
        return {
            "orderNotificationType":OrderNotificationType,
            "orderTrackingId":OrderTrackingId,
            "orderMerchantReference":OrderMerchantReference,
            "status":status.HTTP_200_OK,
        }
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get("/product/payment/callback")
async def payment_callback(OrderTrackingId:str,OrderMerchantReference:str):
    """
    Frontend Redirect Endpoint:
    Pesapal sends the user's browser back here after they interact with the payment prompt.
    """
    if not FRONTEND_PAYMENT_RESULT_URL:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail='Frontend payment result URL is not configured'
        )

    try:
        # 1. Fetch the real-time status from Pesapal to know what screen to show the user
        status_data = await pesapal_client.get_transaction_status(OrderTrackingId)
        payment_status = (status_data.payment_status_description or "").upper()
        created_date = status_data.created_date
        payment_method = status_data.payment_method
        payment_account = status_data.payment_account
        amount = status_data.amount
        # query parameters
        query_params = {
            "status":payment_status,
            "date":created_date,
            "method":payment_method,
            "acc":payment_account,
            "ref":OrderMerchantReference,
            "amount":amount
        }
        # drop None values so they don't become the string "None"
        query_params = {k:v for k,v in query_params.items() if v is not None}

        frontend_redirect_url = f"{FRONTEND_PAYMENT_RESULT_URL}?{urlencode(query_params)}"

        return RedirectResponse(url=frontend_redirect_url)

    except Exception as e:
        raise HTTPException(
            status_code=400, 
            detail=f"Could not verify transaction status: {str(e)}"
        )

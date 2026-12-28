import httpx
from datetime import datetime, timedelta, timezone
from .schemas import OrderData, OrderResponse, TransactionStatus
import os


PESAPAL_CONSUMER_KEY=os.environ.get("PESAPAL_CONSUMER_KEY")
PESAPAL_CONSUMER_SECRET=os.environ.get("PESAPAL_CONSUMER_SECRET")
PESAPAL_BASE_URL=os.environ.get("PESAPAL_BASE_URL")
PESAPAL_IPN_ID=os.environ.get("PESAPAL_IPN_ID") # if already registered, save it here to avoid duplicate registration



class PesapalClient:
    def __init__(self):
        self.base_url= PESAPAL_BASE_URL
        self.consumer_key= PESAPAL_CONSUMER_KEY
        self.consumer_secret= PESAPAL_CONSUMER_SECRET
        self._token = None
        self._token_expires_at = None
    
    async def get_token(self) ->str:
        if self._token and self._token_expires_at and datetime.now(timezone.utc)<self._token_expires_at:
            return self._token
        
        url = f"{self.base_url}/Auth/RequestToken"
        payload = {
            "consumer_key":self.consumer_key,
            "consumer_secret":self.consumer_secret
        }
        headers={
            "Accept":"application/json",
            "Content-Type":"application/json"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url,json=payload,headers=headers)
            if response.status_code == 200:
                data = response.json()
                self._token = data.get("token")
                self._token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=4)
                return self._token
            raise Exception(f"Pesapal Auth Failed: {response.text}")
    
    async def register_ipn(self,webhook_url:str)->str:
        token = await self.get_token()
        url = f"{self.base_url}/URLSetup/RegisterIPN"
        payload = {
            "url":webhook_url,
            "ipn_notification_type":"GET"
        }
        headers = {
            "Accept":"application/json",
            "Content-Type":"application/json",
            "Authorization":f'Bearer {token}'
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url,json=payload,headers=headers)
            if response.status_code == 200:
                return response.json().get("ipn_id")
            raise Exception(f"IPN Registration Failed: {response.text}")
    
    async def submit_order(self,order_data:OrderData, ipn_id, callback_url)->OrderResponse:
        token = await self.get_token()
        url = f'{self.base_url}/Transactions/SubmitOrderRequest'
        payload = {
            "id":order_data.merchant_reference,
            "currency":order_data.currency,
            "amount":order_data.amount,
            "description":order_data.description,
            "callback_url":callback_url,
            "notification_id":ipn_id,
            "billing_address":order_data.billing_address.model_dump()
        }
        headers = {
            "Accept":"application/json",
            "Content-Type":"application/json",
            "Authorization":f'Bearer {token}'
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, headers=headers)
            if response.status_code == 200:
                return OrderResponse.model_validate(response.json())
            raise Exception(f"Order Submission Failed: {response.text}")
    
    async def get_transaction_status(self, order_tracking_id:str) -> TransactionStatus:
        token = await self.get_token()
        url = f'{self.base_url}/Transactions/GetTransactionStatus'
        params = {
            "orderTrackingId":order_tracking_id
        }
        headers = {
            "Accept":"application/json",
            "Content-Type":"application/json",
            "Authorization":f'Bearer {token}'
        }
        async with httpx.AsyncClient() as client:
            response = await client.get(url,params=params,headers=headers)
            if response.status_code == 200:
                return TransactionStatus.model_validate(response.json())
            raise Exception(f'Failed to query Transaction status: {response.text}')
        
        

pesapal_client = PesapalClient()

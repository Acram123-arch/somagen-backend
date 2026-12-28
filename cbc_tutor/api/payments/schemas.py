from pydantic import BaseModel
from enum import Enum


class PaymentFrequency(str,Enum):
    WEEKLY="WEEKLY"
    MONTHLY="MONTHLY"
    TERMLY="TERMLY"

class CustomerData(BaseModel):
    phone_number:str
    first_name:str
    last_name:str

class OrderData(BaseModel):
    merchant_reference:str
    currency:str
    amount:float
    description:str
    billing_address:CustomerData
    
class OrderResponse(BaseModel):
    order_tracking_id:str
    merchant_reference:str
    redirect_url:str
    error:int | None = None
    status:str

class TransactionStatus(BaseModel):
    payment_method:str | None = None
    amount:float
    created_date:str | None = None
    confirmation_code:str | None = None
    payment_status_description:str | None = None
    description:str | None = None
    message:str | None = None
    payment_account:str | None = None
    callback_url:str | None = None
    status_code:int | None = None # 0-INVALID 1-COMPLETED 2-FAILED 3-REVERSED
    merchant_reference:str
    currency:str
    status:str
    
class PaymentRequest(BaseModel):
    phone_number:str
    amount:float
    frequency:PaymentFrequency
    description:str

class UserID(BaseModel):
    uid:str
from pydantic import BaseModel,Field
from enum import Enum

class UserRole(str,Enum):
    STUDENT = "STUDENT"
    TEACHER = "TEACHER"

class UserCreate(BaseModel):
    first_name:str = Field()
    last_name:str = Field()
    phone_number: str = Field()
    password:str = Field()
    level_of_education:str = Field()
    role:UserRole

class UserInDb(BaseModel):
    first_name:str = Field()
    last_name: str = Field()
    phone_number: str = Field()
    level_of_education:str = Field()
    role:UserRole
    uid:str


class UserID(BaseModel):
    uid:str



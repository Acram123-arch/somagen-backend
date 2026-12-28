from pydantic import BaseModel

class ChatRequest(BaseModel):
    message:str
    session_id:str | None = None

class UserID(BaseModel):
    uid:str

class AgentResponse(BaseModel):
    answer:str
    session_id:str

class SessionEvent(BaseModel):
    role:str
    content_text:str | None
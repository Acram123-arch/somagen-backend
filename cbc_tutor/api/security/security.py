from firebase_admin import auth
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from .schemas import UserID
from typing import Annotated

security = HTTPBearer()

def get_current_user(res:Annotated[HTTPAuthorizationCredentials,Depends(security)] )-> UserID:
    try:
        token = res.credentials
        decoded_token = auth.verify_id_token(token)
        uid = decoded_token.get("uid")
        return UserID(uid=uid)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW.Authenticate": "Bearer"}
        ) from e
    except auth.InvalidIdTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW.Authenticate": "Bearer"}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW.Authenticate": "Bearer"}
        )

import asyncio
from ..security import get_current_user
from typing import Annotated
from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel
from ...agent.services import db
from .schemas import *
from firebase_admin import auth
from google.cloud.firestore_v1 import FieldFilter
import datetime
import os


router = APIRouter()

AUTH_EMAIL_DOMAIN = os.environ.get("AUTH_EMAIL_DOMAIN")
if not AUTH_EMAIL_DOMAIN:
    raise RuntimeError("AUTH_EMAIL_DOMAIN must be set (eg. phone.yourapp.com)")


class EducationUpdate(BaseModel):
    level_of_education: str | None = None  # match the type used in UserCreate
    role: UserRole | None = None


def phone_to_email(phone_number: str) -> str:
    digits = "".join(ch for ch in phone_number if ch.isdigit())
    return f'{digits}@{AUTH_EMAIL_DOMAIN}'


def _delete_docs_where(collection: str, field: str, value: str) -> int:
    """Delete all docs in `collection` where field == value, in batches (500-op limit)."""
    docs = list(
        db.collection(collection)
        .where(filter=FieldFilter(field, "==", value))
        .stream()
    )
    for i in range(0, len(docs), 400):
        batch = db.batch()
        for d in docs[i:i + 400]:
            batch.delete(d.reference)
        batch.commit()
    return len(docs)


def _purge_user_data(uid: str) -> None:
    _delete_docs_where("cbc_tutor_sessions", "user_id", uid)    # chat history (ADK events)
    _delete_docs_where("chat_sessions", "uid", uid)             # sidebar titles
    _delete_docs_where("cbc_tutor_user_state", "user_id", uid)  # ADK user state
    db.collection("users").document(uid).delete()               # profile / paywall data
    # If you store payments/receipts per user, add:
    # _delete_docs_where("payments", "uid", uid)


@router.post("/signup", response_model=UserInDb)
async def signup_user(userdata: UserCreate):
    email = phone_to_email(userdata.phone_number)

    try:
        user = await asyncio.to_thread(
            auth.create_user,
            phone_number=userdata.phone_number,
            password=userdata.password,
            email=email,
            email_verified=True,  # synthetic email, nothing to verify
        )
    except (auth.PhoneNumberAlreadyExistsError, auth.EmailAlreadyExistsError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='This phone number is already registered.'
        )
    except ValueError as val_error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_error)
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail='Could not create account. Please try again.'
        )
    try:
        await asyncio.to_thread(
            auth.set_custom_user_claims, user.uid, {'role': userdata.role.value}
        )
        #  store additional user in Firestore
        user_ref = db.collection("users").document(user.uid)
        await asyncio.to_thread(user_ref.set, {"first_name": userdata.first_name,
                                               "last_name": userdata.last_name,
                                               "created_at": datetime.datetime.now(datetime.UTC),
                                               "phone_number": userdata.phone_number,
                                               "level_of_education": userdata.level_of_education,
                                               "role": userdata.role.value,
                                               "subscription_status": 'INACTIVE',
                                               "free_messages_used": 0,
                                               },
                                False, None, None)

    except Exception:
        try:
            await asyncio.to_thread(auth.delete_user, user.uid)
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create account. Please try again.",
        )
    return UserInDb(
        first_name=userdata.first_name,
        last_name=userdata.last_name,
        phone_number=userdata.phone_number,
        level_of_education=userdata.level_of_education,
        role=userdata.role,
        uid=user.uid
    )


@router.get("/read_user", response_model=UserInDb)
async def get_user(uid: Annotated[UserID, Depends(get_current_user)]) -> UserInDb:
    user = await asyncio.to_thread(auth.get_user, uid.uid)
    doc = await asyncio.to_thread(db.collection('users').document(uid.uid).get)

    if not doc.exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User document not found"
        )

    data = doc.to_dict()
    return UserInDb(
        first_name=data.get("first_name"),
        last_name=data.get("last_name"),
        level_of_education=data.get("level_of_education"),
        phone_number=user.phone_number,
        role=data.get("role", UserRole.STUDENT.value),
        uid=user.uid
    )


@router.patch("/update_education", response_model=UserInDb)
async def update_education_level(
    payload: EducationUpdate,
    uid: Annotated[UserID, Depends(get_current_user)],
) -> UserInDb:
    updates = {}
    if payload.level_of_education is not None:
        updates["level_of_education"] = payload.level_of_education
    if payload.role is not None:
        updates["role"] = payload.role.value

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide level_of_education and/or role."
        )

    user_ref = db.collection("users").document(uid.uid)

    doc = await asyncio.to_thread(user_ref.get)
    if not doc.exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User document not found"
        )

    try:
        if payload.role is not None:
            # keep the auth claim in sync with Firestore (same as signup)
            await asyncio.to_thread(
                auth.set_custom_user_claims, uid.uid, {"role": payload.role.value}
            )
        await asyncio.to_thread(user_ref.update, updates)
        user = await asyncio.to_thread(auth.get_user, uid.uid)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update profile. Please try again.",
        )

    data = {**doc.to_dict(), **updates}
    return UserInDb(
        first_name=data.get("first_name"),
        last_name=data.get("last_name"),
        level_of_education=data.get("level_of_education"),
        phone_number=user.phone_number,
        role=data.get("role", UserRole.STUDENT.value),
        uid=user.uid
    )


@router.delete("/delete_account", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(uid: Annotated[UserID, Depends(get_current_user)]) -> None:
    try:
        # Firestore data first, Auth user last: if anything fails midway,
        # the user can still authenticate and retry.
        await asyncio.to_thread(_purge_user_data, uid.uid)
        await asyncio.to_thread(auth.delete_user, uid.uid)
    except auth.UserNotFoundError:
        pass  # already gone, treat as success (idempotent)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete account. Please try again.",
        )

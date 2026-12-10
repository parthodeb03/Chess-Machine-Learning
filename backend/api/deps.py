"""Shared FastAPI dependencies."""
from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.core.security import decode_access_token
from backend.database.session import get_db
from backend.models.models import User
from backend.repositories.user_repository import UserRepository

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    user = UserRepository(db).by_id(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer exists")
    return user


def user_payload(user: User) -> dict:
    profile = user.profile
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "is_guest": user.is_guest,
        "profile": {
            "display_name": profile.display_name if profile else user.username,
            "current_level": profile.current_level if profile else 1,
            "highest_unlocked": profile.highest_unlocked if profile else 1,
            "total_games": profile.total_games if profile else 0,
            "wins": profile.wins if profile else 0,
            "losses": profile.losses if profile else 0,
            "draws": profile.draws if profile else 0,
        } if profile else None,
    }

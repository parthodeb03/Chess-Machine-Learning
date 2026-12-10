"""Authentication API."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user, user_payload
from backend.core.security import create_access_token, hash_password, verify_password
from backend.database.session import get_db
from backend.models.models import User
from backend.repositories.level_repository import LevelRepository
from backend.repositories.user_repository import UserRepository
from backend.schemas.requests import LoginRequest, RegisterRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    users = UserRepository(db)
    if users.by_email(payload.email):
        raise HTTPException(status_code=409, detail="An account with that email already exists")
    if users.by_username(payload.username):
        raise HTTPException(status_code=409, detail="That username is already taken")
    try:
        user = users.create(
            email=payload.email,
            username=payload.username,
            hashed_password=hash_password(payload.password),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    LevelRepository(db).ensure_progress(user.id)
    db.commit()
    db.refresh(user)
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": user_payload(user),
    }


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = UserRepository(db).by_email(payload.email)
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    LevelRepository(db).ensure_progress(user.id)
    db.commit()
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": user_payload(user),
    }


@router.post("/guest", status_code=status.HTTP_201_CREATED)
def guest(db: Session = Depends(get_db)):
    suffix = uuid.uuid4().hex[:10]
    user = UserRepository(db).create(
        email=f"guest-{suffix}@local.invalid",
        username=f"Guest-{suffix[:6]}",
        hashed_password=hash_password(uuid.uuid4().hex),
        is_guest=True,
    )
    LevelRepository(db).ensure_progress(user.id)
    db.commit()
    db.refresh(user)
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": user_payload(user),
    }


@router.get("/profile")
def profile(user: User = Depends(get_current_user)):
    return user_payload(user)

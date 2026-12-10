"""Repository pattern: all user/profile persistence goes through this class."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models.models import PlayerProfile, User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower().strip()))

    def by_username(self, username: str) -> User | None:
        return self.db.scalar(select(User).where(User.username == username.strip()))

    def create(self, email: str, username: str, hashed_password: str, is_guest: bool = False) -> User:
        user = User(
            email=email.lower().strip(),
            username=username.strip(),
            hashed_password=hashed_password,
            is_guest=is_guest,
        )
        self.db.add(user)
        self.db.flush()
        self.db.add(PlayerProfile(
            user_id=user.id,
            display_name=username.strip(),
            behavior={},
        ))
        return user

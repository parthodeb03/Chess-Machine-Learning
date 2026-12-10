"""Pydantic request models (input validation at the API boundary)."""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("username")
    @classmethod
    def valid_username(cls, value: str) -> str:
        value = value.strip()
        if not all(char.isalnum() or char in "_- " for char in value):
            raise ValueError("Username contains invalid characters")
        return value


class LoginRequest(BaseModel):
    email: str
    password: str


class GameCreateRequest(BaseModel):
    level: int = Field(default=1, ge=1, le=10)
    player_color: str = Field(default="white", pattern="^(white|black)$")


class PgnImportRequest(BaseModel):
    pgn: str = Field(min_length=10, max_length=100_000)
    player_color: str = Field(default="white", pattern="^(white|black)$")


class MoveRequest(BaseModel):
    uci: str = Field(min_length=4, max_length=5)
    promotion: str | None = Field(default=None, pattern="^[qrbnQRBN]$")


class LessonAttemptRequest(BaseModel):
    moves: list[str] = Field(default_factory=list, max_length=12)


class AnalyzeFenRequest(BaseModel):
    fen: str = Field(min_length=10, max_length=120)
    level: int = Field(default=5, ge=1, le=10)


class ChooseMoveRequest(BaseModel):
    fen: str = Field(min_length=10, max_length=120)
    level: int = Field(default=1, ge=1, le=10)

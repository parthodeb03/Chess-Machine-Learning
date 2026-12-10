"""Learning Academy API."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user
from backend.database.session import get_db
from backend.models.models import User
from backend.schemas.requests import LessonAttemptRequest
from backend.services.learning_service import LearningService

router = APIRouter(prefix="/api", tags=["learning"])


@router.get("/lessons/categories")
def categories(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"categories": LearningService(db).categories_for_user(user.id)}


@router.get("/lessons")
def lessons(
    category: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"lessons": LearningService(db).lessons_for_user(user.id, category)}


@router.get("/lessons/{slug}")
def lesson(slug: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return LearningService(db).lesson_detail(user.id, slug)


@router.post("/lessons/{slug}/attempt")
def attempt(
    slug: str,
    payload: LessonAttemptRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return LearningService(db).submit_attempt(user, slug, payload.moves)


@router.get("/learning/recommendations")
def recommendations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"recommendations": LearningService(db).recommendations(user)}


@router.get("/learning/progress")
def progress(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return LearningService(db).progress(user.id)

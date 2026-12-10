"""Service layer for the Learning Academy."""
from __future__ import annotations

import chess
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.models.models import Lesson, LessonAttempt, User
from backend.repositories.learning_repository import LearningRepository


class LearningService:
    CATEGORY_SKILL = {
        "attacking": "attacking",
        "defensive": "defense",
        "tactics": "tactics",
        "openings": "openings",
        "endgames": "endgames",
        "strategy": "positional",
    }

    def __init__(self, db: Session):
        self.db = db
        self.repo = LearningRepository(db)

    def categories_for_user(self, user_id: int) -> list[dict]:
        attempts = self.repo.attempts_for_user(user_id)
        passed_lesson_ids = {a.lesson_id for a in attempts if a.passed}
        categories = self.repo.categories()
        return [
            {
                "slug": category.slug,
                "title": category.title,
                "description": category.description,
                "icon": category.icon,
                "lesson_count": len(category.lessons),
                "completed_count": sum(1 for lesson in category.lessons if lesson.id in passed_lesson_ids),
            }
            for category in categories
        ]

    def lessons_for_user(self, user_id: int, category: str | None = None) -> list[dict]:
        attempts = self.repo.attempts_for_user(user_id)
        best: dict[int, LessonAttempt] = {}
        for attempt in attempts:
            if attempt.lesson_id not in best or attempt.score > best[attempt.lesson_id].score:
                best[attempt.lesson_id] = attempt
        return [
            {
                "id": lesson.id,
                "slug": lesson.slug,
                "title": lesson.title,
                "category": lesson.category.slug,
                "category_title": lesson.category.title,
                "difficulty": lesson.difficulty,
                "objective": lesson.objective,
                "estimated_minutes": lesson.estimated_minutes,
                "completed": bool(best.get(lesson.id) and best[lesson.id].passed),
                "best_score": best[lesson.id].score if lesson.id in best else 0,
            }
            for lesson in self.repo.lessons(category)
        ]

    def lesson_detail(self, user_id: int, slug: str) -> dict:
        lesson = self.repo.lesson_by_slug(slug)
        if lesson is None:
            raise HTTPException(status_code=404, detail="Lesson not found")
        attempts = [a for a in self.repo.attempts_for_user(user_id) if a.lesson_id == lesson.id]
        practice_board = chess.Board(lesson.practice_fen)
        demo_board = chess.Board(lesson.fen)
        demonstration = []
        for index, san in enumerate(lesson.solution_moves, start=1):
            try:
                demo_move = demo_board.parse_san(san)
            except ValueError:
                break
            demo_board.push(demo_move)
            demonstration.append({
                "index": index,
                "san": san,
                "uci": demo_move.uci(),
                "fen_after": demo_board.fen(),
                "explanation": lesson.explanation if index == len(lesson.solution_moves) else f"Step {index}: {san}",
            })
        return {
            "id": lesson.id,
            "slug": lesson.slug,
            "title": lesson.title,
            "category": lesson.category.slug,
            "category_title": lesson.category.title,
            "difficulty": lesson.difficulty,
            "objective": lesson.objective,
            "concept": lesson.concept,
            "fen": lesson.fen,
            "demonstration": demonstration,
            "solution_moves": lesson.solution_moves,
            "practice_fen": lesson.practice_fen,
            "practice_legal_moves": [
                {
                    "uci": move.uci(),
                    "san": practice_board.san(move),
                    "from": chess.square_name(move.from_square),
                    "to": chess.square_name(move.to_square),
                    "promotion": chess.piece_symbol(move.promotion) if move.promotion else None,
                }
                for move in practice_board.legal_moves
            ],
            "explanation": lesson.explanation,
            "alternatives": lesson.alternatives,
            "estimated_minutes": lesson.estimated_minutes,
            "best_score": max((a.score for a in attempts), default=0),
            "attempt_count": len(attempts),
            "completed": any(a.passed for a in attempts),
        }

    def submit_attempt(self, user: User, slug: str, moves: list[str]) -> dict:
        lesson = self.repo.lesson_by_slug(slug)
        if lesson is None:
            raise HTTPException(status_code=404, detail="Lesson not found")
        expected = [m.lower() for m in lesson.practice_solution]
        submitted = [m.strip().lower() for m in moves]
        board = chess.Board(lesson.practice_fen)
        correct_prefix = 0
        for index, uci in enumerate(submitted):
            try:
                move = chess.Move.from_uci(uci)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=f"Invalid UCI move: {uci}") from exc
            if move not in board.legal_moves:
                raise HTTPException(status_code=422, detail=f"Illegal move: {uci}")
            if index < len(expected) and uci == expected[index]:
                correct_prefix += 1
            board.push(move)
        score = round(correct_prefix / len(expected) * 100, 1) if expected else 0.0
        # A single first-move exercise is the current lesson format.
        passed = len(submitted) >= len(expected) and correct_prefix == len(expected)
        attempt = LessonAttempt(
            user_id=user.id,
            lesson_id=lesson.id,
            score=score,
            passed=passed,
            answers=submitted,
        )
        self.db.add(attempt)
        skill = self.repo.ensure_skill(user.id, self.CATEGORY_SKILL.get(lesson.category.slug, lesson.category.slug))
        skill.attempts += 1
        if passed:
            skill.passed += 1
        skill.score = max(skill.score, score)
        self.db.commit()
        return {
            "passed": passed,
            "score": score,
            "correct_moves": [lesson.practice_solution[i] for i in range(correct_prefix)],
            "solution": lesson.practice_solution,
            "solution_san": lesson.solution_moves,
            "explanation": lesson.explanation,
            "alternatives": lesson.alternatives,
        }

    def progress(self, user_id: int) -> dict:
        attempts = self.repo.attempts_for_user(user_id)
        passed_ids = {a.lesson_id for a in attempts if a.passed}
        lessons = self.repo.lessons()
        by_category = []
        for category in self.repo.categories():
            ids = {lesson.id for lesson in category.lessons}
            by_category.append({
                "slug": category.slug,
                "title": category.title,
                "completed": len(ids & passed_ids),
                "total": len(ids),
                "percent": round(len(ids & passed_ids) / len(ids) * 100, 1) if ids else 0,
            })
        return {
            "total_lessons": len(lessons),
            "completed_lessons": len(passed_ids),
            "percent": round(len(passed_ids) / len(lessons) * 100, 1) if lessons else 0,
            "by_category": by_category,
        }

    def recommendations(self, user: User) -> list[dict]:
        behavior = user.profile.behavior or {}
        skills = behavior.get("skills", {})
        attempts = self.repo.attempts_for_user(user.id)
        passed_ids = {a.lesson_id for a in attempts if a.passed}
        all_lessons = self.repo.lessons()
        by_slug = {lesson.category.slug: lesson for lesson in all_lessons}
        ranked = sorted(
            self.CATEGORY_SKILL.items(),
            key=lambda item: float(skills.get(item[1], 50.0)),
        )
        recommendations = []
        for category_slug, skill_key in ranked:
            lessons = [l for l in all_lessons if l.category.slug == category_slug and l.id not in passed_ids]
            if not lessons:
                continue
            score = float(skills.get(skill_key, 50.0))
            lesson = sorted(lessons, key=lambda l: (l.difficulty != "Beginner", l.sort_order))[0]
            if skills:
                reason = f"Your measured {skill_key} score is {score:.0f}/100, among your lowest skill areas."
            else:
                reason = "Play a game or complete a diagnostic lesson to establish your strengths."
            recommendations.append({
                "lesson": lesson.slug,
                "title": lesson.title,
                "category": category_slug,
                "category_title": lesson.category.title,
                "skill": skill_key,
                "skill_score": score,
                "reason": reason,
            })
            if len(recommendations) >= 4:
                break
        return recommendations

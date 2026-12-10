"""Idempotent seed data for levels, lesson categories, and validated lessons.

Every lesson line is replayed with python-chess before it is inserted. Invalid
FENs or illegal moves raise at startup rather than being silently published.
"""
from __future__ import annotations

import chess

from backend.ai.levels import LevelFactory
from backend.database.session import SessionLocal, create_tables
from backend.models.models import Lesson, LessonCategory, LevelDefinition


CATEGORIES = [
    ("attacking", "Attacking Moves", "Build direct attacks, king hunts, and combinations.", "⚔", 1),
    ("defensive", "Defensive Moves", "Protect pieces, blunt threats, and defend safely.", "🛡", 2),
    ("tactics", "Tricky & Tactical", "Forks, pins, skewers, and tactical vision.", "♞", 3),
    ("openings", "Opening Moves", "Start with sound principles and avoid early mistakes.", "♟", 4),
    ("endgames", "Endgame Techniques", "Convert endings with precise technique.", "♔", 5),
    ("strategy", "Advanced Strategy", "Improve pieces, structure, and long-term plans.", "♜", 6),
]

LESSONS = [
    {
        "slug": "back-rank-finish",
        "category": "attacking",
        "title": "Finish on the Back Rank",
        "difficulty": "Beginner",
        "objective": "Recognize a back-rank mate and deliver it immediately.",
        "concept": "A king trapped behind its own pawns can be mated by a rook or queen on the back rank. Before attacking, check that every escape square is covered.",
        "fen": "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1",
        "solution": ["Ra8#"],
        "practice_fen": "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1",
        "practice_solution": ["a1a8"],
        "explanation": "Ra8 is checkmate. The black king is boxed in by f7, g7, and h7, and the rook controls the entire eighth rank.",
        "alternatives": "Other rook moves do not attack the king. The key is to use the back rank, not to chase pawns.",
        "minutes": 5,
    },
    {
        "slug": "royal-knight-fork",
        "category": "attacking",
        "title": "Fork King and Rook",
        "difficulty": "Beginner",
        "objective": "Use a knight fork to win material with check.",
        "concept": "A fork attacks two targets at once. A check is especially forcing because the opponent must respond to the king before saving the other piece.",
        "fen": "2r3k1/8/6N1/8/8/8/8/6K1 w - - 0 1",
        "solution": ["Ne7+"],
        "practice_fen": "2r3k1/8/6N1/8/8/8/8/6K1 w - - 0 1",
        "practice_solution": ["g6e7"],
        "explanation": "Ne7+ forks the king on g8 and the rook on c8. After the king moves, the knight captures the rook.",
        "alternatives": "Nf4 and Ne5 do not attack both targets. The knight must land on e7 to create the double attack.",
        "minutes": 6,
    },
    {
        "slug": "make-luft",
        "category": "defensive",
        "title": "Make Luft",
        "difficulty": "Beginner",
        "objective": "Create an escape square before a back-rank attack arrives.",
        "concept": "A back-rank weakness can be prevented cheaply. Giving the king one flight square, called luft, removes many tactical resources from the opponent.",
        "fen": "4r1k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1",
        "solution": ["h3"],
        "practice_fen": "4r1k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1",
        "practice_solution": ["h2h3"],
        "explanation": "h3 gives the White king a square on h2. Without that escape square, a future rook invasion could be decisive.",
        "alternatives": "An immediate rook trade is also possible, but creating luft addresses the structural weakness directly.",
        "minutes": 5,
    },
    {
        "slug": "block-the-check",
        "category": "defensive",
        "title": "Block the Checking Line",
        "difficulty": "Beginner",
        "objective": "Neutralize a check by interposing a piece.",
        "concept": "Against a sliding attack, a check can be stopped by moving the king, capturing the attacker, or placing a piece between the attacker and king.",
        "fen": "4r1k1/8/8/8/8/8/8/2B1K3 w - - 0 1",
        "solution": ["Be3"],
        "practice_fen": "4r1k1/8/8/8/8/8/8/2B1K3 w - - 0 1",
        "practice_solution": ["c1e3"],
        "explanation": "Be3 blocks the e-file. The bishop is protected by the king, so Black cannot simply capture it with the rook.",
        "alternatives": "Kd2 also escapes the check, but Be3 keeps the king centralized and challenges the rook's file.",
        "minutes": 5,
    },
    {
        "slug": "fork-with-check",
        "category": "tactics",
        "title": "Fork with Check",
        "difficulty": "Intermediate",
        "objective": "Find a forcing knight fork that wins a queen.",
        "concept": "Forcing moves reduce the opponent's choices. A check that also attacks a queen is often decisive because the king must move first.",
        "fen": "2q3k1/8/8/5N2/8/8/8/6K1 w - - 0 1",
        "solution": ["Ne7+"],
        "practice_fen": "2q3k1/8/8/5N2/8/8/8/6K1 w - - 0 1",
        "practice_solution": ["f5e7"],
        "explanation": "Ne7+ attacks the king on g8 and the queen on c8. Black must answer the check, and White wins the queen next move.",
        "alternatives": "Nd6 also attacks c8 but does not give check, allowing Black to defend. Forcing the king first is the key.",
        "minutes": 7,
    },
    {
        "slug": "take-the-loose-piece",
        "category": "tactics",
        "title": "Punish a Loose Piece",
        "difficulty": "Beginner",
        "objective": "Spot an undefended piece and capture it safely.",
        "concept": "Before calculating a long variation, scan for undefended pieces. Tactics often begin with a simple capture of a loose piece.",
        "fen": "4k3/8/8/3q4/8/8/3R4/4K3 w - - 0 1",
        "solution": ["Rxd5"],
        "practice_fen": "4k3/8/8/3q4/8/8/3R4/4K3 w - - 0 1",
        "practice_solution": ["d2d5"],
        "explanation": "The black queen on d5 is undefended. White's rook can capture it directly along the d-file.",
        "alternatives": "Trading rook for queen is always favourable here. Delaying gives Black time to move the queen or defend it.",
        "minutes": 5,
    },
    {
        "slug": "claim-the-center",
        "category": "openings",
        "title": "Claim the Center",
        "difficulty": "Beginner",
        "objective": "Start with a central pawn move that opens lines for development.",
        "concept": "Central pawns control important squares and open diagonals. A sound opening usually combines center control, rapid development, and king safety.",
        "fen": chess.STARTING_FEN,
        "solution": ["e4"],
        "practice_fen": chess.STARTING_FEN,
        "practice_solution": ["e2e4"],
        "explanation": "e4 stakes a claim in the center, opens the queen and bishop, and prepares quick development.",
        "alternatives": "d4 and Nf3 are also sound first moves. The lesson objective is understanding central control, not memorizing one move.",
        "minutes": 5,
    },
    {
        "slug": "develop-with-tempo",
        "category": "openings",
        "title": "Develop with a Threat",
        "difficulty": "Intermediate",
        "objective": "Develop a piece while creating a concrete problem for the opponent.",
        "concept": "Development is strongest when it does two jobs at once. A developing move that also attacks or pins something forces the opponent to spend time responding.",
        "fen": "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
        "solution": ["Bb5"],
        "practice_fen": "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
        "practice_solution": ["f1b5"],
        "explanation": "Bb5 develops the bishop and pressures the knight on c6, which is pinned to the king. This is a classic developing move with a threat.",
        "alternatives": "Bc4 is a normal developing move but does not create the same immediate pressure. Bb5 combines development with a concrete tactical idea.",
        "minutes": 7,
    },
    {
        "slug": "queen-mate",
        "category": "endgames",
        "title": "Deliver Queen Mate",
        "difficulty": "Beginner",
        "objective": "Coordinate king and queen to mate a lone king.",
        "concept": "The queen controls many squares, but she needs the king to protect her when delivering mate. Put the enemy king on the edge and bring your king close.",
        "fen": "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1",
        "solution": ["Qg7#"],
        "practice_fen": "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1",
        "practice_solution": ["f7g7"],
        "explanation": "Qg7 is mate. The queen controls g8 and h7 while the White king protects g7.",
        "alternatives": "Qf8+ fails to mate immediately because the king can escape. The queen must be protected and cover both escape squares.",
        "minutes": 6,
    },
    {
        "slug": "promote-with-check",
        "category": "endgames",
        "title": "Promote with Precision",
        "difficulty": "Intermediate",
        "objective": "Convert a passed pawn with a forcing promotion.",
        "concept": "A passed pawn is a future queen. Promoting with check can prevent the defender from organizing a blockade or a counterattack.",
        "fen": "7k/4P3/6K1/8/8/8/8/8 w - - 0 1",
        "solution": ["e8=Q#"],
        "practice_fen": "7k/4P3/6K1/8/8/8/8/8 w - - 0 1",
        "practice_solution": ["e7e8q"],
        "explanation": "e8=Q promotes with check. The new queen controls the eighth rank while the king covers g7 and h7, making the position checkmate.",
        "alternatives": "Promoting to a rook also wins, but the queen is the cleanest conversion. Always promote with purpose rather than automatically.",
        "minutes": 6,
    },
    {
        "slug": "rook-to-the-seventh",
        "category": "strategy",
        "title": "Rook to the Seventh",
        "difficulty": "Intermediate",
        "objective": "Activate a rook on the opponent's second rank.",
        "concept": "A rook on the seventh rank attacks pawns from behind and restricts the enemy king. It is one of the most reliable positional improvements in rook endings.",
        "fen": "6k1/5ppp/8/8/8/8/5PPP/1R4K1 w - - 0 1",
        "solution": ["Rb7"],
        "practice_fen": "6k1/5ppp/8/8/8/8/5PPP/1R4K1 w - - 0 1",
        "practice_solution": ["b1b7"],
        "explanation": "Rb7 puts the rook on the seventh rank, where it attacks f7 and g7 and limits the black king. Activity is more valuable than passive defense.",
        "alternatives": "Rb4 is safe but passive. The lesson is to improve the worst-placed piece and create concrete pressure.",
        "minutes": 7,
    },
    {
        "slug": "castle-for-safety",
        "category": "strategy",
        "title": "Castle at the Right Time",
        "difficulty": "Intermediate",
        "objective": "Connect the rooks and secure the king before starting operations.",
        "concept": "Castling solves two problems at once: it puts the king behind a pawn shield and activates a rook toward the center. Delay only when a concrete tactic demands it.",
        "fen": "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQK2R w KQkq - 0 1",
        "solution": ["O-O"],
        "practice_fen": "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQK2R w KQkq - 0 1",
        "practice_solution": ["e1g1"],
        "explanation": "Castling places the king on g1 behind the pawns and brings the rook to f1. White is ready to use the central files safely.",
        "alternatives": "Developing the bishop first is possible, but castling now improves king safety without weakening anything. Timing depends on concrete threats.",
        "minutes": 6,
    },
]


def _validate_lesson_sequence(fen: str, moves: list[str]) -> None:
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError(f"Invalid lesson FEN: {fen}")
    for san in moves:
        try:
            move = board.parse_san(san)
        except ValueError as exc:
            raise ValueError(f"Illegal lesson move {san!r} in {fen}: {exc}") from exc
        if move not in board.legal_moves:
            raise ValueError(f"Lesson move {san!r} is not legal in {fen}")
        board.push(move)


def seed_database() -> None:
    create_tables()
    db = SessionLocal()
    try:
        for config in LevelFactory.all():
            existing = db.query(LevelDefinition).filter(LevelDefinition.id == config.level).one_or_none()
            payload = {
                "slug": f"level-{config.level}",
                "title": config.name,
                "algorithm": config.algorithm,
                "description": config.description,
                "config": {
                    "strategy": config.strategy,
                    "depth": config.depth,
                    "quiescence": config.quiescence,
                    "use_policy": config.use_policy,
                    "use_stockfish": config.use_stockfish,
                    "adaptive": config.adaptive,
                },
                "sort_order": config.level,
            }
            if existing is None:
                db.add(LevelDefinition(id=config.level, **payload))
            else:
                for key, value in payload.items():
                    setattr(existing, key, value)
        db.commit()

        categories: dict[str, LessonCategory] = {}
        for slug, title, description, icon, order in CATEGORIES:
            category = db.query(LessonCategory).filter(LessonCategory.slug == slug).one_or_none()
            if category is None:
                category = LessonCategory(
                    slug=slug, title=title, description=description, icon=icon, sort_order=order
                )
                db.add(category)
                db.flush()
            categories[slug] = category
        db.commit()

        for index, item in enumerate(LESSONS, start=1):
            _validate_lesson_sequence(item["fen"], item["solution"])
            practice = list(item["practice_solution"])
            _validate_lesson_sequence(item["practice_fen"], [])
            # Practice solutions are UCI; validate them explicitly.
            practice_board = chess.Board(item["practice_fen"])
            for uci in practice:
                move = chess.Move.from_uci(uci)
                if move not in practice_board.legal_moves:
                    raise ValueError(f"Illegal practice move {uci} for {item['slug']}")
                practice_board.push(move)
            existing = db.query(Lesson).filter(Lesson.slug == item["slug"]).one_or_none()
            payload = {
                "category_id": categories[item["category"]].id,
                "title": item["title"],
                "difficulty": item["difficulty"],
                "objective": item["objective"],
                "concept": item["concept"],
                "fen": item["fen"],
                "demonstration": [
                    {"index": i + 1, "san": san, "explanation": item["explanation"]}
                    for i, san in enumerate(item["solution"])
                ],
                "solution_moves": item["solution"],
                "practice_fen": item["practice_fen"],
                "practice_solution": practice,
                "explanation": item["explanation"],
                "alternatives": item["alternatives"],
                "estimated_minutes": item["minutes"],
                "sort_order": index,
            }
            if existing is None:
                db.add(Lesson(slug=item["slug"], **payload))
            else:
                for key, value in payload.items():
                    setattr(existing, key, value)
        db.commit()
        print(f"Seeded {len(LevelFactory.all())} levels, {len(CATEGORIES)} categories, {len(LESSONS)} lessons")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()

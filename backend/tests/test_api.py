from __future__ import annotations


def create_game(client, headers, level=1):
    response = client.post("/api/games", headers=headers, json={"level": level, "player_color": "white"})
    assert response.status_code == 201, response.text
    return response.json()


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_protected_endpoint_requires_auth(client):
    assert client.get("/api/games").status_code == 401
    assert client.get("/api/levels").status_code == 401


def test_guest_session_and_profile(client, auth_headers):
    response = client.get("/api/auth/profile", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["is_guest"] is True
    assert response.json()["profile"]["current_level"] == 1


def test_levels_seeded_and_first_available(client, auth_headers):
    response = client.get("/api/levels", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data["levels"]) == 10
    assert data["levels"][0]["status"] == "available"
    assert data["levels"][1]["status"] == "locked"


def test_create_game_and_reject_locked_level(client, auth_headers):
    assert client.post("/api/games", headers=auth_headers, json={"level": 2}).status_code == 403
    game = create_game(client, auth_headers)
    assert game["turn"] == "white"
    assert len(game["legal_moves"]) == 20
    assert game["status"] == "in_progress"


def test_illegal_move_is_rejected_without_mutating_game(client, auth_headers):
    game = create_game(client, auth_headers)
    before = client.get(f"/api/games/{game['id']}", headers=auth_headers).json()
    response = client.post(f"/api/games/{game['id']}/move", headers=auth_headers, json={"uci": "e2e5"})
    assert response.status_code == 422
    after = client.get(f"/api/games/{game['id']}", headers=auth_headers).json()
    assert after["fen"] == before["fen"]
    assert after["moves"] == []


def test_legal_player_move_and_ai_reply(client, auth_headers):
    game = create_game(client, auth_headers)
    response = client.post(f"/api/games/{game['id']}/move", headers=auth_headers, json={"uci": "e2e4"})
    assert response.status_code == 200, response.text
    state = response.json()
    assert state["moves"][0]["san"] == "e4"
    assert len(state["moves"]) == 2
    assert state["moves"][1]["is_player_move"] is False
    assert state["turn"] == "white"
    assert state["moves"][0]["analysis"]["wdl"]
    assert abs(sum(state["moves"][0]["analysis"]["wdl"].values()) - 1.0) < 0.001


def test_undo_and_redo_full_turn(client, auth_headers):
    game = create_game(client, auth_headers)
    moved = client.post(f"/api/games/{game['id']}/move", headers=auth_headers, json={"uci": "d2d4"}).json()
    assert len(moved["moves"]) == 2
    undone = client.post(f"/api/games/{game['id']}/undo", headers=auth_headers)
    assert undone.status_code == 200
    assert undone.json()["moves"] == []
    assert undone.json()["can_redo"] is True
    redone = client.post(f"/api/games/{game['id']}/redo", headers=auth_headers)
    assert redone.status_code == 200
    assert len(redone.json()["moves"]) == 2


def test_game_ownership_isolation(client):
    first = client.post("/api/auth/guest").json()["access_token"]
    second = client.post("/api/auth/guest").json()["access_token"]
    game = create_game(client, {"Authorization": f"Bearer {first}"})
    response = client.get(f"/api/games/{game['id']}", headers={"Authorization": f"Bearer {second}"})
    assert response.status_code == 404


def test_ai_choose_move_is_legal(client, auth_headers):
    response = client.post(
        "/api/ai/choose-move",
        headers=auth_headers,
        json={"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "level": 1},
    )
    assert response.status_code == 200
    uci = response.json()["uci"]
    import chess
    assert chess.Move.from_uci(uci) in chess.Board().legal_moves


def test_analyze_mate_position(client, auth_headers):
    response = client.post(
        "/api/ai/analyze",
        headers=auth_headers,
        json={"fen": "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1", "level": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["best_san"].endswith("#")
    assert data["wdl"]["white"] > 0.9


def test_lessons_are_valid_and_attempt_is_server_checked(client, auth_headers):
    categories = client.get("/api/lessons/categories", headers=auth_headers).json()["categories"]
    assert len(categories) == 6
    assert sum(category["lesson_count"] for category in categories) >= 12
    lesson = client.get("/api/lessons/back-rank-finish", headers=auth_headers).json()
    assert lesson["practice_legal_moves"]
    bad = client.post("/api/lessons/back-rank-finish/attempt", headers=auth_headers, json={"moves": ["a1a7"]})
    assert bad.status_code == 200
    assert bad.json()["passed"] is False
    good = client.post("/api/lessons/back-rank-finish/attempt", headers=auth_headers, json={"moves": ["a1a8"]})
    assert good.status_code == 200
    assert good.json()["passed"] is True
    assert good.json()["score"] == 100


def test_import_valid_pgn_is_graded_without_progression(client, auth_headers):
    pgn = '[Result "1-0"]\n\n1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0'
    before = client.get("/api/levels/progress", headers=auth_headers).json()
    response = client.post(
        "/api/games/import-pgn",
        headers=auth_headers,
        json={"pgn": pgn, "player_color": "white"},
    )
    assert response.status_code == 201, response.text
    state = response.json()
    assert state["source"] == "pgn"
    assert state["status"] == "white_win"
    assert len(state["moves"]) == 7
    assert state["moves"][-1]["san"] == "Qxf7#"
    assert state["moves"][0]["is_player_move"] is True
    assert state["moves"][1]["is_player_move"] is False
    analysis = client.get(f"/api/games/{state['id']}/analysis", headers=auth_headers).json()
    assert analysis["quality_counts"]
    after = client.get("/api/levels/progress", headers=auth_headers).json()
    assert after["progress"] == before["progress"]


def test_import_invalid_pgn_is_rejected(client, auth_headers):
    response = client.post(
        "/api/games/import-pgn",
        headers=auth_headers,
        json={"pgn": "[Result \"1-0\"]\n\n1. e4 e5 2. NotAMove", "player_color": "white"},
    )
    assert response.status_code == 400


def test_analytics_are_derived_from_records(client, auth_headers):
    game = create_game(client, auth_headers)
    client.post(f"/api/games/{game['id']}/move", headers=auth_headers, json={"uci": "e2e4"})
    overview = client.get("/api/analytics/overview", headers=auth_headers)
    assert overview.status_code == 200
    assert overview.json()["stats"]["total_games"] >= 0
    quality = client.get("/api/analytics/move-quality", headers=auth_headers)
    assert quality.status_code == 200
    assert quality.json()["total_moves"] >= 1

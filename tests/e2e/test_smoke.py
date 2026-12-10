"""Browser smoke tests against a running development server.

Run:
    .venv/Scripts/python.exe tests/e2e/test_smoke.py

Requires Google Chrome and `pip install -r requirements-dev.txt`.
"""
from __future__ import annotations

import os
import sys

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("E2E_BASE_URL", "http://127.0.0.1:8000")
PGN = '[Result "1-0"]\n\n1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0'


def main() -> None:
    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1100})
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))

        # Dashboard creates a guest session and renders real API data.
        page.goto(f"{BASE}/", wait_until="domcontentloaded")
        expect(page).to_have_title("Dashboard · Adaptive Chess Intelligence")
        expect(page.locator("#dashboard-stats .stat-card")).to_have_count(4, timeout=20_000)
        expect(page.locator("#level-journey .rail-node")).to_have_count(10, timeout=20_000)
        print("dashboard: ok")

        # Play one legal move and wait for the AI reply.
        page.goto(f"{BASE}/game.html", wait_until="domcontentloaded")
        expect(page.locator("#game-board .square")).to_have_count(64, timeout=20_000)
        page.locator('[data-square="e2"]').click()
        page.locator('[data-square="e4"]').click()
        expect(page.locator("#move-count")).to_have_text("2 moves", timeout=30_000)
        expect(page.locator("#move-list")).to_contain_text("e4")
        print("gameplay: ok")

        # Import a PGN and verify the review page receives it.
        page.goto(f"{BASE}/", wait_until="domcontentloaded")
        page.locator("#import-pgn-inline").click()
        page.locator("#pgn-text").fill(PGN)
        page.locator("#pgn-submit").click()
        page.wait_for_url("**/analysis.html?game=*", timeout=30_000)
        expect(page.locator(".analysis-main-panel")).to_be_visible(timeout=30_000)
        expect(page.locator(".analysis-main-panel")).to_contain_text("Qxf7#", timeout=30_000)
        print("pgn import: ok")

        # Learning academy opens a validated lesson and reveals its solution.
        page.goto(f"{BASE}/learning.html", wait_until="domcontentloaded")
        expect(page.locator(".lesson-card").first).to_be_visible(timeout=20_000)
        page.locator(".lesson-card").first.click()
        expect(page.locator("#practice-board .square")).to_have_count(64, timeout=20_000)
        page.locator("#reveal-solution").click()
        expect(page.locator("#solution-panel")).to_be_visible(timeout=10_000)
        print("academy: ok")

        browser.close()

    if errors:
        print("browser page errors:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        raise SystemExit(1)
    print("browser smoke tests passed")


if __name__ == "__main__":
    main()

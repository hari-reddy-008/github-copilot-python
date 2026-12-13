import copy
import os
import subprocess
import sys
from pathlib import Path

import pytest

import app

STARTER_DIRECTORY = Path(__file__).resolve().parents[1] / "starter"


VALID_SOLUTION = [
    [5, 3, 4, 6, 7, 8, 9, 1, 2],
    [6, 7, 2, 1, 9, 5, 3, 4, 8],
    [1, 9, 8, 3, 4, 2, 5, 6, 7],
    [8, 5, 9, 7, 6, 1, 4, 2, 3],
    [4, 2, 6, 8, 5, 3, 7, 9, 1],
    [7, 1, 3, 9, 2, 4, 8, 5, 6],
    [9, 6, 1, 5, 3, 7, 2, 8, 4],
    [2, 8, 7, 4, 1, 9, 6, 3, 5],
    [3, 4, 5, 2, 8, 6, 1, 7, 9],
]


def _start_game(monkeypatch, client, puzzle=None):
    if puzzle is None:
        puzzle = copy.deepcopy(VALID_SOLUTION)
        puzzle[0][0] = 0
        puzzle[0][1] = 0

    def generate_puzzle(clues):
        return puzzle, copy.deepcopy(VALID_SOLUTION)

    monkeypatch.setattr(app.sudoku_logic, "generate_puzzle", generate_puzzle)
    response = client.get("/new?clues=35")
    assert response.status_code == 200
    return puzzle


def test_get_root_renders_the_game_page(client):
    response = client.get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert 'id="difficulty-selector"' in page
    assert '<option value="easy">Easy</option>' in page
    assert '<option value="medium" selected>Medium</option>' in page
    assert '<option value="hard">Hard</option>' in page


def test_get_new_returns_puzzle_and_stores_game(monkeypatch, client):
    puzzle = [[0 for _ in range(9)] for _ in range(9)]
    solution = [[1 for _ in range(9)] for _ in range(9)]
    requested_clues = []

    def generate_puzzle(clues):
        requested_clues.append(clues)
        return puzzle, solution

    monkeypatch.setattr(app.sudoku_logic, "generate_puzzle", generate_puzzle)

    response = client.get("/new?clues=30")
    response_data = response.get_json()

    assert response.status_code == 200
    assert response_data == {"puzzle": puzzle}
    assert len(response_data["puzzle"]) == 9
    assert all(len(row) == 9 for row in response_data["puzzle"])
    assert requested_clues == [30]
    assert app.CURRENT["puzzle"] == puzzle
    assert app.CURRENT["solution"] == solution


@pytest.mark.parametrize(
    "clues",
    [
        pytest.param(45, id="easy"),
        pytest.param(35, id="medium"),
        pytest.param(27, id="hard"),
    ],
)
def test_get_new_accepts_difficulty_clue_counts(monkeypatch, client, clues):
    puzzle = [[0 for _ in range(9)] for _ in range(9)]
    solution = [[1 for _ in range(9)] for _ in range(9)]
    requested_clues = []

    def generate_puzzle(requested):
        requested_clues.append(requested)
        return puzzle, solution

    monkeypatch.setattr(app.sudoku_logic, "generate_puzzle", generate_puzzle)

    response = client.get(f"/new?clues={clues}")

    assert response.status_code == 200
    assert response.get_json() == {"puzzle": puzzle}
    assert requested_clues == [clues]


@pytest.mark.parametrize("clues", ["not-a-number", "16", "82"])
def test_get_new_returns_clear_error_for_invalid_clue_counts(client, clues):
    response = client.get(f"/new?clues={clues}")

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "clues must be an integer between 17 and 81"
    }
    assert app.CURRENT["puzzle"] is None
    assert app.CURRENT["solution"] is None


def test_hint_returns_correct_value_for_an_empty_cell_without_overwriting_entry(
    monkeypatch, client
):
    puzzle = _start_game(monkeypatch, client)
    board = copy.deepcopy(puzzle)
    board[0][1] = VALID_SOLUTION[0][1]
    monkeypatch.setattr(app.random, "choice", lambda cells: cells[0])

    response = client.post("/hint", json={"board": board})
    data = response.get_json()

    assert response.status_code == 200
    assert data == {
        "row": 0,
        "col": 0,
        "value": VALID_SOLUTION[0][0],
        "hints_used": 1,
    }
    assert "solution" not in data
    assert app.CURRENT["hinted_cells"] == {(0, 0)}


def test_hint_locks_the_selected_cell_and_tracks_hint_count(monkeypatch, client):
    puzzle = _start_game(monkeypatch, client)
    board = copy.deepcopy(puzzle)
    monkeypatch.setattr(app.random, "choice", lambda cells: cells[0])

    first_hint = client.post("/hint", json={"board": board}).get_json()
    board[first_hint["row"]][first_hint["col"]] = first_hint["value"]
    second_response = client.post("/hint", json={"board": board})
    second_hint = second_response.get_json()

    assert second_response.status_code == 200
    assert (second_hint["row"], second_hint["col"]) == (0, 1)
    assert second_hint["hints_used"] == 2
    assert app.CURRENT["hinted_cells"] == {(0, 0), (0, 1)}

    board[0][0] = 4
    locked_response = client.post("/hint", json={"board": board})
    assert locked_response.status_code == 400
    assert locked_response.get_json()["error"] == "Hinted cells cannot be modified"


def test_new_game_resets_server_hint_state(monkeypatch, client):
    puzzle = _start_game(monkeypatch, client)
    monkeypatch.setattr(app.random, "choice", lambda cells: cells[0])
    client.post("/hint", json={"board": copy.deepcopy(puzzle)})

    response = client.get("/new?clues=35")

    assert response.status_code == 200
    assert app.CURRENT["hints_used"] == 0
    assert app.CURRENT["hinted_cells"] == set()


def test_hint_rejects_attempts_to_change_a_prefilled_cell(monkeypatch, client):
    puzzle = _start_game(monkeypatch, client)
    board = copy.deepcopy(puzzle)
    board[0][2] = 0

    response = client.post("/hint", json={"board": board})

    assert response.status_code == 400
    assert response.get_json()["error"] == "Prefilled cells cannot be modified"


def test_hint_returns_error_when_no_game_is_active(client):
    response = client.post(
        "/hint", json={"board": app.sudoku_logic.create_empty_board()}
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "No game in progress"}


def test_hint_returns_friendly_error_for_a_full_board(monkeypatch, client):
    _start_game(monkeypatch, client, puzzle=copy.deepcopy(VALID_SOLUTION))

    response = client.post("/hint", json={"board": copy.deepcopy(VALID_SOLUTION)})

    assert response.status_code == 409
    assert response.get_json() == {
        "error": "No empty cells are available for a hint"
    }


@pytest.mark.parametrize("endpoint", ["/check", "/hint"])
def test_game_endpoints_reject_malformed_json(client, endpoint):
    response = client.post(
        endpoint, data="{malformed", content_type="application/json"
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "Request body must be a JSON object"}


@pytest.mark.parametrize(
    "board",
    [
        [[0] * 9 for _ in range(8)],
        [[0] * 9 for _ in range(9 - 1)] + [[0] * 8],
        [[0] * 8 + [10]] + [[0] * 9 for _ in range(8)],
        [[0] * 8 + [True]] + [[0] * 9 for _ in range(8)],
    ],
    ids=["too-few-rows", "short-row", "value-over-9", "boolean-value"],
)
def test_check_rejects_malformed_board(client, board):
    response = client.post("/check", json={"board": board})

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_check_reports_incorrect_entries_and_never_solves_incomplete_board(
    monkeypatch, client
):
    puzzle = _start_game(monkeypatch, client)
    incomplete = client.post("/check", json={"board": puzzle}).get_json()
    incorrect_board = copy.deepcopy(VALID_SOLUTION)
    incorrect_board[0][0] = 1
    incorrect = client.post("/check", json={"board": incorrect_board}).get_json()
    solved = client.post("/check", json={"board": VALID_SOLUTION}).get_json()

    assert incomplete["solved"] is False
    assert incomplete["incorrect"] == []
    assert incorrect["solved"] is False
    assert incorrect["incorrect"] == [[0, 0]]
    assert solved == {"incorrect": [], "solved": True}


def test_game_state_is_isolated_between_flask_sessions(monkeypatch, client):
    _start_game(monkeypatch, client)
    another_client = app.app.test_client()

    response = another_client.post(
        "/hint",
        json={"board": app.sudoku_logic.create_empty_board()},
        headers={"X-Game-ID": client.get("/new").headers["X-Game-ID"]},
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "No game in progress"}


def test_game_ids_are_opaque_and_allow_same_browser_tabs_to_stay_isolated(
    monkeypatch, client
):
    puzzles = []

    def generate_puzzle(clues):
        puzzle = copy.deepcopy(VALID_SOLUTION)
        puzzle[0][len(puzzles)] = 0
        puzzles.append(puzzle)
        return puzzle, copy.deepcopy(VALID_SOLUTION)

    monkeypatch.setattr(app.sudoku_logic, "generate_puzzle", generate_puzzle)
    first_response = client.get("/new?clues=35")
    first_game_id = first_response.headers["X-Game-ID"]
    second_response = client.get("/new?clues=35")
    second_game_id = second_response.headers["X-Game-ID"]

    assert len(first_game_id) >= 32
    assert len(second_game_id) >= 32
    assert first_game_id != second_game_id
    assert app.app.config["SECRET_KEY"] not in first_response.get_data(as_text=True)
    assert "solution" not in first_response.get_json()

    monkeypatch.setattr(app.random, "choice", lambda cells: cells[0])
    first_tab_hint = client.post(
        "/hint",
        json={"board": copy.deepcopy(puzzles[0])},
        headers={"X-Game-ID": first_game_id},
    )
    second_tab_hint = client.post(
        "/hint",
        json={"board": copy.deepcopy(puzzles[1])},
        headers={"X-Game-ID": second_game_id},
    )

    assert first_tab_hint.status_code == 200
    assert (first_tab_hint.get_json()["row"], first_tab_hint.get_json()["col"]) == (0, 0)
    assert second_tab_hint.status_code == 200
    assert (second_tab_hint.get_json()["row"], second_tab_hint.get_json()["col"]) == (0, 1)


def test_production_requires_a_persistent_secret_key():
    environment = os.environ.copy()
    environment["APP_ENV"] = "production"
    environment.pop("FLASK_ENV", None)
    environment.pop("FLASK_SECRET_KEY", None)

    missing_key = subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=STARTER_DIRECTORY,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert missing_key.returncode != 0
    assert "FLASK_SECRET_KEY must be configured in production" in missing_key.stderr


def test_game_id_cannot_be_used_from_a_different_session(monkeypatch, client):
    _start_game(monkeypatch, client)
    owner_game = client.get("/new?clues=35")
    another_client = app.app.test_client()

    response = another_client.post(
        "/hint",
        json={"board": app.sudoku_logic.create_empty_board()},
        headers={"X-Game-ID": owner_game.headers["X-Game-ID"]},
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "No game in progress"}


def test_post_check_returns_error_when_no_game_is_active(client):
    response = client.post(
        "/check", json={"board": app.sudoku_logic.create_empty_board()}
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "No game in progress"}
    assert app.CURRENT["solution"] is None

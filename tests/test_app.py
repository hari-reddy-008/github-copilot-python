import app


def test_get_root_renders_the_game_page(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.mimetype == "text/html"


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


def test_post_check_returns_error_when_no_game_is_active(client):
    response = client.post(
        "/check", json={"board": app.sudoku_logic.create_empty_board()}
    )

    assert response.status_code == 400
    assert response.get_json() == {"error": "No game in progress"}
    assert app.CURRENT["solution"] is None

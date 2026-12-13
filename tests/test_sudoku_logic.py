import copy

import pytest

import sudoku_logic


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

KNOWN_UNIQUE_CLUE_POSITIONS = {
    (0, 0), (0, 1), (0, 4),
    (1, 0), (1, 3), (1, 4), (1, 5),
    (2, 1), (2, 2), (2, 7),
    (3, 0), (3, 4), (3, 8),
    (4, 0), (4, 3), (4, 5), (4, 8),
    (5, 0), (5, 4), (5, 8),
    (6, 1), (6, 6), (6, 7),
    (7, 3), (7, 4), (7, 5), (7, 8),
    (8, 4), (8, 7), (8, 8),
}


def assert_board_has_valid_dimensions(board):
    """Assert a Sudoku board has exactly nine rows and nine cells per row."""
    assert len(board) == sudoku_logic.SIZE
    assert all(len(row) == sudoku_logic.SIZE for row in board)


def assert_solution_is_valid(board):
    """Check all rows, columns, and 3x3 boxes contain digits 1 through 9."""
    expected_digits = set(range(1, sudoku_logic.SIZE + 1))
    assert_board_has_valid_dimensions(board)

    assert all(set(row) == expected_digits for row in board)
    assert all(
        {board[row][col] for row in range(sudoku_logic.SIZE)} == expected_digits
        for col in range(sudoku_logic.SIZE)
    )
    assert all(
        {
            board[row][col]
            for row in range(box_row, box_row + 3)
            for col in range(box_col, box_col + 3)
        }
        == expected_digits
        for box_row in range(0, sudoku_logic.SIZE, 3)
        for box_col in range(0, sudoku_logic.SIZE, 3)
    )


def make_known_unique_40_clue_positions():
    """Extend a known unique 30-clue pattern with ten solution cells."""
    positions = set(KNOWN_UNIQUE_CLUE_POSITIONS)
    for row in range(sudoku_logic.SIZE):
        for col in range(sudoku_logic.SIZE):
            if len(positions) == 40:
                return positions
            positions.add((row, col))
    return positions


def test_create_empty_board_has_nine_rows_and_columns_of_empty_cells():
    board = sudoku_logic.create_empty_board()

    assert_board_has_valid_dimensions(board)
    assert all(cell == sudoku_logic.EMPTY for row in board for cell in row)


def test_deep_copy_is_independent_of_original_board():
    original = sudoku_logic.create_empty_board()
    copied = sudoku_logic.deep_copy(original)

    copied[0][0] = 7

    assert original[0][0] == sudoku_logic.EMPTY
    assert copied[0][0] == 7
    assert copied is not original
    assert copied[0] is not original[0]


def test_is_safe_accepts_a_digit_that_does_not_conflict():
    board = copy.deepcopy(VALID_SOLUTION)
    board[0][0] = sudoku_logic.EMPTY

    assert sudoku_logic.is_safe(board, 0, 0, 5) is True


@pytest.mark.parametrize(
    ("conflict_row", "conflict_col"),
    [(0, 4), (5, 0), (1, 1)],
    ids=["same-row", "same-column", "same-box"],
)
def test_is_safe_rejects_a_digit_already_in_row_column_or_box(
    conflict_row, conflict_col
):
    board = sudoku_logic.create_empty_board()
    board[conflict_row][conflict_col] = 5

    assert sudoku_logic.is_safe(board, 0, 0, 5) is False


def test_fill_board_completes_a_nearly_solved_board(monkeypatch):
    board = copy.deepcopy(VALID_SOLUTION)
    board[0][0] = sudoku_logic.EMPTY
    monkeypatch.setattr(sudoku_logic.random, "shuffle", lambda values: None)

    assert sudoku_logic.fill_board(board) is True
    assert_solution_is_valid(board)
    assert board == VALID_SOLUTION


def test_count_solutions_returns_one_for_a_completed_board():
    board = copy.deepcopy(VALID_SOLUTION)

    assert sudoku_logic.count_solutions(board) == 1
    assert board == VALID_SOLUTION


def test_count_solutions_returns_two_for_a_puzzle_with_multiple_solutions():
    board = sudoku_logic.create_empty_board()
    original = copy.deepcopy(board)

    assert sudoku_logic.count_solutions(board) == 2
    assert board == original


def test_count_solutions_returns_zero_for_conflicting_givens():
    board = copy.deepcopy(VALID_SOLUTION)
    board[0][1] = board[0][0]

    assert sudoku_logic.count_solutions(board) == 0


def test_generate_puzzle_has_valid_solution_and_requested_clue_count(monkeypatch):
    clues = 40
    retained_positions = make_known_unique_40_clue_positions()

    def fill_with_known_solution(board):
        board[:] = copy.deepcopy(VALID_SOLUTION)
        return True

    def order_removals(positions):
        positions.sort(key=lambda position: position in retained_positions)

    monkeypatch.setattr(sudoku_logic, "fill_board", fill_with_known_solution)
    # Remove cells outside a known unique 40-clue subset first.
    monkeypatch.setattr(sudoku_logic.random, "shuffle", order_removals)

    puzzle, solution = sudoku_logic.generate_puzzle(clues=clues)

    assert_board_has_valid_dimensions(puzzle)
    assert_board_has_valid_dimensions(solution)
    assert_solution_is_valid(solution)
    assert sum(cell != sudoku_logic.EMPTY for row in puzzle for cell in row) == clues
    assert sudoku_logic.count_solutions(puzzle) == 1
    assert solution == VALID_SOLUTION


@pytest.mark.parametrize("clues", [-1, 0, 16, 82])
def test_generate_puzzle_rejects_clue_counts_outside_supported_range(clues):
    with pytest.raises(ValueError, match="between 17 and 81"):
        sudoku_logic.generate_puzzle(clues=clues)


def test_generate_puzzle_raises_after_bounded_generation_attempts(monkeypatch):
    attempts = []

    def fill_with_known_solution(board):
        board[:] = copy.deepcopy(VALID_SOLUTION)
        return True

    def fail_removal_attempt(board, clues):
        attempts.append(clues)
        return False

    monkeypatch.setattr(sudoku_logic, "MAX_GENERATION_ATTEMPTS", 2)
    monkeypatch.setattr(sudoku_logic, "fill_board", fill_with_known_solution)
    monkeypatch.setattr(sudoku_logic, "_try_remove_cells", fail_removal_attempt)

    with pytest.raises(RuntimeError, match="after 2 attempts"):
        sudoku_logic.generate_puzzle(clues=40)

    assert attempts == [40, 40]

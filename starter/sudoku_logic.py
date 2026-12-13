import copy
import random

SIZE = 9
EMPTY = 0
MIN_CLUES = 17
MAX_CLUES = SIZE * SIZE
MAX_GENERATION_ATTEMPTS = 10

def deep_copy(board):
    return copy.deepcopy(board)

def create_empty_board():
    return [[EMPTY for _ in range(SIZE)] for _ in range(SIZE)]

def is_safe(board, row, col, num):
    # Check row and column
    for x in range(SIZE):
        if board[row][x] == num or board[x][col] == num:
            return False
    # Check 3x3 box
    start_row = row - row % 3
    start_col = col - col % 3
    for i in range(3):
        for j in range(3):
            if board[start_row + i][start_col + j] == num:
                return False
    return True

def fill_board(board):
    for row in range(SIZE):
        for col in range(SIZE):
            if board[row][col] == EMPTY:
                possible = list(range(1, SIZE + 1))
                random.shuffle(possible)
                for candidate in possible:
                    if is_safe(board, row, col, candidate):
                        board[row][col] = candidate
                        if fill_board(board):
                            return True
                        board[row][col] = EMPTY
                return False
    return True


def count_solutions(board):
    """Return 0, 1, or 2 (meaning two or more) solutions for a Sudoku board."""
    if len(board) != SIZE or any(len(row) != SIZE for row in board):
        return 0

    row_values = [set() for _ in range(SIZE)]
    col_values = [set() for _ in range(SIZE)]
    box_values = [set() for _ in range(SIZE)]

    for row in range(SIZE):
        for col in range(SIZE):
            value = board[row][col]
            if not isinstance(value, int) or isinstance(value, bool):
                return 0
            if value == EMPTY:
                continue
            if value < 1 or value > SIZE:
                return 0

            box = (row // 3) * 3 + col // 3
            if (
                value in row_values[row]
                or value in col_values[col]
                or value in box_values[box]
            ):
                return 0
            row_values[row].add(value)
            col_values[col].add(value)
            box_values[box].add(value)

    def search():
        best_row = None
        best_col = None
        best_candidates = None

        for row in range(SIZE):
            for col in range(SIZE):
                if board[row][col] != EMPTY:
                    continue
                candidates = [
                    value
                    for value in range(1, SIZE + 1)
                    if is_safe(board, row, col, value)
                ]
                if not candidates:
                    return 0
                if best_candidates is None or len(candidates) < len(best_candidates):
                    best_row = row
                    best_col = col
                    best_candidates = candidates
                    if len(candidates) == 1:
                        break
            if best_candidates is not None and len(best_candidates) == 1:
                break

        if best_candidates is None:
            return 1

        solution_count = 0
        for candidate in best_candidates:
            board[best_row][best_col] = candidate
            try:
                solution_count += search()
            finally:
                board[best_row][best_col] = EMPTY
            if solution_count >= 2:
                return 2
        return solution_count

    return search()


def _validate_clue_count(clues):
    if (
        not isinstance(clues, int)
        or isinstance(clues, bool)
        or clues < MIN_CLUES
        or clues > MAX_CLUES
    ):
        raise ValueError(
            f"clues must be an integer between {MIN_CLUES} and {MAX_CLUES}"
        )


def _try_remove_cells(board, clues):
    """Attempt one randomized removal order, restoring the board on failure."""
    original = deep_copy(board)
    current_clues = sum(cell != EMPTY for row in board for cell in row)
    if current_clues != MAX_CLUES or count_solutions(board) != 1:
        return False

    positions = [
        (row, col)
        for row in range(SIZE)
        for col in range(SIZE)
    ]
    random.shuffle(positions)

    for row, col in positions:
        if current_clues == clues:
            break
        value = board[row][col]
        if value == EMPTY:
            continue

        board[row][col] = EMPTY
        if count_solutions(board) == 1:
            current_clues -= 1
        else:
            board[row][col] = value

    if current_clues == clues:
        return True

    for row in range(SIZE):
        board[row][:] = original[row]
    return False


def remove_cells(board, clues):
    """Remove clues while preserving a unique solution, or raise if impossible."""
    _validate_clue_count(clues)
    if not _try_remove_cells(board, clues):
        raise RuntimeError(
            f"Could not reach exactly {clues} clues while preserving uniqueness"
        )

def generate_puzzle(clues=35):
    """Generate a puzzle with exactly ``clues`` clues and one valid solution."""
    _validate_clue_count(clues)

    for _ in range(MAX_GENERATION_ATTEMPTS):
        board = create_empty_board()
        if not fill_board(board):
            continue
        solution = deep_copy(board)
        if not _try_remove_cells(board, clues):
            continue

        puzzle = deep_copy(board)
        return puzzle, solution

    raise RuntimeError(
        "Could not generate a unique Sudoku puzzle with exactly "
        f"{clues} clues after {MAX_GENERATION_ATTEMPTS} attempts"
    )

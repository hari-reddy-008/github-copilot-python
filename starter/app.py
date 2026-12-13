import os
import random
import secrets

from flask import Flask, render_template, jsonify, request
from flask import session
import sudoku_logic

app = Flask(__name__)
IS_PRODUCTION = any(
    os.environ.get(name, '').lower() == 'production'
    for name in ('APP_ENV', 'FLASK_ENV')
)
SECRET_KEY = os.environ.get('FLASK_SECRET_KEY')
if IS_PRODUCTION and not SECRET_KEY:
    raise RuntimeError('FLASK_SECRET_KEY must be configured in production')

app.config.update(
    SECRET_KEY=SECRET_KEY or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=IS_PRODUCTION,
)

# Game solutions stay server-side and are isolated by the signed Flask session.
GAMES = {}
CURRENT = {
    'puzzle': None,
    'solution': None,
    'hinted_cells': set(),
    'hints_used': 0
}


def _json_error(message, status=400):
    return jsonify({'error': message}), status


def _read_board_request():
    if not request.is_json:
        return None, _json_error('Content-Type must be application/json')

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, _json_error('Request body must be a JSON object')

    board = data.get('board')
    if (
        not isinstance(board, list)
        or len(board) != sudoku_logic.SIZE
        or any(
            not isinstance(row, list) or len(row) != sudoku_logic.SIZE
            for row in board
        )
    ):
        return None, _json_error('board must be a 9x9 array')

    if any(
        type(value) is not int or value < 0 or value > sudoku_logic.SIZE
        for row in board
        for value in row
    ):
        return None, _json_error('board values must be integers from 0 to 9')

    return board, None


def _current_game():
    browser_id = session.get('browser_id')
    game_id = request.headers.get('X-Game-ID') or session.get('game_id')
    if browser_id is None or game_id is None:
        return None
    game = GAMES.get(game_id)
    if game is None or game.get('owner_id') != browser_id:
        return None
    return game


def _store_current_game(game):
    browser_id = session.get('browser_id')
    if browser_id is None:
        browser_id = secrets.token_urlsafe(32)
        session['browser_id'] = browser_id
    game_id = secrets.token_urlsafe(24)
    session['game_id'] = game_id
    GAMES[game_id] = {**game, 'owner_id': browser_id}

    # Keep CURRENT as a compatibility view for existing code and tests.
    CURRENT.clear()
    CURRENT.update({key: value for key, value in game.items() if key != 'owner_id'})
    return game_id


def _locked_cell_error(board, game):
    for row in range(sudoku_logic.SIZE):
        for col in range(sudoku_logic.SIZE):
            puzzle_value = game['puzzle'][row][col]
            if puzzle_value != sudoku_logic.EMPTY and board[row][col] != puzzle_value:
                return 'Prefilled cells cannot be modified'

            if (row, col) in game['hinted_cells']:
                if board[row][col] != game['solution'][row][col]:
                    return 'Hinted cells cannot be modified'
    return None


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/new')
def new_game():
    try:
        clues = int(request.args.get('clues', 35))
    except (TypeError, ValueError):
        return jsonify({
            'error': 'clues must be an integer between 17 and 81'
        }), 400

    try:
        puzzle, solution = sudoku_logic.generate_puzzle(clues)
    except ValueError as error:
        return jsonify({'error': str(error)}), 400
    except RuntimeError as error:
        return jsonify({'error': str(error)}), 503

    game_id = _store_current_game({
        'puzzle': puzzle,
        'solution': solution,
        'hinted_cells': set(),
        'hints_used': 0
    })
    response = jsonify({'puzzle': puzzle})
    response.headers['X-Game-ID'] = game_id
    return response


@app.route('/hint', methods=['POST'])
def get_hint():
    board, error = _read_board_request()
    if error is not None:
        return error

    game = _current_game()
    if game is None:
        return _json_error('No game in progress', 400)

    locked_error = _locked_cell_error(board, game)
    if locked_error is not None:
        return _json_error(locked_error, 400)

    empty_cells = [
        (row, col)
        for row in range(sudoku_logic.SIZE)
        for col in range(sudoku_logic.SIZE)
        if (
            game['puzzle'][row][col] == sudoku_logic.EMPTY
            and board[row][col] == sudoku_logic.EMPTY
            and (row, col) not in game['hinted_cells']
        )
    ]
    if not empty_cells:
        return _json_error('No empty cells are available for a hint', 409)

    row, col = random.choice(empty_cells)
    game['hinted_cells'].add((row, col))
    game['hints_used'] += 1
    CURRENT.clear()
    CURRENT.update({key: value for key, value in game.items() if key != 'owner_id'})

    return jsonify({
        'row': row,
        'col': col,
        'value': game['solution'][row][col],
        'hints_used': game['hints_used']
    })


@app.route('/check', methods=['POST'])
def check_solution():
    board, error = _read_board_request()
    if error is not None:
        return error

    game = _current_game()
    if game is None:
        return jsonify({'error': 'No game in progress'}), 400

    locked_error = _locked_cell_error(board, game)
    if locked_error is not None:
        return _json_error(locked_error, 400)

    incorrect = []
    solved = True
    for i in range(sudoku_logic.SIZE):
        for j in range(sudoku_logic.SIZE):
            if board[i][j] != game['solution'][i][j]:
                solved = False
                if board[i][j] != sudoku_logic.EMPTY:
                    incorrect.append([i, j])
    return jsonify({'incorrect': incorrect, 'solved': solved})

if __name__ == '__main__':
    app.run(debug=not IS_PRODUCTION and os.environ.get('FLASK_DEBUG') == '1')
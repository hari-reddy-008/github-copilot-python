# Sudoku Game

A browser-based Sudoku game served by Flask. Choose a difficulty, solve a puzzle, request a limited-cell hint, and track your time and digit counts. Completed scores and the selected theme are saved in the browser.

## Features

- Puzzle generation at Easy (45 clues), Medium (35 clues), and Hard (27 clues).
- Unique-solution puzzle generation with bounded retries.
- Server-validated solution checking and hints.
- Per-browser game state; solutions are kept on the server and are not included in API responses.
- Elapsed-time display, immediate row/column/box conflict feedback, and locked hint cells.
- Light/dark themes and a local Top 10 leaderboard.
- Responsive board and keyboard navigation through editable cells.

The leaderboard is browser-local convenience data and is not tamper-resistant. Do not use it as an authoritative ranking for prizes or competition; that requires server-side score recording and validation.

## Requirements and installation

Use Python 3.8 or newer and a modern browser. Node.js is optional and is only needed to run the frontend unit tests.

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

The development requirements include Flask and pytest. Local development remains convenient: without a production environment flag, the app generates a random secret when it starts. Existing sessions are invalidated when the local process restarts.

For production, set `APP_ENV=production` (or `FLASK_ENV=production`) and configure a persistent, randomly generated `FLASK_SECRET_KEY` through the deployment platform's secret manager. For example, generate a value with:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Set that value in the process environment before launching the application. Keep it stable across restarts and workers, do not commit it to source control, and do not render or return it to the browser. The app refuses to start in production if it is missing, and production session cookies are marked `Secure`, `HttpOnly`, and `SameSite=Lax`.

For PowerShell, after generating the value, configure the current process before starting the WSGI service:

```powershell
$env:APP_ENV = "production"
$env:FLASK_SECRET_KEY = "<paste the generated value here>"
```

In a real deployment, configure both variables in the hosting platform or service manager so they are restored consistently after restarts; do not put the key in this README, a checked-in `.env` file, or browser code.

## Run the application

From the repository root, with the virtual environment active:

```powershell
python starter\app.py
```

Open <http://127.0.0.1:5000> in a browser. Game state is held in process memory and is lost when the server restarts. This is suitable only for local, single-process development. Multi-worker or production deployments require a shared persistent store (for example Redis or a database) for game state, with expiration and atomic updates; a fixed session secret alone does not make the in-memory state shared between workers.

The application entry point does not enable Flask debug mode by default. `FLASK_DEBUG=1` is available only for local development and is ignored when the production environment flag is set. Use a production WSGI server rather than Flask's built-in development server for deployment.

## Run tests

Run the complete Python suite from the repository root:

```powershell
python -m pytest -v
```

The frontend timer and difficulty mapping tests use Node's built-in test runner:

```powershell
node --test tests/test_frontend.js
node --check starter\static\main.js
```

### Test coverage summary

- Sudoku board creation, copying, safety checks, filling, clue counts, and unique-solution generation.
- Flask routes, difficulty clue counts, malformed input validation, session isolation, hint selection/locking, and solution checking.
- JavaScript timer formatting, interval reset/stop behavior, and difficulty-to-clue mapping.

## Sudoku uniqueness algorithm

The generator fills a complete valid board, then shuffles candidate clue positions. It tentatively removes a clue and uses a backtracking counter to count completions, stopping as soon as it finds a second solution. A removal is kept only when the puzzle still has exactly one solution. Generation retries a bounded number of times to reach the requested clue count; invalid clue counts are rejected, and an exhausted retry budget raises an error rather than returning a puzzle that violates the requirements.

## Project structure

```text
github-copilot-python/
├── .github/
│   └── copilot-instructions.md
├── Screenshots/                 # Capture genuine screenshots here
├── starter/
│   ├── app.py
│   ├── sudoku_logic.py
│   ├── requirements.txt
│   ├── static/
│   │   ├── main.js
│   │   └── styles.css
│   └── templates/
│       └── index.html
├── tests/
│   ├── conftest.py
│   ├── test_app.py
│   ├── test_frontend.js
│   └── test_sudoku_logic.py
├── prompts.json
└── requirements-dev.txt
```

## GitHub Copilot assistance

GitHub Copilot was used in the project conversation to help establish baseline tests, reason about unique-solution generation, implement the difficulty selector, and plan and implement the remaining game features. The prompts are summarized in [prompts.json](prompts.json). Review generated changes and run the test suite before sharing or deploying the project.

## Screenshots

The `Screenshots` directory is a placeholder and contains no captured screenshots. Capture these manually from the running application and genuine Copilot conversations:

1. Easy, Medium, and Hard selection with the displayed clue difficulty.
2. Timer, digit counts, and a hinted locked cell.
3. Immediate duplicate-entry feedback in a row, column, or 3x3 box.
4. A correctly completed puzzle with the completion message and leaderboard name prompt.
5. The Top 10 leaderboard and restored dark theme after a refresh.
6. The complete board and controls at a narrow mobile viewport.
7. Genuine Copilot conversations showing the implementation prompts and review/iteration.

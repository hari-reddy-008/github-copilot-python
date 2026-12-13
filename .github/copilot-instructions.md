# Copilot instructions for this project

## Layout and commands

- Flask application and Sudoku logic live in `starter/`.
- Python tests live in `tests/`; run them from the repository root with `python -m pytest -v`.
- JavaScript tests use Node's built-in runner: `node --test tests/test_frontend.js`.
- Check frontend syntax with `node --check starter/static/main.js`.

## Application contracts

- Keep the Flask app compatible with its existing `starter/app.py` and static/template directories.
- `GET /new?clues=N` returns only `{"puzzle": ...}`. Never return the stored solution in an API response.
- Keep game solutions server-side and associate them with the Flask session. Keep `CURRENT` synchronized for existing tests and local compatibility.
- Production must have a stable `FLASK_SECRET_KEY`; never expose it to responses or templates. A random key is acceptable only for local development.
- `GAMES` is process-local development state. A multi-worker deployment needs a shared persistent store and atomic updates. Game IDs must remain unpredictable and bound to the owning signed session.
- Validate request JSON, board dimensions, and integer cell values before using them.
- Hints must select only a currently empty, non-given, non-hinted cell. Track hinted coordinates and reject attempts to alter locked values.
- Determine completion on the server from the submitted board; do not trust a client-side solved flag.
- Preserve `generate_puzzle()` and its unique-solution guarantee unless a requested change requires otherwise.

## Frontend guidance

- Keep difficulty clue counts in sync: Easy 45, Medium 35, Hard 27.
- Use event delegation for board input and preserve keyboard navigation.
- Use CSS variables for themes, text labels/live regions for feedback, and visible focus indicators.
- Treat localStorage data as untrusted: validate parsed entries and render user-provided text with `textContent`.
- Keep timer intervals singular and start timing only after a puzzle has loaded successfully.

## Tests and changes

- Do not delete or weaken existing tests. Prefer deterministic fixtures and mock puzzle generation in route tests.
- Add focused tests for new backend behavior and use the Node test runner for timer behavior.
- Do not commit credentials, fabricated screenshots, or generated solution data.
- Run Python tests, Node tests/syntax checks, and `git diff --check` before considering a change complete.

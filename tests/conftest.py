from pathlib import Path
import sys

import pytest


STARTER_DIRECTORY = Path(__file__).resolve().parents[1] / "starter"
sys.path.insert(0, str(STARTER_DIRECTORY))

import app


@pytest.fixture(autouse=True)
def reset_current_game():
    """Keep each test independent of the Flask app's shared game state."""
    app.GAMES.clear()
    app.CURRENT.clear()
    app.CURRENT.update({
        "puzzle": None,
        "solution": None,
        "hinted_cells": set(),
        "hints_used": 0,
    })
    yield
    app.GAMES.clear()
    app.CURRENT.clear()
    app.CURRENT.update({
        "puzzle": None,
        "solution": None,
        "hinted_cells": set(),
        "hints_used": 0,
    })


@pytest.fixture
def client():
    """Provide a Flask test client without starting the development server."""
    return app.app.test_client()

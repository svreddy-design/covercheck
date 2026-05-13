# api/tests/conftest.py
import os
os.environ.setdefault("FIRESTORE_EMULATOR_HOST", "localhost:8081")
os.environ.setdefault("FIRESTORE_PROJECT_ID", "covercheck-dev")

import pytest
import api.db as db_module


@pytest.fixture(autouse=True)
def reset_firestore_client():
    """Reset the Firestore singleton between tests so each test gets a fresh
    client bound to the current event loop (avoids 'Event loop is closed')."""
    db_module._client = None
    yield
    if db_module._client is not None:
        try:
            db_module._client.close()
        except Exception:
            pass
    db_module._client = None

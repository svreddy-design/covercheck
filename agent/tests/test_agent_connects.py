import pytest
import os
os.environ.setdefault("LIVEKIT_URL", "ws://localhost:7880")
os.environ.setdefault("LIVEKIT_API_KEY", "devkey")
os.environ.setdefault("LIVEKIT_API_SECRET", "secret")

from agent.main import create_agent_session

def test_create_agent_session_returns_session():
    # Pass a dummy key so RealtimeModel doesn't raise at construction time
    session = create_agent_session(api_key="test-key-dummy")
    assert session is not None

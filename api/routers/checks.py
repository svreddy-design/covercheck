import uuid
import json
import os
import subprocess
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from livekit import api as livekit_api

from api.db import save_call, get_call

router = APIRouter()

SUPPORTED_PAYERS = [
    {"id": "aetna", "name": "Aetna"},
    {"id": "uhc", "name": "UnitedHealthcare"},
    {"id": "bcbs", "name": "Blue Cross Blue Shield"},
    {"id": "cigna", "name": "Cigna"},
    {"id": "humana", "name": "Humana"},
]

# Path to the agent venv Python — used to spawn mock IVR in dev mode
_REPO_ROOT = Path(__file__).parent.parent.parent
_AGENT_PYTHON = _REPO_ROOT / "agent" / ".venv" / "bin" / "python"


class CheckRequest(BaseModel):
    procedure: str
    payer: str
    member_id: str
    npi: str = ""
    dob: str = ""


def _make_livekit_client():
    return livekit_api.LiveKitAPI(
        url=os.getenv("LIVEKIT_URL", "ws://localhost:7880"),
        api_key=os.getenv("LIVEKIT_API_KEY", "devkey"),
        api_secret=os.getenv("LIVEKIT_API_SECRET", "secret"),
    )


def _make_room_token(room_name: str) -> str:
    token = (
        livekit_api.AccessToken(
            os.getenv("LIVEKIT_API_KEY", "devkey"),
            os.getenv("LIVEKIT_API_SECRET", "secret"),
        )
        .with_identity("user")
        .with_name("User")
        .with_grants(livekit_api.VideoGrants(room_join=True, room=room_name))
        .to_jwt()
    )
    return token


def _spawn_mock_ivr(room_name: str, payer: str) -> None:
    """Launch the mock IVR as a subprocess using the agent venv."""
    env = os.environ.copy()
    subprocess.Popen(
        [str(_AGENT_PYTHON), "-m", "agent.mock_ivr.server", room_name, payer],
        cwd=str(_REPO_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


@router.get("/payers")
async def list_payers():
    return SUPPORTED_PAYERS


@router.post("/checks")
async def create_check(req: CheckRequest, background_tasks: BackgroundTasks):
    call_id = str(uuid.uuid4())
    room_name = f"check-{call_id}"

    lk = _make_livekit_client()
    try:
        await lk.agent_dispatch.create_dispatch(
            livekit_api.CreateAgentDispatchRequest(
                room=room_name,
                agent_name="insurance-agent",
                metadata=json.dumps({
                    "call_id": call_id,
                    "payer": req.payer,
                    "procedure": req.procedure,
                    "member_id": req.member_id,
                    "npi": req.npi,
                    "dob": req.dob,
                    "room_name": room_name,
                }),
            )
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).error("dispatch failed: %s", e)
    finally:
        await lk.aclose()

    await save_call({
        "id": call_id,
        "procedure": req.procedure,
        "payer": req.payer,
        "member_id": f"encrypted:{req.member_id}",
        "status": "pending",
        "result": None,
        "transcript": "",
        "score": 0.0,
        "reviewed": False,
    })

    # In dev mode, spawn the mock IVR so the agent has an IVR to talk to
    if os.getenv("DEV_MOCK_IVR", "true").lower() == "true":
        background_tasks.add_task(_spawn_mock_ivr, room_name, req.payer)

    token = _make_room_token(room_name)
    return {"call_id": call_id, "room_token": token, "room_name": room_name}


@router.get("/checks/{call_id}")
async def get_check_status(call_id: str):
    call = await get_call(call_id)
    if not call:
        raise HTTPException(status_code=404, detail="Check not found")
    return {"call_id": call_id, **call}


@router.get("/checks")
async def list_checks():
    from api.db import _get_client
    db = _get_client()
    docs = await db.collection("calls").limit(50).get()
    return [d.to_dict() for d in docs]

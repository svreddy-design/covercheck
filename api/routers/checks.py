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
    {"id": "aetna",  "name": "Aetna",                       "phone": "+18006240756"},
    {"id": "uhc",    "name": "UnitedHealthcare",             "phone": "+18668925994"},
    {"id": "bcbs",   "name": "Blue Cross Blue Shield",       "phone": "+18007862583"},
    {"id": "cigna",  "name": "Cigna",                        "phone": "+18002446224"},
    {"id": "humana", "name": "Humana",                       "phone": "+18004486262"},
    {"id": "isoa",   "name": "ISO Student Health Insurance", "phone": "+18004140596"},
    {"id": "myphone", "name": "My Phone (SIP test)",         "phone": "+16892691643"},
]

_PAYER_PHONES = {p["id"]: p["phone"] for p in SUPPORTED_PAYERS}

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


async def _dial_phone(room_name: str, payer: str) -> None:
    """Dial the real insurance IVR via LiveKit SIP."""
    import logging
    log = logging.getLogger(__name__)

    e164 = _PAYER_PHONES.get(payer, "")
    if not e164:
        raise ValueError(f"No phone number configured for payer: {payer}")

    trunk_id = os.getenv("LIVEKIT_SIP_TRUNK_ID", "")
    if not trunk_id:
        raise ValueError(
            "LIVEKIT_SIP_TRUNK_ID not set. "
            "Run: agent/.venv/bin/python scripts/setup_sip_trunk.py"
        )

    lk = _make_livekit_client()
    try:
        await lk.sip.create_sip_participant(
            livekit_api.CreateSIPParticipantRequest(
                sip_trunk_id=trunk_id,
                sip_call_to=e164,
                room_name=room_name,
                participant_identity="phone-ivr",
                participant_name=f"{payer.upper()} IVR",
                wait_until_answered=False,
                play_ringtone=False,
            )
        )
        log.info("SIP dial initiated: payer=%s number=%s room=%s", payer, e164, room_name)
    finally:
        await lk.aclose()


def _spawn_mock_ivr(room_name: str, payer: str) -> None:
    """Launch the mock IVR as a subprocess using the agent venv."""
    import logging
    log = logging.getLogger(__name__)
    env = os.environ.copy()
    log_path = "/tmp/mock_ivr_subprocess.log"
    log.info("Spawning mock IVR for room=%s payer=%s python=%s cwd=%s", room_name, payer, _AGENT_PYTHON, _REPO_ROOT)
    with open(log_path, "a") as f:
        proc = subprocess.Popen(
            [str(_AGENT_PYTHON), "-m", "agent.mock_ivr.server", room_name, payer],
            cwd=str(_REPO_ROOT),
            env=env,
            stdout=f,
            stderr=f,
        )
    log.info("Mock IVR spawned pid=%s", proc.pid)


@router.get("/payers")
async def list_payers():
    return SUPPORTED_PAYERS


@router.post("/checks")
async def create_check(req: CheckRequest, background_tasks: BackgroundTasks):
    call_id = str(uuid.uuid4())
    room_name = f"check-{call_id}"

    lk = _make_livekit_client()
    try:
        await lk.room.create_room(livekit_api.CreateRoomRequest(name=room_name))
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

    # DEV_MOCK_IVR=true (default) → local mock IVR subprocess
    # DEV_MOCK_IVR=false          → real SIP dial-out via LiveKit SIP
    if os.getenv("DEV_MOCK_IVR", "true").lower() == "true":
        background_tasks.add_task(_spawn_mock_ivr, room_name, req.payer)
    else:
        background_tasks.add_task(_dial_phone, room_name, req.payer)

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

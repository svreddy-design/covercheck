import asyncio
import os
from dotenv import load_dotenv
from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

load_dotenv()

_client = None

def _get_client():
    """Return the singleton AsyncClient, recreating it if the event loop changed."""
    global _client
    if _client is not None:
        # Detect a stale client bound to a closed/different event loop.
        try:
            loop = asyncio.get_running_loop()
            if getattr(_client, "_loop", None) is not None and _client._loop is not loop:
                try:
                    _client.close()
                except Exception:
                    pass
                _client = None
        except RuntimeError:
            pass
    if _client is None:
        _client = firestore.AsyncClient(project=os.getenv("FIRESTORE_PROJECT_ID", "covercheck-dev"))
        try:
            _client._loop = asyncio.get_running_loop()
        except RuntimeError:
            _client._loop = None
    return _client

async def save_call(call: dict):
    db = _get_client()
    await db.collection("calls").document(call["id"]).set(call)

async def get_call(call_id: str) -> dict | None:
    db = _get_client()
    doc = await db.collection("calls").document(call_id).get()
    return doc.to_dict() if doc.exists else None

async def save_payer_config(payer: str, config: dict, version: int):
    db = _get_client()
    await db.collection("payer_configs").document(payer).set({
        "config": config,
        "version": version,
    })

async def get_payer_config(payer: str) -> dict | None:
    db = _get_client()
    doc = await db.collection("payer_configs").document(payer).get()
    if not doc.exists:
        return None
    return doc.to_dict()["config"]

async def save_training_example(example: dict):
    db = _get_client()
    await db.collection("training_examples").add(example)

# Production Firestore requires a composite index on (reviewed ASC, score ASC).
# Create via: gcloud firestore indexes composite create --collection-group=calls \
#   --field-config field-path=reviewed,order=ascending \
#   --field-config field-path=score,order=ascending
async def get_review_queue(limit: int = 20) -> list[dict]:
    db = _get_client()
    query = (
        db.collection("calls")
        .where(filter=FieldFilter("reviewed", "==", False))
        .where(filter=FieldFilter("score", "<", 0.80))
        .limit(limit)
    )
    docs = await query.get()
    return [d.to_dict() for d in docs]

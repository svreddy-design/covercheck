from fastapi import APIRouter
from pydantic import BaseModel
from datetime import datetime, timezone
from api.db import get_review_queue, save_call, save_training_example

router = APIRouter()

class ReviewSubmission(BaseModel):
    call_id: str
    correct_result: dict
    notes: str = ""

@router.get("/training/queue")
async def get_queue():
    return await get_review_queue()

@router.post("/training/review")
async def submit_review(submission: ReviewSubmission):
    await save_training_example({
        "call_id": submission.call_id,
        "type": "corrected",
        "correct_result": submission.correct_result,
        "notes": submission.notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await save_call({"id": submission.call_id, "reviewed": True, "score": 1.0})
    return {"status": "ok"}

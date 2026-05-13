import pytest
import asyncio
import os
os.environ["FIRESTORE_EMULATOR_HOST"] = "localhost:8081"

from api.db import save_call, get_call, save_payer_config, get_payer_config

@pytest.mark.asyncio
async def test_save_and_get_call():
    call = {
        "id": "test-call-1",
        "procedure": "MRI Scan",
        "payer": "aetna",
        "member_id": "encrypted:ABC123",
        "status": "success",
        "result": {
            "covered": True,
            "copay": 200,
            "coinsurance": 20,
            "deductible_met": True,
            "prior_auth_required": False,
        },
        "transcript": "Agent: Hello...",
        "score": 0.95,
        "reviewed": False,
    }
    await save_call(call)
    fetched = await get_call("test-call-1")
    assert fetched["procedure"] == "MRI Scan"
    assert fetched["result"]["copay"] == 200

@pytest.mark.asyncio
async def test_save_and_get_payer_config():
    await save_payer_config("aetna", {"phone": "1-800-624-0756", "steps": []}, version=1)
    config = await get_payer_config("aetna")
    assert config["phone"] == "1-800-624-0756"

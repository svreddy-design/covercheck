"""
Training runner: fires a benefits verification call for each mock payer,
waits for completion, then prints a scored accuracy report.

Usage:
    python scripts/train.py              # run all 6 payers
    python scripts/train.py aetna cigna  # run specific payers only

Requirements:
    - DEV_MOCK_IVR=true in .env
    - API server running  (uvicorn api.main:app --port 8002)
    - Agent worker running (python -m agent.main start)
    - Firestore emulator running (firebase emulators:start)
"""

import asyncio
import sys
import time
from pathlib import Path

# Ensure repo root is in path
sys.path.insert(0, str(Path(__file__).parent.parent))

import httpx

API_BASE = "http://localhost:8002"
POLL_INTERVAL = 6    # seconds between status checks
CALL_TIMEOUT  = 360  # max seconds to wait per call

# One test case per payer — realistic member IDs and DOBs
TRAINING_CASES = [
    {"payer": "aetna",  "procedure": "Physical Therapy",     "member_id": "AE123456",  "npi": "1234567890", "dob": "1985-03-15"},
    {"payer": "uhc",    "procedure": "MRI",                  "member_id": "UH789012",  "npi": "1234567890", "dob": "1990-07-22"},
    {"payer": "bcbs",   "procedure": "Chiropractic Care",    "member_id": "BC345678",  "npi": "1234567890", "dob": "1978-11-08"},
    {"payer": "cigna",  "procedure": "Physical Therapy",     "member_id": "CI901234",  "npi": "1234567890", "dob": "2000-01-30"},
    {"payer": "humana", "procedure": "Occupational Therapy", "member_id": "HU567890",  "npi": "1234567890", "dob": "1965-09-14"},
    {"payer": "isoa",   "procedure": "MRI",                  "member_id": "IS112233",  "npi": "1234567890", "dob": "2002-05-05"},
]

# Ground truth from mock IVR scripts
EXPECTED = {
    "aetna":  {"covered": True,  "copay": 200.0, "coinsurance": 0.20, "deductible_met": True,  "prior_auth_required": True},
    "uhc":    {"covered": True,  "copay": 50.0,  "coinsurance": 0.30, "deductible_met": False, "prior_auth_required": False},
    "bcbs":   {"covered": True,  "copay": 150.0, "coinsurance": 0.20, "deductible_met": False, "prior_auth_required": False},
    "cigna":  {"covered": True,  "copay": 100.0, "coinsurance": 0.20, "deductible_met": True,  "prior_auth_required": True},
    "humana": {"covered": True,  "copay": 75.0,  "coinsurance": 0.15, "deductible_met": True,  "prior_auth_required": False},
    "isoa":   {"covered": True,  "copay": 0.0,   "coinsurance": 0.20, "deductible_met": False, "prior_auth_required": True},
}

FIELDS = ["covered", "copay", "coinsurance", "deductible_met", "prior_auth_required"]


async def run_case(client: httpx.AsyncClient, case: dict) -> dict:
    payer = case["payer"]
    print(f"\n{'─'*60}")
    print(f"  {payer.upper():10s}  |  {case['procedure']}")
    print(f"{'─'*60}")

    resp = await client.post(f"{API_BASE}/checks", json=case, timeout=15)
    resp.raise_for_status()
    call_id = resp.json()["call_id"]
    print(f"  call_id : {call_id}")
    print(f"  waiting ", end="", flush=True)

    start = time.time()
    while time.time() - start < CALL_TIMEOUT:
        await asyncio.sleep(POLL_INTERVAL)
        r = await client.get(f"{API_BASE}/checks/{call_id}", timeout=10)
        if r.status_code != 200:
            print("?", end="", flush=True)
            continue
        data = r.json()
        status = data.get("status", "pending")
        print(".", end="", flush=True)
        if status in ("success", "partial", "failed"):
            print(f"  done ({status}, score={data.get('score', 0):.2f}, {time.time()-start:.0f}s)")
            return {"payer": payer, "call_id": call_id, **data}

    print(f"  TIMEOUT after {CALL_TIMEOUT}s")
    return {"payer": payer, "call_id": call_id, "status": "timeout", "score": 0.0, "result": {}}


def _check(got, exp) -> str:
    if got is None:
        return "✗ missing"
    if isinstance(exp, float) and isinstance(got, (int, float)):
        return "✓" if abs(float(got) - exp) < 0.02 else f"✗ got {got}, want {exp}"
    return "✓" if got == exp else f"✗ got {got!r}, want {exp!r}"


def print_report(results: list) -> None:
    print(f"\n{'═'*60}")
    print("  TRAINING REPORT")
    print(f"{'═'*60}")

    passing = 0
    for r in results:
        payer   = r["payer"]
        score   = r.get("score", 0.0)
        status  = r.get("status", "?")
        result  = r.get("result") or {}
        exp     = EXPECTED.get(payer, {})
        flag    = "✓ PASS" if score >= 0.8 else ("△ PARTIAL" if score >= 0.5 else "✗ FAIL")
        if score >= 0.8:
            passing += 1

        print(f"\n  {payer.upper():10s}  {flag}  score={score:.2f}  [{status}]")
        for field in FIELDS:
            got  = result.get(field)
            mark = _check(got, exp.get(field))
            print(f"    {field:25s} {mark}")

    avg = sum(r.get("score", 0) for r in results) / len(results) if results else 0
    total = len(results)
    print(f"\n{'═'*60}")
    print(f"  RESULT: {passing}/{total} passing  |  avg score: {avg:.2f}")
    if avg < 0.5:
        print("  ACTION: Agent is struggling — check transcripts and improve system prompt")
    elif avg < 0.8:
        print("  ACTION: Good start — review partial failures to improve extraction")
    else:
        print("  ACTION: Agent is performing well — ready for real call testing")
    print(f"{'═'*60}\n")


async def main() -> None:
    payer_filter = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    cases = [c for c in TRAINING_CASES if payer_filter is None or c["payer"] in payer_filter]

    if not cases:
        avail = [c["payer"] for c in TRAINING_CASES]
        print(f"No matching payers. Available: {avail}")
        sys.exit(1)

    print("CoverCheck Training Runner")
    print(f"Running {len(cases)} payer(s): {[c['payer'] for c in cases]}")
    print("(make sure DEV_MOCK_IVR=true and all services are running)\n")

    results = []
    async with httpx.AsyncClient() as client:
        # Verify API is reachable
        try:
            await client.get(f"{API_BASE}/payers", timeout=5)
        except Exception:
            print(f"ERROR: API not reachable at {API_BASE}")
            print("Start it with: cd api && uvicorn main:app --port 8002")
            sys.exit(1)

        for case in cases:
            result = await run_case(client, case)
            results.append(result)

    print_report(results)


if __name__ == "__main__":
    asyncio.run(main())

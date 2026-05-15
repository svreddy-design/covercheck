#!/usr/bin/env python3
"""
CoverCheck Test Agent
Runs a full end-to-end call for every payer, validates results, prints a report.

Usage:
    python test_agent.py                  # test all payers
    python test_agent.py aetna uhc        # test specific payers
    python test_agent.py --fast           # run all in parallel
"""
import argparse
import asyncio
import sys
import time
from dataclasses import dataclass
from typing import Optional

import httpx

API_BASE = "http://localhost:8002"
POLL_INTERVAL = 8   # seconds between status checks
TIMEOUT = 480       # max seconds to wait per call

# Expected values for each payer — used to validate extraction quality
EXPECTED = {
    "aetna":  {"covered": True, "copay": 200,  "coinsurance": 0.20, "deductible_met": True,  "prior_auth_required": True},
    "uhc":    {"covered": True, "copay": 50,   "coinsurance": 0.30, "deductible_met": False, "prior_auth_required": False},
    "bcbs":   {"covered": True, "copay": 150,  "coinsurance": 0.20, "deductible_met": False, "prior_auth_required": False},
    "cigna":  {"covered": True, "copay": 100,  "coinsurance": 0.20, "deductible_met": True,  "prior_auth_required": True},
    "humana": {"covered": True, "copay": 75,   "coinsurance": 0.15, "deductible_met": True,  "prior_auth_required": False},
    "isoa":   {"covered": True, "copay": 0,    "coinsurance": 0.20, "deductible_met": False, "prior_auth_required": True},
}

MEMBER_ID = "W123456789"
PROCEDURE = "MRI"

# ANSI colors
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


@dataclass
class TestResult:
    payer: str
    call_id: Optional[str]
    status: str          # "pass", "fail", "timeout", "error"
    elapsed: float
    issues: list[str]
    data: Optional[dict]

    @property
    def icon(self) -> str:
        return {"pass": f"{GREEN}✓{RESET}", "fail": f"{RED}✗{RESET}",
                "timeout": f"{YELLOW}⏱{RESET}", "error": f"{RED}!{RESET}"}.get(self.status, "?")


async def submit_call(client: httpx.AsyncClient, payer: str) -> str:
    resp = await client.post(f"{API_BASE}/checks", json={
        "payer": payer,
        "procedure": PROCEDURE,
        "member_id": MEMBER_ID,
    })
    resp.raise_for_status()
    return resp.json()["call_id"]


async def poll_until_done(client: httpx.AsyncClient, call_id: str) -> dict:
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        resp = await client.get(f"{API_BASE}/checks/{call_id}")
        resp.raise_for_status()
        data = resp.json()
        if data["status"] != "pending":
            return data
        await asyncio.sleep(POLL_INTERVAL)
    return {"status": "timeout", "result": None, "transcript": "", "score": 0}


def validate(payer: str, data: dict) -> list[str]:
    issues = []
    result = data.get("result") or {}
    expected = EXPECTED.get(payer, {})

    if data["status"] == "timeout":
        return ["Call timed out — no result"]
    if data["status"] == "failed" and not data.get("transcript"):
        return ["Call failed with empty transcript — pipeline issue"]

    if not data.get("transcript"):
        issues.append("Empty transcript")

    for field, exp_val in expected.items():
        got = result.get(field)
        if got is None:
            issues.append(f"{field} not extracted (expected {exp_val})")
        elif got != exp_val:
            issues.append(f"{field}: expected {exp_val}, got {got}")

    return issues


async def run_one(payer: str, verbose: bool = False) -> TestResult:
    t0 = time.monotonic()
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            print(f"  {CYAN}→{RESET} {payer:<8} submitting call…")
            call_id = await submit_call(client, payer)
            if verbose:
                print(f"           call_id={call_id}")

            data = await poll_until_done(client, call_id)
            elapsed = time.monotonic() - t0

            if data["status"] == "timeout":
                return TestResult(payer, call_id, "timeout", elapsed, ["Timed out"], data)

            issues = validate(payer, data)
            status = "pass" if not issues else "fail"
            return TestResult(payer, call_id, status, elapsed, issues, data)

        except Exception as exc:
            return TestResult(payer, None, "error", time.monotonic() - t0, [str(exc)], None)


async def run_all_sequential(payers: list[str], verbose: bool) -> list[TestResult]:
    results = []
    for payer in payers:
        r = await run_one(payer, verbose)
        icon = r.icon
        print(f"  {icon} {payer:<8} {r.status:<8} ({r.elapsed:.0f}s)")
        if r.issues:
            for issue in r.issues:
                print(f"           {YELLOW}↳{RESET} {issue}")
        results.append(r)
    return results


async def run_all_parallel(payers: list[str], verbose: bool) -> list[TestResult]:
    print(f"  {CYAN}Running {len(payers)} calls in parallel…{RESET}")
    tasks = [run_one(payer, verbose) for payer in payers]
    results = await asyncio.gather(*tasks)
    for r in results:
        icon = r.icon
        print(f"  {icon} {r.payer:<8} {r.status:<8} ({r.elapsed:.0f}s)")
        if r.issues:
            for issue in r.issues:
                print(f"           {YELLOW}↳{RESET} {issue}")
    return list(results)


def print_report(results: list[TestResult]):
    passed  = [r for r in results if r.status == "pass"]
    total   = len(results)

    print()
    print(f"{BOLD}{'─'*56}{RESET}")
    print(f"{BOLD}  COVERCHECK TEST REPORT{RESET}")
    print(f"{BOLD}{'─'*56}{RESET}")

    # Per-payer detail
    for r in results:
        result = (r.data.get("result") or {}) if r.data else {}
        covered  = result.get("covered")
        copay    = result.get("copay")
        coins    = result.get("coinsurance")
        ded      = result.get("deductible_met")
        pa       = result.get("prior_auth_required")
        score    = r.data.get("score", 0) if r.data else 0
        t_len    = len(r.data.get("transcript", "")) if r.data else 0

        c_str = (f"{GREEN}covered{RESET}" if covered else f"{RED}not covered{RESET}") if covered is not None else f"{YELLOW}unknown{RESET}"
        print(f"\n  {r.icon} {BOLD}{r.payer.upper()}{RESET}  score={score:.1f}  transcript={t_len}c")
        print(f"     {c_str}  copay=${copay}  coins={coins}  ded_met={ded}  prior_auth={pa}")
        if r.issues:
            for issue in r.issues:
                print(f"     {RED}✗ {issue}{RESET}")

    # Summary line
    print()
    print(f"{'─'*56}")
    pct = int(100 * len(passed) / total) if total else 0
    color = GREEN if pct == 100 else (YELLOW if pct >= 60 else RED)
    print(f"  {color}{BOLD}{len(passed)}/{total} passed ({pct}%){RESET}   avg time: {sum(r.elapsed for r in results)/total:.0f}s")
    print(f"{'─'*56}")
    print()


async def main():
    parser = argparse.ArgumentParser(description="CoverCheck test agent")
    parser.add_argument("payers", nargs="*", default=list(EXPECTED.keys()),
                        help="Payers to test (default: all)")
    parser.add_argument("--fast", action="store_true",
                        help="Run all payers in parallel")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    payers = args.payers
    invalid = [p for p in payers if p not in EXPECTED]
    if invalid:
        print(f"{RED}Unknown payers: {invalid}. Valid: {list(EXPECTED.keys())}{RESET}")
        sys.exit(1)

    print(f"\n{BOLD}CoverCheck Test Agent{RESET}  —  {len(payers)} payer(s)  {'[parallel]' if args.fast else '[sequential]'}")
    print(f"  Procedure: {PROCEDURE}  |  Member: {MEMBER_ID}  |  API: {API_BASE}\n")

    # Health check
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{API_BASE}/health")
            r.raise_for_status()
    except Exception as exc:
        print(f"{RED}API not reachable at {API_BASE}: {exc}{RESET}")
        print("Run /covercheck-dev to start services.")
        sys.exit(1)

    t_start = time.monotonic()
    if args.fast:
        results = await run_all_parallel(payers, args.verbose)
    else:
        results = await run_all_sequential(payers, args.verbose)

    print(f"\n  Total wall time: {time.monotonic() - t_start:.0f}s")
    print_report(results)

    sys.exit(0 if all(r.status == "pass" for r in results) else 1)


if __name__ == "__main__":
    asyncio.run(main())

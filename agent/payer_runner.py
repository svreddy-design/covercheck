import yaml
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from livekit.agents import AgentSession

PAYERS_DIR = Path(__file__).parent / "payers"


def load_payer_config(payer: str) -> dict:
    path = PAYERS_DIR / f"{payer}.yaml"
    if not path.exists():
        raise ValueError(f"Unknown payer: {payer}. Add {payer}.yaml to agent/payers/")
    with open(path) as f:
        return yaml.safe_load(f)


def _digits_spoken(value: str) -> str:
    """Convert a string to spoken form digit-by-digit for IVR entry.
    'W123' → 'W, one, two, three'
    """
    word_map = {
        "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
        "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine",
    }
    parts = []
    for ch in value.upper():
        parts.append(word_map.get(ch, ch))
    return ", ".join(parts)


def _dob_to_dtmf(dob: str) -> str:
    """Convert 'YYYY-MM-DD' or 'MM/DD/YYYY' to MMDDYYYY digits."""
    import re
    digits = re.sub(r"\D", "", dob)
    if len(digits) == 8 and digits[:4].isdigit() and int(digits[:4]) > 1900:
        # YYYYMMDD → MMDDYYYY
        return digits[4:6] + digits[6:8] + digits[:4]
    return digits  # already MMDDYYYY or similar


class PayerRunner:
    def __init__(self, payer: str, session: "AgentSession"):
        self.config = load_payer_config(payer)
        self.session = session

    def _build_task_prompt(self, member_id: str, procedure: str, npi: str = "", dob: str = "") -> str:
        config = self.config
        payer_name = config.get("name", config["payer"])
        phone = config.get("phone", "")
        dob_digits = _dob_to_dtmf(dob) if dob else ""

        step_lines = []
        for i, step in enumerate(config.get("steps", []), start=1):
            stype = step["type"]
            if stype == "say":
                step_lines.append(f"  {i}. Say: '{step['text']}'")
            elif stype == "wait_for":
                step_lines.append(f"  {i}. Wait until you hear '{step['phrase']}', then respond")
            elif stype == "send_dtmf":
                raw = step["value"]
                value = raw.format_map({
                    "member_id": member_id,
                    "npi": npi or "",
                    "dob_dtmf": dob_digits,
                    "cpt_code": procedure,
                })
                spoken = _digits_spoken(value)
                step_lines.append(f"  {i}. Read each character: {spoken}")
            elif stype == "hold":
                step_lines.append(f"  {i}. Stay silent until a human rep answers")

        steps_text = "\n".join(step_lines) if step_lines else "  Follow the IVR prompts to reach a live representative."

        member_spoken = _digits_spoken(member_id)
        npi_spoken = _digits_spoken(npi) if npi else ""

        return f"""You are calling {payer_name} ({phone}) to verify insurance benefits for a patient.

PATIENT INFORMATION — provide when asked:
- Member ID: {member_id} — read digit by digit: {member_spoken}
- Date of Birth: {dob or "not provided"}
- Provider NPI: {npi or "not provided"}{f" — read digit by digit: {npi_spoken}" if npi else ""}
- Procedure: {procedure}

IVR NAVIGATION:
{steps_text}

FIVE QUESTIONS TO GET ANSWERED (ask one at a time):
1. Is {procedure} covered as an in-network benefit?
2. What is the copay per visit?
3. What is the coinsurance after the deductible?
4. Has the deductible been met this plan year?
5. Is prior authorization required?

Before hanging up, confirm all five answers back to the rep, then close the call."""

    async def execute(self, member_id: str, procedure: str, npi: str = "", dob: str = ""):
        prompt = self._build_task_prompt(member_id=member_id, procedure=procedure, npi=npi, dob=dob)
        steps = self.config.get("steps", [])
        first_say = next((s["text"] for s in steps if s["type"] == "say"), None)
        if first_say:
            # Inject the opening line into the prompt so the model speaks it immediately
            prompt = f"Start the call right now by saying exactly: '{first_say}'\n\n{prompt}"
        await self.session.generate_reply(instructions=prompt)

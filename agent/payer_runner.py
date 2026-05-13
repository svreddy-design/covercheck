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

class PayerRunner:
    def __init__(self, payer: str, session: "AgentSession"):
        self.config = load_payer_config(payer)
        self.session = session
        self._failed_steps = 0

    @staticmethod
    def _build_task_prompt(config: dict, member_id: str, procedure: str, npi: str = "", dob: str = "") -> str:
        payer_name = config.get("name", config["payer"])
        steps_description = "\n".join(
            f"  {i+1}. {step['type']}: {step.get('text') or step.get('phrase') or step.get('value') or ''}"
            for i, step in enumerate(config["steps"])
        )
        return (
            f"You are calling {payer_name} to verify benefits for procedure: {procedure}\n"
            f"Member ID: {member_id}\n"
            f"Provider NPI: {npi or 'not provided'}\n"
            f"Follow this exact sequence:\n{steps_description}\n"
            f"After reaching a representative, ask about:\n"
            f"1. Is {procedure} covered under this plan?\n"
            f"2. What is the copay?\n"
            f"3. What is the coinsurance percentage?\n"
            f"4. Has the deductible been met?\n"
            f"5. Is prior authorization required?\n"
            f"Listen carefully and note all amounts and requirements."
        )

    async def execute(self, member_id: str, procedure: str, npi: str = "", dob: str = ""):
        prompt = self._build_task_prompt(
            self.config, member_id=member_id, procedure=procedure, npi=npi, dob=dob
        )
        await self.session.generate_reply(instructions=prompt)

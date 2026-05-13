import os
import logging
from dotenv import load_dotenv

from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    RoomInputOptions,
    WorkerOptions,
    cli,
)
from livekit.plugins.google import realtime

load_dotenv()
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a benefits verification specialist calling an insurance company on behalf of a patient.
Your job is to:
1. Navigate the IVR phone system using the steps provided
2. Wait patiently on hold without speaking
3. When a live representative answers, politely verify benefits for the specified procedure
4. Ask clearly about: coverage status, copay amount, coinsurance percentage, deductible status, prior authorization requirements
5. Be professional, clear, and concise

Current task will be provided when the call starts."""


def create_agent_session(api_key: str | None = None) -> AgentSession:
    return AgentSession(
        llm=realtime.RealtimeModel(
            # gemini-2.5-flash-native-audio-preview-12-2025 = Gemini API (key-based)
            # gemini-live-2.5-flash-native-audio             = VertexAI only
            model="gemini-2.5-flash-native-audio-preview-12-2025",
            voice="Charon",
            instructions=SYSTEM_PROMPT,
            api_key=api_key or os.environ.get("GOOGLE_API_KEY", ""),
        )
    )


class InsuranceCallAgent(Agent):
    def __init__(self, job_data: dict):
        super().__init__(instructions=SYSTEM_PROMPT)
        self.job_data = job_data
        # Lazy import so the class is usable before training/ is implemented
        from agent.training.recorder import CallRecorder
        self.recorder = CallRecorder(job_data["call_id"])

    async def on_enter(self):
        from agent.payer_runner import PayerRunner
        from agent.result_extractor import extract_result
        from agent.training.scorer import score_call

        payer = self.job_data["payer"]
        procedure = self.job_data["procedure"]
        member_id = self.job_data["member_id"]

        def _on_conversation_item(e):
            if hasattr(e, "item") and hasattr(e.item, "role"):
                role = "agent" if e.item.role == "assistant" else "ivr"
                text = e.item.text_content if hasattr(e.item, "text_content") else str(e.item)
                if text:
                    self.recorder.add_utterance(role, text)

        def _on_user_transcript(e):
            if hasattr(e, "is_final") and e.is_final and hasattr(e, "transcript"):
                self.recorder.add_utterance("ivr", e.transcript)

        self.session.on("conversation_item_added", _on_conversation_item)
        self.session.on("user_input_transcribed", _on_user_transcript)

        runner = PayerRunner(payer, self.session)
        try:
            await runner.execute(member_id=member_id, procedure=procedure)
        except Exception as exc:
            logger.error("PayerRunner failed: %s", exc)
            self.recorder.add_utterance("system", f"Call failed: {exc}")

        transcript = self.recorder.get_transcript()
        result = extract_result(transcript, procedure=procedure)
        score = score_call(result.to_dict(), transcript=transcript)

        await self.recorder.finish(
            payer=payer,
            procedure=procedure,
            result=result.to_dict(),
            score=score,
        )


async def entrypoint(ctx: JobContext):
    import json
    await ctx.connect()
    job_data = ctx.job.metadata
    data = json.loads(job_data) if isinstance(job_data, str) else job_data

    session = create_agent_session()
    await session.start(
        room=ctx.room,
        agent=InsuranceCallAgent(data),
        room_input_options=RoomInputOptions(),
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))

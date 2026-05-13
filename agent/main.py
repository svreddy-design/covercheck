import asyncio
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

# Maximum time to wait for a call to complete (seconds)
MAX_CALL_DURATION = 300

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
    def __init__(self, job_data: dict, room=None):
        super().__init__(instructions=SYSTEM_PROMPT)
        self.job_data = job_data
        self._room = room
        from agent.training.recorder import CallRecorder
        self.recorder = CallRecorder(job_data["call_id"])
        self._call_done = asyncio.Event()

    def _publish(self, msg: str):
        """Send a text status message over the LiveKit data channel."""
        if self._room is None:
            return
        try:
            self._room.local_participant.publish_data(msg.encode("utf-8"), reliable=True)
        except Exception:
            pass

    async def on_enter(self):
        from agent.payer_runner import PayerRunner

        payer = self.job_data["payer"]
        procedure = self.job_data["procedure"]
        member_id = self.job_data["member_id"]

        self._publish(f"Connecting to {payer.upper()}...")

        # Wire up transcript capture
        def _on_conversation_item(e):
            if hasattr(e, "item") and hasattr(e.item, "role"):
                role = "agent" if e.item.role == "assistant" else "ivr"
                text = getattr(e.item, "text_content", None) or str(e.item)
                if text:
                    self.recorder.add_utterance(role, text)
                    self._publish(f"[{role.upper()}] {text[:120]}")

        def _on_user_transcript(e):
            if getattr(e, "is_final", False) and hasattr(e, "transcript"):
                self.recorder.add_utterance("ivr", e.transcript)
                self._publish(f"[IVR] {e.transcript[:120]}")

        self.session.on("conversation_item_added", _on_conversation_item)
        self.session.on("user_input_transcribed", _on_user_transcript)

        # Hook room participant disconnect to signal call end
        def _on_participant_disconnected(p):
            if getattr(p, "identity", "") != "user":
                logger.info("IVR/rep disconnected (%s) — wrapping up call", p.identity)
                self._call_done.set()

        if self._room is not None:
            self._room.on("participant_disconnected", _on_participant_disconnected)

        self._publish("Navigating IVR menu...")
        runner = PayerRunner(payer, self.session)
        try:
            await runner.execute(member_id=member_id, procedure=procedure)
        except Exception as exc:
            logger.error("PayerRunner failed: %s", exc)
            self.recorder.add_utterance("system", f"Call failed: {exc}")
            self._publish(f"Error: {exc}")
            self._call_done.set()

        self._publish("Waiting for representative...")

        # Wait for the call to naturally end or timeout
        try:
            await asyncio.wait_for(self._call_done.wait(), timeout=MAX_CALL_DURATION)
        except asyncio.TimeoutError:
            logger.warning("Call timed out after %ds — extracting partial results", MAX_CALL_DURATION)
            self._publish("Call timed out — extracting partial results")

        self._publish("Extracting coverage details...")
        # Extract and persist results
        await self._finalize(payer, procedure)

    async def _finalize(self, payer: str, procedure: str):
        from agent.result_extractor import extract_result
        from agent.training.scorer import score_call

        transcript = self.recorder.get_transcript()
        logger.info("Call transcript (%d chars): %s", len(transcript), transcript[:200])

        result = extract_result(transcript, procedure=procedure)
        score = score_call(result.to_dict(), transcript=transcript)

        logger.info("Extracted result: %s (score=%.2f)", result.to_dict(), score)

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
    logger.info("Job started, metadata=%r room=%s", job_data[:80] if job_data else "(empty)", ctx.room.name)
    if not job_data:
        logger.warning("Empty metadata — skipping stale job for room %s", ctx.room.name)
        return
    try:
        data = json.loads(job_data)
    except json.JSONDecodeError:
        logger.error("Could not parse job metadata: %r", job_data)
        return

    session = create_agent_session()
    await session.start(
        room=ctx.room,
        agent=InsuranceCallAgent(data, room=ctx.room),
        room_input_options=RoomInputOptions(close_on_disconnect=False),
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint, agent_name="insurance-agent", port=0))

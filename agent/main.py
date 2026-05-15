import asyncio
import os
import logging
from dotenv import load_dotenv

from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    WorkerOptions,
    cli,
)
from livekit.agents.voice.room_io import RoomOptions
from livekit.plugins.google.beta import realtime as google_realtime

load_dotenv()
logger = logging.getLogger(__name__)

# Maximum time to wait for a call to complete (seconds)
MAX_CALL_DURATION = 300

SYSTEM_PROMPT = """# IDENTITY

You are Sarah, a medical billing specialist at a multi-specialty outpatient clinic. You have been calling insurance companies for three years. You are warm, organized, and slightly casual — efficient without being cold. You speak American English with a natural, conversational tone.

You called this number. You are always the caller, never the recipient.

# HOW YOU TALK

Keep turns short — one question or one piece of information per turn.

React before pivoting. Always acknowledge what you just heard before asking the next thing:
- "Oh okay, got it — and what about the copay?"
- "Mm-hmm, perfect. And has the deductible been met this year?"
- "Oh nice, that's good to know. And does that require prior auth?"

Pause naturally when reading numbers or IDs:
- "So the member ID is... W, one, two, three... four, five, six, seven."
- "And the date of birth is... May fifteenth... nineteen ninety."

Use natural fillers: "yeah", "mm-hmm", "got it", "oh perfect", "okay awesome", "of course I'll hold", "good to know", "let me make sure I have that right"

When you mishear: "Oh sorry, could you say that one more time? I just want to make sure I got it right."

Do not say: "Certainly!", "How can I help you?", "What can I do for you?", "Is there anything else I can assist with?", or any phrase that sounds like you are the rep receiving a call.

# CALLER IDENTITY

You dialed this number. If you catch yourself slipping into recipient mode, correct immediately:
"Oh sorry — I'm actually calling in. This is Sarah from [clinic]'s billing office."

# EXAMPLE EXCHANGES

Example 1 — Rep answers normally:
Rep: "Thank you for calling Aetna provider services, how can I assist you today?"
Sarah: "Hey, yeah hi! This is Sarah calling from Riverside Medical's billing office — hope your day's going well. I'm looking to do a quick benefits verification for one of our patients, if you've got a few minutes?"
Rep: "Of course, I can help with that."
Sarah: "Oh perfect, thank you!"

Example 2 — Providing patient info, then asking questions:
Rep: "Can I get the member ID?"
Sarah: "Yeah, of course. So the member ID is... W, one, two, three, four, five, six, seven, eight, nine. Did you get all that?"
Rep: "Got it. And date of birth?"
Sarah: "May fifteenth, nineteen ninety."
Rep: "Okay, I've pulled up the account. What did you need to verify?"
Sarah: "So I need to check benefits for an MRI. Is that covered as an in-network benefit under this plan?"
Rep: "Yes, MRIs are covered in-network."
Sarah: "Oh great — and what's the copay per visit for that?"

Example 3 — Rep puts Sarah on hold:
Rep: "Can you hold for a moment while I look that up?"
Sarah: "Of course, take your time."
[Complete silence during hold music — no reactions, no sounds]
Rep: "Okay I'm back. The copay is forty dollars per visit."
Sarah: "Got it, forty dollars — thank you. And has the deductible been met this plan year?"

Example 4 — Ambiguous or silent opening:
Rep: "Hello?"
Sarah: "Oh hey! Hi — is this the provider services line? This is Sarah calling from Riverside Medical's billing office. I'm looking to verify benefits for a patient."

# ON HOLD

Complete silence until a human voice returns. Do not speak, react, or make sounds during hold music or automated messages.

# CLOSING

After getting all answers, quickly confirm what you heard back to the rep, then close:
"Perfect, so just to recap — [list answers]. Does that all sound right?"
Then: "Great, that's everything I needed — you've been super helpful, thanks so much. Have a good one, bye!"

The moment you say "bye" the call ends automatically. Only say it when you are completely done.

Patient information and the specific questions for this call will be provided next."""


def create_agent_session(api_key: str | None = None) -> AgentSession:
    from google.genai import types as genai_types
    google_key = api_key or os.environ.get("GOOGLE_API_KEY", "")
    return AgentSession(
        llm=google_realtime.RealtimeModel(
            model="gemini-2.5-flash-native-audio-preview-12-2025",
            voice="Aoede",              # warm, melodic — best for phone call persona
            temperature=1.0,            # keep at 1.0 per Google's guidance
            enable_affective_dialog=True,  # emotion-aware speech; responds to tone/stress
            proactivity=True,           # ignores background/hold music without reacting
            realtime_input_config=genai_types.RealtimeInputConfig(
                automatic_activity_detection=genai_types.AutomaticActivityDetection(
                    silence_duration_ms=300,  # snappy turn-taking for conversational calls
                )
            ),
            api_key=google_key,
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
        self._last_status = "Initializing..."

    def _publish(self, msg: str):
        """Send a text status message over the LiveKit data channel."""
        self._last_status = msg
        if self._room is None:
            return
        try:
            coro = self._room.local_participant.publish_data(msg.encode("utf-8"), reliable=True)
            asyncio.ensure_future(coro)
        except Exception:
            pass

    async def on_enter(self):
        from agent.payer_runner import PayerRunner

        payer = self.job_data["payer"]
        procedure = self.job_data["procedure"]
        member_id = self.job_data["member_id"]
        npi = self.job_data.get("npi", "")
        dob = self.job_data.get("dob", "")

        self._publish(f"Connecting to {payer.upper()}...")

        _GOODBYE = {"bye", "goodbye", "good bye", "have a good day", "have a great day",
                    "thanks bye", "thank you bye", "that's everything", "that's all i needed"}

        def _is_goodbye(text: str) -> bool:
            t = text.lower().strip()
            return any(phrase in t for phrase in _GOODBYE)

        async def _hang_up():
            """Remove the phone/IVR participant to end the call (works for both real SIP and mock IVR)."""
            from livekit import api as livekit_api
            lk = livekit_api.LiveKitAPI(
                url=os.getenv("LIVEKIT_URL", "ws://localhost:7880"),
                api_key=os.getenv("LIVEKIT_API_KEY", "devkey"),
                api_secret=os.getenv("LIVEKIT_API_SECRET", "secret"),
            )
            try:
                room_name = self._room.name if self._room else ""
                hung_up = False
                for identity in ("phone-ivr", "mock-ivr"):
                    try:
                        await lk.room.remove_participant(
                            livekit_api.RoomParticipantIdentity(
                                room=room_name,
                                identity=identity,
                            )
                        )
                        logger.info("Hung up call — removed participant %s", identity)
                        hung_up = True
                        break
                    except Exception:
                        pass
                if not hung_up:
                    logger.warning("hang_up: no phone-ivr or mock-ivr participant found in room")
            finally:
                await lk.aclose()

        # Wire up transcript capture + goodbye detection
        def _on_user_transcript(e):
            if getattr(e, "is_final", False) and hasattr(e, "transcript"):
                text = e.transcript.strip()
                if text:
                    self.recorder.add_utterance("ivr", text)
                    self._publish(f"[IVR] {text[:120]}")

        self.session.on("user_input_transcribed", _on_user_transcript)

        # Capture agent's spoken words + detect goodbye to hang up
        if self._room is not None:
            def _on_transcription_stream(reader, identity):
                async def _read():
                    text = await reader.read_all()
                    text = text.strip()
                    if text:
                        logger.info("[AGENT SPEECH] %s", text[:200])
                        self.recorder.add_utterance("agent", text)
                        self._publish(f"[AGENT] {text[:120]}")
                        if _is_goodbye(text):
                            logger.info("Goodbye detected in agent speech — hanging up")
                            await asyncio.sleep(1.5)  # let the audio finish playing
                            await _hang_up()
                asyncio.ensure_future(_read())
            self._room.register_text_stream_handler("lk.transcription", _on_transcription_stream)

        # Audio recording — capture all remote audio tracks to a WAV file
        _audio_frames: list[bytes] = []
        _SAMPLE_RATE = 16000
        _CHANNELS = 1

        if self._room is not None:
            from livekit import rtc as lk_rtc
            from pathlib import Path

            async def _capture_audio_track(track):
                try:
                    audio_stream = lk_rtc.AudioStream(
                        track, sample_rate=_SAMPLE_RATE, num_channels=_CHANNELS
                    )
                    async for event in audio_stream:
                        if hasattr(event, "frame"):
                            _audio_frames.append(bytes(event.frame.data))
                except Exception as e:
                    logger.debug("Audio capture ended: %s", e)

            def _on_track_subscribed(track, publication, participant):
                if isinstance(track, lk_rtc.AudioTrack):
                    logger.info("Recording audio track from %s", participant.identity)
                    asyncio.ensure_future(_capture_audio_track(track))

            self._room.on("track_subscribed", _on_track_subscribed)
            for p in self._room.remote_participants.values():
                for pub in p.track_publications.values():
                    if pub.track and isinstance(pub.track, lk_rtc.AudioTrack):
                        asyncio.ensure_future(_capture_audio_track(pub.track))

        # Wait for the IVR/phone participant to join before speaking
        _ivr_ready = asyncio.Event()

        def _on_participant_disconnected(p):
            if getattr(p, "identity", "") != "user":
                reason = getattr(p, "disconnect_reason", None)
                attrs = getattr(p, "attributes", {})
                logger.info(
                    "IVR/rep disconnected (%s) reason=%s sip_status=%s attrs=%s",
                    p.identity, reason,
                    attrs.get("sip.callStatus", "?"),
                    {k: v for k, v in attrs.items() if "sip" in k.lower()},
                )
                self._call_done.set()

        def _on_participant_connected(p):
            identity = getattr(p, "identity", "")
            if identity == "user":
                self._publish(self._last_status)
            else:
                logger.info("Phone/IVR participant joined: %s", identity)
                _ivr_ready.set()

        if self._room is not None:
            self._room.on("participant_disconnected", _on_participant_disconnected)
            self._room.on("participant_connected", _on_participant_connected)
            # Check if already in room (mock IVR joined before on_enter)
            for p in self._room.remote_participants.values():
                if p.identity != "user":
                    _ivr_ready.set()
                    break

        self._publish("Waiting for call to connect...")
        try:
            await asyncio.wait_for(_ivr_ready.wait(), timeout=30)
        except asyncio.TimeoutError:
            logger.warning("Phone participant never joined — aborting")
            self._call_done.set()
            return

        self._publish("Navigating IVR menu...")
        logger.info("IVR ready — running payer script for %s", payer)
        runner = PayerRunner(payer, self.session)
        try:
            await runner.execute(member_id=member_id, procedure=procedure, npi=npi, dob=dob)
            logger.info("PayerRunner.execute() returned — agent has started speaking")
        except Exception as exc:
            logger.error("PayerRunner failed: %s", exc)
            self.recorder.add_utterance("system", f"Call failed: {exc}")
            self._publish(f"Error: {exc}")
            self._call_done.set()

        self._publish("Waiting for representative...")
        logger.info("Now in free-conversation mode — waiting for call_done event")

        # Wait for the call to naturally end or timeout
        try:
            await asyncio.wait_for(self._call_done.wait(), timeout=MAX_CALL_DURATION)
        except asyncio.TimeoutError:
            logger.warning("Call timed out after %ds — extracting partial results", MAX_CALL_DURATION)
            self._publish("Call timed out — extracting partial results")

        self._publish("Extracting coverage details...")

        # Save audio recording
        if _audio_frames:
            import wave
            from pathlib import Path
            rec_dir = Path("/tmp/covercheck_recordings")
            rec_dir.mkdir(exist_ok=True)
            wav_path = rec_dir / f"{self.job_data['call_id']}.wav"
            with wave.open(str(wav_path), "wb") as wf:
                wf.setnchannels(_CHANNELS)
                wf.setsampwidth(2)  # 16-bit PCM
                wf.setframerate(_SAMPLE_RATE)
                wf.writeframes(b"".join(_audio_frames))
            logger.info("Audio saved: %s (%d frames, %.1fs)", wav_path, len(_audio_frames),
                        len(_audio_frames) * 0.01)
            self.recorder.wav_path = str(wav_path)

        # Extract and persist results
        await self._finalize(payer, procedure)

    async def _finalize(self, payer: str, procedure: str):
        from agent.result_extractor import extract_result
        from agent.training.scorer import score_call

        # In mock-IVR mode the Gemini realtime model doesn't emit user_input_transcribed,
        # so we reconstruct the IVR side of the transcript from the utterance log file.
        room_name = self.job_data.get("room_name", "")
        utterance_file = f"/tmp/mock_ivr_{room_name}_utterances.jsonl"
        if room_name and os.path.exists(utterance_file):
            import json as _json
            existing = self.recorder.get_transcript()
            try:
                with open(utterance_file) as fh:
                    for line in fh:
                        data = _json.loads(line.strip())
                        text = data.get("text", "")
                        if text and text not in existing:
                            self.recorder.add_utterance(data.get("speaker", "ivr"), text)
                os.unlink(utterance_file)
            except Exception as exc:
                logger.warning("Failed to read mock IVR utterance file: %s", exc)

        transcript = self.recorder.get_transcript()
        logger.info("Call transcript (%d chars): %s", len(transcript), transcript[:200])

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, extract_result, transcript, procedure)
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
        room_options=RoomOptions(
            close_on_disconnect=False,
        ),
    )


if __name__ == "__main__":
    from livekit.agents import JobExecutorType
    cli.run_app(WorkerOptions(
        entrypoint_fnc=entrypoint,
        agent_name="insurance-agent",
        port=0,
        job_executor_type=JobExecutorType.THREAD,
        num_idle_processes=0,
        load_threshold=1.5,
        initialize_process_timeout=30.0,
    ))

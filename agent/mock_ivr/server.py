import asyncio
import logging
import os

import numpy as np

from agent.mock_ivr.scripts.aetna import AETNA_SCRIPT

logger = logging.getLogger(__name__)

SCRIPTS = {"aetna": AETNA_SCRIPT}

# Shared Gemini TTS instance (lazy init)
_tts = None

def _get_tts():
    global _tts
    if _tts is None:
        from livekit.plugins.google.beta.gemini_tts import TTS
        _tts = TTS(
            model="gemini-2.5-flash-preview-tts",
            voice="Kore",
            api_key=os.environ.get("GOOGLE_API_KEY", ""),
        )
    return _tts


async def run_mock_ivr(room_name: str, payer: str = "aetna"):
    """Connect to a LiveKit room as the mock IVR and play the script."""
    script = SCRIPTS.get(payer, AETNA_SCRIPT)

    try:
        from livekit import rtc
    except ImportError:
        logger.error("livekit-rtc not installed")
        return

    room = rtc.Room()
    token = _make_ivr_token(room_name)

    await room.connect(os.getenv("LIVEKIT_URL", "ws://localhost:7880"), token)
    logger.info(f"Mock IVR connected to room {room_name}")

    source = rtc.AudioSource(sample_rate=24000, num_channels=1)
    track = rtc.LocalAudioTrack.create_audio_track("ivr-audio", source)
    options = rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE)
    await room.local_participant.publish_track(track, options)

    # Brief pause so the agent is ready before IVR starts
    await asyncio.sleep(2)

    for step in script:
        step_type = step["type"]
        if step_type == "prompt":
            await _speak(source, step["text"])
        elif step_type == "expect":
            await asyncio.sleep(step.get("timeout_s", 6))
        elif step_type == "hold":
            await _play_hold_music(source, duration_s=step.get("duration_s", 5))
        elif step_type in ("rep", "rep_answer"):
            await _speak(source, step["text"])
            await asyncio.sleep(2)

    await room.disconnect()
    logger.info(f"Mock IVR finished for room {room_name}")


def _make_ivr_token(room_name: str) -> str:
    from livekit import api as livekit_api
    token = (
        livekit_api.AccessToken(
            os.getenv("LIVEKIT_API_KEY", "devkey"),
            os.getenv("LIVEKIT_API_SECRET", "secret"),
        )
        .with_identity("mock-ivr")
        .with_name("Mock IVR")
        .with_grants(livekit_api.VideoGrants(room_join=True, room=room_name))
        .to_jwt()
    )
    return token


async def _speak(source, text: str):
    """Synthesize text with Gemini TTS and stream audio frames to the room."""
    from livekit import rtc
    try:
        tts = _get_tts()
        stream = tts.synthesize(text)
        async for event in stream:
            # event.frame is an AudioFrame with sample_rate=24000
            frame_data = event.frame
            frame = rtc.AudioFrame(
                data=frame_data.data,
                sample_rate=frame_data.sample_rate,
                num_channels=frame_data.num_channels,
                samples_per_channel=frame_data.samples_per_channel,
            )
            await source.capture_frame(frame)
    except Exception as exc:
        logger.warning(f"TTS failed ({exc}), using tone fallback")
        await _speak_tone(source, text)


async def _speak_tone(source, text: str):
    """Fallback: play a sine tone proportional to text length."""
    from livekit import rtc
    duration = min(len(text) * 0.06, 3.0)
    t = np.linspace(0, duration, int(24000 * duration))
    pcm = (np.sin(2 * np.pi * 300 * t) * 8000).astype(np.int16)
    frame = rtc.AudioFrame(
        data=pcm.tobytes(),
        sample_rate=24000,
        num_channels=1,
        samples_per_channel=len(pcm),
    )
    await source.capture_frame(frame)


async def _play_hold_music(source, duration_s: float = 5.0):
    from livekit import rtc
    sample_rate = 24000
    total_samples = int(sample_rate * duration_s)
    t = np.linspace(0, duration_s, total_samples)
    tone = (np.sin(2 * np.pi * 440 * t) * 8000).astype(np.int16)
    frame = rtc.AudioFrame(
        data=tone.tobytes(),
        sample_rate=sample_rate,
        num_channels=1,
        samples_per_channel=total_samples,
    )
    await source.capture_frame(frame)


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    room = sys.argv[1] if len(sys.argv) > 1 else "test-room"
    payer = sys.argv[2] if len(sys.argv) > 2 else "aetna"
    asyncio.run(run_mock_ivr(room, payer))

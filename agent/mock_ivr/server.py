import asyncio
import io
import json
import logging
import os

import numpy as np

from agent.mock_ivr.scripts.aetna import AETNA_SCRIPT
from agent.mock_ivr.scripts.uhc import UHC_SCRIPT
from agent.mock_ivr.scripts.bcbs import BCBS_SCRIPT
from agent.mock_ivr.scripts.cigna import CIGNA_SCRIPT
from agent.mock_ivr.scripts.humana import HUMANA_SCRIPT
from agent.mock_ivr.scripts.isoa import ISOA_SCRIPT

logger = logging.getLogger(__name__)

MYPHONE_SCRIPT = [
    {
        "type": "prompt",
        "text": "Hello, this is a test line for benefits verification. Please state the member ID.",
    },
    {"type": "expect", "timeout_s": 8},
    {
        "type": "rep",
        "text": "Got it, thank you. How can I help you today?",
    },
    {"type": "expect", "timeout_s": 10},
    {
        "type": "rep_answer",
        "text": (
            "Yes, I can verify those benefits. "
            "The procedure is covered as an in-network benefit. "
            "No copay applies. "
            "The deductible has been met for this plan year. "
            "Coinsurance is 10 percent after the deductible. "
            "Prior authorization is not required. "
            "Is there anything else I can help with?"
        ),
    },
    {"type": "expect", "timeout_s": 90},
]

SCRIPTS = {
    "aetna": AETNA_SCRIPT,
    "uhc": UHC_SCRIPT,
    "bcbs": BCBS_SCRIPT,
    "cigna": CIGNA_SCRIPT,
    "humana": HUMANA_SCRIPT,
    "isoa": ISOA_SCRIPT,
    "myphone": MYPHONE_SCRIPT,
}

SAMPLE_RATE = 24000
EDGE_TTS_VOICE = "en-US-AriaNeural"

# Gemini TTS — used when available (high quality, but rate-limited)
_gemini_tts = None

def _get_gemini_tts():
    global _gemini_tts
    if _gemini_tts is None:
        from livekit.plugins.google.beta.gemini_tts import TTS
        _gemini_tts = TTS(
            model="gemini-2.5-flash-preview-tts",
            voice_name="Kore",
            api_key=os.environ.get("GOOGLE_API_KEY", ""),
        )
    return _gemini_tts


async def run_mock_ivr(room_name: str, payer: str = "aetna"):
    """Connect to a LiveKit room as the mock IVR and play the script."""
    script = SCRIPTS.get(payer, AETNA_SCRIPT)
    utterance_file = f"/tmp/mock_ivr_{room_name}_utterances.jsonl"

    def _log_utterance(text: str):
        with open(utterance_file, "a") as f:
            f.write(json.dumps({"speaker": "ivr", "text": text}) + "\n")

    try:
        from livekit import rtc
    except ImportError:
        logger.error("livekit-rtc not installed")
        return

    room = rtc.Room()
    token = _make_ivr_token(room_name)

    await room.connect(os.getenv("LIVEKIT_URL", "ws://localhost:7880"), token)
    logger.info("Mock IVR connected to room %s (payer=%s)", room_name, payer)

    source = rtc.AudioSource(sample_rate=SAMPLE_RATE, num_channels=1)
    track = rtc.LocalAudioTrack.create_audio_track("ivr-audio", source)
    options = rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE)
    await room.local_participant.publish_track(track, options)

    await asyncio.sleep(2)

    for step in script:
        step_type = step["type"]
        if step_type == "prompt":
            await _speak(source, step["text"])
            _log_utterance(step["text"])
        elif step_type == "expect":
            await asyncio.sleep(step.get("timeout_s", 6))
        elif step_type == "hold":
            await _play_hold_music(source, duration_s=step.get("duration_s", 5))
        elif step_type in ("rep", "rep_answer"):
            await _speak(source, step["text"])
            _log_utterance(step["text"])
            await asyncio.sleep(2)

    await room.disconnect()
    logger.info("Mock IVR finished for room %s", room_name)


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
    """
    Synthesize text and stream PCM audio frames.
    Priority: Gemini TTS (high quality) → edge-tts (free, no rate limit) → sine tone
    """
    # Try Gemini TTS first; skip immediately on quota errors
    try:
        tts = _get_gemini_tts()
        frames_sent = 0
        async for event in tts.synthesize(text):
            from livekit import rtc
            fd = event.frame
            await source.capture_frame(rtc.AudioFrame(
                data=fd.data,
                sample_rate=fd.sample_rate,
                num_channels=fd.num_channels,
                samples_per_channel=fd.samples_per_channel,
            ))
            frames_sent += 1
        if frames_sent > 0:
            return
    except Exception as exc:
        is_quota = "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc) or "quota" in str(exc).lower()
        if not is_quota:
            logger.warning("Gemini TTS failed (%s), trying edge-tts", exc)

    # edge-tts fallback — Microsoft neural TTS, free, no rate limit
    try:
        await _speak_edge_tts(source, text)
        return
    except Exception as exc:
        logger.warning("edge-tts failed (%s), using tone fallback", exc)

    await _speak_tone(source, text)


async def _speak_edge_tts(source, text: str):
    """Synthesize with Microsoft edge-tts and stream to LiveKit as PCM."""
    import edge_tts
    import av

    mp3_buf = io.BytesIO()
    comm = edge_tts.Communicate(text, voice=EDGE_TTS_VOICE)
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            mp3_buf.write(chunk["data"])

    mp3_buf.seek(0)
    pcm_frames = _decode_mp3_to_pcm(mp3_buf.read())

    from livekit import rtc
    for pcm_chunk in pcm_frames:
        frame = rtc.AudioFrame(
            data=pcm_chunk.tobytes(),
            sample_rate=SAMPLE_RATE,
            num_channels=1,
            samples_per_channel=len(pcm_chunk),
        )
        await source.capture_frame(frame)


def _decode_mp3_to_pcm(mp3_data: bytes, chunk_samples: int = 4800) -> list[np.ndarray]:
    """Decode MP3 bytes → list of int16 PCM chunks at SAMPLE_RATE."""
    import av
    container = av.open(io.BytesIO(mp3_data))
    resampler = av.audio.resampler.AudioResampler(
        format="s16",
        layout="mono",
        rate=SAMPLE_RATE,
    )
    pcm_full = np.array([], dtype=np.int16)
    for frame in container.decode(audio=0):
        resampled = resampler.resample(frame)
        for rf in resampled:
            arr = rf.to_ndarray().flatten().astype(np.int16)
            pcm_full = np.concatenate([pcm_full, arr])

    # Flush resampler
    for rf in resampler.resample(None):
        arr = rf.to_ndarray().flatten().astype(np.int16)
        pcm_full = np.concatenate([pcm_full, arr])

    # Split into chunks
    chunks = []
    for i in range(0, len(pcm_full), chunk_samples):
        chunks.append(pcm_full[i : i + chunk_samples])
    return chunks


async def _speak_tone(source, text: str):
    """Last-resort fallback: sine tone proportional to text length."""
    from livekit import rtc
    duration = min(len(text) * 0.06, 3.0)
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration))
    pcm = (np.sin(2 * np.pi * 300 * t) * 8000).astype(np.int16)
    await source.capture_frame(rtc.AudioFrame(
        data=pcm.tobytes(),
        sample_rate=SAMPLE_RATE,
        num_channels=1,
        samples_per_channel=len(pcm),
    ))


async def _play_hold_music(source, duration_s: float = 5.0):
    from livekit import rtc
    total_samples = int(SAMPLE_RATE * duration_s)
    t = np.linspace(0, duration_s, total_samples)
    tone = (np.sin(2 * np.pi * 440 * t) * 8000).astype(np.int16)
    await source.capture_frame(rtc.AudioFrame(
        data=tone.tobytes(),
        sample_rate=SAMPLE_RATE,
        num_channels=1,
        samples_per_channel=total_samples,
    ))


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    room = sys.argv[1] if len(sys.argv) > 1 else "test-room"
    payer = sys.argv[2] if len(sys.argv) > 2 else "aetna"
    asyncio.run(run_mock_ivr(room, payer))

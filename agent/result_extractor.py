import json
import os
import logging
import time
from dataclasses import dataclass, asdict
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class CoverageResult:
    covered: Optional[bool] = None
    copay: Optional[float] = None
    coinsurance: Optional[float] = None
    deductible_met: Optional[bool] = None
    prior_auth_required: Optional[bool] = None
    notes: str = ""
    confidence: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


EXTRACTION_PROMPT = """Extract insurance coverage information from this call transcript.
Procedure: {procedure}

Transcript:
{transcript}

Return ONLY valid JSON with these exact keys (use null if not mentioned):
{{
  "covered": true/false/null,
  "copay": dollar amount as a number or null (e.g. $200 → 200, "no copay" → 0),
  "coinsurance": decimal between 0 and 1 or null (e.g. "20%" or "20 percent" → 0.20),
  "deductible_met": true/false/null,
  "prior_auth_required": true/false/null,
  "notes": "any important caveats",
  "confidence": 0.0-1.0
}}"""


def _parse_response(text: str) -> CoverageResult:
    # Strip markdown code fences if present
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    data = json.loads(text.strip())
    return CoverageResult(
        covered=data.get("covered"),
        copay=data.get("copay"),
        coinsurance=data.get("coinsurance"),
        deductible_met=data.get("deductible_met"),
        prior_auth_required=data.get("prior_auth_required"),
        notes=data.get("notes", ""),
        confidence=float(data.get("confidence", 0.0)),
    )


def _extract_groq(prompt: str) -> CoverageResult:
    """Extract using Groq (free tier: 14,400 req/day on llama models)."""
    from groq import Groq
    client = Groq(api_key=os.getenv("GROQ_API_KEY", ""))
    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return _parse_response(response.choices[0].message.content)


def _extract_gemini(prompt: str) -> CoverageResult:
    """Extract using Gemini (fallback; free tier: 20 req/day on gemini-2.5-flash)."""
    import google.genai as genai
    import google.genai.types as genai_types

    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY", ""))
    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=genai_types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0,
                ),
            )
            return _parse_response(response.text)
        except Exception as exc:
            exc_str = str(exc)
            is_retryable = (
                "429" in exc_str or "RESOURCE_EXHAUSTED" in exc_str
                or "quota" in exc_str.lower() or "503" in exc_str
            )
            if is_retryable and attempt < 3:
                wait = 15 * (attempt + 1)
                logger.warning("Gemini quota hit, retrying in %ds (attempt %d/4)", wait, attempt + 1)
                time.sleep(wait)
                continue
            raise


def extract_result(transcript: str, procedure: str) -> CoverageResult:
    if not transcript.strip():
        return CoverageResult(confidence=0.0)

    prompt = EXTRACTION_PROMPT.format(procedure=procedure, transcript=transcript)

    # Try Groq first (generous free tier), fall back to Gemini
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        try:
            return _extract_groq(prompt)
        except Exception as exc:
            logger.warning("Groq extraction failed (%s), falling back to Gemini", exc)

    try:
        return _extract_gemini(prompt)
    except Exception as exc:
        logger.error("All extraction backends failed: %s", exc)
        return CoverageResult(confidence=0.0)

import json
import os
from dataclasses import dataclass, asdict
from typing import Optional

import google.genai as genai
import google.genai.types as genai_types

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
  "copay": number or null,
  "coinsurance": number or null,
  "deductible_met": true/false/null,
  "prior_auth_required": true/false/null,
  "notes": "any important caveats",
  "confidence": 0.0-1.0
}}"""


def extract_result(transcript: str, procedure: str) -> CoverageResult:
    if not transcript.strip():
        return CoverageResult(confidence=0.0)

    api_key = os.getenv("GOOGLE_API_KEY", "")
    client = genai.Client(api_key=api_key)
    prompt = EXTRACTION_PROMPT.format(procedure=procedure, transcript=transcript)

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0,
            ),
        )
        data = json.loads(response.text)
        return CoverageResult(
            covered=data.get("covered"),
            copay=data.get("copay"),
            coinsurance=data.get("coinsurance"),
            deductible_met=data.get("deductible_met"),
            prior_auth_required=data.get("prior_auth_required"),
            notes=data.get("notes", ""),
            confidence=float(data.get("confidence", 0.0)),
        )
    except Exception:
        return CoverageResult(confidence=0.0)

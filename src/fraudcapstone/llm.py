import json
import os
from typing import Any

from fraudcapstone.extraction import ComplaintExtractor, DeterministicComplaintExtractor
from fraudcapstone.models import ComplaintExtraction, ComplaintSubmission


class GeminiComplaintExtractor:
    """Optional approved-LLM complaint extractor constrained to the complaint schema.

    It is disabled by default. Local development and tests use the deterministic extractor so no
    synthetic banking data leaves the machine. Enable explicitly with FRAUDCAPSTONE_ENABLE_LLM=true
    and configure GOOGLE_API_KEY through a secrets manager or environment variable.
    """

    def __init__(self, model: str = "gemini-2.0-flash") -> None:
        from google import genai
        from google.genai import types

        self._types = types
        self.model = model
        self.client = genai.Client(api_key=os.environ.get("GOOGLE_API_KEY"))

    def extract(self, submission: ComplaintSubmission) -> ComplaintExtraction:
        schema: dict[str, Any] = {
            "type": "object",
            "required": ["allegation_category", "facts", "summary", "unknown_fields", "validation_flags"],
            "properties": {
                "allegation_category": {
                    "type": "string",
                    "enum": ["unauthorized", "duplicate", "suspicious_payment"],
                },
                "facts": {"type": "object"},
                "summary": {"type": "string"},
                "unknown_fields": {"type": "array", "items": {"type": "string"}},
                "validation_flags": {"type": "array", "items": {"type": "string"}},
            },
        }
        prompt = f"""
You are a banking dispute intake extraction assistant. Extract only facts explicitly supported by
the input. Do not decide fraud. Put unavailable or unconfirmed evidence in unknown_fields. Return
strict JSON matching the schema.

Input:
{submission.model_dump_json()}
""".strip()
        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=self._types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema,
                temperature=0,
            ),
        )
        payload = json.loads(response.text)
        payload["extractor"] = f"gemini:{self.model}"
        return ComplaintExtraction.model_validate(payload)


def build_extractor() -> ComplaintExtractor:
    if os.getenv("FRAUDCAPSTONE_ENABLE_LLM", "").lower() == "true":
        return GeminiComplaintExtractor(os.getenv("FRAUDCAPSTONE_LLM_MODEL", "gemini-2.0-flash"))
    return DeterministicComplaintExtractor()

import os
import json
from openai import OpenAI
from analysis.schema import FEEDBACK_JSON_SCHEMA

def generate_abrsm_feedback(
    piece: str,
    instrument: str,
    level: str,
    goal: str,
    dsp_summary: dict,
    note_alignment_summary: dict | None,
    note_level_possible: bool,
    confidence: dict,
) -> dict:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return {
            "piece_mark_30": 0,
            "result_band": "Below Pass",
            "subscores": {"tone_10": 0, "technique_10": 0, "rhythm_10": 0, "musicality_style_10": 0},
            "strengths": ["OPENAI_API_KEY not configured on server."],
            "top_fixes": ["Set OPENAI_API_KEY environment variable."],
            "timestamped_notes": [],
            "practice_plan": ["Configure OpenAI key and retry."],
            "confidence_note": "LLM feedback disabled (no API key)."
        }

    client = OpenAI(api_key=api_key)

    prompt_text = f"""
You are an ABRSM specialist teacher/examiner for {instrument}.
Give strict but fair feedback for ONE performance.

Context:
- Piece: {piece}
- Instrument: {instrument}
- Level: {level}
- Goal: {goal}

DSP summary (objective metrics):
{json.dumps(dsp_summary, ensure_ascii=False)}

Note-level summary:
{json.dumps(note_alignment_summary, ensure_ascii=False) if note_alignment_summary else "None"}

Confidence:
{json.dumps(confidence, ensure_ascii=False)}

STRICT RULES (non-negotiable):
- If confidence.level == "low": DO NOT claim specific wrong notes, even if alignment exists.
  Provide critique-only feedback and clearly state confidence is low (scan/OMR/transcription/alignment may be unreliable).
- If confidence.level == "medium": You may mention only a small number of likely issues and use probabilistic wording.
- If confidence.level == "high" AND note_alignment_summary.details exists: you may cite a few mismatches with timestamps.
- If note_level_possible is false OR note_alignment_summary is None: do NOT claim specific wrong notes.
- Timestamped_notes must use plausible time ranges in seconds.
- Output must be actionable: 2–6 strengths, 2–5 top fixes, 3–6 practice plan items.

note_level_possible = {str(note_level_possible)}
"""

    resp = client.responses.create(
        model="gpt-4.1-mini",
        input=prompt_text,
        text={
            "format": {
                "type": "json_schema",
                "name": FEEDBACK_JSON_SCHEMA["name"],
                "schema": FEEDBACK_JSON_SCHEMA["schema"],
                "strict": True
            }
        }
    )

    out = resp.output_text
    return json.loads(out)

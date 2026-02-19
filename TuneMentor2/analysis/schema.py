FEEDBACK_JSON_SCHEMA = {
  "name": "abrsm_music_feedback",
  "schema": {
    "type": "object",
    "additionalProperties": False,
    "properties": {
      "piece_mark_30": {"type": "integer", "minimum": 0, "maximum": 30},
      "result_band": {"type": "string", "enum": ["Below Pass", "Pass", "Merit", "Distinction"]},
      "subscores": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
          "tone_10": {"type": "integer", "minimum": 0, "maximum": 10},
          "technique_10": {"type": "integer", "minimum": 0, "maximum": 10},
          "rhythm_10": {"type": "integer", "minimum": 0, "maximum": 10},
          "musicality_style_10": {"type": "integer", "minimum": 0, "maximum": 10}
        },
        "required": ["tone_10", "technique_10", "rhythm_10", "musicality_style_10"]
      },
      "strengths": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 6},
      "top_fixes": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 5},
      "timestamped_notes": {
        "type": "array",
        "items": {
          "type": "object",
          "additionalProperties": False,
          "properties": {
            "t_start": {"type": "number"},
            "t_end": {"type": "number"},
            "issue": {"type": "string"},
            "what_to_do": {"type": "string"}
          },
          "required": ["t_start", "t_end", "issue", "what_to_do"]
        },
        "maxItems": 10
      },
      "practice_plan": {
        "type": "array",
        "items": {"type": "string"},
        "minItems": 3,
        "maxItems": 6
      },
      "confidence_note": {"type": "string"}
    },
    "required": [
      "piece_mark_30",
      "result_band",
      "subscores",
      "strengths",
      "top_fixes",
      "timestamped_notes",
      "practice_plan",
      "confidence_note"
    ]
  }
}

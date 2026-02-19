from typing import Dict, Any, Optional

def compute_overall_confidence(
    dsp_summary: Dict[str, Any],
    score_data: Optional[Dict[str, Any]],
    alignment_summary: Optional[Dict[str, Any]],
    polyphonic: bool,
) -> Dict[str, Any]:
    reasons = []
    score = 100

    # DSP sanity
    inton = (dsp_summary.get("intonation") or {})
    if not polyphonic:
        if not inton.get("ok"):
            score -= 25
            reasons.append("Low pitch confidence (intonation analysis not reliable).")
    else:
        # Poly engine doesn't produce cents; use polyphonic_quality instead
        pq = dsp_summary.get("polyphonic_quality")
        if pq is None:
            score -= 20
            reasons.append("Polyphonic quality unavailable.")
        else:
            # If almost no frames show multiple notes, transcription is suspect
            if pq < 0.05:
                score -= 25
                reasons.append("Very low polyphonic content detected (likely transcription unreliable).")

    note_est = dsp_summary.get("note_count_est", 0)
    if note_est < 10:
        score -= 20
        reasons.append("Too few detected events (recording quality or segmentation issue).")

    # Score sanity
    if score_data:
        score_events = score_data.get("events") or []
        if len(score_events) < 20:
            score -= 35
            reasons.append("Score parsing produced too few events (OMR may be poor or score incomplete).")

        omr_meta = score_data.get("omr_meta") or {}
        if omr_meta.get("omr_confidence_hint") == "low":
            score -= 20
            reasons.append("OMR logs suggest conversion problems.")

    # Alignment sanity
    if alignment_summary:
        matched = alignment_summary.get("matched", 0)
        mism = alignment_summary.get("mismatches", 0)
        missed = alignment_summary.get("missed", 0)
        extra = alignment_summary.get("extra", 0)

        if matched < 10:
            score -= 30
            reasons.append("Too few events could be matched to the score.")

        total_issues = mism + missed + extra
        if matched > 0:
            issue_rate = total_issues / max(1, matched)
            if issue_rate > 0.8:
                score -= 35
                reasons.append("Very high mismatch/missed/extra rate (likely OMR or alignment error).")
            elif issue_rate > 0.4:
                score -= 20
                reasons.append("High mismatch/missed/extra rate (confidence reduced).")

        # Extra polyphonic caution: even moderate mismatch rate can be transcription artifacts
        if polyphonic and mism > 0 and matched > 0:
            if (mism / matched) > 0.35:
                score -= 15
                reasons.append("Polyphonic transcription mismatch rate is high (may be artifacts).")

    score = max(0, min(100, score))

    if score >= 75:
        level = "high"
    elif score >= 45:
        level = "medium"
    else:
        level = "low"

    return {"level": level, "score": score, "reasons": reasons}

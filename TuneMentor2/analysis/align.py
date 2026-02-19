from typing import Dict, Any, List

def _midi_name(midi: int) -> str:
    names = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
    return f"{names[midi % 12]}{(midi // 12) - 1}"

def _jaccard(a: List[int], b: List[int]) -> float:
    A, B = set(a), set(b)
    if not A and not B:
        return 1.0
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)

def align_performance_to_score(
    perf_events: List[Dict[str, Any]],
    score_events: List[Dict[str, Any]],
    score_time_base: str,
) -> Dict[str, Any]:
    """
    Alignment strategy:
    - If score_time_base == seconds (MIDI): time-window matching (start times)
    - If score_time_base == quarterLength (MusicXML/OMR): sequence-based matching
    Comparison uses chord similarity (Jaccard) on pitches.
    """
    if not perf_events or not score_events:
        return {"summary": {"matched": 0, "mismatches": 0, "missed": 0, "extra": 0, "details": []}}

    mismatches = []
    matched = missed = extra = 0

    def event_pitches(e):
        return sorted(set(e.get("pitches") or []))

    if score_time_base == "seconds":
        i = 0
        for pe in perf_events:
            while i < len(score_events) and score_events[i]["end"] < pe["start"]:
                missed += 1
                i += 1
            if i >= len(score_events):
                extra += 1
                continue

            se = score_events[i]
            if abs(se["start"] - pe["start"]) <= 0.40:
                matched += 1
                exp = event_pitches(se)
                got = event_pitches(pe)
                sim = _jaccard(exp, got)
                if sim < 0.5:
                    mismatches.append({
                        "t": float(pe["start"]),
                        "expected": exp,
                        "played": got,
                        "expected_names": [ _midi_name(x) for x in exp[:8] ],
                        "played_names": [ _midi_name(x) for x in got[:8] ],
                        "similarity": float(sim),
                    })
                i += 1
            else:
                extra += 1
        missed += max(0, len(score_events) - i)

    elif score_time_base == "quarterLength":
        n = min(len(perf_events), len(score_events))
        matched = n
        for k in range(n):
            se = score_events[k]
            pe = perf_events[k]
            exp = event_pitches(se)
            got = event_pitches(pe)
            sim = _jaccard(exp, got)
            if sim < 0.5:
                mismatches.append({
                    "t": float(pe.get("start", 0.0)),
                    "expected": exp,
                    "played": got,
                    "expected_names": [ _midi_name(x) for x in exp[:8] ],
                    "played_names": [ _midi_name(x) for x in got[:8] ],
                    "similarity": float(sim),
                })
        missed = max(0, len(score_events) - n)
        extra = max(0, len(perf_events) - n)

    else:
        return {"summary": {"matched": 0, "mismatches": 0, "missed": 0, "extra": 0, "details": []}}

    summary = {
        "matched": matched,
        "mismatches": len(mismatches),
        "missed": missed,
        "extra": extra,
        "details": mismatches[:10],
    }
    return {"summary": summary}

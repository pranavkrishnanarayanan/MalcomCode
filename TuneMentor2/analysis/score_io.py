import os
import tempfile
from typing import Dict, Any, List

import pretty_midi
import music21

from analysis.omr import pdf_to_musicxml_with_audiveris

SUPPORTED_SCORE_EXTS = {".mid", ".midi", ".xml", ".musicxml", ".mxl", ".pdf"}

def _group_midi_chords(notes: List[dict], tol: float = 0.03) -> List[dict]:
    """
    Group MIDI notes by near-simultaneous start times into chord events:
      event: {start, end, pitches:[...]}
    """
    if not notes:
        return []
    notes = sorted(notes, key=lambda n: n["start"])
    events = []
    cur = [notes[0]]
    for n in notes[1:]:
        if abs(n["start"] - cur[0]["start"]) <= tol:
            cur.append(n)
        else:
            start = min(x["start"] for x in cur)
            end = max(x["end"] for x in cur)
            pitches = sorted({int(x["pitch"]) for x in cur})
            events.append({"start": float(start), "end": float(end), "pitches": pitches})
            cur = [n]
    start = min(x["start"] for x in cur)
    end = max(x["end"] for x in cur)
    pitches = sorted({int(x["pitch"]) for x in cur})
    events.append({"start": float(start), "end": float(end), "pitches": pitches})
    return events

def _midi_events(path: str) -> List[Dict[str, Any]]:
    pm = pretty_midi.PrettyMIDI(path)
    flat = []
    for inst in pm.instruments:
        for n in inst.notes:
            flat.append({"start": float(n.start), "end": float(n.end), "pitch": int(n.pitch)})
    return _group_midi_chords(flat)

def _musicxml_events(path: str) -> List[Dict[str, Any]]:
    """
    Returns sequence of events in quarterLength units:
      event: {start_ql, dur_ql, pitches:[...]}
    """
    score = music21.converter.parse(path)
    events = []
    for n in score.recurse().notes:
        start = float(n.offset)
        dur = float(n.duration.quarterLength)
        if n.isChord:
            pitches = sorted({int(p.midi) for p in n.pitches})
        else:
            pitches = [int(n.pitch.midi)]
        events.append({"start_ql": start, "dur_ql": dur, "pitches": pitches})
    return [e for e in events if e.get("pitches")]

def parse_score_file(score_file_storage) -> Dict[str, Any]:
    filename = score_file_storage.filename or "score"
    ext = os.path.splitext(filename.lower())[1]
    if ext not in SUPPORTED_SCORE_EXTS:
        raise ValueError(f"Unsupported score type: {ext}. Use MIDI/MusicXML/PDF.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        score_file_storage.save(tmp.name)
        path = tmp.name

    try:
        if ext in {".mid", ".midi"}:
            return {"type": "midi", "events": _midi_events(path), "time_base": "seconds"}

        if ext in {".xml", ".musicxml", ".mxl"}:
            return {
                "type": "musicxml",
                "events": _musicxml_events(path),
                "time_base": "quarterLength",
                "warning": "MusicXML timing is in quarterLength units; alignment is sequence-based in this MVP."
            }

        if ext == ".pdf":
            mx_path, omr_meta = pdf_to_musicxml_with_audiveris(path)
            events = _musicxml_events(mx_path)
            try:
                os.remove(mx_path)
                try:
                    os.rmdir(os.path.dirname(mx_path))
                except Exception:
                    pass
            except Exception:
                pass
            return {
                "type": "pdf",
                "events": events,
                "time_base": "quarterLength",
                "warning": "PDF converted via OMR. Note-level accuracy depends on scan quality.",
                "omr_meta": omr_meta,
            }

        raise ValueError("Unexpected score extension.")
    finally:
        try:
            os.remove(path)
        except Exception:
            pass

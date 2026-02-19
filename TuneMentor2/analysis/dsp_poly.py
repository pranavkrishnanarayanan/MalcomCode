from typing import Dict, Any, List
import numpy as np
import librosa

# Practical pitch range for polyphonic keyboards/strings
POLY_MIDI_MIN = 36   # C2
POLY_MIDI_MAX = 96   # C7

def _tempo(y: np.ndarray, sr: int) -> Dict[str, Any]:
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beats, sr=sr).tolist()
    stability = None
    if len(beat_times) >= 3:
        stability = float(np.std(np.diff(beat_times)))
    return {"tempo_bpm": float(tempo), "beat_interval_std": stability}

def _onsets(y: np.ndarray, sr: int) -> List[float]:
    frames = librosa.onset.onset_detect(y=y, sr=sr, backtrack=True)
    return librosa.frames_to_time(frames, sr=sr).tolist()

def _poly_transcribe_events(y: np.ndarray, sr: int) -> Dict[str, Any]:
    """
    MVP polyphonic transcription:
    - compute CQT magnitude
    - pick strong bins per frame
    - build chord-like events between onsets by taking mode/union of top pitches

    This is not studio-grade transcription; confidence gating protects correctness claims.
    """
    hop_length = 512
    bins_per_octave = 36
    n_bins = 7 * bins_per_octave  # ~7 octaves
    fmin = librosa.note_to_hz("C2")

    C = np.abs(librosa.cqt(y, sr=sr, hop_length=hop_length, fmin=fmin,
                           n_bins=n_bins, bins_per_octave=bins_per_octave))
    # log compress
    C_db = librosa.amplitude_to_db(C, ref=np.max)

    times = librosa.frames_to_time(np.arange(C_db.shape[1]), sr=sr, hop_length=hop_length)

    # Determine per-frame threshold
    # Top-K per frame plus a dB cutoff
    top_k = 6
    db_cut = -35.0

    frame_pitches = []
    for t in range(C_db.shape[1]):
        col = C_db[:, t]
        idx = np.argsort(col)[-top_k:]
        idx = [i for i in idx if col[i] > db_cut]
        # Convert CQT bin -> frequency -> midi
        freqs = librosa.cqt_frequencies(n_bins=n_bins, fmin=fmin, bins_per_octave=bins_per_octave)[idx]
        midi = librosa.hz_to_midi(freqs)
        midi = [int(round(m)) for m in midi if POLY_MIDI_MIN <= m <= POLY_MIDI_MAX]
        midi = sorted(set(midi))
        frame_pitches.append(midi)

    # A crude “poly quality”: how many frames have >=2 pitches
    poly_frames = sum(1 for p in frame_pitches if len(p) >= 2)
    poly_quality = poly_frames / max(1, len(frame_pitches))

    return {"times": times, "frame_pitches": frame_pitches, "polyphonic_quality": float(poly_quality)}

def _events_from_onsets_poly(onsets: List[float], times: np.ndarray, frame_pitches: List[List[int]]) -> List[Dict[str, Any]]:
    events = []
    if len(onsets) < 2:
        # fallback: one big segment
        pitches = sorted(set(p for frame in frame_pitches for p in frame))
        if pitches:
            events.append({"start": float(times[0]), "end": float(times[-1]), "pitches": pitches})
        return events

    times = np.array(times, dtype=float)

    for i, t0 in enumerate(onsets):
        t1 = onsets[i + 1] if i + 1 < len(onsets) else float(times[-1])

        mask = (times >= t0) & (times < t1)
        idx = np.where(mask)[0]
        if len(idx) < 2:
            continue

        # Union of frame pitches, but require some stability:
        # keep pitches that appear in >= 20% of frames in the segment
        counts = {}
        for j in idx:
            for p in frame_pitches[j]:
                counts[p] = counts.get(p, 0) + 1
        keep = []
        for p, c in counts.items():
            if c / len(idx) >= 0.2:
                keep.append(p)
        keep = sorted(set(keep))

        if keep:
            events.append({"start": float(t0), "end": float(t1), "pitches": keep})

    return events

def run_poly(wav_path: str) -> Dict[str, Any]:
    y, sr = librosa.load(wav_path, sr=22050, mono=True)
    tempo = _tempo(y, sr)
    onsets = _onsets(y, sr)
    poly = _poly_transcribe_events(y, sr)
    events = _events_from_onsets_poly(onsets, poly["times"], poly["frame_pitches"])

    summary = {
        "engine": "poly",
        "duration_s": float(len(y) / sr),
        "tempo_bpm": tempo["tempo_bpm"],
        "beat_interval_std": tempo["beat_interval_std"],
        "onset_count": len(onsets),
        "note_count_est": len(events),
        "intonation": {"ok": False, "reason": "Polyphonic engine: intonation-cents not computed in MVP."},
        "polyphonic_quality": poly["polyphonic_quality"],
    }
    return {"summary": summary, "perf_events": events}

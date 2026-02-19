from typing import Dict, Any, List
import numpy as np
import librosa
import torch
import torchcrepe

INSTRUMENT_RANGES = {
    "Cello": (65.4, 987.8),
    "Violin": (196.0, 2637.0),
    "Viola": (130.8, 1975.5),
    "Double Bass": (41.2, 659.3),
    "Flute": (261.6, 2093.0),
    "Oboe": (220.0, 1760.0),
    "Clarinet": (146.8, 1568.0),
    "Bassoon": (58.3, 880.0),
    "Saxophone": (138.6, 1244.5),
    "Trumpet": (164.8, 1568.0),
    "Horn": (87.3, 1046.5),
    "Trombone": (82.4, 880.0),
    "Euphonium": (73.4, 784.0),
    "Tuba": (43.7, 440.0),
    "Voice": (80.0, 1100.0),
}

def _hz_to_midi(hz: np.ndarray) -> np.ndarray:
    return 69.0 + 12.0 * np.log2(hz / 440.0)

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

def _pitch_track(y: np.ndarray, sr: int, instrument: str) -> Dict[str, Any]:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    audio = torch.tensor(y, dtype=torch.float32, device=device).unsqueeze(0)
    hop_length = 256
    fmin, fmax = INSTRUMENT_RANGES.get(instrument, (65.4, 2000.0))

    with torch.no_grad():
        f0, pd = torchcrepe.predict(
            audio, sr,
            hop_length=hop_length,
            fmin=float(fmin),
            fmax=float(fmax),
            model="full",
            batch_size=2048,
            device=device,
            return_periodicity=True,
        )

    f0 = f0.squeeze().cpu().numpy()
    pd = pd.squeeze().cpu().numpy()
    times = librosa.frames_to_time(np.arange(len(f0)), sr=sr, hop_length=hop_length)

    f0_masked = f0.copy()
    f0_masked[pd < 0.5] = np.nan
    return {"times": times, "f0_hz": f0_masked, "confidence": pd}

def _intonation_summary(pitch: Dict[str, Any]) -> Dict[str, Any]:
    f0 = pitch["f0_hz"]
    valid = f0[~np.isnan(f0)]
    if len(valid) < 10:
        return {"ok": False, "reason": "Not enough confident pitch frames."}
    midi = _hz_to_midi(valid)
    nearest = np.round(midi)
    cents = (midi - nearest) * 100.0
    return {
        "ok": True,
        "cents_mean": float(np.mean(cents)),
        "cents_abs_mean": float(np.mean(np.abs(cents))),
        "cents_std": float(np.std(cents)),
    }

def _segment_events_from_onsets(pitch: Dict[str, Any], onsets: List[float]) -> List[Dict[str, Any]]:
    times = pitch["times"]
    f0 = pitch["f0_hz"]
    events = []
    if len(onsets) < 2:
        return events

    for i, t0 in enumerate(onsets):
        t1 = onsets[i + 1] if i + 1 < len(onsets) else float(times[-1])
        mask = (times >= t0) & (times < t1)
        seg = f0[mask]
        seg = seg[~np.isnan(seg)]
        if len(seg) < 5:
            continue
        hz_med = float(np.median(seg))
        midi = float(_hz_to_midi(np.array([hz_med]))[0])
        pitch_midi = int(np.round(midi))
        events.append({"start": float(t0), "end": float(t1), "pitches": [pitch_midi]})
    return events

def run_mono(wav_path: str, instrument: str) -> Dict[str, Any]:
    y, sr = librosa.load(wav_path, sr=22050, mono=True)
    pitch = _pitch_track(y, sr, instrument)
    onsets = _onsets(y, sr)
    tempo = _tempo(y, sr)
    events = _segment_events_from_onsets(pitch, onsets)
    intonation = _intonation_summary(pitch)

    summary = {
        "engine": "mono",
        "duration_s": float(len(y) / sr),
        "tempo_bpm": tempo["tempo_bpm"],
        "beat_interval_std": tempo["beat_interval_std"],
        "onset_count": len(onsets),
        "note_count_est": len(events),
        "intonation": intonation,
        "polyphonic_quality": None,
    }
    return {"summary": summary, "perf_events": events}

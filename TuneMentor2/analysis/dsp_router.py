from analysis.dsp_mono import run_mono
from analysis.dsp_poly import run_poly

POLYPHONIC_INSTRUMENTS = {"Piano", "Guitar", "Harp"}
PERCUSSION_INSTRUMENTS = {"Drums", "Percussion"}

def run_dsp_analysis(wav_path: str, instrument: str):
    if instrument in PERCUSSION_INSTRUMENTS:
        # For now: treat as poly-ish for tempo/onsets; no pitch claims.
        return run_poly(wav_path)
    if instrument in POLYPHONIC_INSTRUMENTS:
        return run_poly(wav_path)
    return run_mono(wav_path, instrument)

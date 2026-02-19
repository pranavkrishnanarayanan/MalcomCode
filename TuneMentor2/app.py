import os
from flask import Flask, request, jsonify, send_from_directory

from analysis.audio_io import file_to_wav
from analysis.score_io import parse_score_file
from analysis.dsp_router import run_dsp_analysis
from analysis.align import align_performance_to_score
from analysis.confidence import compute_overall_confidence
from analysis.llm import generate_abrsm_feedback

app = Flask(__name__, static_folder="static")

MAX_UPLOAD_MB = 50
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

POLYPHONIC_INSTRUMENTS = {"Piano", "Guitar", "Harp"}
PERCUSSION_INSTRUMENTS = {"Drums", "Percussion"}


@app.route("/api/analyze", methods=["POST"])
def analyze():
    recording = request.files.get("recording")
    score = request.files.get("score")

    instrument = (request.form.get("instrument") or "Unknown").strip()
    level = (request.form.get("level") or "Unknown").strip()
    goal = (request.form.get("goal") or "General practice").strip()
    piece = (request.form.get("piece") or "Unknown piece").strip()
    mode = (request.form.get("mode") or "auto").strip()

    if not recording:
        return jsonify({"error": "Missing recording file."}), 400

    # Decide analysis mode
    if mode == "auto":
        # For polyphonic instruments we DO attempt note-level in this version IF score is provided,
        # but confidence gating will disable it automatically if unreliable.
        if instrument in PERCUSSION_INSTRUMENTS:
            mode = "critique_only"
        else:
            mode = "note_and_critique"

    score_data = None
    if score:
        try:
            score_data = parse_score_file(score)
        except Exception as e:
            return jsonify({"error": f"Score parsing failed: {e}"}), 400
    else:
        if mode == "note_and_critique":
            mode = "critique_only"

    tmp_paths = []
    try:
        wav_path = file_to_wav(recording)
        tmp_paths.append(wav_path)

        dsp = run_dsp_analysis(
            wav_path=wav_path,
            instrument=instrument,
        )

        alignment = None
        note_level_possible = False

        if mode == "note_and_critique" and score_data and score_data.get("events"):
            note_level_possible = True
            alignment = align_performance_to_score(
                perf_events=dsp["perf_events"],
                score_events=score_data["events"],
                score_time_base=score_data.get("time_base", "unknown"),
            )

        confidence = compute_overall_confidence(
            dsp_summary=dsp["summary"],
            score_data=score_data,
            alignment_summary=alignment["summary"] if alignment else None,
            polyphonic=(instrument in POLYPHONIC_INSTRUMENTS),
        )

        # SAFETY GATE: If confidence is low, remove note-level claims.
        if confidence["level"] == "low":
            note_level_possible = False
            alignment = None

        feedback = generate_abrsm_feedback(
            piece=piece,
            instrument=instrument,
            level=level,
            goal=goal,
            dsp_summary=dsp["summary"],
            note_alignment_summary=alignment["summary"] if alignment else None,
            note_level_possible=note_level_possible,
            confidence=confidence,
        )

        return jsonify({
            "mode_used": mode,
            "note_level_possible": note_level_possible,
            "confidence": confidence,
            "score_warning": (score_data or {}).get("warning"),
            "dsp": dsp["summary"],
            "note_alignment": alignment["summary"] if alignment else None,
            "feedback": feedback,
        })

    finally:
        for p in tmp_paths:
            try:
                os.remove(p)
            except Exception:
                pass


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve(path):
    if path and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    return send_from_directory(app.static_folder, "index.html")


if __name__ == "__main__":
    app.run(debug=True)

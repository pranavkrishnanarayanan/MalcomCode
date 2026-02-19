import os
import tempfile
import subprocess

ALLOWED_EXTS = {
    ".webm", ".wav", ".mp3", ".m4a", ".aac", ".mp4", ".mov", ".mkv", ".ogg"
}

def file_to_wav(file_storage, sr: int = 22050) -> str:
    filename = (file_storage.filename or "").lower()
    ext = os.path.splitext(filename)[1]
    if ext and ext not in ALLOWED_EXTS:
        pass

    with tempfile.NamedTemporaryFile(delete=False, suffix=(ext or ".bin")) as tmp_in:
        file_storage.save(tmp_in.name)
        in_path = tmp_in.name

    out_path = in_path + ".wav"
    cmd = ["ffmpeg", "-y", "-i", in_path, "-ac", "1", "-ar", str(sr), out_path]
    result = subprocess.run(cmd, capture_output=True, text=True)

    try:
        os.remove(in_path)
    except Exception:
        pass

    if result.returncode != 0:
        raise RuntimeError(result.stderr[-4000:] if result.stderr else "ffmpeg conversion failed.")
    return out_path

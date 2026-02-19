import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Tuple, Optional

def _find_musicxml(output_root: Path) -> Optional[Path]:
    for ext in ("*.mxl", "*.musicxml", "*.xml"):
        hits = list(output_root.rglob(ext))
        if hits:
            return hits[0]
    return None

def pdf_to_musicxml_with_audiveris(pdf_path: str) -> Tuple[str, dict]:
    aud_cmd = os.environ.get("AUDIVERIS_CMD")
    if not aud_cmd:
        raise RuntimeError("AUDIVERIS_CMD not set. Use 'Audiveris' or 'java -jar /path/Audiveris.jar'.")

    pdf_p = Path(pdf_path)
    if not pdf_p.exists():
        raise FileNotFoundError(pdf_path)

    workdir = Path(tempfile.mkdtemp(prefix="audiveris_"))
    outdir = workdir / "out"
    outdir.mkdir(parents=True, exist_ok=True)

    cmd = aud_cmd.split() + ["-batch", "-export", "-output", str(outdir), "--", str(pdf_p)]

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True)
        meta = {
            "audiveris_cmd": " ".join(cmd),
            "returncode": proc.returncode,
            "stdout_tail": (proc.stdout or "")[-4000:],
            "stderr_tail": (proc.stderr or "")[-4000:],
        }
        if proc.returncode != 0:
            raise RuntimeError(f"Audiveris failed (code {proc.returncode}).")

        mx = _find_musicxml(outdir)
        if not mx:
            raise RuntimeError("Audiveris ran but no MusicXML output was found.")

        final_dir = Path(tempfile.mkdtemp(prefix="musicxml_"))
        final_path = final_dir / mx.name
        shutil.copy2(mx, final_path)

        bad_tokens = ["ERROR", "Exception", "FATAL"]
        meta["omr_confidence_hint"] = "low" if any(t in (proc.stderr or "") for t in bad_tokens) else "unknown"
        return str(final_path), meta

    finally:
        shutil.rmtree(workdir, ignore_errors=True)

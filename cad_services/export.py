"""Export modified workspace as ZIP."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path


def zip_repository(repo_root: str | Path) -> bytes:
    root = Path(repo_root).resolve()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fp in sorted(root.rglob("*")):
            if not fp.is_file():
                continue
            if ".git" in fp.parts:
                continue
            arcname = fp.relative_to(root).as_posix()
            zf.write(fp, arcname)
    buf.seek(0)
    return buf.read()

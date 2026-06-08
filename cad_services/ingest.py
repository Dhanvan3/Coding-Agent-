"""Repository ingest: git clone and zip extract."""

from __future__ import annotations

import json
import shutil
import subprocess
import zipfile
from pathlib import Path

MAX_ZIP_BYTES = 50 * 1024 * 1024


def _safe_extract(zip_path: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.namelist():
            target = (dest / member).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise ValueError(f"Zip slip detected: {member}")
            zf.extract(member, dest)


def _remove_path(path: Path) -> None:
    """Remove a file or directory tree if it exists."""
    if not path.exists():
        return
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=False)
    else:
        path.unlink()


def clone_git_repo(url: str, dest: Path, branch: str | None = None) -> dict:
    """Clone a git repository. `dest` must not exist; git creates it."""
    dest = Path(dest).resolve()
    try:
        _remove_path(dest)
    except OSError as exc:
        return {"ok": False, "error": f"Could not clear clone destination: {exc}"}

    dest.parent.mkdir(parents=True, exist_ok=True)

    cmd = ["git", "clone", "--depth", "1", "--single-branch"]
    if branch:
        cmd.extend(["--branch", branch])
    cmd.extend([url, str(dest)])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        _remove_path(dest)  # clean up partial clone
        err = (proc.stderr or proc.stdout or "git clone failed").strip()
        return {"ok": False, "error": err}
    return {"ok": True, "path": str(dest), "url": url, "branch": branch}


def extract_zip(zip_path: Path, dest: Path) -> dict:
    dest = Path(dest)
    if zip_path.stat().st_size > MAX_ZIP_BYTES:
        return {"ok": False, "error": "Zip file exceeds size limit"}
    try:
        _remove_path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        _safe_extract(zip_path, dest)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "path": str(dest)}


def validate_workspace(repo_root: Path) -> dict:
    if not repo_root.exists():
        return {"ok": False, "error": "Path does not exist"}
    files = list(repo_root.rglob("*"))
    file_count = sum(1 for f in files if f.is_file())
    if file_count == 0:
        return {"ok": False, "error": "Workspace is empty"}
    return {
        "ok": True,
        "path": str(repo_root),
        "file_count": file_count,
        "top_level": [p.name for p in sorted(repo_root.iterdir())[:20]],
    }


def prepare_workspace(session_id: str, workspaces_dir: Path) -> Path:
    path = workspaces_dir / session_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def cleanup_workspace(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)

"""Pinned skill resolution shared by the installer and the director."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor"
LOCK = json.loads((VENDOR / "lock.json").read_text(encoding="utf8"))


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def source(name, rel):
    return VENDOR / name / (rel + ".in" if rel == "SKILL.md" else rel)


def files_match(folder, files):
    try:
        return all((folder / rel).is_file() and digest(folder / rel) == sha
                   for rel, sha in files.items())
    except OSError:
        return False


def verify(name):
    for rel, sha in LOCK["skills"][name]["files"].items():
        path = source(name, rel)
        if not path.is_file() or digest(path) != sha:
            raise ValueError(f"依赖损坏，请重新下载完整仓库 · {name}/{rel}")


def dep(name, script):
    folder = ROOT.parent / name
    if not files_match(folder, LOCK["skills"][name]["files"]):
        verify(name)
        folder = VENDOR / name
    return folder / "scripts" / script

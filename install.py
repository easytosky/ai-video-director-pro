"""Install AI 视频导演 Pro and its two pinned skills. Standard library, Python 3.10+."""
import sys

if sys.version_info < (3, 10):
    sys.exit("请先安装 Python 3.10 或更新版本。")

import argparse
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from dependencies import LOCK, digest, files_match, source, verify

NAME = "ai-video-director-pro"
TARGETS = {"codex": ".agents/skills", "workbuddy": ".workbuddy/skills",
           "antigravity": ".gemini/config/skills"}


def detect(home):
    if os.getenv("WORKBUDDY_HOME") or os.getenv("WORKBUDDY_SESSION_ID"):
        return "workbuddy"
    if os.getenv("ANTIGRAVITY_AGENT") or os.getenv("ANTIGRAVITY_HOME"):
        return "antigravity"
    if any(os.getenv(k) for k in ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_CI")):
        return "codex"
    candidates = []
    for client, markers in (("codex", [".codex"]), ("workbuddy", [".workbuddy"]),
                            ("antigravity", [".gemini/config", ".gemini/antigravity"])):
        if any((home / m).is_dir() for m in markers):
            candidates.append(client)
    if len(candidates) > 1:
        raise ValueError("发现多个客户端，请按当前客户端指定 --client " + " / ".join(candidates))
    return candidates[0] if candidates else "codex"


def director_files():
    files = [Path(x) for x in ("SKILL.md", "README.md", "install.py", "agents/openai.yaml",
                              "vendor/lock.json", "scripts/director.py", "scripts/release.py",
                              "scripts/covers.cjs", "scripts/dependencies.py", "scripts/selftest.py",
                              "references/criteria.md", "references/commands.md", "references/release.md")]
    for name, entry in LOCK["skills"].items():
        verify(name)
        files.extend(source(name, rel).relative_to(ROOT) for rel in entry["files"])
    return {str(path): digest(ROOT / path) for path in files}


def populate(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def install(base, upgrade):
    files = director_files()
    dest = base / NAME
    if base == ROOT or ROOT in base.parents or dest in ROOT.parents:
        raise ValueError("--root 应指向 skills 父目录，不能位于源仓库内")
    same = dest.resolve() == ROOT or files_match(dest, files)
    backup = None
    if not same and os.path.lexists(dest):
        if dest.is_symlink() or not dest.is_dir() or dest.resolve() != dest:
            raise ValueError("保留已有链接或非目录，请检查 " + str(dest))
        previous = dict(LOCK["previous"])
        for rel, sha in LOCK["optional_previous"].items():
            if (dest / rel).exists():
                previous[rel] = sha
        extras = [p for p in dest.rglob("*") if p.is_file() and
                  p.relative_to(dest).as_posix() not in previous and
                  "__pycache__" not in p.parts]
        if extras or not files_match(dest, previous):
            raise ValueError("导演目录含自定义文件、其他版本或 Git 工程，已保留。请在独立 --root 验证后手动合并。")
        if not upgrade:
            raise ValueError("发现原版 1.1，请使用 --upgrade 备份并升级")
        backup = base.parent / ".ai-video-director-backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base, prefix=".avd-") as tmp:
        stage = Path(tmp)
        if not same:
            for rel in files:
                populate(ROOT / rel, stage / NAME / rel)
            if not files_match(stage / NAME, files):
                raise ValueError("导演文件复制校验失败")
        pending = []
        for name, entry in LOCK["skills"].items():
            target = base / name
            if os.path.lexists(target):
                state = "已匹配" if files_match(target, entry["files"]) else "保留已有版本，导演使用随包副本"
                print(name, state)
                continue
            for rel in entry["files"]:
                populate(source(name, rel), stage / name / rel)
            if not files_match(stage / name, entry["files"]):
                raise ValueError("复制校验失败 · " + name)
            pending.append(name)
        for name in pending:
            (stage / name).rename(base / name)
            print("已安装", name, LOCK["skills"][name]["version"])
        if not same:
            if backup:
                backup.parent.mkdir(parents=True, exist_ok=True)
                dest.rename(backup)
                print("原版备份", backup)
            try:
                (stage / NAME).rename(dest)
            except OSError:
                if backup and not os.path.lexists(dest):
                    backup.rename(dest)
                raise
    print("已复用" if same else "已安装", dest, LOCK["version"])
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--client", choices=["auto", *TARGETS], default="auto")
    group.add_argument("--root", type=Path, help="自定义技能父目录")
    parser.add_argument("--upgrade", action="store_true", help="备份并升级未修改的 1.1")
    parser.add_argument("--report", type=Path, help="本机 JSON 报告路径，使用新文件名")
    args = parser.parse_args()
    home = Path.home()
    if args.root is not None:
        base = args.root.expanduser().resolve()
    else:
        client = detect(home) if args.client == "auto" else args.client
        base = (home / TARGETS[client]).resolve()
        print("目标", client, base)
    report = args.report or home / ".ai-video-director" / "reports" / (
        datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".json")
    report = report.expanduser().resolve()
    if report.exists():
        raise ValueError("报告路径已存在，请指定新文件名")
    dest = install(base, args.upgrade)
    sys.stdout.flush()
    return subprocess.call([sys.executable, "-I", "-B", "-X", "utf8",
                            str(dest / "scripts/selftest.py"), "--report", str(report)])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as exc:
        sys.exit("安装未完成 · " + str(exc))

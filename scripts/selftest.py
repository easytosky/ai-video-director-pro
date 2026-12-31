"""Test the installed copy using disposable inputs. Reports never leave the machine."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dependencies import LOCK, ROOT, verify

PY = [sys.executable, "-I", "-B", "-X", "utf8"]
CTL = PY + [ROOT / "scripts/director.py"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def run(*args, code=0):
    result = sp.run(args, capture_output=True, encoding="utf8", errors="replace",
                    timeout=90, stdin=sp.DEVNULL)
    if result.returncode != code:
        details = (result.stderr or result.stdout).strip()
        if len(details) > 700:
            details = details[:340] + " … " + details[-340:]
        raise ValueError(f"{Path(args[0]).name} 返回 {result.returncode} · {details}")
    return result.stdout.strip()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def core(job):
    for name in LOCK["skills"]:
        verify(name)
    doral, nano = run(*CTL, "doctor").splitlines()
    run(*PY, doral, "--self-test")
    run(*PY, nano, "init", job, "--frames", "12", "--fps", "12", "--size", "320x180",
        "--audio", "silent", "--cuts", "7")
    require(len(read(job / "plan.json")["shots"]) == 2, "分镜异常")
    script = job / "口播.txt"
    script.write_text("月亮为什么会变红？看这束穿过大气层的光。", encoding="utf8")
    run(*CTL, "prepare", job, script, job / "plan.json", "--mode", "science",
        "--audience", "中学生", "--control", "review")
    require(read(job / "audit-script.json")["stats"]["han_chars"] > 0, "口播检测异常")
    require(len(read(job / "story.json")["items"]) == 5, "预审表异常")
    run(*CTL, "gate", job, code=3)  # Empty evidence must not pass.
    return {"Doral": doral, "Nano": nano, "checks": "口播体检、分镜、导演预审、空证据拦截"}


def video(job, ffmpeg):
    movie = job / "测试.mp4"
    run(ffmpeg, "-nostdin", "-v", "error", "-f", "lavfi", "-i",
        "testsrc2=size=320x180:rate=12:duration=1", "-c:v", "mpeg4", movie)
    run(*CTL, "audit", job, movie)
    review, = (job / "reviews").iterdir()
    tech = read(review / "technical.json")
    require(tech["frames"] == 12 and not tech["errors"], "视频解码异常")
    require(any(review.glob("sheet-*.jpg")), "抽帧表缺失")
    require(len(read(review / "review.json")["axes"]) == 8 and
            len(read(review / "narrative.json")["items"]) == 5, "审片表异常")
    run(*CTL, "verdict", review, "--skip-release", code=3)
    require((review / "director-report.md").is_file(), "审片报告缺失")
    run(*CTL, "release-plan", movie)
    return "12 帧试片解码、抽帧、13 项审片表、待评拦截、发布计划"


def covers(job, ffmpeg):
    plan, = (job / "发布素材").glob("*/release.json")
    data = read(plan)
    for k, obj in data["platforms"].items():
        obj.update(eyebrow="测试", cover=["模拟画面", "排版测试"], title=k + "标题",
                   intro=k + "生成测试", tags=["测试"])
    for k, obj in data["art"].items():
        size = "240x320" if k.endswith("_v") else "320x240"
        run(ffmpeg, "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=" + size,
            "-frames:v", "1", plan.parent / obj["file"])
        obj["source"] = "FFmpeg testsrc2"
        obj["prompt"] = "自动化排版测试"
    plan.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    run(*CTL, "release-build", plan.parent)
    output = plan.parent / "v01/交付"
    require(len(list(output.rglob("*.jpg"))) == 7 and
            (output / "发布助手.html").exists(), "封面文件缺失")
    return "两平台主封及备用图、预览图和本地发布助手生成成功"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", required=True, type=Path)
    path = parser.parse_args().report.expanduser().resolve()
    checks = {}

    def check(label, fn):
        try:
            result = fn()
            checks[label] = {"ok": True, "detail": result}
            print("通过", label, result)
            return True
        except (OSError, ValueError, KeyError, TypeError, IndexError, sp.SubprocessError) as exc:
            checks[label] = {"ok": False, "detail": str(exc)}
            print("未通过", label, exc)
            return False

    def find(name):
        found = shutil.which(name)
        if found:
            return found
        fallback = Path.home() / ".tools/ffmpeg/bin" / (name + ".exe")
        if name == "node":
            fallback = Path.home() / ".workbuddy/binaries/python/envs/default/Lib/site-packages/playwright/driver/node.exe"
        if fallback.is_file():
            return str(fallback)
        return name

    def blender():
        verify("nano-code2video")
        studio = ROOT / "vendor/nano-code2video/scripts/studio.py"
        return run(*PY, studio, "blender-version").splitlines()[0]

    with tempfile.TemporaryDirectory(prefix="director-") as tmp:
        job = Path(tmp) / "测试 01"
        ok = check("core", lambda: core(job))
        ffmpeg = find("ffmpeg")
        node = find("node")
        ff = check("ffmpeg", lambda: run(ffmpeg, "-version").splitlines()[0])
        probe = check("ffprobe", lambda: run(find("ffprobe"), "-version").splitlines()[0])
        check("blender", blender)
        js = check("node", lambda: run(node, "--version"))
        browser = js and check("playwright", lambda: run(node, ROOT / "scripts/covers.cjs", "--check"))
        media = ok and ff and probe and check("video", lambda: video(job, ffmpeg))
        if media and browser:
            check("covers", lambda: covers(job, ffmpeg))
    failed = not ok or (ff and probe and not media) or ("covers" in checks and not checks["covers"]["ok"])
    status = "failed" if failed else ("complete" if all(c["ok"] for c in checks.values()) else "partial")
    report = dict(version=LOCK["version"], root=str(ROOT), python=sys.version.split()[0],
                  status=status, checks=checks,
                  skipped=sorted({"video", "covers", "playwright"} - checks.keys()))
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
    if status == "partial":
        print("核心已通过，部分扩展工具缺失或不可用。请按 README 补齐并复测。")
    print(status, "· 本机报告", path)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

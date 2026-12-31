# Blender (`bpy`) Reference (Adapt, Do Not Expand)

Deliver `scene.py` (all shots & cameras), `render.sh` (+ `audio.py` if audio is needed). Omit unused UI workspaces and extra helper scripts.

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p out
mkdir build  # use a fresh version directory, never mix previous frames
python3 audio.py   # writes build/audio.wav
blender -b --python-exit-code 1 -P scene.py -a   # scene.py sets the output path to build/f####.png
ffmpeg -n -framerate 30 -i build/f%04d.png -i build/audio.wav \
  -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k out/final.mp4
# Keep this run's frames until output review. Clean only its own intermediates.
```
Pass `--python-exit-code 1` to `blender -b` so Python errors fail `render.sh` under `set -euo pipefail` instead of exiting 0 silently. Hard-code literals; no muxer stream-truncation flags (frames and audio samples must match `DUR` exactly). Look-dev keyframes: replace `-a` with `-f 30 -f 150 ...` in a one-off command (no committed switch).

```python
import bpy
sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = 1280, 720, 30
sc.frame_start, sc.frame_end = 1, int(round(DUR * 30))
def add(kind, loc, mat, **kw): ...               # one factory per primitive family + shared node helper
SHOTS = [(f0, f1, cam_pos, cam_target), ...]     # keyframe camera moves in one loop
PROPS = [(x, y, z, scale), ...]                  # place repeated geometry via tuple table + loop
```

## Windows 本机配置（本地补充）
本机制作三维动画优先用 Blender 4.5 LTS。EEVEE 的引擎标识为 BLENDER_EEVEE_NEXT，Cycles 可用 CPU。勿假定有 CUDA。
PowerShell 进入作品目录后运行以下命令，避免系统 bash 指向 WSL。每个项目使用独立目录。
~~~powershell
# 将本机 Blender 和 FFmpeg 的实际安装目录加入当前会话的 PATH。
$bash = (Get-ChildItem "$HOME\.workbuddy\binaries\PortableGit\versions\*\bin\bash.exe" | Where-Object FullName -NotMatch '\.old\.' | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
if (!$bash) { throw "未找到 Git Bash，请选择实际安装的 bash.exe" }
& $bash render.sh
if ($LASTEXITCODE) { throw "渲染失败" }
~~~
render.sh 使用 LF 换行。直接调用时使用 blender -b --factory-startup --python-exit-code 1 -P scene.py -a 。无声视频省略音频步骤。

# AI 视频导演 Pro 1.2

给 Agent 一个选题，完成文案、分镜、样片、成片检查和返修。也可以只审片，或为已有视频制作抖音和小红书封面与文案。

**[快速安装](#快速安装) · [运行手册](references/commands.md) · [审片标准](references/criteria.md) · [封面与文案](references/release.md)**

## 快速安装

把这段话发给能联网、读写本机文件和运行命令的 Agent。

> 请从 https://github.com/easytosky/ai-video-director-pro 安装 AI 视频导演 Pro。按 README 为当前客户端运行 install.py，补齐 Doral 和 Nano 增强版。检查环境，在授权范围内补齐所需工具并复测。保留已有自定义技能，告诉我安装位置、通过和未通过的功能、报告路径。

### Agent 执行步骤

1. 将仓库下载到新的临时工作目录。可用下方 Git 命令，或解压 [ZIP](https://github.com/easytosky/ai-video-director-pro/archive/refs/heads/main.zip) 后进入包含 `install.py` 的目录。不要只下载 SKILL.md，也不要把仓库覆盖到已有技能上。
2. 找到可用的 Python 3.10+。可使用 `python3`、`py -3` 或本机 Python 的绝对路径。缺少解释器时，先用受信任的系统包管理器安装，已有 uv 也可直接执行 `uv run --no-project --python 3.12 install.py --client codex --upgrade`。
3. 选择当前客户端运行一次安装器。示例为 Codex。使用其他客户端时替换最后一行中的 `codex`。

```sh
git clone --depth 1 https://github.com/easytosky/ai-video-director-pro.git
cd ai-video-director-pro
python -X utf8 install.py --client codex --upgrade
```

| 客户端 | 参数 | 默认安装目录 |
| --- | --- | --- |
| Codex | `--client codex` | `~/.agents/skills` |
| WorkBuddy | `--client workbuddy` | `~/.workbuddy/skills` |
| Antigravity | `--client antigravity` | `~/.gemini/config/skills` |
| 自定义技能库 | `--root "实际路径"` | 指定上级 skills 目录，路径中不含技能名 |

省略客户端时按会话标记和用户目录识别。多客户端无法判断时需显式指定。没有任何标记时使用共享目录 `~/.agents/skills`。客户端采用自定义目录时以其设置为准。

4. 查阅终端和本机 JSON 报告。根据下表补齐当前任务需要的工具，再运行相同安装命令复测。默认报告位于 `~/.ai-video-director/reports/`，也可以用 `--report` 指定新的文件名。报告含本机路径，不要公开上传。
5. 刷新技能列表或打开新会话，确认能找到 `ai-video-director-pro`。可试用“请用 AI 视频导演 Pro 只诊断这句开场白：为什么月亮有时候会变红？” 若无法访问用户电脑，明确说明安装仅发生在哪个环境。

## 如何看报告

- **complete** 表示本次自动检查全部通过。测试包括真实口播诊断、两镜头分镜、1 秒无声测试片生成与解码、抽帧、13 项审片表、空证据拦截及双平台封面排版。Blender 仅检测版本。测试不验证宿主发现技能、三维渲染、配音服务或成片观感。
- **partial** 表示核心技能通过，部分扩展缺失或不可用。查看 `checks` 和 `skipped`，报告具体能力限制。请勿仅凭退出码 0 断言所有功能可用。
- **failed** 或安装报错时，按错误提示修复后重试。文件冲突、安装前校验失败可能只输出终端错误。

| 使用需求 | 环境及补齐方法 |
| --- | --- |
| 写稿、分镜、预审 | Python 3.10+ 标准库。Doral 和 Nano 由安装器从随包源文件自动安装，无需另找仓库或 API 密钥。 |
| 视频检查与发布计划 | 用系统包管理器安装包含 FFmpeg 和 FFprobe 的完整 FFmpeg，确保两个命令都在 PATH 中。建议 FFmpeg 6+。 |
| 封面排版 | 安装 Node.js LTS、Chrome 或 Edge 和可显示中文的字体。缺 Playwright 时可运行 `npm install --prefix "$HOME/.ai-video-director" --ignore-scripts --no-audit --no-fund playwright-core`。也可以用 `DIRECTOR_PLAYWRIGHT` 指定可信模块绝对路径，`DIRECTOR_BROWSER` 指定浏览器。默认会尝试已安装的浏览器和 Playwright 缓存的 Chromium。系统浏览器受限时可明确指定本机已有的 chrome-headless-shell。 |
| Blender 渲染 | 需要此渲染方式时安装 Blender，加入 PATH 或用 `DIRECTOR_BLENDER` 指定程序绝对路径。便携版也可以将同一路径单独写入本机的 `~/.ai-video-director/blender.txt`。Three.js、Python 绘图等其他制作方式按项目准备对应库。 |

安装器只写技能与本机报告，不修改全局 PATH 或静默安装系统软件。Agent 应优先复用现有工具，按用户授权和实际需要安装外部软件。更改环境后在能读取新环境的终端复测。临时设置的 `DIRECTOR_*` 环境变量只对当前会话和子进程有效，新会话要重新提供。

## 版本与已有文件

- 相同版本重复执行会复用文件并重新测试。`--upgrade` 可备份并升级未经修改的 1.1 导演目录，备份位置会打印到终端。已有 Git 工程或自定义导演目录会保留，请使用新的 `--root` 验证后合并。
- 缺失的技能安装到同级目录。已有同名依赖内容不匹配时保留原件，导演直接调用随包版本。运行已安装目录的 `python scripts/director.py doctor` 可看到实际使用的两个脚本路径。随包说明文件使用 `SKILL.md.in`，安装时还原为 `SKILL.md`。
- [版本与校验清单](vendor/lock.json) 固定了两个依赖。校验统一换行格式。后续升级请在新的临时目录下载新版本，再按该版本说明操作。

## 来源与许可

- [Doral (多乐) · Doral-Addictive-Storytelling](https://github.com/Doral2026/Doral-Addictive-Storytelling/tree/a5f82063d45b776b0df81d5f0bb5f6c792e3d87a) 随包保留作者署名、文档、脚本及 [MIT 许可](vendor/doral-addictive-storytelling/LICENSE)。
- [NVIDIA · NVlabs/nanolize](https://github.com/NVlabs/nanolize/tree/8e7d3a89d32c5876847bc0dd93efb474f0e287f9/nano-code2video/skill) 的 Nano Code2Video 技能采用 [Apache 2.0 许可](vendor/nano-code2video/LICENSE)。随包提供本地增强版，增加分镜、队列、审片和工具定位，详见[变更说明](vendor/nano-code2video/NOTICE)。

## 使用方式

在新会话中输入 `$ai-video-director-pro` 加上你的需求即可。默认全自动，会沿用已有项目设置并保留原版。

## 可以直接复制

- **从主题到成片**　使用 $ai-video-director-pro，制作一部给初中生看的两分钟黑洞科普动画，有中文旁白和字幕。全自动完成十三项审片和必要的返修。
- **逐段确认**　使用 $ai-video-director-pro，做一部苏州城市形象片，电影大片模式。请在文案、分镜、样片三个阶段分别等我确认。
- **只看不改**　使用 $ai-video-director-pro，仅审片。按十三项检查我附的视频，优先列出三个值得改的时间点，保留原片。
- **基于旧片改版**　使用 $ai-video-director-pro，把我附的视频改成适合抖音的 60 秒竖版，保留原作风格和事实，另存新版并对照改前改后。
- **课堂讲解**　使用 $ai-video-director-pro，制作“光的折射”教学片，先给学生预测时间，再演示角度变化，让学生解释原理。

## 如何判断结果

默认每个适用项目达到 90 分。前五项为停下、留住、共情、看完、转发，后八项为完整性、构图、模型、声音、环境、特效、运动、物理交互。判定由助手按照片内证据填写并由脚本汇总。没有实际发布数据时，前五项只代表编辑预判。分数和传播表现均不能保证。只有文稿时先做五关分析。

客户端不支持多智能体时，改为同一助手逐岗完成。

## 随片交付封面与文案

默认随成片交付抖音、小红书各自的横封、竖封、作品标题、简介和话题。发布助手可以逐项复制文本、打开原尺寸 JPG。抖音的另外两张比例放在备用目录。解压发布包后打开“发布助手.html”。这些文件只保存在本机，无须授权登录发布账号。

- **省心制作**　使用 $ai-video-director-pro，制作一段科普短片，主题是月食。其他按默认流程。
- **补齐旧片**　使用 $ai-video-director-pro，给我刚刚选中的成片补两端发布素材，保留原视频。
- **单端文案**　使用 $ai-video-director-pro，只为这条视频写小红书标题和简介，附话题。
- **仅封面**　使用 $ai-video-director-pro，给这部作品做抖音和小红书的横竖封面，沿用片中的配色。
- **不出素材**　使用 $ai-video-director-pro，只要成片和审片报告，跳过发布包。

封面优先使用明确可选的 Image 2.6。仅有不标版本的内置工具时注明实际图源。排版使用本地 Node、Playwright 和 Chrome 或 Edge，成片校验使用 FFprobe。

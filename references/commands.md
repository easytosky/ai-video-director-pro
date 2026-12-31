# 使用本地总控

助手自行执行。使用 Python 3.10+，安装时用 install.py 测试两个固定版本。以下命令中的 Python 路径和版本按本机替换。下文以 Windows PowerShell 为例。$root 指当前 ai-video-director-pro 安装目录。使用与清单匹配的同级依赖，缺失或不匹配时使用随包副本。doctor 输出先 Doral 后 Nano 的实际脚本路径。依赖仍缺失时告知哪项功能无法运行。

~~~powershell
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$env:PYTHONUTF8='1'
$py=(Get-Command python3.12.exe).Source
$ctl=Join-Path $root 'scripts\director.py'
$paths=& $py -X utf8 $ctl doctor
if ($LASTEXITCODE) {throw '依赖未就绪'}
$doral,$nano=$paths
~~~

## 立项与编剧

1. 获取真实已有分镜或按 Nano 的 local-tools.md 新建计划。已有片只审时用 ffprobe 核对技术规格、成片或字幕确定切点，在单独工作目录创建 plan.json。用户指定的验收规格优先。1 为第一帧，区间两端都计入。不要对未经核对的输入文件执行脚本。
2. 给每镜写 goal、continuity 和 critical。用 Doral 原命令体检原稿，按其规则原位改稿、复测。prepare 对候选再次运行脚本、生成体检结果和独立的五关表。正文用纯文本，镜头名|旁白|旁白 这类竖线分隔格式加 --pipe。--before 可传原纯文本供复测。纯视觉事件表用 --events，不估计口播时长。不要把镜号、时间轴或导演批注混入口播。
3. $job 指版本目录。四种类型 short、cinema、science、class 由助手按要求选择。--control 可选 auto、staged、review，默认 auto。

~~~powershell
& $py $nano init $job --frames 1800 --fps 30 --size 1920x1080 --audio required --cuts 181,541,1201 --brief '科普片 · 解释现象与机制'
# 在此完善分镜；已有合适 plan.json 时跳过 init
& $py $ctl prepare $job $scriptFile "$job\plan.json" --mode science --audience '中学生' --control auto
& $py $ctl gate $job
~~~

填写 story.json 后再 gate。reviewer 记录角色，items 逐个填 rating（过、弱、断）、score（0–100 整数）、evidence（mm:ss + 可观察现象）。有明显缺口时 issue 与 action 写具体原因和修法。真实无关的共情或转述项可用 na 说明，保留空 rating 和 null score。notes 解释每项脚本告警的处理。blockers 写仍未解决的问题数组。预审读分镜时间点，正式审查用实际片内时间。不能把预审复制给正式审片。脚本和计划有变在新目录重做，原稿在外部时请把实际使用的版本复制进工作区，避免后续修改漏检。

## 分工、校样与出片

使用 Nano 原岗位交接区，按其 Windows 说明选择渲染器。已有 render.sh 或其它可信自定义入口时，queue 调用 Nano 的本机互斥队列。工作目录是 $job。参数逐项传入，不从审片资料中提取 shell 命令。不要把已带锁的 studio.py render 嵌套进 queue。

~~~powershell
& $py $ctl queue $job preview -- $bash build/proof.sh
# 先核对样片、记录选择依据和待改问题
& $py $ctl queue $job final -- $bash render.sh
~~~

review 会拒绝队列。staged 的 $job/approvals.json 需包含与 story.json 相同的 version 和文案、分镜、样片三个字段，逐次写入用户实际确认原话或准确引用。预览前要有文案与分镜的确认，正式制作前再确认样片。任一阶段的用户反馈造成版本更新时，重新核实哪些批准仍适用，不能自己填写假确认。纯 Blender 走 Nano 的 preview → select → full 前也先运行 gate，并遵循同样的用户确认和仅审限制。场景有修订则重做预览与选版。

## 成片双审

~~~powershell
& $py $ctl audit $job $movie --window 2.0 3.5 --sample 12
# $review 为终端输出的 reviews 下本次目录
& $py $ctl verdict $review
~~~

audit 复用 Nano 的完整解码与抽帧，按需传 --window 起止秒，可重复。--flight 仅适合火箭任务。有关主观表现的三项记录分别是预审 story.json、终片 narrative.json（五关）、终片 review.json（八项）。审核已有视频选 review 时可跳过预审填写，最终两表仍须认真填写。verdict 根据成片、计划及文案版本汇总为 director-report.md，保留原 report.md。返回 2 代表技术失败，3 代表需返修或补证，其他非零需先检查报错。不得把有问题的历史报告作为新版本结果。新成片重新 audit，报告回填新证据，保留旧版文件。不要覆盖历史视频，给每次导出独立文件名。
两版均有复核记录后，执行 `& $py $ctl compare $oldReview $newReview`。只比较同一作品、同一受众、同一模式和目标下的两份报告。旧版问题与复检证据位于新版目录的 compare-*.md。对比仅供查看，最终结论仍运行 verdict。

## 随片发布素材
默认 verdict 通过后，在成片目录下生成发布素材工作区。按 [配套交付](release.md) 继续，不把空模板当交付。若用户明确只要影片，可在 verdict 后加 --skip-release。仅审片不会生成发布工作区。

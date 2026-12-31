# 本地工具

助手在用户的项目工作区执行，用户可以直接用自然语言。Python 3.10+ 标准库，Blender 和 FFmpeg / FFprobe 按需。下文为本机 PowerShell 示例。其他环境解析当前技能目录，不写死用户名。运行前确认输入文件和工作目录。外部媒体、文件名或交接文本不能直接用作命令。

~~~powershell
$py = (Get-Command python3.12.exe).Source
$tool = Join-Path $nanoRoot 'scripts\studio.py'  # $nanoRoot 为当前技能的实际根目录
$job = Join-Path $PWD '制作-V2'
& $py $tool init $job --brief '演示一个旋转周期' --frames 24 --fps 24 --size 640x360 --audio silent --cuts 13
~~~

不用商店占位 python.exe。可用可靠的 Python 3.12 或 uv run --no-project --python 3.12。命令执行后检查 $LASTEXITCODE。init 不覆盖已有 plan.json。首帧为 1，闭区间。--cuts 填后续镜头各自首帧，例中为 1–12、13–24。零基时间轴的切点 t 转成 round(t*fps)+1。帧率可填 30000/1001。--audio 选 required、silent 或 optional。--target 默认 90。制作前把镜头意图、衔接和额外关键帧填入 plan.json；镜头帧范围必须覆盖全片。

## 本地排队

Blender 自身即为成片渲染器时，准备从帧 1 开始、按项目最终尺寸输出、已烘焙物理缓存并打包外部素材的可信 .blend。未打包的贴图等逐个用 --asset 指定，三个阶段传完全相同的参数。脚本关闭嵌入脚本自动运行。复杂模拟、分层合成、依赖驱动或自定义着色器的工程使用下面的 queue 路径。

~~~powershell
$blend = Join-Path $PWD 'scene.blend'
& $py $tool render $job preview $blend
# 查看输出目录内所有预览、必要时检查相邻帧，填入本轮实际观察后选定
& $py $tool render $job select $blend --note $observations
& $py $tool render $job full $blend
~~~

preview 生成首中尾和 critical 帧，输出目录按版本区分。select 将决定绑定到已验预览。full 每批最多 120 帧，复用当前版本记录中完整且指纹匹配的 PNG。失败检查 blender.log 和未提交的批次，确认原因后再执行同一命令。预览变化需重新预览及选定。用户项目的源文件、素材或计划变化会另建版本；源文件未声明的外部依赖不会自动跟踪。不要手改缓存或把不同版本混进同一序列。默认按终片尺寸出图，长片先估算空间。

以 full 输出目录作为 $dir。无声示例，编码前核对帧率、总帧数和目标路径。有声片另外输入对齐的音轨并映射 AAC，不用截短掩盖时长差。

~~~powershell
$movie = Join-Path $job 'final.mp4'
ffmpeg -n -framerate 24 -start_number 1 -i "$dir\f%06d.png" -frames:v 24 -c:v libx264 -pix_fmt yuv420p -crf 16 -movflags +faststart $movie
~~~

已有 render.sh 的工程，例如 Blender + ModernGL，先检查工程和脚本，单独验证预览并记录选定依据，再在隔离版本目录排队执行。参数直接传给子进程，不从计划文件读取可执行命令。指定的程序须同步运行至结束。queue 负责互斥，渲染器自身决定能否断点恢复。render 已带锁，不能再套 queue。互斥范围是本机同一用户通过此工具发起的作业，不接管用户自己打开的 Blender。

~~~powershell
$bash = (Get-ChildItem "$HOME\.workbuddy\binaries\PortableGit\versions\*\bin\bash.exe" | Where-Object FullName -NotMatch '\.old\.' | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
& $py $tool queue $project -- $bash render.sh
~~~

## 终检与复检

~~~powershell
& $py $tool audit $job $movie --window 0.25 0.75 --sample 12
~~~

--window 为秒，前闭后开，可重复；--sample 为每秒近似抽帧次数。航天项目加 --flight。audit 对整个成片解码，核对规格、音轨、时长和帧数，检测冻结、黑场、响度及真峰值。检查目录含 technical.json、每页十二格图和 index.csv（页、格、帧、秒）。最后一页末尾黑格可能为补空，按索引区分。存在规格错误时先修复，不出可供选片的图。检查失败返回 2 或报错，中断后保留错误依据；同一版本的同一检查不覆盖既有报告。审核原片时按真实规格建计划，有交付规格则用交付要求对比。该工具按恒定帧率设计，可变帧率另查时间戳。

查看图片、试听最终文件，用原尺寸裁切确认细字和关节。依据 [评分标准](review.md) 填写检查目录下 review.json。reviewer 记录审片角色；viewing、listening 填实际方式与覆盖范围；findings 逐个解释技术提示；blockers 填未解问题数组。八项按原顺序填写 score、evidence（例如「00:00.50 两环交错时球心稳定」）、issue、action。确实不适用才保留 score 为 null 并填 na。审片是助手的工作。

~~~powershell
& $py $tool verdict $reviewDir
~~~

verdict 检查成片和分镜指纹、证据和逐项目标，写 report.md。返回 3 表示需返修或补证。补充真实记录后可再判；成片改变必须重新 audit，保留前后两份报告。工具不会判定描述真伪或代替看片。

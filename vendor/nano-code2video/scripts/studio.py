"""Local assistant for Nano Code2Video. Python 3.10+, standard library only."""
import argparse
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess as sp
import sys
import time
import uuid
import zlib
from fractions import Fraction

def require(ok, message):
    if not ok:
        raise ValueError(message)

def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp=p.with_name(p.name+"."+uuid.uuid4().hex+".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False), encoding="utf8")
    tmp.replace(p)

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def stamp(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def tool(name):
    found=shutil.which(name)
    if name=="blender":
        config=Path.home()/".ai-video-director/blender.txt"
        local=config.read_text(encoding="utf-8-sig").strip() if config.is_file() else None
        candidates=[os.environ.get("DIRECTOR_BLENDER"), found, local,
                    "/Applications/Blender.app/Contents/MacOS/Blender"]
        if os.name=="nt":
            candidates.extend(sorted(Path(os.environ.get("ProgramFiles","C:/Program Files")).glob(
                "Blender Foundation/Blender */blender.exe"), reverse=True))
        for exe in candidates:
            if exe and Path(exe).is_absolute() and Path(exe).is_file():return str(exe)
    elif found:return found
    elif name in ("ffmpeg","ffprobe"):
        f=Path.home()/".tools/ffmpeg/bin"/(name+".exe")
        if f.is_file():return str(f)
    raise ValueError(f"找不到 {name}，请检查 PATH 或工具安装路径")

def check(p):
    n=p["frames"]
    require(type(n)==int and n>0 and 0<Fraction(str(p["fps"]))<=1000,"帧数或帧率不正确")
    require(re.fullmatch(r"[1-9]\d*x[1-9]\d*",p["size"]),"尺寸应形如 1920x1080")
    require(p["audio"] in ("required","silent","optional"),"声音约定无效")
    require(type(p["target"])==int and 1<=p["target"]<=100,"目标须为 1–100 整数")
    expected=1
    for i,s in enumerate(p["shots"],1):
        a,b=s["first"],s["last"]
        require(type(a)==type(b)==int and a==expected and b>=a,f"镜头 {i} 范围重叠、倒置或存在空档")
        require(all(type(f)==int and a<=f<=b for f in s.get("critical",[])),f"镜头 {i} 关键帧越界")
        expected=b+1
    require(expected==n+1,"分镜未覆盖全部帧")
    return p

def init(a):
    root=a.root
    starts=[1]+[int(x) for x in a.cuts.split(",") if x.strip()]+[a.frames+1]
    plan=dict(brief=a.brief,frames=a.frames,size=a.size,fps=a.fps,audio=a.audio,target=a.target,shots=[
        dict(first=x,last=y-1,goal="",continuity="",critical=[]) for x,y in zip(starts,starts[1:])])
    check(plan)
    require(not (root/"plan.json").exists(),"已有分镜表，保留现有项目；新版本请使用新目录")
    for role in ("director","model","motion","fx","qa"):
        (root/"roles"/role).mkdir(parents=True,exist_ok=True)
    save(root/"plan.json",plan)
    print(root/"plan.json")

def anchors(p):
    result=set()
    for s in p["shots"]:
        x,y=s["first"],s["last"]
        result.update([x,(x+y)//2,y,*s.get("critical",[])])
    return sorted(result)

@contextlib.contextmanager
def exclusive():
    # One OS-held lock shared by all projects and all copies of this skill.
    base=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".cache")/"NanoCode2Video"
    base.mkdir(parents=True,exist_ok=True)
    with (base/"render.lock").open("a+b") as f:
        if not f.tell():
            f.write(b"0")
            f.flush()
        def acquire():
            f.seek(0)
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        waiting=False
        while True:
            try:
                acquire()
                break
            except OSError as e:
                if e.errno not in (11,13,35,36):raise
                if not waiting:print("其他渲染正在运行，等待本机队列。",flush=True)
                waiting=True
                time.sleep(1)
        print("已取得本机渲染锁",flush=True)
        try:yield
        finally:
            if os.name=="nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_UN)

def queue(a):
    cmd=a.cmd[1:] if a.cmd[:1]==["--"] else a.cmd
    require(cmd and a.root.is_dir(),"请指定已有工作目录，参数以 -- 分隔，后接可信渲染命令")
    with exclusive():sp.run(cmd,cwd=a.root,check=True)

def valid_png(path,size):
    if not path.is_file():return False
    with path.open('rb') as f:
        if f.read(8)!=b"\x89PNG\r\n\x1a\n":return False
        header=data=False
        while True:
            head=f.read(8)
            if len(head)!=8:return False
            n,name=struct.unpack(">I4s",head)
            if n>path.stat().st_size-f.tell()-4:return False
            chunk=f.read(n)
            if f.read(4)!=struct.pack(">I",zlib.crc32(chunk,zlib.crc32(name))):return False
            if name==b'IHDR':
                if len(chunk)!=13 or "%dx%d"%struct.unpack(">II",chunk[:8])!=size:return False
                header=True
            if name==b'IDAT' and n:data=True
            if name==b'IEND':return header and data and n==0

def render(a):
    blend=a.blend.resolve(strict=True)
    require(blend.suffix.lower()==".blend","请输入已核对的 Blender 场景")
    p=check(read(a.root/"plan.json"))
    exe=Path(tool("blender")).resolve()
    exe=str(exe.with_suffix(".exe") if os.name=="nt" else exe)
    files=[blend]+[f.resolve(strict=True) for f in a.asset]
    def snapshot():
        return dict(plan=stamp(check(read(a.root/"plan.json"))),
                    sources={str(f):digest(f) for f in files},
                    blender=[exe,Path(exe).stat().st_mtime_ns])
    # Bind decisions and reusable frames to the exact plan, scene and declared linked assets.
    identity=snapshot()
    require(identity["plan"]==stamp(p),"分镜正在变化")
    dest=a.root/"renders"/stamp(identity)[:20]
    dest.mkdir(parents=True,exist_ok=True)
    print(dest,flush=True)
    frames=anchors(p)
    def path(i):return dest/("f%06d.png"%i)
    ledger=dest/"frames.json"
    pick=dest/"selected.json"
    with exclusive():
        require(snapshot()==identity,"排队期间源文件已变更，请重新预览")
        save(dest/"source.json",identity)
        done=read(ledger) if ledger.exists() else {}
        def verified(i):
            f=path(i)
            return f.is_file() and done.get(str(i))==digest(f) and valid_png(f,p["size"])
        if a.mode!="preview":
            require(all(verified(i) for i in frames),"缺少可用预览或预览已改动，请先 preview 并复核")
            proof=stamp([identity,[done[str(i)] for i in frames]])
            if a.mode=="select":
                require(a.note and a.note.strip(),"请说明预览检查依据")
                save(pick,dict(proof=proof,note=a.note))
                print("已选定",dest)
                return
            require(pick.exists() and read(pick)["proof"]==proof,"此版预览未选定或已失效")
            frames=range(1,p["frames"]+1)
        bad=[i for i in frames if not verified(i)]
        print(f"待渲染 {len(bad)} / {len(frames)}",flush=True)
        if a.mode=="preview" and bad and pick.exists():
            pick.rename(dest/("prior-selection-"+uuid.uuid4().hex+".json"))
        for start in range(0,len(bad),120):
            batch=bad[start:start+120]
            tmp=dest/("batch-"+uuid.uuid4().hex)
            tmp.mkdir()
            cmd=[exe,"-b","--factory-startup","--disable-autoexec",str(blend),
                 "-o",str(tmp/"f######"),"-F","PNG","-x","1","-f",",".join(map(str,batch))]
            with (dest/"blender.log").open("ab") as log:
                result=sp.run(cmd,stdout=log,stderr=sp.STDOUT,cwd=a.root)
            require(snapshot()==identity,"渲染期间源文件发生变化，未合并本批次")
            for i in batch:
                f=tmp/path(i).name
                if valid_png(f,p["size"]):
                    f.replace(path(i))
                    done[str(i)]=digest(path(i))
            save(ledger,done)
            require(result.returncode==0 and all(verified(i) for i in batch),
                    f"渲染中断或尺寸不符，检查 {dest/'blender.log'} 与 {tmp}，修复后重试")
            if not any(tmp.iterdir()):tmp.rmdir()
            print(f"已完成 {start+len(batch)} / {len(bad)}",flush=True)
        print("帧文件",dest/"f%06d.png")


AXES=[
    ("流程完整性","发射回收流程","导演"),
    ("镜头构图与连续性","镜头构图","导演"),
    ("主体及模型精细度","火箭模型","建模"),
    ("音乐与音效","音乐与音效","声音 / 导演"),
    ("环境可信度","地球与海洋","特效"),
    ("特效与光照","火焰与烟雾","特效"),
    ("运动节奏与速度感","飞行速度感","动画"),
    ("物理交互与接触","着陆物理表现","动画"),
]

def audit(a):
    plan=check(read(a.root/"plan.json"))
    movie=a.movie.resolve(strict=True)
    before=digest(movie)
    dest=a.root/"reviews"/(before[:12]+"-"+stamp([plan,a.window,a.sample,a.flight])[:10])
    require(not dest.exists(),f"此版本已有检查目录 {dest}，复用证据或在新的工作目录复检")
    probe=json.loads(sp.check_output([tool("ffprobe"),"-v","error","-show_streams",
        "-show_format","-of","json",str(movie)],encoding="utf8"))
    videos=[x for x in probe["streams"] if x["codec_type"]=="video"]
    audio=[x for x in probe["streams"] if x["codec_type"]=="audio"]
    require(len(videos)==1,"需含单一路视频，请先选择成片轨道")
    v=videos[0]
    fps=Fraction(str(plan["fps"]))
    expected=float(plan["frames"]/fps)
    tol=max(1/float(fps),.025)+.0001
    errors=[];warnings=[]
    if f"{v['width']}x{v['height']}"!=plan["size"]:errors.append("尺寸不符")
    if abs(float(Fraction(v["avg_frame_rate"])-fps))>.0005:errors.append("平均帧率不符")
    if v.get("r_frame_rate")!=v["avg_frame_rate"]:warnings.append("核对可变帧率与镜头时间")
    if not audio and plan["audio"]=="required":errors.append("缺少声音")
    if audio and plan["audio"]=="silent":errors.append("约定无声但包含音轨")
    if len(audio)>1:warnings.append("自动音量检查仅覆盖首条音轨，逐条复听")
    for track in [v,*audio]:
        if not track.get("duration"):warnings.append("需确认轨道时长 "+track["codec_type"])
        elif abs(float(track["duration"])-expected)>tol:errors.append("时长不符 "+track["codec_type"])
        if abs(float(track.get("start_time",0))-float(v.get("start_time",0)))>tol:
            errors.append("音画起点偏移")
    cmd=[tool("ffmpeg"),"-nostdin","-v","info","-nostats","-xerror","-progress","pipe:1",
        "-i",str(movie),"-map","0:v:0","-vf","scale=320:-2,blackdetect=d=0.16:pix_th=0.08,freezedetect=n=-48dB:d=0.5",
        "-fps_mode","passthrough"]
    if audio:cmd+=["-map","0:a:0","-af","ebur128=peak=true:framelog=verbose"]
    res=sp.run(cmd+["-f","null","-"],capture_output=True,encoding="utf8",errors="replace")
    require(res.returncode==0,"完整解码失败 "+res.stderr[-500:])
    counts=re.findall(r"(?m)^frame=\s*(\d+)",res.stdout)
    require(counts,"无法读取解码帧数")
    count=int(counts[-1])
    if count!=plan["frames"]:errors.append(f"帧数不符，实际 {count}")
    for line in res.stderr.splitlines():
        if "black_start:" in line or "freeze_start:" in line or "freeze_end:" in line:
            warnings.append(line.split("] ")[-1])
    peak=re.findall(r"Peak:\s+([-0-9.inf]+) dBFS",res.stderr)
    loud=re.findall(r"I:\s+([-0-9.inf]+) LUFS",res.stderr)
    if audio:
        if not peak or not loud:warnings.append("需要人工确认响度和峰值")
        elif float(peak[-1])<-70:errors.append("音轨静音或近乎无声")
        elif float(peak[-1])>=0:warnings.append("真峰值达到或超过 0 dBFS，检查削波")
    sel=set(anchors(plan))
    for start,end in a.window:
        require(0<=start<end<=expected+1e-6,"加密抽帧时段超出片长")
        sel.update(range(math.floor(start*fps)+1,math.ceil(end*fps)+1,
                         max(1,round(float(fps)/a.sample))))
    if not errors:
        nums=sorted(i for i in sel if i<=count)
        require(len(nums)<=2400,"请按片段分批检查，单次上限 2400 张")
        # Balance the expression so FFmpeg's parser never descends once per frame.
        def choose(seq):
            if len(seq)<=8:return "+".join("eq(n,%d)"%(i-1) for i in seq)
            mid=len(seq)//2
            return f"if(lt(n,{seq[mid]-1}),{choose(seq[:mid])},{choose(seq[mid:])})"
        expr=choose(nums)
        vf=f"scale=480:-2,select='{expr}',tile=3x4:padding=2:margin=2"
        import tempfile
        with tempfile.TemporaryDirectory(dir=a.root) as root:
            work=Path(root)
            # Filter file avoids the Windows command-line length limit.
            (work/"sheet.txt").write_text(vf,encoding="utf8")
            filters=["-vf",vf] if len(vf)<22000 else ["-/filter:v","sheet.txt"]
            command=[tool("ffmpeg"),"-v","error","-nostdin","-xerror","-i",str(movie),"-an"]
            output=["-fps_mode","vfr","-q:v","2","sheet-%03d.jpg"]
            result=sp.run(command+filters+output,cwd=work,stderr=sp.PIPE)
            if result.returncode and b"Unrecognized option" in result.stderr and len(vf)>=22000:
                sp.run(command+["-filter_script:v","sheet.txt"]+output,cwd=work,check=True)
            elif result.returncode:
                raise ValueError(result.stderr.decode("utf8","replace")[-700:])
            sheets=list(work.glob("sheet-*.jpg"))
            require(len(sheets)==math.ceil(len(nums)/12),"抽帧数量与计划不符，请检查解码顺序")
            require(digest(movie)==before,"生成证据期间视频已修改，需重新检查")
            dest.mkdir(parents=True)
            for f in sheets:f.rename(dest/f.name)
            index=["sheet,cell,frame,seconds"]+[f"{k//12+1},{k%12+1},{i},{(i-1)/float(fps):.4f}" for k,i in enumerate(nums)]
            (dest/"index.csv").write_text("\n".join(index),encoding="utf-8-sig")
    else:
        dest.mkdir(parents=True)
    axes=[dict(id=i+1,name=row[int(a.flight)],owner=row[2],score=None,evidence="",issue="",action="",na="") for i,row in enumerate(AXES)]
    tech=dict(movie=str(movie),sha256=before,plan=stamp(plan),frames=count,errors=errors,warnings=warnings,
              peak_dBFS=peak[-1] if peak else None,LUFS=loud[-1] if loud else None,
              target=plan["target"],flight=a.flight)
    save(dest/"technical.json",tech)
    save(dest/"review.json",dict(sha256=before,plan=tech["plan"],reviewer="",viewing="",listening="",
                                  findings="",blockers=[],axes=axes))
    print(dest)
    print("技术问题",errors,"待核提示",len(warnings),"人工审片待完成")
    if errors:raise SystemExit(2)

def verdict(a):
    d=a.review.resolve()
    base=read(d/"technical.json")
    doc=read(d/"review.json")
    p=check(read(d.parent.parent/"plan.json"))
    require(base["sha256"]==doc["sha256"]==digest(Path(base["movie"])) and
            base["plan"]==doc["plan"]==stamp(p),"成片、分镜或审片记录已变化，需重新采证")
    goal=p["target"]
    require(type(doc["blockers"])==list and all(isinstance(x,str) and x.strip() for x in doc["blockers"]),"阻断项须写成字符串列表")
    pending=list(base["errors"])+list(doc["blockers"]);marks=[]
    def filled(s):return isinstance(s,str) and bool(s.strip())
    for k in ("reviewer","viewing","listening"):
        if not filled(doc[k]):pending.append("未记录 "+k)
    if base["warnings"] and not filled(doc["findings"]):pending.append("技术提示未复核")
    require([x["id"] for x in doc["axes"]]==list(range(1,9)),"须保留八项及其顺序")
    rows=[];repairs=[]
    def clean(s):return str(s).replace("|","｜").replace("\n"," ")
    for x,ref in zip(doc["axes"],AXES):
        label=ref[int(base["flight"])]
        require(x["name"]==label,"评分项与检查版本不符")
        score=x["score"];na=x["na"]
        require(not filled(na) or score is None,"不适用项不能同时给分")
        if filled(na):
            require(x["id"] not in (1,2) and not (x["id"]==4 and p["audio"]=="required"),"必检项不能豁免")
            score="不适用"
        elif score is None:
            score="未评";pending.append(label+"未评")
        else:
            require(type(score)==int and 0<=score<=100,"分值应为 0–100 整数")
            marks.append(score)
            ev=x["evidence"]
            ts=re.findall(r"(?<!\d)(\d+):([0-5]\d(?:\.\d+)?)",ev)
            if not ts or any(int(m)*60+float(sec)>=float(p["frames"]/Fraction(str(p["fps"]))) for m,sec in ts) or len(re.sub(r"[\s0-9.:–-]","",ev))<3:
                pending.append(label+"缺少有效时间点与观察")
            if score<goal:
                pending.append(label+"未达标")
                repairs.append(f"- {ref[2]} · {label}　{x['issue']} → {x['action']}")
                if not filled(x["issue"]) or not filled(x["action"]):pending.append(label+"缺少返修方案")
        rows.append("|"+"|".join(clean(s) for s in (label,score,na or x["evidence"],x["issue"],x["action"]))+"|")
    if not marks:pending.append("无评分")
    decision="需返修或补证" if pending else "按已填写的审片记录达标"
    avg=f"{sum(marks)/len(marks):.2f}" if marks else "—"
    lines=["# "+decision,"",f"单项目标 {goal}　已评分项均分 {avg}　评分数 {len(marks)}",
           "",f"成片 {base['movie']}",f"版本 {base['sha256']}","",
           f"解码 {base['frames']} 帧　综合响度 {base.get('LUFS') or '—'} LUFS　真峰值 {base.get('peak_dBFS') or '—'} dBFS","",
           f"审片人 {doc['reviewer']}　画面 {doc['viewing']}　声音 {doc['listening']}",
           f"技术提示复核 {doc['findings']}","","|项目|主观分|证据或豁免原因|问题|下一步|",
           "|---|---:|---|---|---|",*rows,"","## 待办",*["- "+s for s in pending],*repairs]
    (d/"report.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    print(decision, "目标",goal,"均分",avg,d/"report.md")
    if pending:raise SystemExit(3)

def main():
    cmd=argparse.ArgumentParser(description="Nano Code2Video 本地增强版")
    sub=cmd.add_subparsers(required=True)
    sub.add_parser("blender-version",help="检测渲染器").set_defaults(
        run=lambda a:sp.run([tool("blender"),"--version"],check=True))
    def add(name,fn,desc):
        q=sub.add_parser(name,help=desc)
        q.set_defaults(run=fn)
        q.add_argument("review" if name=="verdict" else "root",type=lambda s:Path(s).resolve())
        return q
    q=add("init",init,"创建项目及五个岗位的交接目录")
    q.add_argument("--frames",type=int,required=True)
    q.add_argument("--cuts",default="",help="后续镜头的起始帧，以 1 为首帧，逗号分隔")
    q.add_argument("--fps",required=True)
    q.add_argument("--size",required=True)
    q.add_argument("--brief",default="")
    q.add_argument("--target",type=int,default=90)
    q.add_argument("--audio",choices=["optional","required","silent"],default="optional")
    q=add("render",render,"Blender 预览、选定或续渲")
    q.add_argument("mode",choices=["preview","select","full"])
    q.add_argument("blend",type=Path)
    q.add_argument("--note")
    q.add_argument("--asset",type=Path,action="append",default=[])
    q=add("queue",queue,"串行执行显式指定的本地渲染命令")
    q.add_argument("cmd",nargs=argparse.REMAINDER)
    q=add("audit",audit,"检查成片并生成审片证据")
    q.add_argument("movie",type=Path)
    q.add_argument("--flight",action="store_true")
    q.add_argument("--window",nargs=2,type=float,action="append",default=[])
    q.add_argument("--sample",type=int,choices=range(1,61),default=8)
    q=add("verdict",verdict,"按真实审片记录汇总质量与返修任务")
    a=cmd.parse_args()
    a.run(a)

if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError,OSError,sp.CalledProcessError,ZeroDivisionError) as e:
        sys.exit("未完成 · "+str(e))

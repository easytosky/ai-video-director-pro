"""Bridge for the installed Doral and Nano Code2Video skills. Python 3.10+."""
import argparse,hashlib,json,os,re,sys,subprocess as sp
from fractions import Fraction
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parent))
import release

MODES={'short':'短视频','cinema':'电影大片','science':'科普纪录片','class':'教学课件'}
CONTROLS={'auto':'全自动','staged':'分阶段确认','review':'仅审片'}
GATES=['停下 Stop','留住 Stay','共情 Feel','看完 Finish','转发 Send']
def check(cond,reason):
    if not cond:raise ValueError(reason)
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def write(path,obj):
    tmp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    tmp.write_text(obj if isinstance(obj,str) else json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    tmp.replace(path)
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):h.update(data)
    return h.hexdigest()
def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def dep(name,script):
    for folder in (Path(__file__).resolve().parents[2],Path.home()/'.agents/skills',Path.home()/'.workbuddy/skills'):
        root=folder/name
        p=root/'scripts'/script
        if (root/'SKILL.md').is_file() and p.is_file():return p
    raise ValueError(f'找不到依赖 {name}/{script}，先检查本机共享中心')
def run(p,*args,quiet=False):
    return sp.run([sys.executable,'-X','utf8',str(p),*map(str,args)],stdout=sp.PIPE if quiet else None,encoding='utf8')
def need(p,*args):
    r=run(p,*args,quiet=True)
    check(r.returncode==0,'依赖执行失败 '+str(p))
    return r.stdout
def template(key):
    return dict(version=key,reviewer='',blockers=[],notes='',items=[
        dict(name=g,rating='',score=None,evidence='',issue='',action='',na='') for g in GATES])
def info(job):
    cfg=read(job/'director.json')
    plan=read(job/'plan.json')
    if cfg.get('root_script'):
        src=job/cfg['root_script']
        check(sha(src)==cfg['source_hash'],'原始口播或事件表已变，请用新工作目录重新预审')
    key=fingerprint([cfg,plan,sha(job/'story.txt'),sha(job/'audit-script.json')])
    check(key==read(job/'story.json')['version'],'分镜或文稿版本已变，请在新工作目录重新预审')
    return cfg,plan,key
def prepare(a):
    j=a.job
    check(not any((j/n).exists() for n in ('director.json','story.json','story.txt','audit-script.json')),'工作目录已有版本，请新建版本目录或复用原记录')
    j.mkdir(exist_ok=True,parents=True)
    text=a.script.read_text(encoding='utf-8-sig').strip()
    if a.pipe:
        rows=[line.split('|') for line in text.splitlines() if line.strip()]
        check(all(len(l)>1 for l in rows),'每行应为 镜头名|口播|口播')
        text='\n'.join(''.join(l[1:]) for l in rows)
    check(text,'无台词时提交按时间排序的视觉事件表')
    original=read(a.plan)
    check(original['frames']>0 and Fraction(str(original['fps']))>0,'规格不完整')
    n=1
    for shot in original['shots']:
        check(shot['first']==n and shot['last']>=n,'镜头不连续')
        n=shot['last']+1
    check(n==original['frames']+1,'镜头未覆盖全片')
    if (j/'plan.json').exists():
        check(read(j/'plan.json')==original,'工作区分镜与输入不一致')
    else:write(j/'plan.json',original)
    write(j/'story.txt',text+'\n')
    audit={'events':True,'issues':[]} if a.events else json.loads(need(doral,j/'story.txt','--json'))
    if a.before and not a.events:write(j/'compare.txt',need(doral,'--compare',a.before,j/'story.txt'))
    cfg=dict(mode=a.mode,control=a.control,audience=a.audience,source_hash=sha(a.script),
             root_script=os.path.relpath(a.script,j) if a.script.is_relative_to(j) else None)
    write(j/'director.json',cfg)
    write(j/'audit-script.json',audit)
    rec=template(fingerprint([cfg,original,sha(j/'story.txt'),sha(j/'audit-script.json')]))
    write(j/'story.json',rec)
    print(MODES[a.mode],CONTROLS[a.control],j/'story.json')
    print('已载入视觉事件表，不估算口播时长。' if a.events else need(doral,j/'story.txt').strip())
def filled(x):return isinstance(x,str) and bool(x.strip())
def grade(data,key,p):
    check(data['version']==key,'五关记录与版本不符')
    check([x['name'] for x in data['items']]==GATES,'五关名称或顺序不符')
    check(isinstance(data['blockers'],list) and all(filled(x) for x in data['blockers']),'阻断项应是文字列表')
    issues=data['blockers'][:]
    if not filled(data['reviewer']):issues.append('未署名审片方式')
    for i,x in enumerate(data['items']):
        g=x['name'];score=x['score']
        if filled(x['na']):
            check(i in (2,4) and score is None and not x['rating'],'只允许明确不适用的共情或转述项留空并写理由')
            continue
        if score is None or not x['rating']:
            issues.append(g+' 待评');continue
        check(type(score)==int and 0<=score<=100 and x['rating'] in ('过','弱','断'),'五关需给出过/弱/断与整数分')
        ev=x['evidence']
        times=re.findall(r'(?<!\d)(\d+):([0-5]\d(?:\.\d+)?)',ev)
        if not times or any(60*int(m)+float(s)>=p['frames']/float(Fraction(str(p['fps']))) for m,s in times) or len(re.sub(r'[\s0-9.:–-]','',ev))<3:
            issues.append(g+' 缺有效时间码或观察')
        if score<p['target'] or x['rating']!='过':
            issues.append(g+' 需返修')
            if not all(filled(x[k]) for k in ('issue','action')):issues.append(g+' 缺少原因或对策')
    return issues
def gate(j,printout=True):
    cfg,p,key=info(j)
    doc=read(j/'story.json')
    issues=grade(doc,key,p)
    if read(j/'audit-script.json').get('issues') and not filled(doc['notes']):issues.append('文案警告未核对')
    if printout:print('预审',issues or '五关通过')
    return cfg,p,key,issues
def queue(a):
    check(read(a.job/'director.json')['control']!='review','仅审片模式不能启动制作')
    cfg,p,key,issues=gate(a.job)
    check(not issues,'文案五关尚未达标')
    check(all(filled(x.get('goal')) and filled(x.get('continuity')) for x in p['shots']),'请补齐分镜目标与衔接')
    if cfg['control']=='staged':
        approvals=read(a.job/'approvals.json') if (a.job/'approvals.json').exists() else {}
        required=['文案','分镜']+(['样片'] if a.step=='final' else [])
        check(approvals.get('version')==key and all(filled(approvals.get(k)) for k in required),'未记录用户对当前版本的阶段确认')
    args=a.cmd[1:] if a.cmd[:1]==['--'] else a.cmd
    check(args,'缺少显式渲染命令')
    raise SystemExit(run(nano,'queue',a.job,'--',*args).returncode)
def audit(a):
    cfg,p,key=info(a.job)
    opts=['--sample',a.sample]
    for window in a.window:opts+=['--window',*window]
    if a.flight:opts+=['--flight']
    r=run(nano,'audit',a.job,a.movie,*opts,quiet=True)
    print(r.stdout,end='')
    if r.returncode not in (0,2):raise SystemExit(r.returncode)
    d=Path(r.stdout.splitlines()[0])
    check(d.resolve().parent==(a.job/'reviews').resolve(),'检查目录异常')
    tech=read(d/'technical.json')
    write(d/'narrative.json',template(fingerprint([key,tech['sha256']])))
    print('成片五关与八项独立填写',d/'narrative.json',d/'review.json')
    raise SystemExit(r.returncode)
def safe(s):return str(s).replace('|','｜').replace('\n',' ')
def verdict(a):
    d=a.review;j=d.parent.parent
    cfg,p,key,pre=gate(j,False)
    tech=read(d/'technical.json');film=read(d/'review.json');story=read(d/'narrative.json')
    issues=grade(story,fingerprint([key,tech['sha256']]),p)
    if cfg['control']!='review':issues+=['预审 · '+s for s in pre]
    result=run(nano,'verdict',d,quiet=True)
    check(result.returncode in (0,3),'八项复核失败，核对成片指纹、证据和分镜')
    if result.returncode:issues.append('制作八项或技术检查未通过，请查看 report.md')
    items=story['items']+film['axes']
    scores=[x['score'] for x in items if type(x['score'])==int and not filled(x.get('na'))]
    avg=f"{sum(scores)/len(scores):.2f}" if scores else '—'
    status='需返修或补证' if issues else '适用项均达标'
    output=[f'# AI 视频导演 Pro · {status}','',p.get('brief',''),'',f"模式 {MODES[cfg['mode']]}　操作 {CONTROLS[cfg['control']]}　受众 {cfg['audience']}",
            f"单项目标 {p['target']}　已评 {len(scores)} / 13　主观均分 {avg}",
            '','前五项是编辑预判，不能代替真实留存、点赞或转发数据。','',
            f"叙事复核 {story['reviewer']}　制作复核 {film['reviewer']}",
            '',film['viewing'],'',film['listening'],'',film['findings'],'',
            '|编号|项目|判断|分数|证据或豁免原因|问题与建议|','|---|---|---|---|---|---|']
    repairs=[]
    for num,x in enumerate(items,1):
        score=x['score']
        mark=x.get('rating') if num<=5 else ('待评' if score is None else '过' if score>=p['target'] else '弱')
        if filled(x['na']):mark='不适用'
        row=[num,x['name'],mark or '待评',score if score is not None else '—',x['na'] or x['evidence'],' '.join([x['issue'],x['action']])]
        output.append('|'+'|'.join(map(safe,row))+'|')
        if mark not in ('过','不适用') or (score is not None and score<p['target']):
            repairs.append(f"- {x.get('owner','编剧 / 导演')} · {x['name']}　{x['issue']}　{x['action']}")
    output+=['','## 复检与返修','',*['- '+s for s in issues],*repairs]
    if not issues:output+=['逐项满足当前目标。轻微限制及可选优化见上表。']
    output+=['',story.get('notes',''),'',f"视频指纹 {tech['sha256']}"]
    write(d/'director-report.md','\n'.join(output)+'\n')
    print(status,'均分',avg,d/'director-report.md')
    if issues:raise SystemExit(3)
    if cfg['control']!='review' and not a.skip_release:
        release.plan(Path(tech['movie']),a.platform,a.parts,tech['sha256'])
def compare(a):
    sides=[]
    for d in (a.old,a.new):
        cfg,p,key=info(d.parent.parent)
        rec=read(d/'narrative.json');tech=read(d/'technical.json')
        grade(rec,fingerprint([key,tech['sha256']]),p)
        result=run(nano,'verdict',d,quiet=True)
        check(result.returncode in (0,3),'原记录与视频或分镜不匹配，须复检')
        sides.append((cfg,p,rec['items']+read(d/'review.json')['axes'],tech))
    left,right=sides
    check(left[0]['mode']==right[0]['mode'] and left[1]['target']==right[1]['target'] and
          left[0]['audience']==right[0]['audience'],'类型、受众或目标不同，不能直接对比分数')
    check(left[3]['sha256']!=right[3]['sha256'],'两份报告指向同一视频内容')
    rows=['# 两版审片对照','',f"改前 {left[3]['movie']}",f"改后 {right[3]['movie']}",'',
          '以下是两个版本的主观审片记录。时间点按各自片内时钟查找，分辨率和样片质量也可能影响判断。','',
          '|项目|改前|改后|变化|首轮观察|复检证据|','|---|---|---|---|---|---|']
    for l,r in zip(left[2],right[2]):
        check(l['name']==r['name'],'两版评价口径不同')
        old,new=l['score'],r['score']
        diff=f"{new-old:+d}" if type(old)==type(new)==int else '—'
        def mark(x):return '不适用' if x['na'] else '待评' if x['score'] is None else x['score']
        row=[r['name'],mark(l),mark(r),diff,l['issue'] or l['na'] or l['evidence'],r['na'] or r['evidence']]
        rows.append('|'+'|'.join(map(safe,row))+'|')
    dest=a.new/('compare-'+left[3]['sha256'][:10]+'.md')
    write(dest,'\n'.join(rows)+'\n')
    print(dest)

def main():
    global doral,nano
    doral=dep('doral-addictive-storytelling','script_audit.py')
    nano=dep('nano-code2video','studio.py')
    app=argparse.ArgumentParser(description='AI 视频导演 Pro · 叙事五关与制作八项')
    sub=app.add_subparsers(required=True)
    path=lambda x:Path(x).resolve()
    def add(name,fn):
        q=sub.add_parser(name)
        q.set_defaults(fn=fn)
        if name!='doctor':q.add_argument('review' if name=='verdict' else 'job',type=path)
        return q
    add('doctor',lambda _:print(doral,nano,sep='\n'))
    q=add('prepare',prepare)
    q.add_argument('script',type=path);q.add_argument('plan',type=path)
    style=q.add_mutually_exclusive_group()
    style.add_argument('--pipe',action='store_true');style.add_argument('--events',action='store_true')
    q.add_argument('--before',type=path);q.add_argument('--mode',choices=MODES,required=True)
    q.add_argument('--control',choices=CONTROLS,default='auto')
    q.add_argument('--audience',required=True)
    add('gate',lambda a:sys.exit(3 if gate(a.job)[3] else 0))
    q=add('queue',queue)
    q.add_argument('step',choices=['preview','final'])
    q.add_argument('cmd',nargs=argparse.REMAINDER)
    q=add('audit',audit)
    q.add_argument('movie',type=path);q.add_argument('--window',nargs=2,type=float,action='append',default=[])
    q.add_argument('--sample',type=int,default=8);q.add_argument('--flight',action='store_true')
    q=add('verdict',verdict);release.options(q)
    q.add_argument('--skip-release',action='store_true')
    release.register(sub,path)
    q=sub.add_parser('compare');q.set_defaults(fn=compare)
    q.add_argument('old',type=path);q.add_argument('new',type=path)
    a=app.parse_args();a.fn(a)
if __name__=='__main__':
    try:main()
    except (OSError,KeyError,ValueError,TypeError,ZeroDivisionError,IndexError) as e:
        sys.exit('未完成 · '+str(e))

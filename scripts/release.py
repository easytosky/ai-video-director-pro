"""Local cover and copy packaging. No login or posting."""
import json,re,os,shutil,subprocess as sp,hashlib,tempfile,zipfile,html
from pathlib import Path
NAMES={'dy':'抖音','xhs':'小红书'}
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def check(cond,why):
    if not cond:raise ValueError(why)
def sha(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def valid_text(s):
    return isinstance(s,str) and s.strip() and not re.search(r'【待|TODO|待填写|请填写|<[^>]+>',s,re.I)
def probe(movie):
    exe=shutil.which('ffprobe') or str(Path.home()/'.tools/ffmpeg/bin/ffprobe.exe')
    x=json.loads(sp.check_output([exe,'-v','error','-select_streams','v:0','-show_entries','stream=width,height:format=duration','-of','json',str(movie)],encoding='utf8'))
    v=x['streams'][0];return (v['width'],v['height'],float(x['format'].get('duration',0)))
def plan(movie,platform='both',parts='both',expected=None):
    movie=movie.resolve(strict=True)
    digest=sha(movie)
    if expected:check(digest==expected,'检查后影片发生变化')
    w,h,t=probe(movie)
    check(t>0,'需要可读取时长的最终影片')
    root=movie.parent/'发布素材'/(movie.stem[:36]+'-'+digest[:9]+('' if (platform,parts)==('both','both') else '-'+platform+'-'+parts))
    root.mkdir(parents=True,exist_ok=True)
    f=root/'release.json'
    if not f.exists():
        active=list(NAMES) if platform=='both' else [platform]
        art={}
        data={}
        for k in active:
            data[k]={}
            if parts!='covers':data[k].update(title='',intro='',tags=[])
            if parts!='copy':
                data[k].update(eyebrow='',cover=['',''],ink='light',accent='#FFBD61' if k=='dy' else '#96E2F8')
                for axis in ('v','h'):
                    key=k+'_'+axis
                    art[key]=dict(file='art/'+key+'.png',source='',prompt='',position=[50,50])
        (root/'art').mkdir(exist_ok=True)
        dump(f,dict(movie=str(movie),sha256=digest,duration=t,parts=parts,platforms=data,art=art,extras=True))
    check(read(f)['sha256']==digest,'现有发布工作区不匹配')
    print('随片发布素材',root)
    prior=list(root.glob('v*/发布包.zip'))
    if not prior:print('封面或文案尚未交付，按 references/release.md 完成 build 和 finish。')
    else:print('已有本地打包记录，复用前核对当前输入。')
    return root

def validate(root):
    cfg=read(root/'release.json')
    movie=Path(cfg['movie'])
    check(movie.is_file() and sha(movie)==cfg['sha256'],'成片不存在或已改动，重新建立发布工作区')
    check(abs(probe(movie)[2]-cfg['duration'])<.05,'成片时长不一致')
    check(cfg['parts'] in ('copy','covers','both') and set(cfg['platforms']) and set(cfg['platforms'])<=set(NAMES),'无效平台或交付范围')
    inputs={'release.json':sha(root/'release.json')}
    specs=[];warnings=[]
    for k,p in cfg['platforms'].items():
        if cfg['parts']!='covers':
            check(all(valid_text(p[i]) for i in ('title','intro')) and '\n' not in p['title'] and '\r' not in p['title'],'标题须为一行，简介须有内容')
            check(isinstance(p['tags'],list) and all(valid_text(x) and not re.search(r'[#\s]',x) for x in p['tags']) and len(set(p['tags']))==len(p['tags']),'话题请逐项填写且不要带 # 或空格')
            cap=30 if k=='dy' else 20
            if len(p['title'])>cap:warnings.append(f"{NAMES[k]}标题超过编辑建议 {cap} 字，核对发布页计数")
            if len(p['intro'])+sum(len(x)+2 for x in p['tags'])>1000:warnings.append(NAMES[k]+'简介较长，核对发布入口')
            for m,s in re.findall(r'(?<![\d:])(\d{1,3}):(\d\d)(?![:\d])',p['intro']):
                check(int(s)<60 and int(m)*60+int(s)<cfg['duration'],'简介中的分秒时间点超出片长')
        if cfg['parts']=='copy':continue
        if cfg['parts']=='both' and p.get('cover') and ''.join(p['cover']) in p['title']:
            warnings.append(NAMES[k]+'标题完整重复封面大字，建议换成互补角度')
        check(valid_text(p['eyebrow']) and len(p['eyebrow'])<=19 and re.fullmatch(r'#[a-fA-F0-9]{6}',p['accent']),'检查眉题和强调色')
        for field in ['cover','vertical','horizontal']:
            if field in p:
                check(type(p[field])==list and len(p[field]) in (1,2) and all(valid_text(x) and '\n' not in x for x in p[field]),'封面短句需分 1–2 行')
        check('cover' in p and p['ink'] in ['dark','light'],'需提供封面标题和文字明暗方案')
        sizes=[('v',1080,1440,'3比4'),('h',1440,1080,'4比3')]
        if k=='dy' and cfg.get('extras',True):sizes += [('v',1080,1920,'9比16'),('h',1920,1080,'16比9')]
        for idx,(axis,w,h,r) in enumerate(sizes):
            key=k+'_'+axis;art=cfg['art'][key];f=(root/art['file']).resolve(strict=True)
            check(f.is_relative_to((root/'art').resolve()) and f.suffix.lower() in ('.png','.jpg','.jpeg'),'请复制底图到本版 art 目录')
            sw,sh,_=probe(f)
            check((sw<sh)==(w<h) and sw!=sh,'横竖图方向不匹配，请单独构图')
            check(valid_text(art['source']) and valid_text(art['prompt']),'请记录实际图源、提示词或选帧理由')
            pos=art.get('position',[50,50])
            check(len(pos)==2 and all(0<=x<=100 for x in pos),'焦点为百分比')
            inputs[art['file']]=sha(f)
            folder=NAMES[k]+('/备用/' if idx>=2 else '/')
            file=folder+('竖封' if axis=='v' else '横封')+'_'+r+f'_{w}x{h}.jpg'
            specs.append(dict(key=key,platform=k,w=w,h=h,axis=axis,file=file,extra=idx>=2))
    if len(cfg['platforms'])==2 and cfg['parts']!='covers':
        for name in ['title','intro']:
            check(cfg['platforms']['dy'][name].strip()!=cfg['platforms']['xhs'][name].strip(),'两平台需分别拟定标题和简介')
    return cfg,inputs,specs,warnings

def copyfiles(out,cfg,specs):
    style="""*{box-sizing:border-box}body{margin:auto;background:#0b1421;color:#eff5fc;font:17px/1.7 "Microsoft YaHei",sans-serif;padding:3vw;max-width:1140px}article{margin:24px 0;background:#142133;padding:24px;border-radius:14px}h1,h2{line-height:1.4}small,b{color:#ffd599}section{display:flex;gap:3%;align-items:flex-start;flex-wrap:wrap}a{color:#a2e4ff;text-decoration:none;display:block}img{width:100%;border-radius:6px;display:block}pre{font:inherit;margin:8px 0 24px;white-space:pre-wrap}button{background:#203b50;color:#b5edff;border:none;padding:7px 15px;border-radius:8px;cursor:pointer;margin-left:12px}button:focus{outline:2px solid #fbcb83}summary{cursor:pointer}a{min-width:0;font-size:clamp(13px,3.3vw,17px)}@media(max-width:520px){article{padding:14px}body{font-size:16px}h1{font-size:26px;overflow-wrap:anywhere}}"""
    page=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>发布素材</title><style>'+style+'</style><body><small>AI 视频导演 PRO　 /　 本地交付</small><h1>'+html.escape(Path(cfg['movie']).stem)+'</h1>']
    tip='点图打开原尺寸文件，请在发布入口核对裁切。' if specs else ''
    if cfg['parts']!='covers':tip+='点击复制标题或正文，粘贴后核对话题和格式。'
    page.append('<p>'+tip+'此页面只提供本地素材，不会上传或发布。</p>')
    for k,p in cfg['platforms'].items():
        folder=out/NAMES[k];folder.mkdir(exist_ok=True)
        page.append('<article><h2>'+NAMES[k]+'</h2>')
        if cfg['parts']!='covers':
            topics=' '.join('#'+x for x in p['tags'])
            full=p['intro'].strip()+('\n\n'+topics if topics else '')
            fields={'作品标题':p['title'],'作品简介':p['intro'],'话题':topics,'简介含话题':full}
            for name,text in fields.items():
                if not text:continue
                (folder/(name+'.txt')).write_text(text,encoding='utf-8-sig')
                page.append('<b>'+name+'</b><button onclick="copyText(this)">复制</button><pre>'+html.escape(text)+'</pre>')
        for extra in (False,True):
            assets=[s for s in specs if s['platform']==k and s['extra']==extra]
            if not assets:continue
            if extra:page.append('<details><summary>其他裁切比例备用</summary>')
            page.append('<section>')
            for s in assets:
                f=s['file'];width=34 if s['axis']=='v' else 61
                label=' '.join(Path(f).stem.split('_')[:2]).replace('比','∶')
                page.append(f'<a style="width:{width}%" href="{f}" title="{s["w"]} × {s["h"]}"><img src="{f}" alt="{label}">{label}</a>')
            page.append('</section>')
            if extra:page.append('</details>')
        page.append('</article>')
    page.append("""<script>async function copyText(b){let e=b.nextElementSibling;try{await navigator.clipboard.writeText(e.textContent);b.textContent="已复制"}catch{let r=document.createRange();r.selectNodeContents(e);getSelection().removeAllRanges();getSelection().addRange(r);b.textContent="请手动复制选区"}}</script></body></html>""")
    (out/'发布助手.html').write_text('\n'.join(page),encoding='utf8')

def inventory(root):
    return {p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
def build(root):
    cfg,inputs,specs,warnings=validate(root)
    for n in range(1,1000):
        dest=root/f'v{n:02}'
        if not dest.exists():break
    else:raise ValueError('工作版本目录已满')
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work=Path(tmp);out=work/'交付';out.mkdir()
        if specs:
            dump(out/'sizes.json',specs)
            nod=shutil.which('node') or str(Path.home()/'.workbuddy/binaries/python/envs/default/Lib/site-packages/playwright/driver/node.exe')
            sp.run([nod,str(Path(__file__).with_name('covers.cjs')),str(root),str(out)],check=True)
            for name in ('layout.json','sizes.json'):(out/name).rename(work/name)
            for s in specs:
                p=out/s['file']
                check(probe(p)[:2]==(s['w'],s['h']),'输出尺寸错误')
                if p.stat().st_size>4*1024*1024:warnings.append(s['file']+' 较大，核对发布入口限制')
        copyfiles(out,cfg,specs)
        dump(work/'manifest.json',dict(inputs=inputs,files=inventory(out),warnings=warnings,sha256=cfg['sha256']))
        shutil.copyfile(root/'release.json',work/'release.json')
        work.rename(dest)
    print(dest)
    scope='、'.join(NAMES[k] for k in cfg['platforms'])
    checks=[]
    if specs:checks.append('主图及缩略图')
    if any(s['extra'] for s in specs):checks.append('备用图裁切')
    if cfg['parts']!='covers':checks.append('标题、简介及话题')
    print('请复核'+scope+'的'+'、'.join(checks))
    for warn in warnings:print('提示',warn)

def finish(version,note):
    root=version.parent
    cfg,inputs,specs,warnings=validate(root)
    manifest=read(version/'manifest.json')
    check(inputs==manifest['inputs'] and manifest['sha256']==cfg['sha256'],'配置或底图已变更，请重新排版')
    out=version/'交付'
    check(inventory(out)==manifest['files'],'导出文件发生变化，请重新检查')
    check(valid_text(note) and len(note.strip())>=8,'请记录缩略图、裁切、内容或文案检查结果')
    archive=version/'发布包.zip'
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        for f in manifest['files']:z.write(out/f,f)
    with zipfile.ZipFile(archive) as z:
        check(z.testzip() is None and set(z.namelist())==set(manifest['files']),'压缩包校验失败')
        for f,expected in manifest['files'].items():
            check(hashlib.sha256(z.read(f)).hexdigest()==expected,'文件版本不一致')
    dump(version/'复核.json',dict(movie_sha256=cfg['sha256'],zip_sha256=sha(archive),note=note,warnings=manifest['warnings']))
    print(archive)
def register(sub,path):
    q=sub.add_parser('release-plan',help='为现有成片创建本地发布工作区')
    q.add_argument('movie',type=path);options(q)
    q.set_defaults(fn=lambda a:plan(a.movie,a.platform,a.parts))
    q=sub.add_parser('release-build',help='本地排版、生成文案文件与预览页')
    q.add_argument('folder',type=path);q.set_defaults(fn=lambda a:build(a.folder))
    q=sub.add_parser('release-finish',help='人工看图核字后校验并打包')
    q.add_argument('version',type=path);q.add_argument('--note',required=True)
    q.set_defaults(fn=lambda a:finish(a.version,a.note))
def options(q):
    q.add_argument('--platform',choices=['dy','xhs','both'],default='both')
    q.add_argument('--parts',choices=['both','copy','covers'],default='both')

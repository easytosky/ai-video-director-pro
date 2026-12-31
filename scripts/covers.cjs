// Local typography and publication layout. Artwork is supplied separately.
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const lookup = [process.env.DIRECTOR_PLAYWRIGHT,'playwright-core','playwright',
    path.join(os.homedir(),'.ai-video-director','node_modules','playwright-core'),
    path.join(os.homedir(),'.workbuddy','binaries','python','envs','default','Lib','site-packages','playwright','driver','package')];
let pw;
for(const name of lookup.filter(Boolean)) {try {pw=require(name);if(pw.chromium) break;}catch{}}
if(!pw?.chromium)throw Error('找不到 Playwright。请配置 DIRECTOR_PLAYWRIGHT 或安装本地 playwright-core。');
const browsers = process.env.DIRECTOR_BROWSER ? [process.env.DIRECTOR_BROWSER] : [ 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    path.join(os.homedir(),'AppData/Local/Google/Chrome/Application/chrome.exe'),'/usr/bin/chromium','/usr/bin/google-chrome',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge','/usr/bin/chromium-browser',pw.chromium.executablePath()].filter(p=>p&&fs.existsSync(p));
if (!process.env.DIRECTOR_BROWSER) browsers.push(undefined); // Playwright's cached headless shell
async function launch() {
  const errors=[];
  for (const exe of new Set(browsers)) {
    const name=exe || 'Playwright Chromium';
    try {
      const browser=await pw.chromium.launch({executablePath:exe,headless:true,timeout:12000,
        args:['--force-color-profile=srgb','--disable-background-networking']});
      return {browser,name};
    } catch (e) { errors.push(name+' · '+e.message.split('\n')[0].slice(0,140)); }
  }
  throw Error('请设置 DIRECTOR_BROWSER 指向可用浏览器。'+errors.join(' / '));
}
const [dir,output] = process.argv.slice(2);
const load=p=>JSON.parse(fs.readFileSync(p,'utf8').replace(/^\uFEFF/,''));

const uri=(p)=>'data:image/'+(path.extname(p).toLowerCase()==='.png'?'png':'jpeg')+';base64,'+fs.readFileSync(p).toString('base64');
async function main(){
  const {browser,name}=await launch();
  try {
    if (dir==='--check') { console.log('Playwright / '+browser.version()+' · '+name); return; }
    const cfg=load(path.join(dir,'release.json')),spec=load(path.join(output,'sizes.json'));
    const page=await browser.newPage({deviceScaleFactor:1});
    await page.route(/^https?:/,r=>r.abort());
    const fonts=process.env.WINDIR||'C:/Windows';
    let css='';
    for(const [font,file] of [['SansSC','NotoSansSC-VF.ttf'],['SerifSC','NotoSerifSC-VF.ttf']]){
      const p=path.join(fonts,'Fonts',file);
      if(fs.existsSync(p))css+="@font-face{font-family:"+font+";font-weight:100 900;src:url(data:font/ttf;base64,"+fs.readFileSync(p).toString('base64')+")}";
    }
    await page.setContent('<!doctype html><meta charset=utf-8><style>'+css+'*{box-sizing:border-box}body{margin:0;background:#09111e;color:white;font-family:SansSC,"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif;overflow:hidden}</style><body></body>');
    const metrics=[];
    for(const job of spec){
      const {w,h,key,platform,file,axis}=job;
      await page.setViewportSize({width:w,height:h});
      const p=cfg.platforms[platform], art=cfg.art[key];
      const img=uri(path.join(dir,art.file));
      const measurement=await page.evaluate(async ({p,img,w,h,axis,platform,align})=>{
        const V=h>w,D=platform==='dy',tall=h/w>1.6,wide=w/h>1.6;
        const el=(tag,parent,style,s)=>{let o=document.createElement(tag);parent.appendChild(o);o.style.cssText=style;if(s)o.textContent=s;return o};
        const body=document.body;
        body.replaceChildren();body.style.cssText='position:relative;width:100vw;height:100vh';
        const b=el('img',body,'position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:'+align[0]+'% '+align[1]+'%');
        b.src=img;await b.decode();
        const palette=p.accent,ink=p.ink;
        const fade=ink==='dark'?'245,239,222':'4,9,22';
        const pos=p.position||'auto';
        const bottom=V&&pos==='bottom',right=!V&&pos==='right';
        el('div',body,'position:absolute;inset:0;background:linear-gradient('+(V?(bottom?'0deg':'180deg'):(right?'270deg':'90deg'))+',rgba('+fade+',.32) 0%,rgba('+fade+',.11) 34%,transparent 59%)');
        const W=w*(V?.834:wide?.399:.414);
        const x=V?(w-W)/2:right?w-W-w*.068:w*.068;
        const box=el('div',body,'position:absolute;padding:0;left:'+x+'px;width:'+W+'px;text-align:'+(V?'center':'left')+';color:'+(ink==='dark'?'#101923':'#fffaf1')+';text-shadow:0 3px 18px rgba(0,0,0,.18);');
        const font=D?'SansSC,"Microsoft YaHei",sans-serif':'SerifSC,"Songti SC","Microsoft YaHei",serif';
        const unit=V?w:h;
        const kicker=el('div',box,'display:flex;white-space:nowrap;align-items:center;justify-content:'+(V?'center':'flex-start')+';gap:'+unit*.018+'px;color:'+palette+';font-weight:680;font-size:'+unit*.034+'px;letter-spacing:.125em;line-height:1.38;margin-bottom:'+unit*.024+'px');
        function rule(){el('div',kicker,'flex:none;height:3px;width:'+unit*.052+'px;background:'+palette)}
        rule();el('span',kicker,'',p.eyebrow);if(V)rule();
        const lines=axis==='v'?(p.vertical||p.cover):(p.horizontal||p.cover);
        const spans=lines.map((s,i)=>el('div',box,'width:max-content;max-width:none;white-space:nowrap;font-family:'+font+';font-weight:'+(D?900:860)+';line-height:1.16;letter-spacing:'+(D?'-.028em':'-.019em')+';font-size:100px;'+(V?'margin:auto;':'')+'color:'+(i===0?'inherit':palette),s));
        await Promise.all([...document.fonts].map(x=>x.load())); await document.fonts.ready;
        const maxH=V?(tall?.322:.327)*h:.53*h;
        const sizes=spans.map((s,i)=>Math.min(100*W/s.getBoundingClientRect().width,unit*(V?(i===0?.151:.128):(i===0?.147:.127))));
        const scale=Math.min(1,(maxH-kicker.getBoundingClientRect().height-unit*.024)/(sizes.reduce((a,x)=>a+x*1.16,0)));
        spans.forEach((s,i)=>s.style.fontSize=Math.floor(sizes[i]*scale)+'px');
        if(kicker.scrollWidth>W+1)throw Error('缩短眉题');
        let center=V?(tall?.307:.247):(D?.357:.478);
        if(bottom)center=1-center;
        const top=center*h-box.getBoundingClientRect().height/2;
        box.style.top=top+'px';
        const rect=[kicker,...spans].map(e=>e.getBoundingClientRect());
        const minX=Math.min(...rect.map(b=>b.left)),maxX=Math.max(...rect.map(b=>b.right));
        if(minX<w*.049||maxX>w*.951||top<.059*h||top+box.offsetHeight>.941*h||Math.min(...sizes)*scale<unit*.067)
          throw Error('主标题排版超界或字号过小，请缩短文案或调整排版');
        const frame=Math.max(w/b.naturalWidth,h/b.naturalHeight);
        const offsetX=(b.naturalWidth*frame-w)*align[0]/100,offsetY=(b.naturalHeight*frame-h)*align[1]/100;
        return {source:[b.naturalWidth,b.naturalHeight],fontSize:sizes.map(n=>Math.floor(n*scale)),textBox:[minX,top,maxX,top+box.offsetHeight].map(Math.round),
          visible:[offsetX/frame/b.naturalWidth,offsetY/frame/b.naturalHeight,(w+offsetX)/frame/b.naturalWidth,(h+offsetY)/frame/b.naturalHeight]};
      },{p,img,w,h,axis,platform,align:art.position||[50,50]});
      const f=path.join(output,file);
      fs.mkdirSync(path.dirname(f),{recursive:true});
      const bytes=await page.screenshot({path:f,type:'jpeg',quality:95,animations:'disabled'});
      metrics.push({...job,...measurement,bytes:bytes.length});
    }
    const list=spec.filter(x=>!x.extra).map(o=>({...o,src:uri(path.join(output,o.file))}));
    const high=list.length===4?1180:650;
    await page.setViewportSize({width:1226,height:high});
    await page.evaluate(async(list)=>{
      document.body.replaceChildren();
      for(let i=0;i<list.length;i++){
        let {src,platform,w,h}=list[i],v=h>w,row=Math.floor(i/2);
        let div=document.createElement('div');document.body.append(div);
        div.style.cssText='position:absolute;top:'+(row*550+48)+'px;left:'+(v?72:512)+'px;color:#c9dbef;font-size:23px;letter-spacing:.05em';
        div.textContent=(platform==='dy'?'抖音':'小红书')+'    /    '+(v?'竖封   3∶4':'横封   4∶3')+'　'+w+' × '+h;
        let im=document.createElement('img');div.append(im);im.src=src;
        im.style.cssText='display:block;height:476px;width:auto;margin-top:15px';
        await im.decode();
      }
    },list);
    await page.screenshot({path:path.join(output,'主封面预览.jpg'),type:'jpeg',quality:94});
    fs.writeFileSync(path.join(output,'layout.json'),JSON.stringify(metrics,null,2));
  } finally {await browser.close()}
}
main().catch(err=>{console.error(err.message);process.exitCode=1});

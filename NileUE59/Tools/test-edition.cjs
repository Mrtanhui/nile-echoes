// Local, network-blocked presentation tests. The test never opens a user profile or changes the clipboard.
const fs=require('node:fs');
const {resolve,join,relative}=require('node:path');
const {pathToFileURL,fileURLToPath}=require('node:url');
const assert=require('node:assert/strict');
const cache=join(process.env.HOME,'.npm/_npx');
const candidates=[process.env.PLAYWRIGHT_PATH,'playwright', ...(fs.existsSync(cache)?fs.readdirSync(cache):[]).map(d=>join(cache,d,'node_modules/playwright'))].filter(Boolean);
let playwright;
for(const path of candidates){try{playwright=require(path);break;}catch(e){}}
assert(playwright,'Install Playwright or set PLAYWRIGHT_PATH');
const {chromium}=playwright;
const root=resolve(__dirname,'..'),copy=process.argv.find(s=>s.startsWith('--player='));
const dir=copy?resolve(copy.slice(9)):join(root,'Delivery'),out=join(root,copy?'Reports/edition-copy':'Reports/edition');
const layout=process.argv.includes('--layout');
const report={mode:layout?'draft':'full',devices:[],files:new Set(),jumps:[]};
fs.mkdirSync(out,{recursive:true});
const visiblePaths=new Set(),errors=[];
const localURL=name=>pathToFileURL(join(dir,name)).href;
const check=href=>{
  const url=new URL(href);
  assert.equal(url.protocol,'file:',href);
  const target=fileURLToPath(url);
  const rel=relative(dir,target);
  assert(!rel.startsWith('..'),rel);
  assert(fs.existsSync(target),rel);
  assert(fs.statSync(target).size>0,rel);
  if(url.hash && rel.endsWith('.html')) {
    const anchor=decodeURIComponent(url.hash.slice(1));
    assert(fs.readFileSync(target,'utf8').includes('id="'+anchor+'"'),rel+'#'+anchor);
  }
  visiblePaths.add(rel);
};
async function links(p){
  const tags=await p.evaluate(()=>[...document.querySelectorAll('a[href],link[href],video[src],img[src],script[src]')].map(e=>e.href||e.src));
  tags.forEach(check);
  const anchorMiss=await p.evaluate(()=>[...document.querySelectorAll('a[href^="#"]')].filter(a=>!document.getElementById(decodeURIComponent(a.hash.slice(1)))).map(a=>a.getAttribute('href')));
  assert.deepEqual(anchorMiss,[]);
}
async function noOverflow(p){
  const dimensions=await p.evaluate(()=>({body:document.documentElement.scrollWidth,window:innerWidth,frames:[...document.images].filter(el=>el.complete&&!el.naturalWidth).map(x=>x.src)}));
  assert(dimensions.body<=dimensions.window+1,JSON.stringify(dimensions));
  assert.deepEqual(dimensions.frames,[]);
  return dimensions.window;
}
async function picture(p,s,id,width) {
  const target=p.locator(s);
  await target.scrollIntoViewIfNeeded();
  await p.evaluate(async s=>{await Promise.all([...document.querySelectorAll(s+' img')].map(i=>i.decode()))},s);
  await p.waitForTimeout(70);
  await target.screenshot({path:join(out,id+'-'+width+'.jpg'),type:'jpeg',quality:86,animations:'disabled'});
}
async function test(){
  const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  const browser=await chromium.launch({headless:true,...fs.existsSync(chrome)&&{executablePath:chrome},
    args:['--no-first-run','--disable-background-networking','--disable-sync','--disable-component-update','--disable-gpu','--mute-audio','--no-default-browser-check','--disable-default-apps']});
  try {
    for(const [width,height] of [[1440,900],[1024,748],[820,1080],[390,844],[360,780],[320,620]]){
      const context=await browser.newContext({viewport:{width,height},locale:'zh-CN',reducedMotion:'reduce',deviceScaleFactor:1,offline:true});
      const p=await context.newPage();
      p.setDefaultTimeout(6000);
      p.on('pageerror',e=>errors.push(e.message));
      if(!layout)p.on('requestfailed',r=>{if(!['media'].includes(r.resourceType()))errors.push([r.url(),r.failure().errorText])});
      await p.route('**/*',r=>{
        const url=r.request().url();
        if(!url.startsWith('file:')){errors.push(url);return r.abort()}
        return r.continue();
      });
      await p.addInitScript(()=>{
        Object.defineProperty(navigator,'clipboard',{value:{writeText: async t=>{window.copied=t}}});
        document.addEventListener('DOMContentLoaded',()=>document.querySelectorAll('video').forEach(v=>v.muted=true));
      });
      await p.goto(localURL('从这里开始.html'));
      await p.evaluate(async()=>{await document.fonts.ready;await document.querySelector('.back').decode();});
      const first=await noOverflow(p);
      const snaps=[1440,390].includes(width);
      if(snaps||width===820||width===320)await p.screenshot({path:join(out,'first-'+width+'.jpg'),quality:88,type:'jpeg',animations:'disabled'});
      if(!layout)await links(p);
      await p.locator('nav a').first().click();
      if(snaps)await picture(p,'#scenes','scenes',width);
      const range=p.locator('#split');
      const box=await range.boundingBox();
      const place=async v=>p.mouse.move(box.x+box.width*v,box.y+box.height*.5);
      await place(.42);await p.mouse.down();await place(.78);await p.mouse.up();
      const split=Number(await range.inputValue());assert(split>70&&split<85,'drag '+split);
      await range.press('ArrowLeft');assert.equal(Number(await range.inputValue()),split-1);
      for(let j=0;j<2;j++){
        await p.locator('#source button').nth(j).click();
        for(let i=0;i<4;i++){
          await p.locator('.places button').nth(i).click();
          const [left,right,pressed,n]=await p.evaluate(async()=>{
            const a=[document.querySelector('#left'),document.querySelector('#right')];
            await Promise.all(a.map(img=>img.decode()));
            return [decodeURIComponent(a[0].src),decodeURIComponent(a[1].src),document.querySelectorAll('.places [aria-pressed="true"]').length,a[1].naturalWidth]
          });
          assert(left.includes(j?'/Cycles/':'/原试玩/'));
          assert(right.endsWith('/实机/'+['street','river','hero','night'][i]+'.png'));
          assert.equal(n,1920);assert.equal(pressed,1);
          if(!layout)await links(p);
        }
      }
      for(let j=0;j<4;j++){
        await p.locator('.names button').nth(j).click();
        const names=await p.locator('.portraits img').evaluateAll(async imgs=>{await Promise.all(imgs.map(img=>img.decode()));return imgs.map(img=>img.src.slice(-11))});
        assert.deepEqual(names,['cast-0'+j+'.jpg','cast-0'+(j+4)+'.jpg']);
        if(!layout)await links(p);
      }
      if(snaps)await picture(p,'#people','people',width);
      if(!layout){
        assert.equal(await p.locator('.strip article').count(),4);
        if(snaps)await picture(p,'#album','album',width);
        for(const i of [1,0]){
          await p.locator('#test-groups button').nth(i).click();
          assert.equal(await p.locator('#runs tr').count(),6);
          assert.equal(await p.locator('#runs td').first().innerText(),i?'夜间驾驶舱':'商业街步行');
          if(snaps)await picture(p,'#tests','quick-'+i,width);
        }
        await p.locator('.traces summary').click();
        await p.locator('#plot-groups button').nth(1).click();
        await p.locator('#second').press('Home');
        assert.equal(await p.locator('#second').inputValue(),'1');
        await p.locator('#next-cut').click();
        assert.equal(await p.locator('#second').inputValue(),'10');
        assert.match(await p.locator('#trace-name').innerText(),/沙地骑行/);
        assert.equal(await p.locator('#chart svg rect').count(),162);
        await p.locator('#prev-cut').click();
        assert.equal(await p.locator('#second').inputValue(),'1');
        await p.locator('#plot-groups button').nth(0).click();
        if(snaps)await picture(p,'.traces','chart',width);
        await p.locator('.traces summary').click();
        await p.locator('#arrivals summary').click();
        for (const [i,count] of [[1,22],[2,30],[0,52]]) {
          await p.locator('#cross-group button').nth(i).click();
          const chart=await p.locator('#arrivals').evaluate(el=>({
            texts:[...el.querySelectorAll('.cross-count')].map(x=>x.textContent),
            bars:[...el.querySelectorAll('.cross-track span')].map(x=>x.getBoundingClientRect().width),
            times:[...el.querySelectorAll('.cross-time')].map(x=>parseFloat(x.textContent)),
            fits:el.clientWidth+1>=el.scrollWidth
          }));
          assert(chart.fits,JSON.stringify([width,chart]));
          assert(chart.texts.length===2 && chart.texts.every(t=>t.startsWith(count+' 次')));
          assert(chart.bars.every(x=>x>0) && chart.times.every(x=>x>0));
          assert(Math.abs(chart.bars[0]/chart.bars[1]-chart.times[0]/chart.times[1])<.035);
        }
        if(snaps)await picture(p,'#arrivals','arrivals',width);
        await p.locator('#arrivals summary').click();
        await p.locator('#dock-test summary').click();
        await p.waitForFunction(()=>{const v=document.querySelector('#dock-video');return !v.seeking && v.readyState>=2 && v.currentTime>4.26});
        const pair=await p.locator('#dock-video').evaluate(v=>[v.videoWidth,v.videoHeight,v.duration,v.muted]);
        assert.deepEqual(pair,[1920,540,5.5,true]);
        for (const [button,frame] of [['#dock-prev',255],['#dock-peak',256]]){
          await p.locator(button).click();
          await p.waitForFunction(f=>{const v=document.querySelector('#dock-video');return v.paused&&!v.seeking&&Math.floor(v.currentTime*60)===f},frame);
        }
        if(snaps){
          await p.waitForFunction(()=>document.querySelector('#dock-video').readyState>=3);
          await picture(p,'#dock-test','dock',width);
        }
        await p.locator('#dock-replay').click();
        await p.waitForFunction(()=>{const v=document.querySelector('#dock-video');return !v.paused&&v.playbackRate===.25&&v.currentTime>3.58&&v.currentTime<4.2});
        await p.locator('#dock-normal').click();
        await p.waitForFunction(()=>{const v=document.querySelector('#dock-video');return !v.paused&&v.playbackRate===1&&v.currentTime>.03&&v.currentTime<1});
        await noOverflow(p);
        await p.locator('#dock-test summary').click();
        await p.waitForFunction(()=>document.querySelector('#dock-video').paused);
        report.camera=pair;
      }
      await p.locator('#copy').click();
      assert.equal(await p.evaluate(()=>window.copied),'~/Library/Application Support/Epic/NileEchoes-UE59/');
      if(snaps)await picture(p,'#keys','keys',width);
      if(!layout&&snaps){
        await p.locator('#watch').click();
        await p.waitForFunction(()=>document.getElementById('film').currentTime>.1);
        const m=await p.locator('#film').evaluate(v=>[v.videoWidth,v.videoHeight,v.duration,v.muted]);
        assert(m[2]>=40 && m[3]&&m[0]===1920&&m[1]===1080,JSON.stringify(m));report.video=m;
        const N=await p.locator('#jumps button').count();assert(N>=4);
        for(let j=0;j<N;j++){
          await p.locator('#jumps button').nth(j).click();
          await p.waitForFunction(i=>{const v=document.querySelector('#film');const time=window.NILE.chapters[i][0];return !v.seeking&&v.currentTime>=time-.015&&v.currentTime-time<1.5},j);
          report.jumps.push([width,j,await p.locator('#film').evaluate(v=>v.currentTime)]);
        }
        await p.screenshot({path:join(out,'video-'+width+'.jpg'),type:'jpeg',quality:85});
        await p.keyboard.press('Escape');
        await p.waitForFunction(()=>document.querySelector('#film').paused && !document.querySelector('dialog').open);
      }
      if(!layout)await noOverflow(p);
      for(const name of (layout?['使用说明']:['使用说明','实测报告'])){
        await p.goto(localURL(name+'.html'));await p.evaluate(()=>document.fonts.ready);
        if(!layout)await links(p);
        await noOverflow(p);
        if(snaps)await p.screenshot({path:join(out,name+'-'+width+'.jpg'),type:'jpeg',quality:85});
      }
      assert.deepEqual(errors,[]);
      report.devices.push({width,height,split,header:first});
      await context.close();console.log('OK',width,height);
    }
    report.files=[...visiblePaths].sort();
    fs.writeFileSync(join(out,layout?'layout.json':'verified.json'),JSON.stringify(report,null,2));
    console.log('Checked',visiblePaths.size,'files.',errors.length,'errors.');
  } finally {await browser.close()}
}
test().catch(err=>{console.error(err.message,err.stack,errors.slice(0,2));process.exitCode=1});

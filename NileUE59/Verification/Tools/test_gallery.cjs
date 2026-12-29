/* Headless local-file checks. Only the offline gallery and its PNGs may be loaded. */
const {resolve}=require('node:path')
const {pathToFileURL}=require('node:url')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const root=resolve(__dirname,'..'),out=resolve(root,'Records')
let lib
for(const name of [process.env.NILE_PLAYWRIGHT,'playwright',resolve(root,'../../shanghai-1996/node_modules/playwright')].filter(Boolean)){
  try{lib=require(name);break}catch{}
}
assert(lib,'Please set NILE_PLAYWRIGHT to a Playwright installation.')
async function test(){
  const browser=await lib.chromium.launch({headless:true,args:['--disable-gpu','--disable-background-networking']})
  try{
    const proof={screens:[],resources:[],errors:[]},links=new Set()
    const page=await browser.newPage({viewport:{width:1440,height:920}})
    await page.route('**/*',r=>r.request().url().startsWith('file:')?r.continue():r.abort())
    page.on('pageerror',err=>proof.errors.push(String(err)))
    page.on('response',r=>{if(r.url().startsWith('file:'))links.add(r.url().split('/').pop())})
    await page.goto(pathToFileURL(resolve(root,'场景核对.html')).href)
    for(const [width,height] of [[1440,920],[768,1024],[390,844]]){
      await page.setViewportSize({width,height})
      const sample={width,height,tabs:0,pairs:0}
      for(const era of ['modern','old']){
        await page.locator('#'+era).click()
        const buttons=page.locator('nav button'),n=await buttons.count()
        assert.equal(n,era==='modern'?6:7)
        for(let i=0;i<n;i++){
          await buttons.nth(i).click()
          await page.evaluate(async()=>{await Promise.all([...document.querySelectorAll('img:not([hidden])')].map(im=>im.decode()))})
          const m=await page.evaluate(()=>{
            let pics=[...document.querySelectorAll('img:not([hidden])')]
            return {overflow:document.body.scrollWidth-window.innerWidth,actual:pics.map(p=>[p.naturalWidth,p.naturalHeight]),shown:pics.map(p=>[p.clientWidth,p.clientHeight]),links:document.querySelectorAll('.links a').length}
          })
          assert(m.overflow<=1)
          assert(m.links===m.actual.length && m.links>=1)
          assert(m.actual.every(([w,h])=>w===1920&&h===1080))
          assert(m.shown.every(([w,h])=>Math.abs(9*w-16*h)<25))
          if(m.links===2){
            await page.locator('input').press('ArrowRight')
            assert.equal(await page.locator('figure').evaluate(el=>el.style.getPropertyValue('--split')),'51%')
            sample.pairs++
          }
          if(i===0 && (width===1440||width===390)){
            await page.screenshot({path:resolve(out,'Gallery-'+era+'-'+width+'.png'),fullPage:true})
          }
          sample.tabs++
        }
      }
      proof.screens.push(sample)
    }
    await page.setViewportSize({width:1520,height:1020})
    await page.evaluate(async()=>{
      const list=new Map()
      for (const [era,{groups}] of Object.entries(data)){
        for (const group of groups){
          for (const frame of group.frames){
            if(!list.has(frame.src))list.set(frame.src,(era==='modern'?'现代':'古代')+'　'+group.title+'　·　'+frame.label)
          }
        }
      }
      document.body.innerHTML=''
      Object.assign(document.body.style,{padding:'18px',display:'grid',gridTemplateColumns:'repeat(4,minmax(0,1fr))',gap:'10px',alignContent:'start'})
      for (const [src,title] of list){
        const item=document.createElement('div')
        const photo=document.createElement('img')
        photo.src=src
        Object.assign(photo.style,{position:'static',width:'100%',height:'auto',marginBottom:'5px'})
        item.append(photo,document.createTextNode(title))
        document.body.append(item)
      }
      await Promise.all([...document.images].map(el=>el.decode()))
    })
    await page.screenshot({path:resolve(out,'Gallery-contact.png'),fullPage:true})
    proof.resources=[...links].filter(x=>x.endsWith('.png')).sort()
    assert.equal(proof.resources.length,16)
    assert.deepEqual(proof.errors,[])
    fs.writeFileSync(resolve(out,'GalleryTests.json'),JSON.stringify(proof,null,2)+'\n')
    console.log(proof.screens)
  }finally{await browser.close()}
}
test().catch(err=>{console.error(err);process.exitCode=1})

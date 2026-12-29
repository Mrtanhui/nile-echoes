'use strict'
const {existsSync,writeFileSync} = require('node:fs')
const {resolve,join} = require('node:path')
const {pathToFileURL,fileURLToPath}=require('node:url')
const assert=require('node:assert/strict')
const A=resolve(__dirname,'..')
const proof=process.argv.includes('--proof')
const pageName=proof?'Studies/画幅校对.html':'四景对照.html'
let playwright
for(const source of ['playwright',process.env.NILE_PLAYWRIGHT]){
  if(!source)continue
  try{playwright=require(source);break}catch{}
}
assert(playwright,'Playwright not installed. Set NILE_PLAYWRIGHT to an existing installation.')
async function main(){
  const browser=await playwright.chromium.launch({headless:true,args:['--disable-gpu','--disable-background-networking']})
  const issues=[],results=[]
  try{
    for (const [label,width,height] of [['desktop',1440,960],['mobile',393,852],['tablet',768,1024]]){
      const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,offline:true})
      page.on('pageerror',e=>issues.push(e.message))
      page.on('requestfailed',req=>issues.push(req.url()))
      await page.goto(pathToFileURL(join(A,pageName)).href)
      const fix=async()=>{
        await page.evaluate(async()=>await Promise.all(Array.from(document.images).map(e=>e.decode())))
        await page.locator('#pic[aria-busy=false]').waitFor({state:'visible'})
      }
      await fix()
      const get=async(id,attr)=>page.locator('#'+id).getAttribute(attr)
      const bounds=await page.locator('#pic').boundingBox()
      const actual=await page.evaluate(()=>document.documentElement.scrollWidth)
      assert(actual<=width+1,[actual,width])
      assert.ok(Math.abs(bounds.width/bounds.height-16/9)<.001)
      await page.screenshot({path:join(A,'Checks',label+(proof?'-proof':'-gallery')+'.png'),fullPage:true})
      const key=page.keyboard
      await page.locator('#divide').focus()
      await key.press('Shift+ArrowRight')
      assert.equal(await get('divide','aria-valuenow'),'51')
      await page.mouse.move(bounds.x+bounds.width*.51,bounds.y+bounds.height*.5)
      await page.mouse.down()
      await page.mouse.move(bounds.x+bounds.width*.72,bounds.y+bounds.height*.35,{steps:6})
      await page.mouse.up()
      assert.equal(await get('divide','aria-valuenow'),'72')
      await page.locator('#mode').click()
      assert.equal(await get('mode','aria-pressed'),'true')
      assert.equal(await page.locator('#divide').isVisible(),false)
      await page.locator('#plus').click()
      assert.equal(await page.locator('#scale').textContent(),'2×')
      await page.locator('#trial').click()
      assert.equal(await get('trial','aria-pressed'),'true')
      await fix()
      assert.equal(await page.locator('#before').evaluate(e=>e.naturalWidth),1728)
      await page.locator('#expand').click()
      assert.equal(await get('expand','aria-label'),'退出放映')
      await key.press('Escape')
      assert.equal(await get('expand','aria-label'),'展开放映')
      const journeys=[]
      for(let k=1;k<=4;k++){
        await key.press(''+k)
        await fix()
        const state=await page.evaluate(()=>({position:document.getElementById('serial').textContent,
           links:Array.from(document.querySelectorAll('.actions a')).map(a=>a.href),
           size:[document.getElementById('new').naturalWidth,document.getElementById('new').naturalHeight],
           selected:Array.from(document.querySelectorAll('.shot')).map(e=>e.getAttribute('aria-pressed')==='true')}))
        assert.equal(state.position,'0'+k)
        assert.equal(state.selected.filter(Boolean).length,1)
        assert.equal(state.selected[k-1],true)
        assert.equal(new URL(page.url()).hash,'#'+['street','river','hero','night'][k-1])
        const spot=page.locator('#focus button').nth(k%2)
        await spot.click()
        assert.equal(await page.locator('#scale').textContent(),'4×')
        const matched=await page.evaluate(()=>document.getElementById('new').style.transform===document.getElementById('before').style.transform)
        assert.equal(matched,true)
        await spot.click()
        assert.equal(await page.locator('#scale').textContent(),'1×')
        if(!proof){
          assert.deepEqual(state.size,[3840,2160])
          for(const link of state.links)assert(existsSync(fileURLToPath(link)))
        }
        journeys.push([state.position,...state.size])
      }
      await page.locator('#old').click()
      await fix()
      assert.equal(await page.locator('#before').evaluate(e=>e.naturalWidth),1920)
      await page.reload()
      await fix()
      assert.equal(await page.locator('#serial').textContent(),'04')
      results.push({label,width,height,contentWidth:actual,shots:journeys})
      await page.close()
    }
    assert.deepEqual(issues,[])
    const evidence={pageName,results,issues,verified:['sources','PNG dimensions','links','position','controls','zoom','detail alignment','full view','keyboard','overflow','per-shot URL hashes','reload']}
    writeFileSync(join(A,'Checks',proof?'comparison-proof.json':'comparison.json'),JSON.stringify(evidence,null,2)+'\n')
    console.log(evidence)
  }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})

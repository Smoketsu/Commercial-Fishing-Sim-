const {chromium}=require('playwright'),assert=require('node:assert'),path=require('node:path');
(async()=>{
 const browser=await chromium.launch({executablePath:process.argv[3],args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
 const page=await browser.newPage({viewport:{width:1260,height:880}});
 const errors=[];page.on('pageerror',e=>errors.push(e));
 await page.goto(require('url').pathToFileURL(path.resolve(process.argv[2],'Bell-Bank-Fog-Drill.html')).href);
 const click=s=>page.locator(s).click();
 const btn=page.locator('nav button');assert.equal(await btn.count(),6);
 for(let i=0;i<6;i++){
    await btn.nth(i).click();
    for(const id of ['#base','#over'])assert.equal(await page.locator(id).evaluate(async el=>{await el.decode();return el.naturalWidth}),1152);
    await click('#onlyClear');assert.equal(await page.locator('#slide').inputValue(),'100');
    await click('#onlyFog');await page.locator('#slide').press('ArrowRight');assert.equal(await page.locator('#drag').inputValue(),'1');
    await click('#listen');await page.waitForFunction(()=>clip.currentTime>0,{},{timeout:6000});await click('#listen');
    await click('#mate');
    if(i>3)await click('dialog button:first-of-type');
    assert.equal(await page.locator('#chart').evaluate(async el=>{await el.decode();return el.naturalWidth}),1200);await click('#close');
    const option=page.locator('#answers button'),which=[1,0,1,0,1,0][i];await option.nth(1-which).click();
    assert(await page.locator('#advance').isHidden());await option.nth(which).click();
    assert(await page.locator('#advance').isVisible());
    console.log('PASS',i+1,await page.locator('#prompt').textContent());
 }
 assert.equal(await page.locator('#score').textContent(),'6 / 6 CORRECT');
 await click('#reset');assert.equal(await page.locator('#score').textContent(),'0 / 6 CORRECT');
 await page.screenshot({path:path.resolve(process.argv[2],'desktop.png')});
 await page.setViewportSize({width:375,height:820});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await page.screenshot({path:path.resolve(process.argv[2],'mobile.png'),fullPage:true});
 assert.deepEqual(errors,[]);console.log('PASS six comparisons and audio clips, charts, wrong and right choices, reset, mobile width')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})

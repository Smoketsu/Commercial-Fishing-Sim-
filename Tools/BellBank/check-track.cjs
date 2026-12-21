const {chromium}=require('playwright'),assert=require('node:assert'),path=require('node:path');
(async()=>{
 const browser=await chromium.launch({executablePath:process.argv[3],args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
 const page=await browser.newPage({viewport:{width:1200,height:830}});
 const errors=[];page.on('pageerror',e=>errors.push(e));
 await page.goto(require('url').pathToFileURL(path.resolve(process.argv[2],'Outer-Rib.html')).href);
 const buttons=page.locator('nav button');assert.equal(await buttons.count(),8);
 for(let i=0;i<8;i++){
 await buttons.nth(i).click();
 assert.equal(await buttons.nth(i).getAttribute('aria-current'),'true');
 const width=await page.locator('img').evaluate(async im=>{await im.decode();return im.naturalWidth});
 assert(width>=640);
 console.log(await page.locator('#title').textContent(),await page.locator('#clock').textContent(),await page.locator('#gap').textContent());
 }
 await buttons.nth(4).click();
 await page.screenshot({path:path.resolve(process.argv[2],'chart.png')});
 const val=()=>page.locator('#bar').evaluate(b=>+b.value);
 const before=await val();await page.locator('#play').click();await page.waitForTimeout(300);
 await page.locator('#play').click();assert(await val()>before);
 await page.locator('#bar').press('End');assert.equal(await page.locator('#clock').textContent(),'7:13 / 7:13');
 await page.setViewportSize({width:375,height:820});
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);console.log('PASS 8 views, clock, playback, end and mobile width')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})

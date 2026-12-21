const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path');
(async()=>{
 const browser=await chromium.launch({executablePath:process.argv[3],args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
 const p=await browser.newPage({viewport:{width:1200,height:875}});
 const errors=[];p.on('pageerror',err=>errors.push(err));
 await p.goto(require('url').pathToFileURL(path.resolve(process.argv[2],'Bell-Quay-Last-Call.html')).href);
 await p.click('#start');
 await p.waitForFunction(()=>document.querySelector('video').currentTime>.2);
 assert(await p.isDisabled('#tie'));
 await p.keyboard.press('m');assert(await p.isDisabled('#ring'));
 await p.evaluate(()=>document.querySelector('video').currentTime=4.8);
 await p.waitForSelector('#tie:enabled');await p.keyboard.press('m');
 await p.waitForSelector('#ring:enabled');
 await p.keyboard.down('h');await p.waitForTimeout(270);await p.keyboard.up('h');
 await p.waitForTimeout(100);assert.equal(await p.locator('i').evaluate(e=>e.style.width),'0%');
 await p.keyboard.down('h');await p.waitForSelector('#ring:disabled',{timeout:3000});await p.keyboard.up('h');
 assert.match(await p.textContent('#status'),/Sold for \$900/);
 console.log('PASS playback, early tie rejected, partial hold resets, keyboard sale');
 await p.click('#start');await p.waitForFunction(()=>document.querySelector('video').currentTime<1);
 await p.evaluate(()=>document.querySelector('video').currentTime=17.35);
 await p.click('#tie');await p.waitForSelector('#ring:enabled');
 await p.waitForSelector('#ring:disabled',{timeout:2500});assert.match(await p.textContent('#status'),/\$450 recovery/);
 console.log('PASS tied without sale, buyer closes');
 await p.setViewportSize({width:375,height:790});
 await p.click('#start');await p.waitForFunction(()=>document.querySelector('video').currentTime<1);
 await p.evaluate(()=>document.querySelector('video').currentTime=7.5);
 await p.waitForSelector('#tie:enabled');await p.screenshot({path:path.resolve(process.argv[2],'mobile.jpg')});
 await p.click('#tie');await p.hover('#ring');await p.mouse.down();await p.waitForTimeout(1100);await p.mouse.up();
 assert.match(await p.textContent('#status'),/Sold for \$900/);
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);console.log('PASS narrow layout, retry, pointer sale and no exceptions');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})

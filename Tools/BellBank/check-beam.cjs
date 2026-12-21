const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path');
(async()=>{
 const browser=await chromium.launch({executablePath:process.argv[3],args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
  const page=await browser.newPage({viewport:{width:1170,height:840}});
  const errors=[];page.on('pageerror',e=>errors.push(e));
  await page.goto(require('url').pathToFileURL(path.resolve(process.argv[2],'Bell-Point-Review.html')).href);
  await page.waitForFunction(()=>document.querySelector('video').readyState>=2);
  const state=()=>page.locator('video').evaluate(v=>[v.videoWidth,v.videoHeight,v.duration,v.currentTime,v.paused]);
  assert.deepEqual((await state()).slice(0,3),[896,1512,12]);
  await page.click('#play');await page.waitForFunction(()=>document.querySelector('video').currentTime>.22);
  await page.click('button[data-frame="159"]');
  await page.waitForFunction(()=>!document.querySelector('video').seeking);
  const frozen=await state();assert(frozen[4]);assert(Math.abs(frozen[3]-6.36)<.04);
  assert.match(await page.textContent('#bearing'),/48 m/);
  for(let n=1;n<=3;n++){
    await page.keyboard.press(String(n));
    assert.equal(await page.locator('nav button').nth(n-1).getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('video').evaluate(v=>v.style.top),((1-n)*100)+'%');
    assert.deepEqual(await state(),frozen);
  }
  console.log('PASS three treatments at the identical kiln frame, 12 seconds, 25 Hz');
  await page.keyboard.press('ArrowRight');
  assert.equal(await page.inputValue('#scrub'),'160');
  await page.click('[data-frame="219"]');
  await page.waitForFunction(()=>!document.querySelector('video').seeking);
  await page.screenshot({path:path.resolve(process.argv[2],'beam-browser.jpg')});
  await page.click('#sound');assert.equal(await page.locator('video').evaluate(v=>v.muted),false);
  await page.setViewportSize({width:375,height:760});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.click('nav button:nth-child(2)');
  await page.click('[data-frame="54"]');
  assert.match(await page.textContent('#bearing'),/510 m/);
  assert.deepEqual(errors,[]);
  console.log('PASS playback, pause, stepping, mobile width, view buttons, range display and unmute');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})

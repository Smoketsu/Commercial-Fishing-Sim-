const path=require('path'),folder=path.resolve(process.argv[2]);
const {chromium}=require('playwright');
const assert=require('node:assert');
(async()=>{
 const browser=await chromium.launch({executablePath:process.argv[3],headless:true,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']});
 try{
 const page=await browser.newPage({viewport:{width:1200,height:900}});
 const errors=[];
 page.on('pageerror',e=>{console.log('ERROR',e);errors.push(e)});page.on('console',m=>console.log(m.type(),m.text().slice(0,130)));
 await page.goto(require('url').pathToFileURL(path.join(folder,'Bell-Quay-Air.html')).href);
 page.setDefaultTimeout(45000);
 const pixels=()=>page.evaluate(async()=>{let im=document.querySelector('img');await im.decode();return [im.naturalWidth,im.src.length]});
 for(let i=0;i<7;i++){
 await page.locator('nav button').nth(i).click();
 const [w,n]=await pixels();assert.equal(w,1440);
 if(i<5){
 await page.locator('#compare').click();let [other,size]=await pixels();assert.equal(other,w);assert.notEqual(size,n);
 await page.locator('#compare').click();assert.equal((await pixels())[1],n)
 }
 console.log('view',i,'PASS')
 }
 await page.locator('nav button').last().click();
 await page.waitForTimeout(340);await page.screenshot({path:path.join(folder,'orbit.png')});
 await page.locator('#play').click();await page.waitForTimeout(800);await page.locator('#play').click();
 const t=Number(await page.locator('#scrub').inputValue());console.log('time',t);assert(t>0);
 await page.evaluate(()=>{let s=document.querySelector('#scrub');s.value=9.2;s.dispatchEvent(new Event('input'))});
 await page.screenshot({path:path.join(folder,'unload.png')});
 await page.locator('canvas').press('ArrowRight');
 await page.mouse.move(450,330);await page.mouse.down();await page.mouse.move(342,400);await page.mouse.up();
 await page.locator("#lane").click();await page.screenshot({path:path.join(folder,"tender.png")});
 await page.locator('#fog').click();await page.locator('#closer').click();
 await page.screenshot({path:path.join(folder,'mist.png')});
 const error=await page.evaluate(()=>document.querySelector('canvas').getContext('webgl').getError());assert.equal(error,0);
 await page.evaluate(()=>{let s=document.querySelector("#scrub");s.value=23.99;s.dispatchEvent(new Event("input"))});
 assert.equal(await page.evaluate(()=>document.querySelector("canvas").getContext("webgl").getError()),0);
 await page.locator('#reset').click();
 await page.setViewportSize({width:384,height:700});
 await page.screenshot({path:path.join(folder,'mobile.png')});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),384);
 await page.locator('nav button').first().click();
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),384);
 assert.equal(errors.length,0);console.log("PASS WebGL final sample, tender, scrub, play/pause, orbit, fog, zoom, reset and mobile width")
 }finally{await browser.close()}
})()

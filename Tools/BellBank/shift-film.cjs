// node Tools/BellBank/shift-film.cjs /path/to/review /path/to/chromium
const {chromium}=require('playwright'),fs=require('fs'),path=require('path');
const folder=path.resolve(process.argv[2]),frames=path.join(folder,'frames');
fs.mkdirSync(frames,{recursive:true});
(async()=>{
 const browser=await chromium.launch({executablePath:process.argv[3],headless:true,args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']});
 try{
 const page=await browser.newPage({viewport:{width:1400,height:1000}});
 await page.goto(require('url').pathToFileURL(path.join(folder,'Bell-Quay-Air.html')).href);
 await page.locator('nav button').last().click();
 await page.addStyleTag({content:'main{width:1024px!important}'});
 for(let i=0;i<300;i++){
   const image=await page.evaluate(i=>{
     const t=i/12.5;
     fog=false;
     if(t<8){az=-.21+.021*t;el=-.028;r=112-4*t;cx=-3;cy=82;cz=9}
     else if(t<14){az=-1.165+.007*(t-8);el=-.025;r=78;cx=151;cy=49;cz=5.8}
     else if(t<19){az=-.65+.038*(t-14);el=.135;r=22;cx=6;cy=74;cz=2.6}
     else{az=-.08;el=-.023;r=142;cx=-3;cy=82;cz=9;fog=(t-19)/5}
     const bar=document.querySelector('#scrub');bar.value=t+.005;bar.dispatchEvent(new Event('input'));
     return document.querySelector('canvas').toDataURL('image/jpeg',.94).split(',')[1];
   },i);
   fs.writeFileSync(path.join(frames,String(i).padStart(3,'0')+'.jpg'),Buffer.from(image,'base64'));
 }
 }finally{await browser.close()}
})();

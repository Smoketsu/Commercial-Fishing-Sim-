// shot.js: draws mesh.bin with its .rgba textures in headless Chrome.
// node shot.js FOLDER_WITH_MESH OUTPUT_FOLDER CHROME [cull]
// Serves on 127.0.0.1 only. Without "cull", backs of triangles show in magenta and are counted.
const fs=require('fs'),http=require('http'),path=require('path'),os=require('os'),{spawn}=require('child_process');
const [from,out,chrome,cull]=process.argv.slice(2);
// name: [from, at, horizontal field of view], in chart east, north, height (m) and degrees
const views={'1-pier':[[225,300,3],[150,345,18],75],'2-winch-side':[[225,300,3],[110,480,30],75],'3-wide':[[300,420,3],[150,330,30],70],'4-quay':[[200,322,3],[155,338,4],75],'5-cove':[[985,150,3],[1075,200,25],75],'6-above':[[400,290,250],[170,400,20],65],'h400':[[520,410,3],[120,390,30],50],'n100':[[205,500,3],[95,520,26],78],'n20':[[133,520,3],[95,532,12],82],'c20':[[1046,170,3],[1090,190,11],82],'far-north':[[430,560,3],[500,1180,40],62],'far-east':[[560,330,3],[1100,330,60],60],'far-air':[[900,-250,520],[850,650,0],75],'p20':[[222,300,3],[200,318,1.5],70]};
// 40 water points from the checker, four ways each: only counted, no picture kept.
const pts=JSON.parse(fs.readFileSync(path.join(from,'points.json')));
if(cull!='cull')pts.forEach(([e,n],i)=>{for(let k=0;k<4;k++){const a=k*Math.PI/2;views['w'+i+'-'+k]=[[e,n,3],[e+100*Math.sin(a),n+100*Math.cos(a),18],91]}});
fs.mkdirSync(out,{recursive:true});
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'shot-')); // a throwaway browser profile, never the user's own
let kid;const end=(code,text)=>{console.log(text);if(kid)kid.kill();srv.close();setTimeout(()=>{try{fs.rmSync(profile,{recursive:true,force:true})}catch{}process.exit(code)},1500)};
const srv=http.createServer((q,r)=>{
  if(q.method=='POST'){const parts=[];q.on('data',d=>parts.push(d)).on('end',()=>{const b=Buffer.concat(parts);r.end();
    if(q.url.startsWith('/png/'))fs.writeFileSync(path.join(out,path.basename(q.url)+'.png'),b);
    else if(q.url=='/log')console.log(''+b);else if(q.url=='/done')end(''+b=='ok'?0:1,''+b)});return}
  if(q.url=='/'){r.setHeader('content-type','text/html');return r.end(PAGE)}
  if(q.url=='/viewer.js'){r.setHeader('content-type','text/javascript');return r.end(fs.readFileSync(path.join(__dirname,'viewer.js')))}
  if(q.url=='/job')return r.end(JSON.stringify({views,cull:cull=='cull',grey:!!process.env.GREY,haze:+(process.env.HAZE||2100)}));
  const f=path.join(from,path.basename(q.url));if(!fs.existsSync(f)){r.statusCode=404;return r.end()}fs.createReadStream(f).pipe(r)});
const PAGE=fs.readFileSync(path.join(__dirname,'page.html'));
srv.listen(0,'127.0.0.1',()=>{kid=spawn(chrome,['--headless=new','--no-first-run','--user-data-dir='+profile,...(process.env.SHOT_ARGS||'').split(' ').filter(Boolean),'http://127.0.0.1:'+srv.address().port+'/'],{stdio:'ignore'});kid.on('error',e=>end(1,'FAILED: '+e))});
setTimeout(()=>end(1,'FAILED: no answer in 3 minutes'),180000);

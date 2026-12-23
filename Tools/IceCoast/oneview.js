// node oneview.js FOLDER OUT "name=e,n,h>e,n,h>fov;..."   Draws any extra views of a built round.
const fs=require('fs'),path=require('path'),{execFileSync}=require('child_process');const [f,o,v]=process.argv.slice(2);
let s=fs.readFileSync(path.join(__dirname,'view/shot.js'),'utf8');const views={};v.split(';').forEach(t=>{const [n,r]=t.split('='),[a,b,w]=r.split('>');views[n]=[a.split(',').map(Number),b.split(',').map(Number),+w]});
s=s.replace(/^const views=\{.*$/m,'const views='+JSON.stringify(views)+';').replace(/if\(cull!='cull'\)pts/,'if(0)pts');const t=path.join(__dirname,'view/tmp-'+process.pid+'.js');fs.writeFileSync(t,s);
try{process.stdout.write(execFileSync('node',[t,f,o,process.env.CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe']))}finally{fs.unlinkSync(t)}

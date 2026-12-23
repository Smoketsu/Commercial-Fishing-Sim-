const VS="attribute vec3 p,g;attribute vec2 t;uniform mat4 m;varying vec3 w,h;varying vec2 q;void main(){w=p;h=g;q=t;gl_Position=m*vec4(p,1.);}";
const FS="#extension GL_OES_standard_derivatives:enable\nprecision highp float;varying vec3 w,h;varying vec2 q;uniform vec3 e;uniform sampler2D C,N,M;uniform float lamp;uniform float sea;uniform float haze;uniform float grey;\nvec3 sky(vec3 d){float y=clamp(d.y,0.,1.);return mix(vec3(.55,.61,.66),vec3(.30,.40,.50),pow(y,.6));}\nvoid main(){vec3 L=normalize(vec3(.55,.62,-.45)),v=normalize(e-w);vec3 o;\nif(sea>.5){vec3 n=normalize(vec3(.05*sin(w.x*.7+w.z*.3)+.03*sin(w.z*1.9),1.,.05*sin(w.z*.6-w.x*.4)));float f=.03+.97*pow(1.-max(dot(n,v),0.),5.);o=mix(vec3(.02,.05,.06),sky(reflect(-v,n)),f);}\nelse if(lamp>.5)o=vec3(3.,2.1,.9);\nelse{vec3 n=normalize(h),dx=dFdx(w),dy=dFdy(w);vec2 ax=dFdx(q),ay=dFdy(q);vec3 px=cross(n,dx),py=cross(dy,n);vec3 T=py*ax.x+px*ay.x,B=py*ax.y+px*ay.y;float s=1./sqrt(max(max(dot(T,T),dot(B,B)),1e-20));\nvec3 k=texture2D(N,q).xyz*2.-1.;n=normalize(T*s*k.x+B*s*k.y+n*k.z);vec3 a=pow(texture2D(C,q).rgb,vec3(2.2));vec4 z=texture2D(M,q);\nfloat d=max(dot(n,L),0.),r=1.-z.a;r=max(r*r,.02);vec3 H=normalize(L+v);float nh=max(dot(n,H),0.),D=r*r/(3.14*pow(nh*nh*(r*r-1.)+1.,2.));vec3 F=mix(vec3(.04),a,z.r);\no=a*(1.-z.r)*(d*vec3(1.5,1.42,1.3)+z.g*mix(vec3(.20,.21,.20),vec3(.55,.63,.72),n.y*.5+.5))+F*min(D*d*.6,4.)+F*z.g*sky(reflect(-v,n))*(1.-r)*.8;}\nif(grey>.5&&sea<.5){vec3 n=normalize(h);o=.32*(max(dot(n,L),0.)*vec3(1.5)+mix(.2,.62,n.y*.5+.5));}\nfloat f=1.-exp(-distance(e,w)/haze);o=mix(o,vec3(.55,.61,.66),f);o=o/(o+.62)*1.25;gl_FragColor=vec4(pow(o,vec3(1./2.2)),1.);if(!gl_FrontFacing&&sea<.5)gl_FragColor=vec4(1.,0.,1.,1.);}";
// gl: the WebGL context; pr: the shader program; sets: one buffer per surface and the sea; tex: textures by surface name + C, N or M.
let gl,pr,haze,grey,views,cull;const sets=[],tex={};
const say=(path,body)=>fetch(path,{method:'POST',body});
async function load(){
  gl=c.getContext('webgl',{antialias:true,preserveDrawingBuffer:true});gl.getExtension('OES_standard_derivatives');
  const an=gl.getExtension('EXT_texture_filter_anisotropic'); // sharper textures at a slant
  pr=gl.createProgram();
  for(const [kind,src] of [[gl.VERTEX_SHADER,VS],[gl.FRAGMENT_SHADER,FS]]){const x=gl.createShader(kind);gl.shaderSource(x,src);gl.compileShader(x);if(!gl.getShaderParameter(x,gl.COMPILE_STATUS))throw gl.getShaderInfoLog(x);gl.attachShader(pr,x)}
  gl.linkProgram(pr);gl.useProgram(pr);
  // mesh.bin: count, then name[32], n, full, positions, normals, coordinates. Pieces of one surface are joined.
  const b=await(await fetch('/mesh.bin')).arrayBuffer(),dv=new DataView(b),by={};let o=4; // o: read position in bytes
  for(let i=0,k=dv.getInt32(0,true);i<k;i++){
    const name=new TextDecoder().decode(new Uint8Array(b,o,32)).trim(),n=dv.getInt32(o+32,true),full=dv.getInt32(o+36,true);o+=40;
    if(full!=1)throw 'piece '+i+' has no normals';
    const p=new Float32Array(b,o,n*3),g=new Float32Array(b,o+n*12,n*3),t=new Float32Array(b,o+n*24,n*2),v=new Float32Array(n*8);o+=n*32;
    for(let j=0;j<n;j++){v.set(p.subarray(j*3,j*3+3),j*8);v.set(g.subarray(j*3,j*3+3),j*8+3);v.set(t.subarray(j*2,j*2+2),j*8+6)}
    (by[name]=by[name]||[]).push(v)}
  if(o!=b.byteLength)throw 'mesh.bin: '+(b.byteLength-o)+' bytes left over';
  const sea=[];for(const [x,z] of [[-1,-1],[-1,1],[1,1],[-1,-1],[1,1],[1,-1]])sea.push(700+x*7000,0,400+z*7000,0,1,0,0,0);
  by.sea=[new Float32Array(sea)];
  for(const name in by){const all=new Float32Array(by[name].reduce((a,v)=>a+v.length,0));let at=0;for(const v of by[name]){all.set(v,at);at+=v.length}
    const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,all,gl.STATIC_DRAW);sets.push({name,n:all.length/8,buf});
    if(name=='sea'||name=='FFD588')continue;
    const r=await fetch('/'+name+'.rgba');if(!r.ok)throw 'no texture '+name;const px=new Uint8Array(await r.arrayBuffer()),L=1024*1024*4;
    'CNM'.split('').forEach((k,i)=>{const t=tex[name+k]=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1024,1024,0,gl.RGBA,gl.UNSIGNED_BYTE,px.subarray(i*L,i*L+L));gl.generateMipmap(gl.TEXTURE_2D);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);if(an)gl.texParameterf(gl.TEXTURE_2D,an.TEXTURE_MAX_ANISOTROPY_EXT,4)})}
}
// eye, at: world metres; wide: horizontal field of view in degrees; cull: hide back faces instead of painting them magenta.
function draw(eye,at,wide,cull){
  const sub=(a,b)=>a.map((x,i)=>x-b[i]),cr=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],nm=a=>{const l=Math.hypot(...a);return a.map(x=>x/l)},d=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  // f, r, up: the camera's forward, right and up; W: zoom across; F: zoom upwards; N, X: near and far limits in metres.
  const f=nm(sub(at,eye)),r=nm(cr([0,1,0],f)),up=cr(f,r),W=1/Math.tan(wide*Math.PI/360),F=W*1280/720,N=.3,X=7000,q=(X+N)/(X-N);
  const m=new Float32Array([r[0]*W,up[0]*F,f[0]*q,f[0],r[1]*W,up[1]*F,f[1]*q,f[1],r[2]*W,up[2]*F,f[2]*q,f[2],-d(r,eye)*W,-d(up,eye)*F,-d(f,eye)*q-2*X*N/(X-N),-d(f,eye)]);
  const u=n=>gl.getUniformLocation(pr,n);gl.uniformMatrix4fv(u('m'),false,m);gl.uniform3fv(u('e'),eye);gl.uniform1f(u('haze'),haze);gl.uniform1f(u('grey'),grey?1:0);
  gl.enable(gl.DEPTH_TEST);cull?gl.enable(gl.CULL_FACE):gl.disable(gl.CULL_FACE);gl.frontFace(gl.CW); // clockwise: the world is left-handed
  gl.clearColor(.63,.70,.76,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  // Fronts first, then backs pushed a hair away, so that cloth with two sides in one place is not counted.
  for(const pass of cull?[0]:[0,1]){gl.enable(gl.CULL_FACE);gl.cullFace(pass?gl.FRONT:gl.BACK);pass?gl.enable(gl.POLYGON_OFFSET_FILL):gl.disable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,2);
  for(const s of sets){gl.uniform1f(u('sea'),s.name=='sea'?1:0);gl.uniform1f(u('lamp'),s.name=='FFD588'?1:0);
    'CNM'.split('').forEach((k,i)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,tex[s.name+k]||null);gl.uniform1i(u(k),i)});
    gl.bindBuffer(gl.ARRAY_BUFFER,s.buf);[['p',3,0],['g',3,12],['t',2,24]].forEach(([n,z,o])=>{const l=gl.getAttribLocation(pr,n);gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,z,gl.FLOAT,false,32,o)});gl.drawArrays(gl.TRIANGLES,0,s.n)}}
  // magenta: backs of triangles that this view shows, in pixels
  const px=new Uint8Array(1280*720*4);gl.readPixels(0,0,1280,720,gl.RGBA,gl.UNSIGNED_BYTE,px);let bad=0;for(let i=0;i<px.length;i+=4)if(px[i]>200&&px[i+1]<70&&px[i+2]>200)bad++;return bad}
(async()=>{try{({views,cull,haze,grey}=await(await fetch('/job')).json());await load();
  const P=v=>[v[0]-225,v[2],v[1]-396]; // chart east, north, height to world
  for(const k in views){const [a,b,w]=views[k],bad=draw(P(a),P(b),w,cull);if(k[0]!='w'||bad)await say('/log',k+' from '+a.join(',')+': '+bad+' magenta pixels');if(k[0]!='w'||bad)await say('/png/'+k,await new Promise(r=>c.toBlob(r,'image/png')))}
  await say('/done','ok')}catch(x){await say('/done','FAILED: '+(x.stack||x))}})();

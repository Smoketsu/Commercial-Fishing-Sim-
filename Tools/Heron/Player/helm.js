const T=THREE,$=id=>document.getElementById(id),scene=new T.Scene(),boat=new T.Group(),rig=new T.Group(),groups={},cam=new T.PerspectiveCamera(74,1,.028,690)
const renderer=new T.WebGLRenderer({antialias:true}),rad=Math.PI/180
document.body.append(renderer.domElement)
renderer.setPixelRatio(Math.min(1.5,devicePixelRatio))
function resize(){cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight)}
resize();window.onresize=resize
scene.background=new T.Color(0x9bbed3)
scene.add(rig);rig.add(boat);boat.position.z=9
const sun=new T.DirectionalLight(0xffeccc,2.3);sun.position.set(-4,11,6);scene.add(sun)
scene.add(new T.HemisphereLight(0xdaf2ff,0xb3c2cc,1.69))
const lamp=new T.PointLight(0xd2edff,3.7,6)
boat.add(lamp)
const key={},bays=[7.05,7.85,8.65,9.45,10.25,11.05,6.91,7.68,9.75,10.55,11.35,12.15]
let yaw=0,pitch=0,action=0,storm=0,view=0,state,paused=true,last=0,busy=false,ticket=0
function place(g,x,y,z,a=0){
 g.position.set(x,y,-z);g.rotation.set(0,-a*rad,0);return g
}
function surface(isSky){
 const mat=new T.ShaderMaterial({uniforms:{timeS:{value:0},voyage:{value:new T.Vector4()},turn:{value:new T.Vector2()},strength:{value:1}},
 vertexShader:'uniform float strength;'+oceanV+' varying vec3 loc;void main(){vec4 p=modelMatrix*vec4(position,1.);'+(isSky?'':'p.y=waterHeight(p.xz)*strength;')+'loc=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}',
 fragmentShader:oceanF+' varying vec3 loc;void main(){vec3 eyeV=normalize(cameraPosition-loc);vec3 paint='+(isSky?'skyColor(-eyeV)':'mix(water(loc,eyeV),vec3(.29,.42,.51),.75*smoothstep(44.,174.,length(loc-cameraPosition)))')+';gl_FragColor=vec4(sqrt(clamp(paint,0.,1.)),1.);}',side:T.DoubleSide})
 const mesh=new T.Mesh(isSky?new T.SphereGeometry(311,32,18):new T.PlaneGeometry(480,480,205,205).rotateX(-Math.PI/2),mat)
 scene.add(mesh);return mesh
}
const sea=surface(false),sky=surface(true)
let crates=[],doors=[],red=[],green=[],grip=[],forearms=[]
async function meshes(){
 let buf=new DataView(await new Response((await fetch('mesh')).body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()),o=4
 const u8=()=>buf.getUint8(o++),f=()=>{o+=4;return buf.getFloat32(o-4,true)}
 for(let n=u8();n;n=u8()){
 let id=String.fromCharCode(...Array.from({length:n},u8)),x=f(),y=f(),z=f(),k=buf.getInt32(o,true);o+=4
 let geo=new T.BufferGeometry(),pos=new Float32Array(3*k),nor=new Float32Array(3*k),col=new Float32Array(3*k)
 for(let j=0;j<3*k;j+=3){
 pos[j]=f();pos[j+1]=f();pos[j+2]=-f()
 for(let a=0;a<3;a++)nor[j+a]=buf.getInt8(o++)/127*(a==2?-1:1)
 for(let a=0;a<3;a++)col[j+a]=(u8()/255)**2
 }
 for(let [name,v] of [['position',pos],['normal',nor],['color',col]])geo.setAttribute(name,new T.BufferAttribute(v,3))
 const signal=/^(light|slot|toggle|warning)/.test(id)
 const mat=signal?new T.MeshBasicMaterial({vertexColors:true}):new T.MeshStandardMaterial({roughness:.73,metalness:id.startsWith('Steel')?.38:.04,vertexColors:true,side:T.DoubleSide})
 const g=groups[id]=new T.Mesh(geo,mat);boat.add(g);place(g,x,y,z)
 }
 if(o<buf.byteLength){
  if(buf.getUint32(o,true)!==0x32335655)throw Error('Unknown finish')
  o+=4;let len=buf.getUint32(o,true);o+=4
  const url=URL.createObjectURL(new Blob([new Uint8Array(buf.buffer,o,len)],{type:'image/jpeg'}));o+=len
  const atlas=await new T.TextureLoader().loadAsync(url);URL.revokeObjectURL(url)
  atlas.colorSpace=T.SRGBColorSpace;atlas.anisotropy=4
  for(const [id,m] of Object.entries(groups)){
   const uv=new Float32Array(m.geometry.attributes.position.count*2)
   for(let j=0;j<uv.length;j++,o+=2)uv[j]=buf.getUint16(o,true)/65535
   m.geometry.setAttribute('uv',new T.BufferAttribute(uv,2))
   m.material.vertexColors=false;m.material.map=atlas;m.material.needsUpdate=true
   if(id==='Wheelhouse_glazing'){m.material.transparent=true;m.material.opacity=.25;m.material.depthWrite=false}
  }
 }
 function copy(id){let g=groups[id].clone();boat.add(g);return g}
 for(let n=0;n<96;n++)crates.push(copy('boxP'+(n%4)))
 for(let i=0;i<12;i++){doors.push(copy('swing'));red.push(copy('warning'));green.push(copy('toggle'))}
 for(let i=0;i<2;i++){grip.push(copy('palm'));forearms.push(copy('arm'))}
 for(let n of ['swing','camLever','toggle','warning','link','arm','palm','boxP0','boxP1','boxP2','boxP3'])groups[n].visible=false
}
function draw(){
 if(!state)return
 const w=state.sim,h=w.Crew[0],p=h.Pos,g=groups,ext=view===1||paused,room=h.Lower&&!ext
 rig.position.set(w.X,w.Heave,-w.Z);rig.rotation.set(-w.Pitch*rad,-w.Heading*rad,w.Roll*rad,'YXZ')
 sky.position.set(w.X,0,-w.Z);sea.position.copy(sky.position);sea.visible=!room
 for(let a of [sky,sea]){
 let u=a.material.uniforms
 u.timeS.value=w.Time;u.voyage.value.set(w.X,-w.Z,w.Heading*rad,Math.abs(w.Speed));u.turn.value.set(0,0);u.strength.value=[.09,.36,1][w.Storm]
 }
 sun.intensity=room?.25:w.Storm==2?.9:2.3
 lamp.visible=room;lamp.intensity=w.Power?4:1.4;lamp.position.set(p.X,-.52,-p.Z)
 g.crewPlan.visible=ext&&!h.Lower;place(g.crewPlan,p.X,p.Y,p.Z,h.Yaw)
 g.drum.rotation.x=w.NetPhase==1?-(4-w.NetTime)*3:w.NetPhase==3?(6-w.NetTime)*3:0
 const hub=new T.Vector3(-2.07,1.15,-1.07)
 g.drum.position.copy(hub).sub(hub.clone().applyQuaternion(g.drum.quaternion))
 g.wing.visible=w.NetPhase>0;place(g.wing,-10,-w.Heave+Math.sin(w.Time)*.11,2)
 g.wing.scale.setScalar(w.NetPhase===1?1-w.NetTime/4:w.NetPhase===3?w.NetTime/6:1)
 g.shoal.visible=w.Raw>0||w.Sorted>0||w.Cut>0;place(g.shoal,w.Raw?-2.38:-2.08,1.008,w.Raw?5.17:w.Sorted?6.67:8.17)
 g.light0.visible=w.Locked||w.Damage||!!w.Fault||!w.Power
 g.light1.visible=!g.light0.visible&&!w.CanFeed;g.light2.visible=w.CanFeed
 g.slot0.visible=w.Waiting>0;g.slot1.visible=w.Waiting>1
 g.gate0.position.y=w.CanFeed?.8:1.01;g.gate1.position.y=w.Waiting&&w.Drop<=0&&w.Fault!=1?-1.54:-1.31
 g.crank.rotation.x=-w.Wind*12.566;g.brake.rotation.x=w.Brake?-1.2:0
 g.grip.position.set(1.073,-1.767+.153*Math.sin(g.crank.rotation.x),-8.67-.153*Math.cos(g.crank.rotation.x))
 for(let name of ['Steel_Hold','Mist_Hold'])g[name].visible=!w.Panel
 for(let j=0;j<6;j++)g['Steel_Roll'+(j<3?'0':'1')+j%3].rotation.z=w.Drop*20
 let k=0
 function box(x,y,z,a=0){let obj=crates[k++];obj.visible=true;return place(obj,x,y,z,a)}
 for(let i=0;i<12;i++){
  let s=i<6?-1:1,z=bays[i]
  place(doors[i],1.084*s,-.001,z-.34,-s*159*w.Gate[i])
  for(let obj of [red[i],green[i]])place(obj,1.023*s,-1.209,z+.329)
  red[i].visible=!w.Shut[i];green[i].visible=w.Shut[i]
  for(let j=0;j<w.Count[i];j++)box(s*(j<4?1.917:1.398),-1.958+j%4*.294,z,s<0?180:0)
 }
 for(let j=0;j<2;j++){
  let y=-1.45+j*.46
  if(j===w.Waiting-1)y=w.Fault===1?-1.105-.345*w.Wind:y+(.88-y)*w.Drop
  g['skid'+j].position.y=y;g['skid'+j].visible=j<w.Waiting
  if(j<w.Waiting)box(1.57,y+.147,8.67).rotation.z=w.Fault===1?.11*(1-w.Wind):0
 }
 for(let b of w.Loose)if(b.On)box(b.X,-2.33+b.Y,b.Z).rotation.z=rad*b.Tilt
 const a=yaw*rad
 for(let i=0;i<2;i++){
  let q=i?1:-1,reach=h.Box?.55:.32,x=p.X+Math.sin(a)*reach+q*.33*Math.cos(a),z=p.Z+Math.cos(a)*reach-q*.33*Math.sin(a),y=p.Y+(h.Duck?.58:1.12)-(h.Box?0:.27)
  let palm=place(grip[i],x,y,z,yaw);palm.visible=forearms[i].visible=!ext&&!h.Stun
  let arm=place(forearms[i],p.X+q*.39*Math.cos(a),y+.09,p.Z-q*.39*Math.sin(a));arm.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),palm.position.clone().sub(arm.position).normalize());arm.scale.y=arm.position.distanceTo(palm.position)
 }
 if(h.Box)box(p.X+Math.sin(a)*.65,p.Y+(h.Duck?.52:1.06),p.Z+Math.cos(a)*.65,yaw)
 for(;k<crates.length;k++)crates[k].visible=false
 if(ext){
 cam.position.set(20*Math.sin(a+.79),10,20*Math.cos(a+.79)).applyAxisAngle(new T.Vector3(0,1,0),-w.Heading*rad).add(rig.position)
 cam.up.set(0,1,0);cam.lookAt(rig.position)
 }else{
 cam.position.copy(boat.localToWorld(new T.Vector3(p.X,p.Y+(h.Stun?.68:h.Duck?1.04:1.63),-p.Z)))
 cam.quaternion.copy(rig.quaternion).multiply(new T.Quaternion().setFromEuler(new T.Euler(-pitch*rad,-a,0,'YXZ')))
 }
 renderer.render(scene,cam)
}
const keys=()=>[Number(!!key.KeyD)-Number(!!key.KeyA),Number(!!key.KeyW)-Number(!!key.KeyS),Math.round(yaw*10),Math.round(pitch*10),(key.ShiftLeft?1:0)|(key.ControlLeft?2:0)|(key.KeyQ?8:0)|(key.KeyE?128:0)]
async function frame(mode=-1){
 let count=++ticket;busy=true
 let data=[mode,...keys(),action,storm];action=storm=0
 try{
 const result=await (await fetch('frame?'+data.join(','),{method:'POST'})).json()
 if(count!==ticket)return
 state=result
 let w=result.sim,h=w.Crew[0]
 if(mode>=0){yaw=h.Yaw;pitch=h.Pitch;view=0}
 $('top').textContent='BLUE HERON    /    '+['CALM','SWELL','STORM'][w.Storm]+'     '+w.Knots.toFixed(1)+' kn   '+((w.Heading+360)%360).toFixed(0)+'°   '+Math.round(w.Throttle*100)+'%\n'+result.status
 $('note').textContent='Heel '+w.Roll.toFixed(1)+'°   /   '+w.Loose.filter(b=>b.On).length+' loose'
 $('cues').textContent=result.help
 $('fade').style.opacity=h.Climb>0?Math.min(1,h.Climb*2.6):0
 $('guide').textContent=h.Lower?'HOLD   /   R toggles a gate\nE picks up or places a crate\nAft ladder by diesel • Forward escape\nQ + move pushes loose crates':w.Pilot===0?'Drive below 3 kn for net work.\nPress E to leave the wheel.':'E   Stern winch → set and haul\nPort benches → sort, cut, ice\nStarboard → chute and ladder\nQ   Brace   /   R   Rack latch'
 }catch(e){$('message').textContent='Connection lost. Restart the practice player.';pause()}finally{if(count===ticket)busy=false}
}
function pause(){if(document.pointerLockElement)document.exitPointerLock();paused=true;action=storm=0;$('menu').hidden=false;$('hud').hidden=true;for(let k in key)key[k]=false}
function play(i){
 paused=false;$('menu').hidden=true;$('hud').hidden=false;$('resume').hidden=false
 if(i>=0)frame(i);if(!document.pointerLockElement)renderer.domElement.requestPointerLock()
}
document.onpointerlockchange=()=>{if(!document.pointerLockElement)pause()}
window.onblur=()=>{if(!paused){document.exitPointerLock();pause()}}
document.onmousemove=e=>{if(!paused){yaw=(yaw+e.movementX*.12)%360;pitch=Math.max(-79,Math.min(79,pitch+e.movementY*.12))}}
document.onkeydown=e=>{if(paused||e.repeat)return;key[e.code]=true
 if(e.code==='KeyE')action=1;if(e.code==='KeyR')action=2;if(e.code==='KeyT')storm=1
 if(e.code==='KeyV')view=1-view;if(e.code==='KeyH')$('guide').hidden=!$('guide').hidden
 if(e.code==='Escape')pause()
}
document.onkeyup=e=>key[e.code]=false
function loop(now){if(!paused&&!busy&&now-last>17){last=now;frame()}if(!paused)draw();requestAnimationFrame(loop)}
meshes().then(async()=>{
 await frame(0);yaw=32;draw()
 $('message').textContent='Take the helm, work a set and stow the catch. Choose Missed latch to start below with an unsecured rack. The gate opens about 11 seconds in.'
 $('games').hidden=false
 ;['go','even','port','spill','jam','resume'].forEach((id,i)=>$(id).onclick=()=>play(i==5?-1:i))
 requestAnimationFrame(loop)
}).catch(e=>{$('message').textContent=e.message})

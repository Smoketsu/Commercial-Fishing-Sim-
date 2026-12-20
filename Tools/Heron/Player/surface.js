const oceanV=`
uniform float timeS;
float waterHeight(vec2 q){
 float phase=(timeS-11.1);return .974*sin(-q.x*.166+q.y*.016+1.084*phase+.19)+.384*sin(-q.x*.269+q.y*.056+1.48*phase+1.38)+.242*sin(q.x*.054-q.y*.153+.935*phase)+.108*sin(dot(q,vec2(.75,-.25))+2.16*timeS);
}`
const oceanF=`
uniform vec4 voyage;
uniform vec2 turn;
uniform float timeS;
float seed2(vec2 q){
 vec3 p=fract(q.xyx*vec3(.1031,.1030,.0973));p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);
}
float shoreNoise(vec2 q){
 vec2 i=floor(q),f=fract(q);
 f=f*f*(3.-2.*f);
 return mix(mix(seed2(i),seed2(i+vec2(1,0)),f.x),mix(seed2(i+vec2(0,1)),seed2(i+1.),f.x),f.y);
}
vec3 skyColor(vec3 ray){
 float fill=max(0.,ray.y);
 vec3 c=mix(vec3(.65,.794,.85),vec3(.177,.385,.535),min(1.,fill*2.8));
 vec2 uv=ray.xz/max(.045,fill)*vec2(.7,1.9)+timeS*.013;
 float clouds=shoreNoise(uv)*.64+.28*shoreNoise(uv*2.3)+.08*shoreNoise(uv*6.);
 return mix(vec3(.144,.224,.288),vec3(.56,.64,.68),.74*clouds+.19);
}
vec3 water(vec3 pt,vec3 eyeV){
 vec2 u=pt.xz;float t=timeS;
 vec2 q=vec2(dot(u,vec2(1.04,.53)),dot(u,vec2(-.53,1.04)));
 float slow=shoreNoise(.342*q+vec2(0.,.61*t))-.5;
 float chop=shoreNoise(q*vec2(1.52,3.23)+vec2(0.,t))-.5;
 float rip=sin(dot(q,vec2(.974,5.9))+2.8*t+6.*slow+3.*chop);
 float sml=shoreNoise(q*vec2(5.95,12.72)+vec2(t*.7,t*3.75))-.5;
 vec3 n=normalize(vec3(+.183*cos(-u.x*.166+u.y*.016+1.084*(t-11.1)+.19)+.10*cos(-u.x*.269+u.y*.056+1.48*(t-11.1)+1.38)+slow*.23+chop*.119+.03*rip,1.,rip*.044+.22*chop+.146*sml+.067*slow));
 vec3 spec=reflect(-eyeV,n);
 float glint=pow(max(0.,dot(spec,normalize(vec3(-.72,.59,-.28)))),84.);
 float z=clamp(1.-dot(eyeV,n),0.,1.);
 vec3 blue=mix(vec3(.008,.068,.098),vec3(.038,.193,.194),.57+slow+.24*chop);
 vec3 waterC=mix(blue,vec3(.46,.665,.79),.82*z*z)+.55*glint+.02*sml;
 vec2 rel=u-voyage.xy;float h=voyage.z;float speed=voyage.w;
 float side=dot(rel,vec2(cos(h),sin(h))),f=dot(rel,vec2(sin(h),-cos(h)));
 float trail=max(-f-7.6,0.);
 float yaw=turn.x;
 float a=abs(side-clamp(.5*yaw*trail*trail,0.,15.));
 float edge=3.29-3.25*pow(clamp((f-5.)/4.44,0.,1.),2.);
 float hull=1.-smoothstep(.0,.95,abs(a-edge));
 float turb=abs(slow+.28*chop+.16*rip);
 float crest=1.-smoothstep(.26,1.+turb,abs(a-edge-.216*max(8.7-f,0.)-.55*slow));
 float prop=exp(-a*a/max(.06,pow(1.69+.123*trail,2.)))*smoothstep(7.6,10.,-f);
 float foam=(.66*hull+crest*.83)*smoothstep(-16.,-6.,f)*(1.-smoothstep(8.8,9.8,f))*speed/4.;
 foam+=prop*(1.-smoothstep(.0,34.,trail))*max(turn.y,speed/4.);
 float varF=shoreNoise(u*6.+t*.48)+shoreNoise(u*1.1+t*.2)*.61;
 float white=clamp(foam*(.33+varF*1.12+sml)-.13,0.,1.);
 float shadeBoat=1.-.46*(1.-smoothstep(2.8,5.,a))*(1.-smoothstep(7.2,10.,abs(f)));white=max(white,smoothstep(.82,1.24,pt.y+turb*.87+.34*chop)*clamp(.19+1.4*chop+1.1*sml+slow,0.,.92));return mix(waterC*shadeBoat*.72,vec3(.777,.92,.959),white);
}`

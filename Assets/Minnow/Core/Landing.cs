using static System.Math;
namespace Minnow.Pots {
 // Transverse section, R5. Relative to table centre S=3.10, U=0. Hull axes.
 public sealed class Landing {
  public double t,x,z,a,vx,vz,w,hook,arm,ex,ez,evx,evz,length,rate,tension,tag,reach,tagPaid;
  public double roll,heave,wet,rail,table,peakRail,peakT,peakTable,readyAt=-1,lockedAt=-1,touch=-1;
  public bool locked,ready,held;
  public double phase,brake,down,pace;
  public static double C(double v,double lo=0,double hi=1)=>Max(lo,Min(v,hi));
  public static double E(double u,double start,double span){double v=C((u-start)/span);return v*v*(3-2*v);}
  public double Tilt(double s)=>E(s,0,2.95)*(.117*Sin(1.29*(s+phase)+.4)+.044*Sin(2.07*(s+phase)-1.6));
  public double Lift(double s)=>E(s,0,2.95)*(.47*Sin(1.29*(s+phase)-.95)+.16*Cos(2.07*(s+phase)));
  public double Surface(double X,double Y=0){
   double u=t+phase;
   return -1.06+.99*Sin(.235*(X+3.1)+.228*Y-1.29*u+1.8)+.44*Sin(.49*X-.33*Y-2.07*u+.2)+.095*Sin(1.9*X+1.53*Y-3.05*u)-heave-(X+3.1)*Sin(roll);
  }
  public Landing(Pickup p,double wave=0,double stop=6.9,double lower=11.5,double traverse=4.2){
   phase=wave;brake=stop;down=lower;pace=traverse;
   x=p.px+1.4;z=p.pz-Pickup.deck;a=p.angle;vx=p.vx;vz=p.vz;w=p.w;
   ex=p.eyeX+1.4;ez=p.eyeZ-Pickup.deck;evx=p.ex;evz=p.ez;
   hook=p.anchorX+1.4;arm=p.anchorZ-Pickup.deck;length=p.paid;rate=-p.rate;tension=p.tension;
  }
  public double lugX=>x-1.025*Cos(a);
  public double lugZ=>z-1.025*Sin(a);
  public void Step(double h,double pull=0,bool latch=false){
   t+=h;roll=Tilt(t);heave=Lift(t);
   double om=(Tilt(t+h)-Tilt(t-h))/(2*h),al=(Tilt(t+h)+Tilt(t-h)-2*roll)/(h*h),g=9.81+(Lift(t+h)+Lift(t-h)-2*heave)/(h*h);
   if(locked){tension=tag=0;return;}
   double old=hook,last=arm;
   double f=E(t,0,2.6);
   hook=(3.42+.085*Sin(1.35*(19+t))*(1-f))*(1-E(t,5.36,pace));
   arm=(3.22+.22*Sin(1.37*(19+t)+.4)+.055*Cos(2.05*(19+t)))*(1-f)+5.25*f;
   double dx=(hook-old)/h,dz=(arm-last)/h;
   // Pay out a short lowering stroke and brake before crossing the rail.
   double cmd=-1.12*(1-E(t,4.21,1.48))+.74*E(t,5.65,.58);
   held=t>=brake&&t<down;
   if(held)cmd=0;
   if(t>=down)cmd=C((3.06-length)*2.65,0,.69);
   rate+=C(cmd-rate,-h*3.6,h*3.25);
   length+=h*rate;
   double xx=hook-ex,zz=arm-ez,d=Max(.001,Sqrt(xx*xx+zz*zz));
   double sep=(xx*(dx-evx)+zz*(dz-evz))/d-rate;
   tension=d>length?Max(0,(36500+48000*f)*(d-length)+(1080+1870*f)*sep):0;
   peakT=Max(peakT,tension);
   double fx=400*(-g*Sin(roll)+2*om*vz+al*z+om*om*(x+3.1));
   double fz=400*(-g*Cos(roll)-2*om*vx-al*(x+3.1)+om*om*z);
   double xf=xx/d*tension-44*evx+18*(-g*Sin(roll)+2*om*evz+al*ez+om*om*(ex+3.1));
   double zf=zz/d*tension-64*evz+14+18*(-g*Cos(roll)+9.81-2*om*evx-al*(ex+3.1)+om*om*ez);
   double s=Sin(a),c=Cos(a),torque=-202*al-(225+320*E(t,3,2))*w;
   table=rail=wet=0;bool both=true;
   for(int i=0;i<2;i++){
    double side=i==0?-1:1,rx=side*.98*c-.40*s,rz=side*.98*s+.40*c;
    double X=ex-x-rx,Z=ez-z-rz,r=Max(.001,Sqrt(X*X+Z*Z));
    double speed=((evx-vx+w*rz)*X+(evz-vz-w*rx)*Z)/r;
    double rest=i==0?1.118:1.157;
    double leg=r>rest?Max(0,98000*(r-rest)+1080*speed):0;
    double u=leg*X/r,v=leg*Z/r;
    xf-=u;zf-=v;fx+=u;fz+=v;torque+=rx*v-rz*u;
    rx=side*1.035*c+.45*s;rz=side*1.035*s-.45*c;
    double px=x+rx,pz=z+rz,ux=vx-w*rz,uz=vz+w*rx;
    double deep=C((Surface(px)-pz)/.9);wet+=deep*.5;
    double bv=deep*(345-205*uz*Abs(uz)-58*uz);
    fz+=bv;torque+=bv*rx;
    bool on=Abs(px)<1.155,edge=px>=1.27&&px<1.53;
    double height=on?.85:edge?1.06:0;
    if(!on||pz>=height)both=false;
    if(px<1.53&&pz<height&&x<2.52){
     double n=Max(0,385000*(height-pz)-12400*uz),fr=C(-24000*ux,-.58*n,.58*n);
     if(on)table+=n;else if(edge)rail+=n;
     fz+=n;fx+=fr;torque+=rx*n-rz*fr;
    }
   }
   if(Abs(c)>.01){
    double crown=s<0?1.53:1.27,off=(crown-x-.45*s)/c;
    double pen=1.06-(z+off*s-.45*c);
    if(Abs(off)<1.035&&pen>0){
     double n=Max(0,995000*pen-20900*(vz+w*(crown-x)));
     fz+=n;rail+=n;torque+=(crown-x)*n;
    }
   }
   fx+=wet*(72-250*vx-130*vx*Abs(vx))-(1-wet)*(110+440*E(t,7.3,2))*vx;
   double hx=lugX+2.1,hz=lugZ-1.28;
   reach=Sqrt(hx*hx+hz*hz);
   double vel=((vx+1.025*s*w)*hx+(vz-1.025*c*w)*hz)/Max(.001,reach);
   if(pull<=0||tagPaid==0)tagPaid=reach+.11;
   else tagPaid=Max(.10,tagPaid-h*1.28*pull);
   tag=tagPaid<reach?C(5700*(reach-tagPaid)+140*(vel+1.28*pull),0,980*pull):0;
   tagPaid=Max(tagPaid,reach-980*pull/5700);
   double tx=-tag*hx/reach,tz=-tag*hz/reach;
   fx+=tx;fz+=tz;torque+=1.025*(s*tx-c*tz);
   evx+=h*xf/18;evz+=h*zf/18;ex+=evx*h;ez+=evz*h;
   vx+=h*fx/400;vz+=h*fz/400;w+=h*torque/202;x+=vx*h;z+=vz*h;a+=w*h;
   peakRail=Max(peakRail,rail);peakTable=Max(peakTable,table);
   if(table>50&&touch<0)touch=t;
   ready=both&&Abs(x)<.105&&Abs(a)<.04&&Abs(vx)<.09&&Abs(vz)<.09&&Abs(w)<.1;
   if(ready&&readyAt<0)readyAt=t;
   if(ready&&latch&&pull==0){locked=true;lockedAt=t;vx=vz=w=evx=evz=0;}
  }
 }
}

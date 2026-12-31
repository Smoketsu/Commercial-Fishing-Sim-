using System;
using static System.Math;
namespace Minnow.Pots
{
 // Fixed 1 ms substep. S relative to R3 starboard rail, F relative to line block.
 // Deck coordinates for the pickup, seabed frame for the suspended body.
 public enum Stage {Drift,Cast,Find,Hooked,Rail,InGroove,Locked,Lifting,Haul,Transfer}
 public struct Order {
  public bool cast,retrieve,feed,close,arm,stop,drop,reset;
  public double aimF,drive;
 }
 public sealed class Pickup {
  public double t,bx,bf,bz,hx,hf,hz,pull,feed,gate,rise;
  public double px=3.36,pz=.45,angle,vx,vz,w,eyeX=3.36,eyeZ=1.06,ex,ez;
  public double anchorX,anchorZ,paid=15.95,rate,tension,stretch,legL,legR,work;
  public double hit=-1,breakout=-1,liftL=-1,liftR=-1,clear=-1;
  public double haul=1; // What the winch's speed is multiplied by.
  public bool stopped,stalled,brokenL,brokenR;
  public Stage stage;
  public const double deck=11.5;
  double flight,aim,prevX,preX,preZ,gripX,gripF;
  bool armed=true;
  public static double Clip(double v,double l=0,double h=1)=>Max(l,Min(h,v));
  static double Smooth(double a){a=Clip(a);return a*a*(3-2*a);}
  public static double Wave(double x,double f,double t)=>-1.06+.37*Sin(.56*x+.29*f-1.54*t+1.4)+.16*Sin(.97*x-.61*f-2.14*t+.7)+.05*Sin(2*x+3*f-3.5*t);
  public static Order Demo(double tm)=> new Order{cast=tm>=.75&&tm<.85,aimF=-1.28,retrieve=tm>1.62,feed=tm>=6.2,close=tm>=7.92,arm=tm>=8.56,drive=tm>10.4?1:0};
  public Pickup(){preX=.76;preZ=deck+1.36+.28;}
  public double Bottom { get; private set; } = deck;
  double waveStart;
  public double WaveTime=>waveStart+t;
  public void FromSet(double x,double z,double tilt,double scope,double waveOffset){
   waveStart=waveOffset;
   Bottom=CrabSet.Bed;
   px=x;pz=z;angle=tilt;eyeX=x;eyeZ=z+.95;paid=scope;
   bx=2.26;bf=-.13;bz=Wave(bx,bf,WaveTime);hx=-.23;hf=-1.56;hz=1.32;
   anchorX=preX=.30;
   anchorZ=preZ=Bottom+1.64+.22*Sin(.4)+.055;
  }
  public void Step(Order o,double h=.001){
   t+=h;
   if(o.stop) stopped=true;
   if(o.reset&&!o.stop&&Abs(o.drive)<.001)stopped=false;
   if(!o.cast)armed=true;
   if(o.drop&&(int)stage<=(int)Stage.InGroove){stage=Stage.Drift;hit=-1;feed=pull=0;}
   if(stage==Stage.Drift&&o.cast&&armed&&!o.drop){
    stage=Stage.Cast;armed=false;flight=t;aim=Clip(o.aimF,-3.5,1.5);
   }
   double u=Smooth(pull),v=Smooth((pull-.65)/.35);
   double x=2.26+.16*Sin(1.45*t),f=-.13-.065*(Bottom==deck?t:Min(3,t))+.15*Sin(t);
   bx=x*(1-u)+.32*u-.61*v;bf=f*(1-u)-.58*u;
   double up=Smooth((pull-.575)/.425);bz=Wave(bx,bf,WaveTime)*(1-up)+1.31*up+.85*Sin(up*PI);
   if(stage==Stage.Drift){hx=-.23;hf=-1.56;hz=1.32;}
   if(stage==Stage.Cast){
    double a=Clip((t-flight)/.90);
    hx=-.23+3.75*a;hf=-1.56+(aim+1.56)*a;
    hz=1.32*(1-a)+(Wave(hx,hf,WaveTime)-.09)*a+3.97*a*(1-a);
    if(a>=1)stage=Stage.Find;
   }
   if(stage==Stage.Find&&o.retrieve){
    hx-=h*1.83;hf+=( -1.43-hf)*h*.47;hz=Wave(hx,hf,WaveTime)-.05;
    // Swept crossing of the trailing surface line.
    if(prevX>=bx&&hx<=bx&&hf<=bf-.08&&hf>=bf-1.92){
     hit=t;stage=Stage.Hooked;gripX=hx;gripF=hf;
    }else if(hx<.12)stage=Stage.Drift;
   }
   if(stage==Stage.Hooked){
    if(o.retrieve)pull=Min(1,pull+h/3.38);
    hx=gripX*(1-u)-.22*u;hf=gripF*(1-u)-1.26*u;
    double q=Smooth((pull-.34)/.56);
    hz=(Wave(hx,hf,WaveTime)-.05)*(1-q)+1.24*q+.79*Sin(q*PI);
    if(pull>=1)stage=Stage.Rail;
   }
   prevX=hx;
   if(stage==Stage.Rail&&o.feed){feed=Min(1,feed+h/1.56);if(feed>=1)stage=Stage.InGroove;}
   if(stage==Stage.InGroove&&o.close){gate=Min(1,gate+h/.44);if(gate>=1)stage=Stage.Locked;}
   if(stage==Stage.Locked&&o.arm&&!stopped)stage=Stage.Lifting;
   if(stage==Stage.Lifting&&!stopped){rise=Min(1,rise+h/1.5);if(rise>=1)stage=Stage.Haul;}
   double a1=Smooth(rise);
   // Index the final traverse by remaining scope so an operator can pause underwater.
   double clock=Bottom==deck?t:19-(paid-7.19)/1.12;
   anchorX=.30+.46*a1+1.26*Smooth((clock-13.6)/4.5)+.085*Sin(1.35*clock);
   anchorZ=Bottom+1.64+1.58*a1+.22*Sin(1.37*clock+.4)+.055*Cos(2.05*clock);
   double ax=(anchorX-preX)/h,az=(anchorZ-preZ)/h;preX=anchorX;preZ=anchorZ;
   double drive=stage==Stage.Haul&&!stopped?Clip(o.drive,-.65,1):0;
   stalled=drive>0&&tension>=6900;
   double wish=drive>0?drive*1.12*haul*Clip((7000-tension)/2800):drive*1.12;
   rate+=Clip(wish-rate,-h*3.2,h*1.72);
   if(stopped||stage==Stage.Transfer)rate=0;
   paid=Clip(paid-h*rate,1.65,Bottom==deck?20:32);
   double dx=anchorX-eyeX,dz=anchorZ-eyeZ,d=Max(.001,Sqrt(dx*dx+dz*dz));
   stretch=d-paid;
   double sep=((ax-ex)*dx+(az-ez)*dz)/d+rate;
   tension=(int)stage>=(int)Stage.Haul&&stretch>0?Max(0,36500*stretch+1080*sep):0;
   work+=h*tension*rate;
   double xf=dx/d*tension-44*ex, zf=dz/d*tension-64*ez+14;
   double c=Cos(angle),s=Sin(angle);
   double fx=72-250*vx-130*vx*Abs(vx),fz=-400*9.81+690-410*vz*Abs(vz)-116*vz,torque=-225*w;
   for(int i=0;i<2;i++){
    double side=i==0?-1:1,rx=side*.98*c-.40*s,rz=side*.98*s+.40*c;
    double xx=eyeX-px-rx,zz=eyeZ-pz-rz,r=Max(.001,Sqrt(xx*xx+zz*zz));
    double speed=((ex-vx+w*rz)*xx+(ez-vz-w*rx)*zz)/r;
    double rest=i==0?1.118:1.157;
    double leg=r>rest?Max(0,98000*(r-rest)+1080*speed):0;
    if(i==0)legL=leg;else legR=leg;
    double xxF=leg*xx/r,zzF=leg*zz/r;
    xf-=xxF;zf-=zzF;fx+=xxF;fz+=zzF;torque+=rx*zzF-rz*xxF;
    rx=side*1.03*c+.45*s;rz=side*1.03*s-.45*c;
    double y=pz+rz,uz=vz+w*rx,ux=vx-w*rz;
    double normal=y<0?Max(0,-425000*y-9600*uz):0;
    double friction=Clip(-22000*ux,-normal*.65,normal*.65);
    double resistance=0;
    if(i==0&&!brokenL||i==1&&!brokenR){
     double force=i==0?360:1770;
     double bound=Clip((y+.004)*130000+uz*1200,0,force);
     resistance=bound;
     if(i==0){if(y>.045){brokenL=true;liftL=t;}}
     else if(y>.091){brokenR=true;liftR=t;}
    }
    fz+=normal-resistance;fx+=friction;torque+=rx*(normal-resistance)-rz*friction;
   }
   ex+=h*xf/18;ez+=h*zf/18;eyeX+=ex*h;eyeZ+=ez*h;
   vx+=h*fx/400;vz+=h*fz/400;w+=h*torque/202;
   px+=h*vx;pz+=h*vz;angle+=h*w;
   if(brokenL&&brokenR&&breakout<0)breakout=t;
   if(pz>1.46&&clear<0)clear=t;
   if(stage==Stage.Haul&&pz>Bottom-3.95){stage=Stage.Transfer;rate=0;}
  }
 }
}

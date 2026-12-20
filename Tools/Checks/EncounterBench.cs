using System;
using System.IO;
using System.Numerics;
using Minnow;
using static System.MathF;
using V=System.Numerics.Vector3;

static partial class OceanBench
{
    // NDBC 46061, 2026-11-27 02:40 and 12-03 12:40 UTC. Relative directions,
    // spread, phases and sidebands follow the game study, not a measured trace.
    sealed class RecordSea {

      public struct Part { public float kx,kz,w,phase,amp; }
      readonly Part[] bands=new Part[18];
      public RecordSea(int weather,int seed,float from){
        var rng=new Random(seed);
        void Add(int j,float height,float period,float angle,float spread,float width){
          for(int i=-4;i<=4;i++){
            float theta=(angle+(float)(rng.NextDouble()*2-1)*spread)/deg;
            float freq=2*PI/period*(1+i*width);
            float k=freq*freq/9.81f;
            bands[j+i+4]=new Part{kx=k*Sin(theta),kz=k*Cos(theta),w=freq,phase=(float)(rng.NextDouble()*2*PI),amp=height*Sqrt(2)/12};
          }
        }
        if(weather==0){Add(0,2,13.8f,from,12,.037f);Add(9,.3f,4,from+22.5f,27,.06f);}
        else {Add(0,1.8f,5,from,27,.06f);Add(9,.7f,10.8f,from-22.5f,12,.037f);}
      }

      public float At(V p,float t){
        float h=0;
        foreach(var b in bands)h+=b.amp*Sin(b.kx*p.X+b.kz*p.Z+b.w*t+b.phase);
        return h;
      }
    }
    static void Encounters(TextWriter csv)
    {
        var e=new SeaEncounter();
        var f=new Frame(V.UnitY*.8f,Quaternion.Identity,V.UnitZ*4,V.Zero,V.Zero);
        void Tick(float height,float slope=0,float twist=0,int epoch=0,bool valid=true)
        {
            for(int i=0;i<12;i++)
            {
                var p=Hydro.Sample(i);
                e.Read(i,height+p.Z*slope+p.X*p.Z*twist);
            }
            e.Step(f,V.UnitZ,4,1,.5f,epoch,valid);
            Require(e.Slam>=0 && e.Slam<=3.6f && Abs(e.Surge)<2.1f &&
                Abs(e.Stern)<=.52f && e.Rudder>=.54f && e.Rudder<=1,"Encounter bounds");
        }
        for(int n=0;n<100;n++)Tick(0);
        Require(e.Slam==0 && e.Surge==0 && e.Stern==0 && e.Rudder==1,"Calm bias");
        for(int n=0;n<10;n++)Tick(-.9f);
        Tick(-.6f);
        Require(e.Strike && e.Slam>0 && e.Surge<0 && e.Arm==0,"Bow landing");
        float impulse=e.Slam*dt;
        for(int n=0;n<80;n++){Tick(-.55f+.025f*Sin(n));impulse+=e.Slam*dt;Require(!e.Strike,"Wet chatter");}
        Require(impulse>0 && impulse<.253f && e.Slam==0,"Unbounded impulse");
        for(int n=0;n<10;n++)Tick(-.9f);
        Tick(-.6f,epoch:1);
        Require(!e.Strike && e.Slam==0,"Cut landing");
        for(int n=0;n<10;n++)Tick(-.9f);
        Tick(0,valid:false);
        Tick(0);
        Require(!e.Strike && e.Slam==0 && e.Rudder==1,"Projection recovery");
        for(int n=0;n<100;n++)
        {
            var moving=new Frame(f.Origin+V.UnitZ*(n*dt*4),f.Rotation,f.Velocity,V.Zero,V.Zero);
            for(int j=0;j<12;j++)e.Read(j,-moving.World(Hydro.Sample(j)).Z*.12f);
            e.Step(moving,V.UnitZ,4,1,1,0,true);
        }
        Require(e.Following==0 && e.Surge==0,"Travel through a stationary slope");
        e.Read(9,float.NaN);
        e.Step(f,V.UnitZ,4,1,1,0,true);
        Require(!e.Strike && e.Slam==0 && e.Stern==0,"Invalid water");
        float Twist(float side,float direction)
        {
            e.Clear();
            float sum=0;
            for(int n=0;n<400;n++)
            {
                float phase=1.4f*n*dt;
                Tick(.6f*Sin(phase),direction*.12f*Cos(phase),side*.02f);
                sum+=e.Stern;
            }
            return sum;
        }
        float port=Twist(-1,-1),starboard=Twist(1,-1),head=Twist(1,1);
        Require(starboard>5 && Abs(port+starboard)<.001f && head==0,"Directional stern pressure");
        float lo=2,hi=0,last=0,shortLast=0;
        for(int n=0;n<15000;n++)
        {
            SeaEncounter.Groups(n*dt,2,out float a,out float b);
            Require(a>.82f && a<1.13f && b>.73f && b<1.2f,"Group envelope");
            if(n>0)Require(Abs(a-last)<.002f && Abs(b-shortLast)<.004f,"Band discontinuity");
            lo=Min(a,lo);hi=Max(a,hi);last=a;shortLast=b;
        }
        Require(hi-lo>.2f,"Missing lulls");
        csv.WriteLine("sea,from_deg,seed,mode,mean_kn,sd_kn,pitch_rms_deg,roll_rms_deg,peak_slam_mps2,strikes,follow_mean,peak_yaw_deg_per_s,min_rudder");
        int hits=0;
        foreach(int sea in new[]{0,1})
        foreach(int angle in new[]{0,45,90,135,180})
        foreach(bool revised in new[]{false,true})
        {
            double avg=0,sd=0,roll=0,pitch=0,follow=0,yaw=0;
            int strikes=0;
            for(int seed=160;seed<164;seed++)
            {
                var m=new Model(0){velocity=V.UnitZ*(8/knots)};
                m.Sea.Record=new RecordSea(sea,seed,angle).At;
                if(revised)m.Encounter=new SeaEncounter();
                double v=0,v2=0,r=0,p=0,following=0;
                float rudder=1,peak=0,turn=0;
                int events=0;
                const int steps=6000;
                for(int n=-500;n<steps;n++)
                {
                    float previous=m.yaw;
                    m.Step(.34f,0,.2f);
                    if(n<0)continue;
                    float k=m.surge*knots;
                    v+=k;v2+=k*k;r+=m.roll*m.roll;p+=m.pitch*m.pitch;
                    turn=Max(turn,Abs(m.yaw-previous)*deg/dt);
                    if(!revised)continue;
                    var response=m.Encounter;
                    if(response.Strike)events++;
                    peak=Max(peak,response.Slam);
                    following+=response.Following;
                    rudder=Min(rudder,response.Rudder);
                }
                double speed=v/steps,spread=Math.Sqrt(Math.Max(0,v2/steps-speed*speed));
                double pr=Math.Sqrt(p/steps)*deg,rr=Math.Sqrt(r/steps)*deg;
                Require(speed>6 && speed<10 && rr<18 && pr<16 && turn<15,"Sea trial outside limits");
                csv.WriteLine(FormattableString.Invariant($"{sea},{angle},{seed},{(revised?1:0)},{speed:F4},{spread:F4},{pr:F4},{rr:F4},{peak:F4},{events},{following/steps:F4},{turn:F4},{rudder:F4}"));
                avg+=speed/4;sd+=spread/4;roll+=rr/4;pitch+=pr/4;strikes+=events;
                follow+=following/steps/4;yaw+=turn/4;
            }
            if(sea==1 && angle==0 && revised)hits=strikes;
            if(sea==1 && angle==180 && revised)Require(follow>.45 && sd>.08,"No following response");
            if(angle==0)Require(follow<.12,"Reversed direction");
            Console.WriteLine($"Encounter {sea} {angle,3} {(revised?"new":"old")} kn {avg:F3} sd {sd:F3} pitch {pitch:F2} roll {roll:F2} strikes {strikes} follow {follow:F2} yaw {yaw:F2}");
        }
        Require(hits>0,"No bow impacts in steep head sea");
        Console.WriteLine("PASS  80 paired-seed encounter runs, directional forces, impact, cuts and groups");
    }
}

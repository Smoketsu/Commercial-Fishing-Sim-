using System;
using System.IO;
using System.Numerics;
using Minnow;
using static System.MathF;
using V=System.Numerics.Vector3;

// Reduced 50 Hz dynamics. Angles in radians, water in metres. No collision solver,
// GPU readback, actual Phillips spectrum or invented mapping from HDRP wind to waves.
static partial class OceanBench
{
    const float dt=.02f, knots=1.94384f, deg=180/PI;
    static void Require(bool ok,string what) {if(!ok) throw new Exception(what);}
    public sealed class Waves : ISea
    {
        public float Time,Amplitude=1,Course;
        public Func<V,float,float> Record;
        public float Height(V p)=>At(p,Time);
        public float At(V p,float t)
        {
            if(Record!=null)return Record(p,t);
            float Wave(float k,float a)=>Sin(k*(p.X*Sin(a)+p.Z*Cos(a))+Sqrt(9.81f*k)*t);
            return Amplitude*(.58f*Wave(.156f,Course)+.32f*Wave(.231f,Course+.19f)
                +.21f*Wave(.49f,Course-.68f)+.086f*Wave(.91f,Course+.52f));
        }
    }

    sealed class Model
    {
        public readonly Waves Sea=new Waves();
        public SeaEncounter Encounter;
        public bool Pivot;                    // The lines hold the model's origin, as in Unity, so rolling moves her. Otherwise her centre of mass.
        readonly V centre;
        readonly float mass;
        readonly bool hold,slow;
        public V position,velocity;
        public float yaw,pitch,roll,surge,wet,prop;
        float dp,dr,dy,wetProp=1;
        public Frame Pose
        {
            get
            {
                var q=Quaternion.CreateFromYawPitchRoll(yaw,pitch,roll);
                V angular=V.Transform(new V(dp,0,dr),Quaternion.CreateFromAxisAngle(V.UnitY,yaw))+V.UnitY*dy;
                return new Frame(position-V.Transform(centre,q),q,velocity,angular,position);
            }
        }
        public Model(int load)
        {
            int side=Abs(load)==1?load:0;
            var water=new Bilge{Left=load==-2?3000:0,Right=load==2?3000:0};
            slow=water.Slow;hold=load==3;
            float ballast=750*Abs(side);
            mass=6400+ballast+10*water.Points;
            centre=Hydro.LoadedCentre(Hydro.Centre(6400,ballast,side),6400+ballast,water,10);
            position=centre+V.UnitY*.8f;
        }
        public void Strike()
        {
            // East-origin impulse applied above the centre of mass. Resolve
            // its world +Z torque onto pitch and roll at the actual heading.
            velocity.X-=.8f;
            dp-=Sin(yaw)*.8f*1.15f/10.7f;
            dr+=Cos(yaw)*.8f*1.15f/2.5f;
        }
        public void Step(float throttle,float rudder,float boost,float relative=0,bool tied=false,float scale=1)
        {
            var f=Pose;
            V fw=new V(Sin(yaw),0,Cos(yaw)),right=V.Cross(V.UnitY,fw);
            float force=0,tx=0,tz=0;
            void Add(float lift,V arm)
            {
                force+=lift;
                tx-=lift*V.Dot(arm,fw);
                tz+=lift*V.Dot(arm,right);
            }
            for(int j=0;j<12;j++)
            {
                V p=f.World(Hydro.Sample(j));
                float h=Sea.Height(p);
                Encounter?.Read(j,h);
                // Same world point at both times, an optimistic estimate without readback jitter.
                float rate=relative==0 ? 0 : Math.Clamp((h-Sea.At(p,Sea.Time-dt))/dt,-1,1);
                Add(Hydro.Lift(h-p.Y,f.At(p).Y-relative*rate,6400,.68f,4.6f),p-position);
            }
            wet=Math.Clamp(force/(mass*6),0,1);
            if(hold) for(int i=0;i<6;i++) Add(-5.4f*9.81f,f.World(Deck.Pad(i))-position);
            var stern=f.World(new V(0,-1.28f,-5.5f));
            prop=Math.Clamp((Sea.Height(stern)-stern.Y)/.32f,0,1);
            surge=V.Dot(velocity,fw);
            wetProp+=Math.Clamp(prop-wetProp,-5*dt,5*dt);
            if(Encounter!=null)
            {
                Encounter.Step(f,fw,surge,wet,wetProp,0,true);
                if(Encounter.Slam>0)Add(mass*Encounter.Slam,f.World(new V(Encounter.Arm,-1.48f,Hydro.Sample(10).Z))-position);
            }
            float heel=Acos(Math.Clamp(f.Direction(V.UnitY).Y,-1,1))*deg;
            float restore=mass*Math.Clamp((heel-23)*3,0,50);
            dp=(dp+dt*(tx-restore*Sin(pitch))/(mass*10.7f))*.988f;
            dr=(dr+dt*(tz-restore*Sin(roll))/(mass*2.5f))*.988f;
            pitch+=dt*dp;roll+=dt*dr;
            float sway=V.Dot(velocity,right);
            float thrust=13900*scale*throttle*wet*(slow?.55f:1)*Hydro.DriveFactor(throttle,surge,boost)
                *(boost>0?.35f+.65f*wetProp:1);
            float steer=950*rudder*Hydro.RudderFlow(surge,throttle)*wet;
            if(Encounter!=null)steer=steer*Encounter.Rudder-mass*Encounter.Stern;
            dy=(dy+dt*(4.75f*steer/mass-(tied?34:6)*dy)/11.9f)*.988f;
            yaw+=dy*dt;
            V acceleration=fw*(thrust/mass+Hydro.Drag(surge))
                -right*(steer/mass+sway*(1.3f+.4f*Abs(sway)))+V.UnitY*(force/mass-9.81f);
            if(Encounter!=null)acceleration+=fw*Encounter.Surge;
            if(tied) acceleration-=Fishery.Flat(Pivot?f.Origin:position-centre)*3+Fishery.Flat(velocity)*4;
            velocity+=dt*acceleration;
            position+=dt*velocity;
            Sea.Time+=dt;
            Require(heel<60 && Abs(position.Y)<3,"Hull diverged");
        }
    }

    // The Tin Minnow at anchor, as Vessel.HoldLines keeps her. Tuna bait washes away above TunaRig.Calm knots, so waves alone must stay below it.
    // sea: 0 and 1 are the two measured seas, 2 and up the made-up swell. angle: degrees the waves come from.
    // peak: fastest she moved in one sea, knots. over: ticks above the limit in all of them. knock: a rogue wave hits her every 20 seconds.
    public static void Anchored()
    {
        foreach(bool knock in new[]{false,true})
        for(int sea=0;sea<5;sea++)
        {
            float peak=0;int over=0,ticks=0;
            foreach(int load in new[]{0,1,3,2})
            for(int angle=0;angle<360;angle+=45)
            {
                var m=new Model(load){Encounter=new SeaEncounter(),Pivot=true};
                if(sea<2)m.Sea.Record=new RecordSea(sea,160+angle,angle).At;
                else {m.Sea.Amplitude=new[]{.82f,1.6f,2}[sea-2];m.Sea.Course=angle/deg;}
                for(int n=-500;n<6000;n++)
                {
                    if(knock && n>=0 && n%1000==0)m.Strike();
                    m.Step(0,0,0,0,true);
                    if(n<0)continue;
                    float k=Harbor.Speed(m.Pose);
                    peak=Max(peak,k);ticks++;if(k>TunaRig.Calm)over++;
                }
            }
            Console.WriteLine($"Anchored sea {sea} {(knock?"rogue waves":"waves only ")} peak {peak:F2} kn, over the bait limit {100f*over/ticks:F2}%");
            Require(knock?over<ticks*.05f:peak<TunaRig.Calm,"Waves wash the tuna bait away at anchor");
        }
    }

    static void Trials(TextWriter csv)
    {
        csv.WriteLine("load,drive,control,throttle,t5_s,t10_s,kn30,coast_m,matched10_coast_m,matched10_S_m,diameter_m,cut_turn_m");
        foreach(float mass in new[]{6400,7150})
        foreach(string drive in new[]{"stock","launch","cruise","flat20"})
        foreach(bool step in new[]{false,true})
        foreach(float lever in new[]{1,.85f})
        {
            float Force(float v,float gas)=>13900*gas/mass*(drive=="flat20"?1.2f:
                drive=="cruise"?1.27f:Hydro.DriveFactor(gas,v,drive=="launch"?.2f:0));
            float v=0,t5=0,t10=0;
            for(int i=1;i<=1500;i++)
            {
                float gas=step?lever:Min(lever,i*dt*.54f);
                v+=dt*(Force(v,gas)+Hydro.Drag(v));
                if(t5==0 && v*knots>=5)t5=i*dt;
                if(t10==0 && v*knots>=10)t10=i*dt;
            }
            float Stop(float speed,float gas)
            {
                float dist=0;
                while(speed*knots>=2)
                {
                    gas=Max(0,gas-.54f*dt);
                    speed+=dt*(Force(speed,gas)+Hydro.Drag(speed));
                    dist+=dt*speed;
                }
                return dist;
            }
            float Turn(bool cut)
            {
                var m=new Model(mass==6400?0:1);
                m.Sea.Amplitude=0;
                m.velocity.Z=10/knots;
                for(int i=0;i<3000 && m.yaw<PI;i++)
                {
                    m.Step(cut && i>=120?0:lever,1,drive=="launch"?.2f:0,
                        scale:drive=="flat20"?1.2f:drive=="cruise"?1.27f:1);
                    if(cut && i>=120 && m.surge*knots<2) break;
                }
                return cut?Fishery.Flat(m.position).Length():m.position.X;
            }
            var row=FormattableString.Invariant($"{mass},{drive},{(step?"step":"W")},{lever},{t5:F2},{t10:F2},{v*knots:F2},{Stop(v,0):F2},{Stop(10/knots,0):F2},{Stop(10/knots,lever):F2},{Turn(false):F2},{Turn(true):F2}");
            csv.WriteLine(row);
            if(!step && mass==6400)Console.WriteLine(row);
        }
    }

    public static void Run()
    {
        var folder=Environment.GetEnvironmentVariable("MINNOW_OCEAN");
        TextWriter Output(string file)=>folder==null?TextWriter.Null:new StreamWriter(Path.Combine(folder,file+".csv"));
        Anchored();
        WakeTrials();
        using(var encounters=Output("encounters"))Encounters(encounters);
        Maneuvers();
        ContactCourse();
        Breakers(folder);
        Routes(folder);
        if(folder!=null)Capture(folder);
        using(var drive=Output("drive"))Trials(drive);
        using var csv=Output("seas");
        csv.WriteLine("amplitude_m,heading_deg,load,lever,case,deck_above_mean_m,heave_range_m,pitch_rms_deg,pitch_peak_deg,roll_rms_deg,roll_peak_deg,list_deg,speed_kn,prop_dry_ticks,rail_wet_ticks,settle_s,drift_m,projection_failures");
        int cases=0;
        foreach(float wave in new[]{.14f,.4f,.82f,1.60f})
        foreach(int heading in new[]{0,45,90,180})
        foreach(int load in new[]{0,-1,1,3,-2,2})
        foreach(float lever in new[]{0,.18f,.85f,-.45f})
        foreach(string variant in new[]{"stock","launch","relative"})
        {
            var m=new Model(load);
            m.Sea.Amplitude=wave;m.Sea.Course=heading/deg;
            float low=10,high=-10,p2=0,r2=0,y=0,p=0,r=0,list=0,u=0;
            int dry=0,rail=0;
            const int count=1500;
            for(int i=-500;i<count;i++)
            {
                m.Step(lever,0,variant=="stock"?0:.2f,variant=="relative"?.55f:0);
                if(i<0)continue;
                var f=m.Pose;
                low=Min(low,f.Origin.Y);high=Max(high,f.Origin.Y);y+=f.Origin.Y;
                p2+=m.pitch*m.pitch;r2+=m.roll*m.roll;list+=m.roll;u+=m.surge;
                p=Max(p,Abs(m.pitch));r=Max(r,Abs(m.roll));
                if(m.prop==0)dry++;
                V a=f.World(new V(-2.3f,0,-4)),b=f.World(new V(2.3f,0,-4));
                if(m.Sea.Height(a)>a.Y||m.Sea.Height(b)>b.Y)rail++;
            }
            float drift=Fishery.Flat(m.Pose.Origin).Length();
            if(lever==0 && wave==.4f && heading==90 && load!=0 && load!=3)
                Require(list*load<0,"Load listed to wrong side");
            m.Sea.Amplitude=0;
            var poses=new V[500];
            for(int i=0;i<poses.Length;i++)
            {
                m.Step(0,0,0);
                poses[i]=new V(m.pitch*deg,m.roll*deg,m.Pose.Origin.Y*10);
            }
            float settle=0;
            for(int i=0;i<poses.Length;i++)if(V.Distance(poses[i],poses[^1])>.2f) settle=(i+1)*dt;
            Require(settle<9 && (lever!=0 || drift<.25f),"Settling or drift");
            csv.WriteLine(FormattableString.Invariant($"{wave},{heading},{load},{lever},{variant},{y/count:F4},{high-low:F4},{Sqrt(p2/count)*deg:F3},{p*deg:F3},{Sqrt(r2/count)*deg:F3},{r*deg:F3},{list/count*deg:F3},{u/count*knots:F3},{dry},{rail},{settle:F2},{drift:F3},NA"));
            cases++;
        }
        var tied=new Model(0);
        tied.Sea.Amplitude=.55f;tied.velocity.X=.8f;
        for(int i=0;i<1000;i++)tied.Step(0,0,0,0,true);
        Require(Fishery.Flat(tied.position).Length()<.01f,"Mooring failed");
        Console.WriteLine($"PASS  {cases} reduced sea runs + mooring and 32 drive comparisons");
    }
}

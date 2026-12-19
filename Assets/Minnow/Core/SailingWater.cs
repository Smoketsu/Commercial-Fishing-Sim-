using System;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    // Display-space only. Never submit any of these points to the solver.
    public sealed class SailingWater
    {
        public struct Patch
        {
            public V Position,Forward;
            public float Width,Length,Foam,Lift,Seed;
        }
        public struct Drop { public V Position,Velocity; public float Age,Life,Size; }
        struct Station { public V Point,Forward; public float Time,Power,Wash,Seed,Turn; }
        public const int Capacity=56;
        readonly Station[] history=new Station[Capacity];
        public readonly Patch[] Patches=new Patch[Capacity*3+16];
        public readonly Drop[] Spray=new Drop[256];
        readonly float[] depth=new float[2],cool=new float[2],carry=new float[2];
        readonly bool[] primed=new bool[2];
        public float Stem=6.18f,Transom=5.5f,Beam=2.3f,PropDepth=1.28f,SprayScale=1;
        public V Wind=new V(.5f,0,.85f);
        public int Count,Stations,Drops;
        public float Wash,Speed,Slap,Hiss,Lap;
        public int ImpactSide;
        int epoch,head,serial;
        bool ready,tracking;
        float time;
        V last,origin;
        uint noise=3217;
        float Rand(){noise=unchecked(noise*1664525+1013904223);return (noise>>8)/16777216f;}
        static float Sat(float a)=>Math.Clamp(a,0,1);
        // Transport only the part of a crest that actually clears the raised
        // forepeak. The three columns are port, stem and starboard. Sample the
        // native surface without deformation, so our bow wave cannot feed back.
        public const int Rows=31,Columns=51;
        public struct Breaker { public V Position; public float Opacity; }
        public readonly Breaker[] Sheet=new Breaker[Rows*Columns];
        public readonly Drop[] Spindrift=new Drop[384];
        readonly V[] water=new V[Rows];
        public int Flecks {get;private set;}
        public readonly WetGlass Glass=new WetGlass();
        V GlassFlux;
        public float Overwash {get;private set;}
        // Draw-only depression under the sealed wheelhouse. No gameplay
        // sampler includes these local deformations. Do not hide the forepeak.
        public const float CabinZ=2.62f,CabinWidth=4.12f,CabinLength=5.28f;
        public float Shelter {get;private set;}
        void Cabin(Frame hull,ISea sea,float severity)
        {
            Shelter=0;
            if(severity<=.5f)return;
            for(int i=0;i<6;i++)
            {
                V p=hull.World(new V(i%2==0?-1.28f:1.28f,.12f,1.05f+1.62f*(i/2)));
                float y=sea.Height(p);
                if(!float.IsNaN(y))Shelter=Max(Shelter,y-p.Y);
            }
            Shelter=Min(2.1f,Shelter*1.23f);
        }
        public float Lip=7.36f,LipHeight=.95f;
        bool validLip;
        float mist;
        void Drain()
        {
            Array.Clear(water,0,Rows);
            GlassFlux=V.Zero;validLip=false;Overwash=mist=0;Flecks=0;
        }
        void Forepeak(Frame hull,ISea sea,float now,float dt,float severity)
        {
            if(dt<=0 || dt>.12f || severity<=.5f || SprayScale<=0)
            {
                if(validLip || Flecks>0)Drain();
                return;
            }
            float width=Beam*.63f;
            float Probe(int side)
            {
                V p=hull.World(new V(side*width,LipHeight-.04f*Abs(side),Lip-.69f*Abs(side)));
                return sea.Height(p)-p.Y;
            }
            V level=new V(Probe(-1),Probe(0),Probe(1));
            if(float.IsNaN(level.X+level.Y+level.Z)){Drain();return;}
            float scale=Sat((severity-.5f)*3);
            V head=V.Min(new V(1.25f),V.Max(V.Zero,level))*scale;
            if(!validLip){validLip=true;return;}
            float flow=2.9f+.49f*Math.Clamp(Speed,0,7);
            float shift=dt*flow*(Rows-1)/2.5f;
            Overwash=0;
            // Walk aft to forward so the source rows still hold the previous frame.
            for(int row=Rows-1;row>=0;row--)
            {
                float a=row-shift;
                int k=Math.Max(0,(int)a);
                V h=a<=0 ? V.Lerp(head,water[0],row/shift)
                    : V.Lerp(water[k],water[Math.Min(Rows-1,k+1)],a-k);
                water[row]=h;
                Overwash=Max(Overwash,Max(h.X,Max(h.Y,h.Z))*(1-row/(float)(Rows-1)));
            }
            for(int i=Flecks-1;i>=0;i--)
            {
                ref var d=ref Spindrift[i];
                d.Age+=dt;
                d.Velocity+=(Wind*2.3f-V.UnitY*9.81f)*dt;
                d.Position+=d.Velocity*dt;
                V local=hull.Local(d.Position);
                if(d.Age>=d.Life || local.Z<Lip-2.56f || local.Y<.35f)
                    Spindrift[i]=Spindrift[--Flecks];
            }
            // Only water that has travelled aft on the raised deck can reach the glass.
            GlassFlux=water[(Rows-1)*4/5];
            if(Overwash<.002f){GlassFlux=V.Zero;Overwash=0;return;}
            V right=hull.Direction(V.UnitX),forward=hull.Direction(V.UnitZ);
            for(int row=0;row<Rows;row++)
            {
                V h=water[row];
                float v=row/(float)(Rows-1);
                float arc=4*v*(1-v);
                for(int col=0;col<Columns;col++)
                {
                    float u=2f*col/(Columns-1)-1,edge=Abs(u);
                    float height=h.Y*(1-edge)+(u<0?h.X:h.Z)*edge;
                    float froth=Sat(height*4);
                    float churn=Sin(15*u+13*v-11*now)+.55f*Sin(29*u-21*v+15*now);
                    float x=u*(width+.30f*v*Beam)+.07f*churn*arc;
                    float z=Lip-2.5f*v-.69f*u*u*(1-v);
                    float y=LipHeight-.04f*u*u-.13f*v+height*(1-.47f*v)
                        +froth*(.04f+arc*(.42f+.111f*churn)+.028f*churn);
                    V p=hull.World(new V(x,y,z));
                    float alpha=froth*Sat((1-v)*5)*Sat((1-edge)*9);
                    Sheet[row*Columns+col]=new Breaker{Position=p,Opacity=alpha};
                    // Break off the leading edge. Initial velocity is relative
                    // to the moving contact, then the drops fly in world space.
                    if(alpha<=0 || row==0 || Flecks>=Spindrift.Length)continue;
                    mist+=alpha*dt*SprayScale*(2.08f+.76f*churn);
                    if(mist<1)continue;
                    mist-=1;
                    Spindrift[Flecks++]=new Drop{Position=p,
                        Velocity=hull.At(p)-forward*(1+4*Rand())+right*(u*3+Rand()*3-1.5f)
                            +V.UnitY*(.7f+Rand()*3.6f),
                        Life=.24f+.42f*Rand(),Size=.008f+.042f*Rand()};
                }
            }
        }
        public void Clear()
        {
            Glass.Clear();Drain();Shelter=0;
            Count=Stations=Drops=head=serial=0;
            Wash=Speed=Slap=Hiss=Lap=0;
            ready=tracking=false;
            for(int i=0;i<2;i++){primed[i]=false;cool[i]=carry[i]=0;}
        }
        void Stamp(V p,V forward,float width,float length,float foam,float lift,float seed)
        {
            if(foam<.006f && lift<.005f)return;
            Patches[Count++]=new Patch{Position=p,Forward=forward,Width=width,Length=length,
                Foam=Sat(foam),Lift=lift,Seed=seed};
        }
        // The supplied sea returns NaN for missing display queries. Never make
        // a splash or an immersion derivative from a sea-level fallback.
        public void Step(Frame hull,ISea sea,float now,int generation,float throttle,float severity)
        {
            float dt=now-time;
            if(!ready || epoch!=generation || dt<-.08f || dt>.32f || V.DistanceSquared(origin,hull.Origin)>16)
            {
                Clear();ready=true;epoch=generation;dt=0;
            }
            else if(dt<=0){Slap=0;return;}
            origin=hull.Origin;time=now;
            Count=0;Hiss=Lap=Slap=0;
            V fw=V.Normalize(Fishery.Flat(hull.Direction(V.UnitZ)));
            V side=V.Cross(V.UnitY,fw);
            Speed=V.Dot(hull.Velocity,fw);
            Cabin(hull,sea,severity);
            Forepeak(hull,sea,now,dt,severity);
            if(SprayScale<=0)Glass.Clear();
            else Glass.Step(dt,GlassFlux,-hull.Direction(V.UnitX).Y);
            float ahead=Sat((Speed-.25f)/6.5f);
            float drive=Sat((Abs(Speed)-.25f)/6.5f);
            for(int i=Drops-1;i>=0;i--)
            {
                ref var d=ref Spray[i];
                d.Age+=dt;
                if(d.Age>=d.Life){Spray[i]=Spray[--Drops];continue;}
                d.Velocity+=(Wind*(1.1f+severity*4)-V.UnitY*9.81f)*dt;
                d.Position+=d.Velocity*dt;
            }
            V prop=hull.World(new V(0,-PropDepth,-Transom));
            float h=sea.Height(prop);
            float wet=float.IsNaN(h)?0:Sat((h-prop.Y)/.32f);
            float target=throttle*wet;
            Wash+=(target-Wash)*(1-Exp(-dt*9));
            if(float.IsNaN(h))Wash=0;
            float churn=Abs(Wash);
            // Astern churn is deflected around the two transom corners.
            for(int i=0;i<4;i++)
            {
                float k=i/3f;
                V jet=Wash<0?fw:-fw;
                float spread=Wash<0?(i%2*2-1)*(Beam+.16f):.21f*Sin(now*5+i);
                V p=prop-fw*.35f+jet*(.2f+k*(Wash<0?1.75f:3.3f))+side*spread;
                Stamp(p,fw,1.2f+k*1.5f,1.8f,churn*(1-.57f*k),churn*(.042f+.022f*Sin(13*now+i)),i);
            }
            for(int i=0;i<2;i++)
            {
                int sign=i*2-1;
                V outboard=side*sign;
                // Follow the raked stem. At deck Y=-.8 the tip is at z=6.18,
                // with shoulders approximately 2.2 m off axis by z=5.35.
                V nose=hull.World(new V(sign*.29f*Beam,-.8f,Stem-.04f));
                float surface=sea.Height(nose);
                if(float.IsNaN(surface)){primed[i]=false;continue;}
                float rise=surface-nose.Y;
                V bow=hull.World(new V(sign*.76f*Beam,-.8f,Stem-.42f));
                float level=sea.Height(bow);
                if(float.IsNaN(level)){primed[i]=false;continue;}
                float immersion=level-bow.Y;
                float entry=primed[i] && dt>.0001f ? Math.Clamp((immersion-depth[i])/dt,-4,4):0;
                depth[i]=immersion;
                float plunge=Max(0,.72f*entry-.28f*hull.At(bow).Y);
                float contact=Sat((immersion+.49f)/.46f);
                float speed=Sat((V.Dot(fw,hull.At(bow))-.25f)/6.5f);
                float pressure=speed*contact*(1+Math.Clamp(sign*hull.Angular.Y*.75f,-.4f,.4f));
                Lap=Max(Lap,contact*Sat(.07f+Abs(entry)*.38f));
                Hiss=Max(Hiss,pressure);
                cool[i]-=dt;
                float hit=0;
                if(primed[i] && cool[i]<=0 && immersion>-.32f && immersion<.32f && plunge>.83f)
                {
                    hit=Sat((plunge-.75f)*.6f);
                    cool[i]=.46f;
                    if(hit>Slap){Slap=hit;ImpactSide=sign;}
                }
                primed[i]=true;
                float rake=Math.Clamp(rise,-.45f,.5f)*.69f;
                float stemWet=Sat((rise+.37f)/.38f);
                for(int j=0;j<5;j++)
                {
                    float k=j*.25f;
                    float x=Beam*(.13f+.92f*Min(1,k*2.2f))+k*k*(.25f+.85f*ahead);
                    float z=Stem+rake*(1-k)-k*k*4.3f-.16f*k;
                    V p=hull.World(new V(sign*x,-.8f,z));
                    float amount=j<2?speed*stemWet:pressure;
                    float lift=(.13f-.066f*k)*amount;
                    V tangent=V.Normalize(fw-outboard*(j<2?1.7f:.25f));
                    Stamp(p,tangent,.7f+k*.94f,1.88f+k*1.55f,amount*(.86f-.3f*k)+hit*.4f,lift,18*i+j);
                }
                carry[i]+=SprayScale*(dt*pressure*(8+29*ahead+plunge*28)+hit*46);
                int n=(int)carry[i];carry[i]-=n;
                for(int j=0;j<n && Drops<Spray.Length;j++)
                {
                    float up=.55f+Rand()*(1.6f*ahead+hit*3.9f);
                    V start=bow+outboard*(.37f+Rand()*.34f)+fw*(rake*.53f-Rand()*.35f);
                    start.Y=level+.07f;
                    Spray[Drops++]=new Drop{Position=start,Velocity=hull.At(bow)*.48f+
                        outboard*(1.3f+Rand()*2.4f)+V.UnitY*up,Age=0,
                        Life=.16f+up*.13f,Size=.016f+.057f*Rand()};
                }
            }
            // Leave stations where the transom actually travelled, independent of heading changes.
            V tail=Fishery.Flat(prop);
            if(drive<=0 || wet<=0 || float.IsNaN(h)) tracking=false;
            else
            {
                if(!tracking){last=tail;tracking=true;Record(tail,now);}
                float distance=V.Distance(last,tail);
                while(distance>=1.05f)
                {
                    last+=(tail-last)*(1.05f/distance);
                    distance=V.Distance(last,tail);
                    Record(last,now-Min(dt,distance/Max(.25f,Abs(Speed))));
                }
            }
            void Record(V point,float stamp)
            {
                history[head]=new Station{Point=point,Forward=fw,Time=stamp,Power=drive,
                    Wash=churn,Seed=serial++%997,Turn=hull.Angular.Y};
                head=(head+1)%Capacity;Stations=Math.Min(Stations+1,Capacity);
            }
            for(int j=0;j<Stations;j++)
            {
                var a=history[(head-1-j+Capacity)%Capacity];
                float age=now-a.Time;
                if(age>=8){Stations=j;break;}
                float fade=Sat(1-age/8);
                float intensity=a.Power*fade*(.75f+.23f*Cos(a.Seed*2.4f+age*1.3f));
                V axis=V.Cross(V.UnitY,a.Forward);
                V center=a.Point+Wind*(.055f*age);
                // Bubbles break up with age, the wash outlives the engine effort.
                Stamp(center,a.Forward,1.65f+age*.6f,2.5f,intensity*(.26f+.62f*a.Wash)*fade,0,a.Seed);
                for(int s=-1;s<=1;s+=2)
                {
                    float spread=Beam+age*(.54f+.95f*a.Power)+.2f*Sin(a.Seed+age);
                    Stamp(center+axis*(s*spread),V.Normalize(a.Forward-axis*(s*.22f)),1+age*.41f,2.5f,
                        intensity*(.66f+.39f*s*a.Turn),.042f*intensity*fade,a.Seed+s*17);
                }
            }
        }
    }
}

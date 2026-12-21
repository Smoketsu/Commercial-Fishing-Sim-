using System;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    // Display-space only. Never submit any of these points to the solver.
    public sealed partial class SailingWater
    {
        public struct Patch
        {
            public V Position,Forward;
            public float Width,Length,Foam,Lift,Seed;
            // Lane zero is an isolated hull patch. A joined row follows the
            // same lane three entries earlier (wash, port, starboard).
            public int Lane;
            public float Age;
            public bool Join,Jet;
        }
        public struct Drop { public V Position,Velocity; public float Age,Life,Size,Strength; public bool Fan; public int Seed; }
        struct Station { public V Point,Forward; public float Time,Power,Wash,Turn; public int Id; public bool Start; }
        public const int Capacity=224;
        public float Lifetime=24;
        const float Spacing=1.05f;
        readonly Station[] history=new Station[Capacity];
        public readonly Patch[] Patches=new Patch[Capacity*3+28];
        public readonly Drop[] Spray=new Drop[256];
        readonly float[] depth=new float[2],cool=new float[2],carry=new float[2];
        readonly bool[] primed=new bool[2];
        public float Stem=6.18f,Transom=5.5f,Beam=2.3f,PropDepth=1.28f,SprayScale=1;
        public V Wind=new V(.5f,0,.85f);
        public int Count,Stations,Drops;
        public float Wash,Speed,Slap,Hiss,Lap;
        public float BrakeFoam {get;private set;}
        public int ImpactSide;
        int epoch,head,serial;
        bool ready,tracking,astern;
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
            Glass.Clear();Drain();ResetContact();Shelter=0;
            Count=Stations=Drops=head=serial=0;
            BrakeFoam=Wash=Speed=Slap=Hiss=Lap=0;
            ready=tracking=false;
            for(int i=0;i<2;i++){primed[i]=false;cool[i]=carry[i]=0;}
        }
        void Stamp(V p,V forward,float width,float length,float foam,float lift,float seed,bool jet=false)
        {
            if(foam<.006f && lift<.005f)return;
            Patches[Count++]=new Patch{Position=p,Forward=forward,Width=width,Length=length,
                Foam=Sat(foam),Lift=lift,Seed=seed,Jet=jet};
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
            Flow=(Flow+dt*Max(0,Speed))%4096;
            Array.Clear(ValidRib,0,ValidRib.Length);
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
                V acceleration=Wind*(1.1f+severity*4)-V.UnitY*9.81f;
                d.Position+=(d.Velocity+acceleration*(.5f*dt))*dt;
                d.Velocity+=acceleration*dt;
            }
            V prop=hull.World(new V(0,-PropDepth,-Transom));
            float h=sea.Height(prop);
            float wet=float.IsNaN(h)?0:Sat((h-prop.Y)/.32f);
            float target=throttle*wet;
            Wash+=(target-Wash)*(1-Exp(-dt*9));
            if(float.IsNaN(h))Wash=0;
            float churn=Abs(Wash);
            // As headway dies the speed-driven trail fades, but a reversing
            // prop is still churning water. Divert some of the four corner
            // patches' foam into a short boil clear of the transom. No extra
            // displacement or historic station. Fade it out under sternway.
            float load=churn*(1+.44f*(1-drive));
            float brake=Wash<0 ? wet*Sat((Speed+1.8f)/1.8f)*Sat((3.4f-Speed)/2.4f) : 0;
            float boil=.62f*load*brake*brake*(3-2*brake);
            // Corner weights sum to 4 - .34 * (0 + 1/3 + 2/3 + 1).
            BrakeFoam=boil>=.006f?boil:0;
            float corner=load-BrakeFoam/3.32f;
            for(int i=0;i<4;i++)
            {
                float k=i/3f;
                V jet=Wash<0?fw:-fw;
                float turn=Math.Clamp(hull.Angular.Y,-.45f,.45f);
                float pulse=Sin(now*8.1f-i*1.9f);
                float spread=Wash<0?(i%2*2-1)*(Beam+.22f+.47f*k):
                    (.12f+.2f*k)*pulse-3.5f*turn*k*k;
                V p=prop-fw*.36f+jet*(.28f+k*(Wash<0?2.24f:4.55f))+side*spread;
                float width=(Wash<0?1.78f:2.04f)+k*(Wash<0?1.17f:2.67f);
                Stamp(p,fw,width,3.0f+k,corner*(1-.34f*k),
                    load*(.095f+.045f*pulse),i,true);
            }
            if(BrakeFoam>0)
                Stamp(prop-fw*1.45f,fw,Beam*1.16f,2.6f,BrakeFoam,0,0,true);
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
                    float lift=(.235f-.118f*k)*amount;
                    V tangent=V.Normalize(fw-outboard*(j<2?1.7f:.25f));
                    Stamp(p,tangent,.7f+k*.94f,1.88f+k*1.55f,amount*(.86f-.3f*k)+hit*.4f,lift,18*i+j);
                }
                Chine(hull,sea,i,outboard,fw,rake,speed*stemWet,pressure,plunge,hit,now);
                ThrowSpray(i,hull,bow,outboard,fw,level,pressure,plunge,hit,dt,ahead);
            }
            // Leave stations where the transom actually travelled, independent of heading changes.
            V tail=Fishery.Flat(prop);
            bool reverse=Speed<0;
            if(drive<=0 || wet<=0 || float.IsNaN(h)) tracking=false;
            else
            {
                if(!tracking || astern!=reverse)
                {
                    last=tail;tracking=true;astern=reverse;Record(tail,now,true);
                }
                float distance=V.Distance(last,tail);
                while(distance>=Spacing)
                {
                    last+=(tail-last)*(Spacing/distance);
                    distance=V.Distance(last,tail);
                    Record(last,now-Min(dt,distance/Max(.25f,Abs(Speed))),false);
                }
            }
            void Record(V point,float stamp,bool start)
            {
                history[head]=new Station{Point=point,Forward=fw,Time=stamp,Power=drive,
                    Wash=churn,Id=serial++,Turn=hull.Angular.Y,Start=start};
                head=(head+1)%Capacity;Stations=Math.Min(Stations+1,Capacity);
            }
            // Thin distant samples by permanent ID. Re-indexing from the
            // stern would shift the entire mesh on every new station.
            float lifetime=Math.Clamp(Lifetime,8,30);
            bool join=false;
            // Bridge the fraction of a spacing since the last emission.
            // This temporary row never becomes part of the saved track.
            for(int j=tracking ? -1:0;j<Stations;j++)
            {
                var a=j<0 ? new Station{Point=tail,Forward=fw,Time=now,
                    Power=drive,Wash=churn,Turn=hull.Angular.Y}
                    : history[(head-1-j+Capacity)%Capacity];
                float age=now-a.Time;
                if(j>=0 && age>=lifetime){Stations=j;break;}
                int stride=age<2?1:age<5?2:age<11?4:6;
                if(join && !a.Start && a.Id%stride!=0 && j+1<Stations)continue;
                float fade=Sat(1-age/lifetime);
                float energy=a.Power*fade*(.58f+.42f*fade);
                V axis=V.Cross(V.UnitY,a.Forward);
                V center=a.Point+Wind*(.055f*age);
                float spread=age*(.53f+1.05f*a.Power);
                // Limit the inner crest before it folds through the turn centre.
                float radius=Max(Beam+1,(.25f+6.5f*a.Power)/Max(.01f,Abs(a.Turn)));
                float bend=Math.Clamp(a.Turn*1.35f,-.58f,.58f);
                for(int lane=0;lane<3;lane++)
                {
                    int sign=lane==0?0:lane==1?-1:1;
                    float offset=Beam+.24f+spread;
                    if(sign*a.Turn>0)offset=Min(offset,.70f*radius);
                    float width=sign==0 ? 3.4f+2.05f*Sqrt(age)+.27f*age
                        : 2.4f+1.12f*Sqrt(age)+.24f*age;
                    // Feather the open ends after a dry prop, stop or reversal.
                    float taper=a.Start?0:(!join && j>=0?0:1);
                    float foam=sign==0 ? energy*(.34f+1.04f*a.Wash)
                        : energy*(.84f-.44f*sign*bend);
                    Patches[Count++]=new Patch{Position=center+axis*(sign*offset),
                        Forward=a.Forward,Width=width,Foam=foam*taper,Age=age,
                        // Approximate footprint for the legacy patch-only film exporter.
                        Length=2.5f*stride,
                        Lane=sign==0?2:sign,Join=join};
                }
                join=!a.Start;
            }
        }
    }
}

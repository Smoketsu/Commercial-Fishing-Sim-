using System;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    // Coordinates are metres on the raked panes, measured from each pane centre.
    // A parallel linkage translates all three blades without tipping the rubber.
    public sealed class WetGlass
    {
        public const int Width=192, Height=256, Stride=3*Width;
        public const float HalfWidth=.368f, HalfHeight=.49f, Spacing=.94667f;
        public const float Arm=.745f, Mount=-.69f, Travel=.334f, HalfBlade=.392f;
        public const float Cycle=1.48f, Tick=.02f;
        public static readonly V Up=V.Normalize(new V(0,.575f,.16f));
        public static readonly V Normal=V.Cross(V.UnitX,Up);
        public static V Centre(int pane)=>new V((pane-1)*Spacing,1.645f,4.505f);
        public static float BladeY(float x)=>Mount+Sqrt(Arm*Arm-x*x);
        public const string Rail="Wiper blades";
        public static string Link(int i)=>"Wiper link "+i;
        public readonly byte[] Film=new byte[Stride*Height];
        public float X {get;private set;}=-Travel;
        public float Angle=>(Asin(-Travel/Arm)-Asin(X/Arm))*57.29578f;
        public V Offset=>(X+Travel)*V.UnitX+(BladeY(X)-BladeY(-Travel))*Up;
        public bool Sweeping=>phase>0;
        public bool Wet=>life>0;
        public int Count {get;private set;}
        public int Cycles {get;private set;}
        public int Revision {get;private set;}
        struct Bead { public int Pane; public float X,Y,Size,Speed,Wait,Phase,Age; }
        readonly Bead[] beads=new Bead[1200];
        readonly float[] source=new float[3];
        uint seed=1637;
        float pending,phase,delay,life;
        int remaining;
        float Noise(){seed=unchecked(seed*1664525+1013904223);return (seed>>8)/16777216f;}
        public void Clear()
        {
            if(Wet){Array.Clear(Film,0,Film.Length);Revision++;}
            Count=Cycles=remaining=0;
            pending=life=phase=delay=0;
            X=-Travel;seed=1637;
            Array.Clear(source,0,source.Length);
        }
        public void Step(float dt,V flux,float rollGravity)
        {
            if(dt<=0)return;
            if(dt>.12f){Clear();return;}
            pending+=dt;
            while(pending>=Tick-.000001f)
            {
                pending-=Tick;
                Advance(flux,Math.Clamp(rollGravity,-1,1));
            }
        }
        void Advance(V flux,float slope)
        {
            float head=Max(flux.X,Max(flux.Y,flux.Z));
            if(head>.025f)
            {
                if(remaining==0)delay=.58f;
                remaining=2;life=12;
                for(int pane=0;pane<3;pane++)
                {
                    float h=pane==0?flux.X:pane==1?flux.Y:flux.Z;
                    float flow=Min(1,(.83f*h+.17f*head)*1.95f);
                    source[pane]+=flow*Tick*690;
                    int n=(int)source[pane];source[pane]-=n;
                    for(int j=0;j<n && Count<beads.Length;j++)
                    {
                        float r=Noise();
                        beads[Count++]=new Bead{Pane=pane,X=(2*Noise()-1)*HalfWidth,
                            Y=HalfHeight*(2*Noise()*(.69f+.31f*flow)-1),
                            Size=.0036f+.0139f*r*r*r,Wait=.025f+Noise()*.27f,Phase=Noise()*6.28f};
                    }
                }
            }
            if(!Wet)return;
            if(life<=Tick){Clear();return;}
            life-=Tick;Revision++;
            float prev=X;
            if(delay>0)delay-=Tick;
            else if(remaining>0)
            {
                phase+=Tick;
                X=-Travel*Cos(phase*(2*PI/Cycle));
                if(phase>=Cycle-.00001f)
                {
                    Cycles++;remaining--;phase=0;X=-Travel;
                }
            }
            // Thin trails disappear faster than drops pinned by surface tension.
            for(int j=0;j<Film.Length;j++)if(Film[j]!=0)Film[j]=(byte)Max(0,Film[j]-(Film[j]>102?16:5));
            for(int i=Count-1;i>=0;i--)
            {
                ref var b=ref beads[i];
                b.Age+=Tick;
                if(b.Age>b.Wait)
                {
                    float target=Min(.59f,Max(0,(b.Size-.0068f)*50));
                    b.Speed+=(target-b.Speed)*.13f;
                    b.Y-=Tick*b.Speed;
                    b.X+=Tick*b.Speed*(slope+.199f*Sin(31*b.Y+b.Phase));
                }
                b.Size-=Tick*(.00056f+b.Speed*.012f);
                if(b.Size<.002f || b.Y< -HalfHeight || Abs(b.X)>HalfWidth ||
                   (prev!=X && InPass(b.X,b.Y,prev,X)))
                {
                    beads[i]=beads[--Count];continue;
                }
                Paint(b);
            }
            if(prev!=X)Wipe(prev,X);
        }
        static bool InPass(float x,float y,float a,float b)=>
            x>=Min(a,b)-.009f && x<=Max(a,b)+.009f && Abs(y-BladeY(Math.Clamp(x,Min(a,b),Max(a,b))))<=HalfBlade;
        void Paint(Bead b)
        {
            float px=(b.X+HalfWidth)*Width/(2*HalfWidth)-.5f;
            float py=(b.Y+HalfHeight)*Height/(2*HalfHeight)-.5f;
            float r=b.Size*Width/(2*HalfWidth),vertical=r*(1+1.4f*b.Speed);
            int start=Math.Max(0,(int)(py-vertical)),end=Math.Min(Height-1,(int)(py+vertical));
            int left=Math.Max(0,(int)(px-r)),right=Math.Min(Width-1,(int)(px+r));
            for(int y=start;y<=end;y++)
            for(int x=left;x<=right;x++)
            {
                float u=(x-px)/r,v=(y-py)/vertical;
                float h=1-u*u-v*v;
                if(h<=0)continue;
                int index=y*Stride+b.Pane*Width+x;
                byte cap=(byte)(Sqrt(h)*Min(252,92+36*r));
                if(cap>Film[index])Film[index]=cap;
            }
        }
        void Wipe(float a,float b)
        {
            int first=Math.Max(0,(int)((Min(a,b)+HalfWidth-.009f)*Width/(2*HalfWidth)));
            int last=Math.Min(Width-1,(int)((Max(a,b)+HalfWidth+.009f)*Width/(2*HalfWidth)));
            for(int x=first;x<=last;x++)
            {
                float u=(x+.5f)*(2*HalfWidth/Width)-HalfWidth;
                float y=BladeY(Math.Clamp(u,Min(a,b),Max(a,b)));
                int bottom=(int)((y-HalfBlade+HalfHeight)*Height/(2*HalfHeight));
                int top=(int)((y+HalfBlade+HalfHeight)*Height/(2*HalfHeight));
                for(int j=bottom;j<=top;j++)
                {
                    int k=j*Stride+x;
                    Film[k]=Film[k+Width]=Film[k+2*Width]=0;
                }
            }
        }
    }
}

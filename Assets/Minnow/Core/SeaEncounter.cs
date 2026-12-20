using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The only surface is the one sampled by the hull. Keep a short history across
    // readback frames. Forces below are per kg, in the horizontal hull frame.
    public sealed class SeaEncounter
    {
        const int Window=5;
        struct Sample
        {
            public V Centre;
            public float Height,Port,Middle,Starboard;
            public float Bow(int i)=>i==0?Port:i==1?Middle:Starboard;
        }
        readonly Sample[] history=new Sample[Window];
        readonly float[] surface=new float[Hydro.Points];
        int cursor,count,epoch,armed,cooldown;
        float flux,energy,pulse,arm;
        public float Following {get;private set;}
        public float Surge {get;private set;}
        public float Stern {get;private set;}
        public float Rudder {get;private set;}=1;
        public float Slam {get;private set;}
        public float Arm=>arm;
        public bool Strike {get;private set;}
        static float Unit(float x)=>Math.Clamp(x,0,1);

        // Independently modulate the existing two native bands, without restarting
        // either spectrum. Leave enough headroom for sets even at full storm gain.
        public static void Groups(float time,float severity,out float swell,out float chop)
        {
            float a=.55f*Sin(.21f*time)+.30f*Sin(.307f*time+1.9f)+.15f*Sin(.097f*time);
            float b=.47f*Sin(.49f*time+.7f)+.35f*Sin(.352f*time)+.18f*a;
            float strength=Unit(severity*.5f);
            swell=1-.024f*strength+(.04f+.11f*strength)*a;
            chop=1-.032f*strength+(.07f+.16f*strength)*b;
        }

        public void Clear()
        {
            cursor=count=armed=cooldown=0;
            flux=energy=pulse=arm=Surge=Stern=Following=Slam=0;
            Rudder=1;
            Strike=false;
        }
        public void Read(int i,float height)=>surface[i]=height;

        // All twelve samples belong to one 50 Hz step. Invalidate the entire
        // encounter on a missing projection, discontinuity or clock rebase.
        public void Step(Frame f,V forward,float speed,float wet,float propWet,int revision,bool valid)
        {
            if(revision!=epoch || !valid){Clear();epoch=revision;}
            if(!valid)return;
            float mean=0;
            for(int i=0;i<Hydro.Points;i++)
            {
                if(!(Abs(surface[i])<20)){Clear();return;}
                mean+=surface[i]/Hydro.Points;
            }
            var now=new Sample{
                Centre=f.World(new V(0,-1.48f,0)),Height=mean,
                Port=surface[9]-f.World(Hydro.Sample(9)).Y,
                Middle=surface[10]-f.World(Hydro.Sample(10)).Y,
                Starboard=surface[11]-f.World(Hydro.Sample(11)).Y
            };
            if(count>0)
            {
                var prev=history[(cursor+Window-1)%Window];
                if(V.DistanceSquared(prev.Centre,now.Centre)>.36f || Abs(prev.Height-mean)>.65f)
                    Clear();
            }
            Sample old=history[cursor];
            history[cursor]=now;
            cursor=(cursor+1)%Window;
            Strike=false;
            if(count<Window){count++;return;}

            const float span=Motor.Dt*Window;
            V right=V.Cross(V.UnitY,forward);
            float along=0,across=0;
            for(int j=0;j<3;j++)along+=(surface[9+j]-surface[j])/(3*8.58f);
            for(int j=0;j<4;j++)across+=(surface[3*j+2]-surface[3*j])/(4*3.56f);
            // Remove travel through the slope before estimating the direction
            // of propagation. A following wave has opposite rate and slope.
            V travel=now.Centre-old.Centre;
            float rate=Math.Clamp((mean-old.Height-along*V.Dot(travel,forward)
                -across*V.Dot(travel,right))/span,-4,4);
            float strength=Abs(rate)*Sqrt(along*along+across*across);
            flux+=.025f*(-rate*along-flux);
            energy+=.025f*(strength-energy);
            Following=Unit((flux/(energy+.012f)-.25f)*1.6f);
            float ride=Following*Unit((speed-.5f)/2)*wet;
            float face=Unit((-along-.025f)*6)*ride;
            float aft=(surface[2]-surface[0])/3.56f;
            float bow=(surface[11]-surface[9])/3.56f;
            // Cross-slope pressure acts aft of the centre. Common beam slope
            // largely cancels. Preserve steerage with a partially exposed prop.
            Stern=Math.Clamp((bow-aft)*1.4f,-.52f,.52f)*face;
            Rudder=1-face*(.13f+.32f*(1-propWet));
            Surge=Math.Clamp(-along*2.3f,-.65f,.65f)*ride;

            // Require actual emergence, then re-entry. One short triangular
            // pulse for the row, biased toward the shoulder that landed first.
            if(cooldown>0)cooldown--;
            float hit=0,weighted=0;
            for(int j=0;j<3;j++)
            {
                float depth=now.Bow(j);
                if(depth<-.08f)armed|=1<<j;
                if(depth<0 || (armed&(1<<j))==0)continue;
                armed&=~(1<<j);
                float amount=Unit(((depth-old.Bow(j))/span-1.35f)/3.5f);
                hit+=amount;
                weighted+=amount*(j-1);
            }
            if(hit>0 && cooldown==0)
            {
                Strike=true;
                pulse=3.6f*Min(1,hit*.62f);
                arm=1.78f*weighted/hit;
                cooldown=23;
            }
            Slam=pulse*Max(0,cooldown-17)/6;
            Surge-=Slam*.38f*Unit(speed/3);
        }
    }
}

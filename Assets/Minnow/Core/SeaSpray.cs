using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Spray that the wind tears off the sea: none in the harbor and close to land unless it storms, a lot in open water. Only for the eyes and ears. It moves no
    // boat, freezes on nothing and is never sent. Runtime/HullContact.cs draws it. Guide: Docs/Sea-Spray.md.
    public sealed class SeaSpray
    {
        const float Near=35,Far=280;    // Metres from the nearest shore at which the spray begins, and at which the water counts as open.
        const float Breeze=.38f;        // Strength of the spray in open water on an ordinary day, 0 to 1.
        const float Frost=.7f;          // The same where spray freezes.
        const float Cover=.3f;          // Share of a storm's spray that is left close to land.
        public const int Most=300;      // Puffs in the air at once in a full storm.
        public const int Drops=5;       // Drops that fly with each puff.
        const float Life=1.5f;          // Seconds an average puff lasts.
        const float Reach=46;           // Metres around the eye in which they start.

        public struct Puff
        {
            public V At,Velocity;       // World metres, and metres a second.
            public float Age,Span;      // Seconds it has flown, and seconds it lasts.
            public float Girth;         // Half its length when it is fully grown, metres.
            public int Seed;            // Tells its shape and drops from those of the others.
            public float Size=>Girth*(.35f+.65f*Age/Span); // Half its length now, metres.
            public float Show=>Sin(PI*Min(1,Age/Span)); // How much of it is seen: it swells up and fades away, 0 to 1.
            // One of its drops, k from 0. At: world metres. Size: half its thickness, metres. They spread out as the puff grows, and fall out of it.
            public (V At,float Size) Drop(int k)
            {
                float a=Seed*1.7f+k*2.4f;   // A number of its own for each drop.
                return (At+new V(Sin(a*3.1f),.7f*Sin(a*5.3f),Cos(a*4.7f))*Size-V.UnitY*(.8f*Age*Age*(.5f+.5f*Sin(a))),.006f+.005f*(1+Sin(a*7.9f)));
            }
        }
        public readonly Puff[] Puffs=new Puff[Most];
        public int Count {get;private set;} // How many of Puffs are in the air. They come first.
        float due;                      // Puffs that should have started by now, with the part of the next one.
        uint dice=90107;                // State of the random numbers.
        float Rand(){dice=unchecked(dice*1664525+1013904223);return (dice>>8)/16777216f;} // 0 to 1.

        // How open the water is at p, 0 close to land to 1 far out. p: world metres.
        public static float Open(V p)
        {
            // Counts from the wind's side, as the ice on the boat does, and like it starts only away from the pier.
            if(Region.Water is IceStrait strait)return strait.Exposure(p)*Inlet.Ease(40,110,Inlet.Range(p,Harbor.Berth));
            float gap;                  // Metres to the nearest shore.
            if(Region.Coast!=null)gap=Region.Coast(p);
            else
            {
                gap=p.X-InletMainland.East(p.Z); // Gull Inlet's mainland lies to the west.
                foreach(var s in InletShore.Land)gap=Min(gap,s.Gap(p));
            }
            return Inlet.Ease(Near,Far,gap);
        }
        // Strength of the spray, 0 to 1. open: from Open. sea: how rough the water is, 0 calm to 1 storm. freezing: a trip on which spray freezes.
        public static float Strength(float open,float sea,bool freezing)=>
            Math.Clamp(Max(open*(freezing?Frost:Breeze),sea*(Cover+(1-Cover)*open)),0,1);

        public void Clear(){Count=0;due=0;}
        // Moves the puffs on and starts new ones. dt: seconds. eye: the camera. way: where the wind blows to, one metre long and level.
        // amount: strength from Strength. sea: the drawn water. Its height is NaN where it can't be told.
        public void Step(float dt,V eye,V way,float amount,ISea sea)
        {
            dt=Math.Clamp(dt,0,.1f);
            for(int i=Count-1;i>=0;i--)
            {
                ref var p=ref Puffs[i];
                p.Age+=dt;
                if(p.Age>=p.Span){Puffs[i]=Puffs[--Count];continue;}
                p.Velocity.Y-=1.2f*dt;  // Falls slowly, because the air holds it up.
                p.At+=p.Velocity*dt;
            }
            amount=Math.Clamp(amount,0,1);
            due=Min(due+dt*amount*Most/Life,20); // After a hitch they don't all start at once.
            for(;due>=1;due--)
            {
                if(Count==Most)continue;
                float far=Reach*(.08f+.92f*Rand()),turn=2*PI*Rand(); // Place around the eye. As many near it as far off, so they are thickest close by.
                V at=new V(eye.X+far*Cos(turn),0,eye.Z+far*Sin(turn))-way*9; // They fly toward the eye's surroundings, so they start upwind.
                V next=at+way*3.5f;     // A second place half a short wave on. The higher one is nearer to a crest, where the wind gets hold of the water.
                float a=sea.Height(at),b=sea.Height(next);
                if(float.IsNaN(a+b))continue;
                if(b>a){at=next;a=b;}
                float girth=(.55f+1.1f*Rand())*(.7f+.6f*amount);
                at.Y=a+.25f*girth;
                float speed=6+8*amount+3*Rand(); // Metres a second.
                Puffs[Count++]=new Puff{At=at,Velocity=way*speed+V.UnitY*(.8f+1.5f*Rand()*(.5f+amount)),Span=Life*(.65f+.7f*Rand()),Girth=girth,Seed=(int)(Rand()*4096)};
            }
        }
    }
}

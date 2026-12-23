using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The big storm wave that rolls at the boat: one crooked, breaking crest. Display only.
    // It lifts the drawn water, never the water the boat floats on, and it gives way around the hull.
    public sealed class StrikeWave
    {
        public const float Reach=24;                    // Metres from the boat where it first shows and where it is gone.
        public const float Peak=1.15f;                  // Height of the lifted water at full strength, metres.
        public const int Swells=9;                      // Lifted patches of water along the crest.
        public const int Rows=61,Foams=21,Lips=9;       // Foam rows along the crest, points across the white water, points across the lip.
        const int Readings=(Rows-1)/3+1;                // Every third row reads the sea's height. Straight lines join them.
        const float Above=.1f;                         // Foam's height over the water, metres. Flat pieces of foam span a curved wave.
        const float Deep=9;                             // Size of a lifted patch across the crest, metres.

        // One lifted patch, in the shape SailingRidge.shader draws.
        // At: its middle. Long: size along the crest, metres. Lift: height, metres, 0 when unused.
        public struct Swell { public V At; public float Long,Lift; }
        // One foam corner. Across, Along, Foam, Kind: the four values SailingFoam.shader reads.
        public struct Point { public V At; public float Across,Along,Foam,Kind; }

        public readonly Swell[] Water=new Swell[Swells];
        public readonly Point[] White=new Point[Rows*Foams],Lip=new Point[Rows*Lips];
        readonly float[] behind=new float[Readings],before=new float[Readings]; // Sea's height behind and in front of the crest, metres.
        public readonly bool[] Valid=new bool[Rows];    // False where the sea's height is unknown, so no foam is drawn there.

        // Smooth, slow wobble from about -1 to 1 along the crest. s: metres along it.
        static float Wobble(float s)=>.55f*Sin(s*.23f)+.3f*Sin(s*.61f+1.7f)+.15f*Sin(s*1.37f+4);

        // hull: the drawn boat. beam, stem, stern: metres from its middle to its side, bow and stern.
        // offset: metres from the boat to the crest along world X. way: 1 when it rolls toward +X, -1 toward -X.
        // size: 0 hides it, 1 is full strength. clock: seconds. sea: height of the drawn water, NaN when unknown.
        public void Step(Frame hull,float beam,float stem,float stern,float offset,float way,float size,float clock,ISea sea)
        {
            size*=SeaMotion.Ease((Reach-Abs(offset))/11);
            float half=Min(22,8+.5f*(stem+stern));      // Half the length of the crest, metres.
            V o=hull.Origin;
            // Crest line in world metres at s metres along it. The ends trail behind the middle.
            V Crest(float s)=>new V(o.X+offset+1.5f*Wobble(o.Z+s+clock*.35f)-way*.011f*s*s,0,o.Z+s);
            // Strength at s: fades to nothing at both ends and is uneven between them.
            float Strength(float s)=>size*SeaMotion.Ease((half-Abs(s))/(.5f*half))*(.84f+.16f*Wobble((o.Z+s)*1.7f-clock*.6f));
            // Metres from the outside of the hull, 0 or less on board.
            float Clear(V p)
            {
                V q=hull.Local(new V(p.X,o.Y,p.Z));
                float x=Max(0,Abs(q.X)-beam),z=Max(0,Max(q.Z-stem,-stern-q.Z));
                return Sqrt(x*x+z*z);
            }
            float gap=2*half/(Swells+1);                // Metres between lifted patches.
            for(int i=0;i<Swells;i++)
            {
                float s=(i+1)*gap-half;
                V p=Crest(s);p.X-=way*.5f;              // The lip falls ahead of the top.
                Water[i]=new Swell{At=p,Long=2.86f*gap,Lift=Peak*Strength(s)*SeaMotion.Ease((Clear(p)-1.2f)/4)};
            }
            // Two readings of the sea, behind and in front, with straight lines between them.
            for(int k=0;k<Readings;k++)
            {
                V top=Crest(half*(2*k/(Readings-1f)-1));
                behind[k]=sea.Height(top-V.UnitX*way*4);before[k]=sea.Height(top+V.UnitX*way*1.5f);
            }
            for(int row=0;row<Rows;row++)
            {
                float s=half*(2*row/(Rows-1f)-1);
                V top=Crest(s);
                float strength=Strength(s);
                int a=row/3,b=row%3==0 ? a:a+1;              // The readings on each side of this row, or its own twice.
                float mix=row%3/3f;                     // How far it is from the first to the second.
                float back=behind[a]+(behind[b]-behind[a])*mix,front=before[a]+(before[b]-before[a])*mix;
                Valid[row]=!float.IsNaN(back) && !float.IsNaN(front);
                if(!Valid[row])continue;
                V On(float ahead,float above)           // ahead: metres in front of the crest. above: metres over the water.
                {
                    V p=top+V.UnitX*way*ahead;
                    p.Y=back+(front-back)*Math.Clamp((ahead+4)/5.5f,0,1)+Lift(p)+above;
                    return p;
                }
                float torn=.68f+.5f*Wobble((o.Z+s)*2.6f+clock*.9f); // Parts of the crest break hard and parts barely.
                float Foam(V p)=>strength*torn*SeaMotion.Ease((Clear(p)-.25f)/1.6f);
                for(int k=0;k<Foams;k++)
                {
                    float u=2*k/(Foams-1f)-1;           // -1 at the back edge, 1 at the front edge.
                    float ahead=u<0 ? u*(4.2f+1.3f*Wobble(o.Z+s*2.3f)):u*1.1f;
                    V p=On(ahead,Above);
                    White[row*Foams+k]=new Point{At=p,Across=u,Along=.3f+Max(0,-ahead)*.9f,Foam=1.25f*Foam(p),Kind=2};
                }
                for(int k=0;k<Lips;k++)
                {
                    float v=k/(Lips-1f);                // 0 at the top of the wave, 1 where the lip lands.
                    V p=On(-.35f+2.1f*v,Above+.42f*strength*Sin(PI*Min(1,v*1.05f)));
                    Lip[row*Lips+k]=new Point{At=p,Across=v*.86f,Along=o.Z+s,Foam=.95f*Foam(p),Kind=9};
                }
            }
        }

        // Height added to the drawn water at p, metres. Same footprint as SailingRidge.shader.
        public float Lift(V p)
        {
            float sum=0;
            foreach(var w in Water)
            {
                if(w.Lift<=0)continue;
                float x=(p.X-w.At.X)/(Deep*.5f),z=(p.Z-w.At.Z)/(w.Long*.5f),r=x*x+z*z;
                if(r<1)sum+=w.Lift*(1-r)*(1-r)*(1-2.25f*r);
            }
            return sum;
        }
        public static float Across=>Deep;
    }
}

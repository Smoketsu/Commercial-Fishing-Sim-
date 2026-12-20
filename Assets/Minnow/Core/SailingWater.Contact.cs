using System;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    public sealed partial class SailingWater
    {
        // One strip per side. Across runs from just inside the plating to the
        // open water. Along is a travel coordinate in metres for the foam.
        public const int Ribs=28,Across=7;
        public struct LipVertex
        {
            public V Position;
            public float Across,Along,Foam;
        }
        public readonly LipVertex[] Contact=new LipVertex[2*Ribs*Across];
        public const int PeelRows=16,PeelWidth=5;
        public readonly LipVertex[] Peel=new LipVertex[2*PeelRows*PeelWidth];
        public readonly bool[] ValidRib=new bool[2*Ribs];
        public bool DrawContact=true;
        public float Displacement=1;
        public float Flow {get;private set;}
        readonly float[] fans=new float[2];
        readonly V[] nearEdge=new V[Ribs],farEdge=new V[Ribs];

        void ResetContact()
        {
            Array.Clear(ValidRib,0,ValidRib.Length);
            fans[0]=fans[1]=Flow=0;
        }

        void Chine(Frame hull,ISea sea,int side,V outward,V forward,float rake,
            float nose,float pressure,float plunge,float hit,float now)
        {
            if(!DrawContact || (nose<.01f && pressure<.01f))return;
            float drive=Sat(pressure);
            float energy=Sat(drive*.9f+.24f*plunge);
            float turn=Sat(.5f-(2*side-1)*hull.Angular.Y);
            // A quarter ellipse sweeps the raked forefoot. Continue aft along
            // the straight chine into the two existing transom trails.
            for(int j=0;j<Ribs;j++)
            {
                float u=Min(1,j/9f),angle=u*PI*.5f;
                float tail=Max(0,(j-9f)/(Ribs-10));
                float x=(Beam-.13f)*Sin(angle);
                float z=Stem+rake*Cos(angle)-1.05f*(1-Cos(angle))
                    -tail*(Stem-1.05f+Transom+.80f);
                V normal=outward*Sin(angle)+forward*Cos(angle);
                V p=hull.World(new V((side*2-1)*x,-.8f,z));
                float bloom=Sin(PI*Sqrt(tail));
                float extent=.69f+u*(.55f+drive*(.73f+.86f*bloom+.48f*turn))
                    +energy*.34f;
                nearEdge[j]=p-.16f*normal;
                farEdge[j]=p+extent*normal;
            }
            // Use two display projections per three ribs. Suppress triangles
            // across failed queries instead of connecting them to sea level.
            for(int k=0;k<Ribs;k+=3)
            {
                nearEdge[k].Y=sea.Height(nearEdge[k]);
                farEdge[k].Y=sea.Height(farEdge[k]);
            }
            for(int j=0;j<Ribs;j++)
            {
                int lo=j-j%3,hi=j==lo?lo:lo+3;
                float f=(j-lo)/3f;
                V a=nearEdge[j],b=farEdge[j];
                a.Y=nearEdge[lo].Y*(1-f)+nearEdge[hi].Y*f;
                b.Y=farEdge[lo].Y*(1-f)+farEdge[hi].Y*f;
                if(float.IsNaN(a.Y+b.Y))continue;
                float u=Min(1,j/9f),tail=Max(0,(j-9f)/(Ribs-10));
                float along=2.75f*u+(Stem+Transom-.25f)*tail;
                float wave=Sin(3.2f*along-Flow*2.5f+side)+.48f*Sin(6*along-9*now);
                float intensity=nose*(1-u)+pressure*u;
                float breakUp=(.54f+.46f*u)*Exp(-tail*5);
                float height=(.055f+.45f*breakUp)*intensity*(.85f+.14f*wave)
                    +breakUp*(.15f*Min(plunge,2)+.13f*hit);
                int rib=side*Ribs+j;
                ValidRib[rib]=true;
                for(int k=0;k<Across;k++)
                {
                    float v=k/(Across-1f);
                    float crest=.30f+.22f*tail+.047f*wave;
                    float offset=(v-crest)*(v<crest?3.5f:5.8f);
                    float shape=Exp(-offset*offset);
                    V point=V.Lerp(a,b,v);
                    point.Y+=.034f+Displacement*height*shape;
                    float crestFoam=(.62f+.49f*breakUp+.18f*turn)*intensity;
                    Contact[rib*Across+k]=new LipVertex{Position=point,Across=v,
                        Along=along, Foam=Sat(crestFoam+hit*.36f)*(1-Sat((tail-.89f)*9))};
                }
                if(j>=PeelRows || SprayScale<=0)continue;
                // Thin outward sheet with an attached root and a ballistic lip.
                // Break up before the turn of the bilge, never into the deck.
                var root=Contact[rib*Across+2];
                float band=Sat((j-2)*.25f)*Sat((PeelRows-1-j)*.20f);
                float throwSpeed=energy*band*(.78f+.16f*wave+.34f*Min(plunge,1));
                float heightScale=Sat(drive*1.4f);
                for(int k=0;k<PeelWidth;k++)
                {
                    float q=k/(PeelWidth-1f);
                    float flight=q*.41f*throwSpeed;
                    V pos=root.Position+outward*((2.5f+.45f*wave)*flight)
                        -forward*(Speed*.55f*flight)+V.UnitY*(flight*(3.6f*throwSpeed-4.905f*flight)-.025f);
                    Peel[(side*PeelRows+j)*PeelWidth+k]=new LipVertex{Position=pos,
                        Across=q,Along=along,Foam=Sat(pressure*SprayScale)*band*heightScale};
                }
            }
        }

        void ThrowSpray(int side,Frame hull,V bow,V outward,V forward,float level,
            float rake,float pressure,float plunge,float hit,float dt,float ahead)
        {
            float impact=Sat(.64f*plunge+hit);
            float energy=Sat(pressure*(.68f+.32f*ahead)+impact*.39f);
            // Fine droplets and coherent handfuls of spray share the same
            // ballistic update. Spray cards carry their own breakup phase.
            carry[side]+=SprayScale*(dt*pressure*(10+64*ahead+42*plunge)+hit*54);
            fans[side]+=SprayScale*(dt*pressure*(4+21*ahead+10*plunge)+hit*4);
            int fine=(int)carry[side],coarse=(int)fans[side];
            carry[side]-=fine;fans[side]-=coarse;
            for(int j=0;j<fine+coarse && Drops<Spray.Length;j++)
            {
                bool fan=j<coarse;
                float strength=Rand();
                float up=.65f+energy*(1.48f+strength*2.63f)+impact*(.62f+1.74f*strength);
                if(fan)up+=.74f*energy;
                float outSpeed=1.06f+energy*(1.64f+Rand()*2.33f);
                V start=bow+outward*(.56f+Rand()*.53f)+forward*(rake*.6f-Rand()*.96f);
                start.Y=level+.07f+energy*(.13f+.23f*Rand());
                Spray[Drops++]=new Drop{Position=start,Velocity=hull.At(bow)*(.31f+.38f*Rand())
                    +outward*outSpeed+V.UnitY*up,Life=.11f+up*.183f,
                    Size=fan?(.23f+.34f*Rand())*(.5f+energy):.006f+.018f*Rand(),
                    Fan=fan,Strength=energy,Mirror=Rand()>.5f};
            }
        }
    }
}

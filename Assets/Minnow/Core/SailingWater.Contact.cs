using System;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    public sealed partial class SailingWater
    {
        // Scene-linear radiance of the white end of the foam palette.
        // A porous, partly submerged layer reflects less than solid white.
        // The sky term approximates diffuse fill for the Sea Trial gradient.
        // Weather can reach the vessel independently of the swell.
        // night: share of the day's skylight that is left, 1 by day. skyEV goes on telling the day's weather.
        public static V FoamRadiance(float sunLux,float sunHeight,V linearSun,float skyEV,float night=1)
        {
            // Broad skylight reaches more bubble faces than the direct beam.
            // Keep the low-light response proportional to incident light. No
            // emissive floor, and no change to exposure or native whitecaps.
            float cloud=Sat((10-skyEV)/1.8f);
            float skyLux=19500*Pow(2,skyEV-10)*night;
            float luma=V.Dot(linearSun,new V(.2126f,.7152f,.0722f));
            V tint=V.Lerp(linearSun,new V(luma),.60f);
            V direct=tint*(Max(0,sunLux)*Sat(sunHeight)*.21f);
            V diffuse=new V(.86f,.95f,1)*(skyLux*(.32f+.20f*cloud));
            return (direct+diffuse)/PI;
        }

        // A wide strip supported only by the centre tangent can cut metres
        // into a wave. Sample under the visible shoulders. Keep the fading
        // tips on the secant instead of extrapolating a steep centre normal.
        public static float TrailFit(float severity,float age)
        {
            float sea=Sat((severity-.45f)/1.05f);
            return sea*sea*(3-2*sea)*(1-Sat((age-12)/6));
        }

        public static float ShoulderOffset(ISea display,V center,V half,float fit)
        {
            if(fit<=0)return 0;
            V shoulder=center+half*.6f;
            float water=display.Height(shoulder);
            return float.IsNaN(water)?0:(water+.042f-shoulder.Y)*fit;
        }

        // One strip per side. Across runs from just inside the plating to the
        // open water. Along is a travel coordinate in metres for the foam.
        public const int Ribs=28,Across=7;
        public struct LipVertex
        {
            public V Position;
            public float Across,Along,Foam;
        }
        public readonly LipVertex[] Contact=new LipVertex[2*Ribs*Across];
        public const int PeelRows=16,PeelWidth=7;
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
            if((!DrawContact && SprayScale<=0) || (nose<.01f && pressure<.01f))return;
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
                float wave=.82f*Sin(2.86f*along-Flow*1.57f+side)+.33f*Sin(5*along-8*now)
                    +.23f*Sin(1.8f*along-2.7f*now+side);
                float intensity=nose*(1-u)+pressure*u;
                float breakUp=(.54f+.46f*u)*Exp(-tail*5);
                float height=(.055f+.45f*breakUp)*intensity*(.85f+.14f*wave)
                    +breakUp*(.15f*Min(plunge,2)+.13f*hit);
                int rib=side*Ribs+j;
                ValidRib[rib]=true;
                // Water piles up at the plate before it rolls outboard.
                float shoulder=Sat((j-2)*.25f)*Sat((PeelRows-j)*.16f)*drive;
                for(int k=0;k<Across;k++)
                {
                    float v=k/(Across-1f);
                    float crest=.30f+.22f*tail+.047f*wave-.102f*shoulder;
                    float offset=(v-crest)*(v<crest?3.5f:5.8f);
                    float shape=Exp(-offset*offset);
                    V point=V.Lerp(a,b,v);
                    point.Y+=.034f+Displacement*height*shape*(1+.35f*shoulder);
                    float crestFoam=(.62f+.49f*breakUp+.18f*turn)*intensity;
                    Contact[rib*Across+k]=new LipVertex{Position=point,Across=v,
                        Along=along, Foam=Sat(crestFoam+hit*.36f)*(1-Sat((tail-.89f)*9))};
                }
                if(j>=PeelRows || SprayScale<=0)continue;
                // Share the crest vertices exactly. The first span overlaps
                // the wet side, so no air can show below the curling edge.
                int row=(side*PeelRows+j)*PeelWidth;
                float band=Sat((j-1)*.25f)*Sat((PeelRows-1-j)*.20f);
                float load=band*Sat(pressure*SprayScale);
                float pulse=Sat(.57f+wave*.15f+Min(plunge,1)*.23f);
                float e=band*energy*(.81f+.34f*pulse+.24f*Min(plunge,1));
                var root=Contact[rib*Across+2];
                for(int k=0;k<PeelWidth;k++)
                {
                    float q=Max(0,(k-1f)/(PeelWidth-2));
                    float flight=q*.37f*e;
                    V pos=k==0?Contact[rib*Across+1].Position:root.Position;
                    // Aft pull begins gradually. All rows stay connected even
                    // when adjacent stations meet the wave at different times.
                    pos+=outward*(flight*(1.16f+.59f*q+.38f*pulse))
                        -forward*(Speed*.51f*flight*(.4f+.6f*q))
                        +V.UnitY*(flight*(3.99f*e-4.905f*flight));
                    Peel[row+k]=new LipVertex{Position=pos,Across=k==0?-.23f:q,
                        Along=along,Foam=load*(.66f+.34f*pulse)};
                }
            }
        }

        void ThrowSpray(int side,Frame hull,V bow,V outward,V forward,float level,
            float pressure,float plunge,float hit,float dt,float ahead)
        {
            if(SprayScale<=0)return;
            float impact=Sat(.64f*plunge+hit);
            float energy=Sat(pressure*(.68f+.32f*ahead)+impact*.39f);
            carry[side]+=SprayScale*(dt*pressure*(14+83*ahead+42*plunge)+hit*40);
            fans[side]+=SprayScale*(dt*pressure*(5+23*ahead+12*plunge)+hit*5);
            int fine=(int)carry[side],coarse=(int)fans[side];
            carry[side]-=fine;fans[side]-=coarse;
            for(int j=0;j<fine+coarse && Drops<Spray.Length;j++)
            {
                // Release on an actual edge of the drawn triangles, never
                // across a missed projection. Keep the heavy foam on the lip.
                int rib=5+(int)(Rand()*7);
                int index=side*Ribs+rib;
                int column=2+(int)(Rand()*3);
                int n=(side*PeelRows+rib)*PeelWidth+column;
                V start;
                if(ValidRib[index] && ValidRib[index+1])
                    start=V.Lerp(Peel[n].Position,Peel[n+PeelWidth].Position,Rand());
                else if(Speed<=.25f && hit>0)
                {
                    // A stationary bow can slap the sea without a forward crest.
                    start=bow+outward*.49f;
                    start.Y=level;
                }
                else continue;
                bool fan=j<coarse;
                float strength=Rand();
                float up=.55f+energy*(1.03f+strength*1.48f)+impact*(.66f+strength*1.68f);
                float lateral=.63f+energy*(1.15f+Rand()*1.15f);
                V speed=hull.At(start);
                V v=speed-forward*(Speed*(.37f+.31f*Rand()))+outward*lateral;
                v.Y=up+Math.Clamp(speed.Y*.25f,-.52f,.52f);
                float height=Max(.01f,start.Y-level);
                float life=(v.Y+Sqrt(v.Y*v.Y+19.62f*height))/9.81f;
                Spray[Drops++]=new Drop{Position=start,Velocity=v,Life=Max(.06f,life),
                    Size=.003f+.009f*Rand(),Fan=fan,Strength=energy,Seed=(int)(Rand()*4096)};
            }
        }

        // A packet separates into individual ballistic drops. Their velocities
        // are stable over their lifetime and independent of the viewing angle.
        public const int PacketSize=16;
        public struct Speck { public V Point,Velocity; public float Radius,Opacity; }
        static readonly V[] scatter=MakeScatter();
        static V[] MakeScatter()
        {
            var pattern=new V[128];
            for(int i=0;i<pattern.Length;i++)
                pattern[i]=new V(.68f*Sin(41.3f*i),.86f*Cos(3.37f*i),.77f*Sin(8.17f*i));
            return pattern;
        }
        public static Speck Fragment(Drop d,int particle)
        {
            var extra=particle==0?V.Zero:scatter[(d.Seed+particle*13)%scatter.Length];
            float age=d.Age/d.Life;
            return new Speck{Point=d.Position+extra*d.Age,Velocity=d.Velocity+extra,
                Radius=d.Size*(particle==0?1:.69f+extra.X*.35f),
                Opacity=Sat((1-age)*2.8f)*d.Strength*(particle==0?.86f:.65f)};
        }
    }
}

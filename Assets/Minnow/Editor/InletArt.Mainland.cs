using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using BankLine=Minnow.InletMainland;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        // Transects start at the wet rock and extend inland across three ranges.
        // The edge shared with the town uses its actual grade, even at reduced detail.
        static readonly float[] Depths={0,1.1f,3,6,11,18,27,38,53,72,93,120,159,210,279,
                                       360,450,575,710,910,1190,1510,2020,2760,3500};
        // The pocket beaches flatten out where the broken headlands shelter them.
        static float Sand(float z)
        {
            float Cove(float mid,float width)=>Inlet.Ease(width,width*.48f,Abs(z-mid));
            return Max(Max(Cove(56,9),Cove(113,17)),Max(Cove(-13,25),
                Max(Cove(-232,19),Max(Cove(174,24),Inlet.Ease(.66f,.97f,Sin(z*.046f-.8f))))));
        }
        static float Crag(float z)=>Inlet.Ease(-.46f,.82f,Sin(.131f*z-2)+.46f*Cos(.278f*z))*(1-Sand(z));
        static float Relief(float z,float d)
        {
            float tide=1.1f+.27f*Sin(z*.17f)+.2f*Cos(z*.415f);
            float u=d-BankLine.East(z)-30;
            float grade=Grade(Min(u,107),Math.Clamp(z+96,-62,35));
            float atTown=Inlet.Ease(19,0,Max(z-BankLine.North,BankLine.South-z));
            float height=tide;
            float fold=Sin(z*.034f+d*.022f)+.51f*Cos(z*.087f+d*.019f)+.31f*Sin(d*.14f+z*.155f);
            float bluff=(.5f+.5f*Cos(z*.043f+.9f))*(.75f+.25f*Cos(z*.13f));
            height+=Inlet.Ease(0,13,d)*(2+bluff*9+1.1f*Sin(.264f*z));
            height+=Inlet.Ease(0,69,d)*(15+9*fold+10*Cos(.014f*z));
            height+=Inlet.Ease(45,190,d)*(26+15*Cos(.016f*z+.01f*d)+9*Sin(z*.039f));
            // Keep small shoreline folds out of the long faces of the two distant ridges.
            float broad=Inlet.Ease(85,320,d);
            height+=broad*(53+10*Sin(z*.006f+d*.01f)-height);
            height+=Inlet.Ease(170,480,d)*(54+32*Sin(.009f*z+.01f*d)+27*Cos(.019f*z+.024f*d));
            height+=Inlet.Ease(445,1050,d)*(145+63*Sin(.009f*z-.004f*d)+36*Cos(.021f*z+.006f*d)+33*Sin(.006f*d));
            // The overlap tucks beneath the village. Merge into its wooded ridge to the west.
            float overlap=atTown*Inlet.Ease(160,104,u);
            height=height*.78f;
            float sand=Sand(z),crag=Crag(z);
            float beach=.16f+.068f*d+.053f*Sin(.9f*z+d);
            height+=(beach-height)*sand*Inlet.Ease(19,5,d);
            height+=(1.7f+5.9f*Inlet.Ease(0,4,d)+.81f*Sin(z*.76f))*crag*Inlet.Ease(30,5,d);
            return Max(.11f,height+overlap*(grade-.51f-height));
        }
        static V Transect(float z,float d)
        {
            float height=Relief(z,d);
            float setback=d==0 && (z<BankLine.South || z>BankLine.North)?
                Min(.87f,height*.72f)*(.81f+.18f*Sin(z*1.24f)):0;
            return P(BankLine.East(z)-d-setback,height,z);
        }
        static int Strata(float z,float d)
        {
            float flicker=.91f+.045f*((int)Abs(z*13+d*41)%5);
            int c=d<3?0x8a8272:d<9?0x656653:d<23?0x52653c:d<53?0x3b5738:
                d<119?0x304c3c:d<240?0x344e45:d<450?0x3a5350:d<770?0x455866:0x61707a;
            if(d<10 && Sand(z)>.49f)c=d<1?0x957e5c:d<6?0xcbb789:0x99904f;
            else if(d<9 && Crag(z)>.38f)c=d<1?0x585954:d<5?0x777875:0x707056;
            if(d>470 && Relief(z,d)>212+21*Sin(.031f*z))c=0xa1abae;
            return d>119?c:Shade(c,flicker);
        }
        void Mainland()
        {
            var rows=new List<float>();
            for(int i=0;i<BankLine.Count-1;i++)
            {
                float a=BankLine.Point(i).Z,b=BankLine.Point(i+1).Z;
                float step=Abs(a)<385?3.4f:Abs(a)<760?15:Abs(a)<1620?39:110;
                int count=(int)Ceiling((b-a)/(a>=BankLine.South && a<BankLine.North?2.2f:step));
                for(int j=0;j<count;j++)rows.Add(a+(b-a)*j/count);
            }
            rows.Add(BankLine.Limit);
            Begin("Western ranges • mainland",range:10000);
            Thin(rows);
            V Ground(int row,int i)=>Slope(rows,(row,i));
            void Skirt(V a,V b,bool tidal=false)
            {
                V c=P(a.X,Min(.34f,a.Y*.64f),a.Z),d=P(b.X,Min(.34f,b.Y*.64f),b.Z);
                if(tidal){c.X=BankLine.East(a.Z);d.X=BankLine.East(b.Z);}
                soil=Sand(a.Z)>.5f?Soil.Sand:Soil.Rock;
                Quad(Sand(a.Z)>.5f?0xa28462:0x696661,b,d,c,a);
                if(soil==Soil.Rock)soil=Soil.Plain;    // The wet foot of the rocks stays painted. A beach runs on under the water.
                V down=P(tidal?-5:0,Deep,0);           // To the bottom, and a little inland, so that the coast's corners fade out.
                Quad(0x334242,d,d+down,c+down,c);
            }
            int end=rows.Count-1,back=Depths.Length;
            for(int i=0;i<back;i++)
            {
                for(int k=0;k<kept[i+1].Length-1;k++)
                    foreach(var (p,q,r) in Cell(i,k))
                    {
                        float z=rows[Math.Min(p.Row,Math.Min(q.Row,r.Row))]; // Its southern end.
                        soil=Bed(z,Depths[i]);
                        Tri(Strata(z,Depths[i]),Slope(rows,p),Slope(rows,q),Slope(rows,r));
                    }
                Skirt(Ground(0,i+1),Ground(0,i));
                Skirt(Ground(end,i),Ground(end,i+1));
            }
            for(int j=0;j<end;j++)
                if(rows[j]<BankLine.South || rows[j]>=BankLine.North)Skirt(Ground(j,0),Ground(j+1,0),true);
            for(int k=0;k<kept[back].Length-1;k++)
                Skirt(Ground(kept[back][k+1],back),Ground(kept[back][k],back));
            Timber(rows);
            Littoral(rows);
        }

        int[][] kept;                             // Rows that have a point at each depth, and last at the back edge. Each list is part of the one before.
        // The farther up the slope, the fewer rows, so that the hills have broad faces and not hundreds of thin stripes.
        // rows: Z of every row at the shore, south to north, metres.
        void Thin(List<float> rows)
        {
            kept=new int[Depths.Length+1][];
            kept[0]=new int[rows.Count];
            for(int j=0;j<rows.Count;j++)kept[0][j]=j;
            for(int i=1;i<=Depths.Length;i++)
            {
                float depth=i<Depths.Length?Depths[i]:BankLine.Limit;
                float gap=depth<30?0:Min(70,.12f*depth); // Least distance between rows, metres.
                var line=new List<int>{0};
                foreach(int j in kept[i-1])
                {
                    bool town=depth<230 && rows[j]>=BankLine.South && rows[j]<=BankLine.North; // Lies just under the village's own ground.
                    if(j>0 && (town || j==rows.Count-1 || rows[j]-rows[line[line.Count-1]]>=gap))line.Add(j);
                }
                kept[i]=line.ToArray();
            }
        }
        // Triangles between depths i and i+1, from the k-th row kept at i+1 to the next one there. Each corner is a row and a depth number.
        IEnumerable<((int Row,int I) A,(int Row,int I) B,(int Row,int I) C)> Cell(int i,int k)
        {
            int low=kept[i+1][k],high=kept[i+1][k+1];
            int a=Array.BinarySearch(kept[i],low),b=Array.BinarySearch(kept[i],high),mid=(a+b)/2; // Their places among the rows at i.
            yield return ((kept[i][mid],i),(low,i+1),(high,i+1));
            for(int j=a;j<b;j++)
                yield return ((j<mid?low:high,i+1),(kept[i][j+1],i),(kept[i][j],i));
        }
        // Where a corner lies. rows: as above.
        static V Slope(List<float> rows,(int Row,int I) at)=>at.I==Depths.Length?P(BankLine.West,81,rows[at.Row]):Transect(rows[at.Row],Depths[at.I]);

        // The point of the drawn bank at z, d metres inland, for trees and rocks that stand on it.
        V Root(List<float> rows,float z,float d)
        {
            int i=0;
            while(Depths[i+1]<d)i++;
            int k=0;
            while(k<kept[i+1].Length-2 && rows[kept[i+1][k+1]]<=z)k++;
            V best=default;float most=float.MinValue; // most: smallest share of a corner, above 0 inside a triangle.
            foreach(var (p,q,r) in Cell(i,k))
            {
                float pz=rows[p.Row],qz=rows[q.Row],rz=rows[r.Row],pd=Depths[p.I],qd=Depths[q.I],rd=Depths[r.I];
                float area=(qz-pz)*(rd-pd)-(rz-pz)*(qd-pd);
                float v=((z-pz)*(rd-pd)-(rz-pz)*(d-pd))/area,w=((qz-pz)*(d-pd)-(z-pz)*(qd-pd))/area,u=1-v-w; // Shares of the corners p, q and r.
                float least=Min(u,Min(v,w));
                if(least<=most)continue;
                most=least;best=Slope(rows,p)*u+Slope(rows,q)*v+Slope(rows,r)*w;
            }
            return best;
        }
    }
}

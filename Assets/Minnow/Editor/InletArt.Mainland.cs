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
            return Max(.72f,height+overlap*(grade-.51f-height));
        }
        static V Transect(float z,float d)=>P(BankLine.East(z)-d,Relief(z,d),z);
        static int Strata(float z,float d)
        {
            float flicker=.91f+.045f*((int)Abs(z*13+d*41)%5);
            int c=d<3?0x8a8272:d<9?0x656653:d<23?0x52653c:d<53?0x3b5738:
                d<119?0x304c3c:d<240?0x344e45:d<450?0x3a5350:d<770?0x455866:0x61707a;
            if(d>470 && Relief(z,d)>212+21*Sin(.031f*z))c=0xa1abae;
            return d>119?c:Shade(c,flicker);
        }
        void Mainland()
        {
            var rows=new List<float>();
            for(int i=0;i<BankLine.Count-1;i++)
            {
                float a=BankLine.Point(i).Z,b=BankLine.Point(i+1).Z;
                float step=Abs(a)<385?6:Abs(a)<760?15:Abs(a)<1620?39:110;
                int count=(int)Ceiling((b-a)/(a>=BankLine.South && a<BankLine.North?2.2f:step));
                for(int j=0;j<count;j++)rows.Add(a+(b-a)*j/count);
            }
            rows.Add(BankLine.Limit);
            Begin("Western ranges • mainland",range:10000);
            V Ground(float z,int i)=>i==Depths.Length?P(BankLine.West,81,z):Transect(z,Depths[i]);
            void Skirt(V a,V b)
            {
                V c=P(a.X,.34f,a.Z),d=P(b.X,.34f,b.Z);
                Quad(0x746d60,b,d,c,a);
                Quad(0x334242,d,d-Y*9,c-Y*9,c);
            }
            for(int j=0;j<rows.Count-1;j++)
            {
                float a=rows[j],b=rows[j+1];
                for(int i=0;i<Depths.Length;i++)
                {
                    V p=Ground(a,i),q=Ground(a,i+1),r=Ground(b,i+1),s=Ground(b,i);
                    Quad(Strata(a,Depths[i]),p,q,r,s);
                    if(j==0)Skirt(q,p);
                    if(j==rows.Count-2)Skirt(s,r);
                }
                if(a<BankLine.South || a>=BankLine.North)Skirt(Ground(a,0),Ground(b,0));
                Skirt(Ground(b,Depths.Length),Ground(a,Depths.Length));
            }
            // Close-set fir silhouettes follow the hill crests. A separate seed prevents
            // the fishing and wharf assets from moving when a tree belt changes density.
            Begin("Cedar breaks • headlands",range:2500);
            var rgen=new Random(2816);
            float Pick(float a,float b)=>a+(b-a)*(float)rgen.NextDouble();
            for(int i=0;i<2220;i++)
            {
                float z=i>=1700?Pick(-251,176):i<1120?Pick(-387,351):Pick(-890,940);
                float d=i>=1700?Pick(35,109):i%3==0?Pick(28,122):Pick(9,49);
                float h=Pick(7,14)+2*Sin(z*.053f);
                if(z>BankLine.South && z<BankLine.North && BankLine.East(z)-d>-133)continue;
                if(distant && i%3!=0)continue;
                V p=Transect(z,d)-Y*4;
                int c=i%7==0?Crowns[i%6]:Needles[i%Needles.Length];
                if(i%7==0 && !distant)
                {
                    Ball(c,p+Y*h*.67f,P(.41f,.48f,.4f)*h,5,3);
                    continue;
                }
                for(int k=0;k<(distant?1:2);k++)
                {
                    V center=p+Y*(h*k*.39f);
                    float radius=h*(k==0?.296f:.175f);
                    V tip=center+P(.57f*Sin(z),h*(distant?1.1f:k==0?.84f:.73f),.26f*Cos(z));
                    V Limb(int j)
                    {
                        float angle=j*PI*.4f+i;
                        return center+P(Cos(angle),.045f*Sin(3*angle),Sin(angle))*radius;
                    }
                    for(int j=0;j<5;j++)Tri(k==0?c:Shade(c,1.22f),Limb(j),tip,Limb(j+1));
                }
            }
            Begin("Fluted ledges • rockweed",range:820,fine:true);
            for(int i=0;i<248;i++)
            {
                float z=Pick(-365,294);
                if(z>BankLine.South-3 && z<BankLine.North+3)continue;
                float width=Pick(.88f,2.71f);
                float top=Pick(1.45f,4.21f);
                float edge=Min(BankLine.East(z),Min(BankLine.East(z-width),BankLine.East(z+width)));
                V a=P(edge-width*1.18f,0,z);
                V topPoint=a+P(-.54f,top,0);
                V Corner(int j)=>a+P(width*Cos(j*PI/3),0,width*Sin(j*PI/3));
                for(int j=0;j<6;j++)
                {
                    V b=Corner(j),c=Corner(j+1);
                    V e=V.Lerp(b,topPoint,.41f),f=V.Lerp(c,topPoint,.41f);
                    Quad(0x474f46,b-Y,e,f,c-Y);
                    Tri(Shade(0x888375,.78f+.063f*j),e,topPoint,f);
                }
            }
        }
    }
}

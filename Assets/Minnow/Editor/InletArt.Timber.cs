using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using BankLine=Minnow.InletMainland;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        // All LODs use the same world-space root, yaw and species.
        public readonly List<(V root,float height,float yaw,int model)> Forest=new List<(V,float,float,int)>();
        void Plant(V p,float h,int key,bool broad,bool gold)
        {
            int model=broad?(gold?5:key%3==0?4:6+key%2):key%4;
            Forest.Add((p,h,(key%360)*PI/180,model));
        }
        public int MainlandTrees {get;private set;}
        public int ForestPatches {get;private set;}
        void Timber(List<float> rows)
        {
            for(int band=-9;band<9;band++)
            {
                float mid=band*106+53;
                ForestPatches++;
                var rng=new Random(2816+band*73);
                float Pick(float a,float b)=>a+(float)rng.NextDouble()*(b-a);
                bool outer=Abs(mid)>390;
                // Jittered forest floor. Patches of bare rock and the gravel fans
                // stay clear. Larger mature trees occupy the second and third benches.
                float row=outer?10.6f:4.24f;
                for(float lane=row*.5f;lane<106;lane+=row)
                for(int i=0;i<(outer?16:32);i++)
                {
                    float z=mid-53+lane+Pick(-.47f,.47f)*row;
                    float d=4+(i+Pick(-.43f,.43f))*(outer?9:3.78f);
                    float h=Pick(9,17);
                    float species=Pick(0,1);
                    float gap=Pick(0,1);
                    int key=rng.Next(0,15000);
                    if(z>BankLine.South-2 && z<BankLine.North+2 && BankLine.East(z)-d>-135)continue;
                    if(d<4+8*Sand(z)+3*Crag(z)+1.52f*Cos(.32f*z))continue;
                    float wet=.52f*Sin(.071f*z+.13f*d)+.27f*Cos(.127f*z-.091f*d);
                    if(gap<.085f+.11f*wet || (wet>.67f && d>31))continue;
                    h*=outer?1.35f:.6f+.4f*Inlet.Ease(5,29,d);
                    V root=Root(rows,z,d);
                    bool hardwood=species<.21f+.18f*wet;
                    Plant(root,h,key,hardwood,Cos(.063f*z-.057f*d)>.73f);
                    // Seedlings along broken edges fill the gaps below the mature trees.
                    if(d<22 && key%3!=0)
                        Plant(Root(rows,z+1.6f,d+1.45f),2.4f+key%34*.1f,key/5,key%5==0,false);
                    MainlandTrees++;
                }
            }
        }

        public int ShoreRocks {get;private set;}
        void Littoral(List<float> rows)
        {
            Begin("High tide • granite and rockweed",range:1080);
            var rng=new Random(872);
            float Pick(float a,float b)=>a+(float)rng.NextDouble()*(b-a);
            for(int i=0;i<336;i++)
            {
                float z=Pick(-359,372);
                if(z>BankLine.South-3 && z<BankLine.North+3)continue;
                float crag=Crag(z),sand=Sand(z);
                if(sand>.67f && i%7!=0)continue;
                // Fractured beds running into the surf, with smaller chips in the lee.
                for(int j=0;j<4;j++)
                {
                    float along=z+Pick(-2.7f,2.7f);
                    float radius=Pick(.57f,1.65f)*(1+.59f*crag)*(j==0?1.38f:.84f);
                    float d=Pick(.08f,1.5f)+(j==0?0:Pick(.22f,4));
                    float h=Pick(.51f,1.7f)*radius*(1+.55f*crag);
                    int key=rng.Next(2000);
                    if(distant && j>0)continue;
                    float bottom=Root(rows,along,d).Y-.41f;
                    Ledge(along,d,radius,bottom,h,key);
                    ShoreRocks++;
                }
            }
            // Flat rocks sit against the tidal face. Every fan follows exactly one waterline
            // segment, so the stone cannot bridge a cove and hang out over navigable water.
            Begin("Intertidal • fractured shelves",range:550);
            for(int i=0;i<BankLine.Count-1;i++)
            {
                V a=BankLine.Point(i),b=BankLine.Point(i+1);
                if(a.Z>360 || b.Z< -360 || (a.Z>=BankLine.South && b.Z<=BankLine.North))continue;
                float length=b.Z-a.Z;
                for(float f=.13f;f<length-.19f;)
                {
                    float span=Min(length-f,Pick(.28f,1.75f));
                    float z=a.Z+f+span*.5f;
                    int key=rng.Next(3000);
                    f+=span*Pick(.52f,1.22f);
                    if(Sand(z)>.7f && key%6!=0 || distant && key%3!=0)continue;
                    float level=Relief(z,0);
                    float h=level*(.45f+.068f*(key%8))+.07f;
                    V Stone(float t,float x,float y)
                    {
                        float station=z+span*t;
                        return P(BankLine.East(station)-x,y,station);
                    }
                    V l=Stone(-.5f,.057f,h*.86f),r=Stone(.49f,.031f,h*.92f);
                    V mid=Stone(.12f,.009f,h*.98f);
                    V tip=Stone(-.16f,.68f,h*1.11f);
                    int c=Shade(key%3==0?0x67644a:0x82796a,.74f+.078f*(key%5));
                    int wet=key%4==0?0x514c27:0x3f4a40;
                    V baseL=Stone(-.5f,.012f,-.36f),baseR=Stone(.49f,.012f,-.36f);
                    Tri(wet,baseL,l,mid);Tri(Shade(c,.7f),mid,r,baseR);
                    Tri(wet,baseL,mid,baseR);
                    soil=Soil.Rock;                         // Above the weed.
                    Tri(c,l,tip,mid);Tri(Shade(c,1.08f),mid,tip,r);
                    Tri(c,tip,l,Stone(-.48f,1.1f,.14f));
                    Tri(c,r,tip,Stone(.47f,.9f,.09f));
                    soil=Soil.Plain;
                }
            }
            Begin("Salt grass • low juniper and driftwood",range:420,fine:true);
            for(int i=0;i<680;i++)
            {
                float z=Pick(-350,350),d=Pick(2.7f,9.5f);
                if(z>BankLine.South-2 && z<BankLine.North+2)continue;
                if(distant && i%6!=0)continue;
                V p=Root(rows,z,d);
                if(Sand(z)>.57f)
                {
                    if(i%7==0)
                    {
                        V b=Root(rows,z+1.96f,d+.33f);
                        Pole(0x9c8b67,p,b,.113f,6,.07f);
                        Pole(0x76684e,V.Lerp(p,b,.37f),p+P(-.47f,.47f,.56f),.056f,5,.025f);
                    }
                    else Grass(p,.66f);
                    continue;
                }
                float r=.8f+.59f*Sin(z*.53f+d);
                Ball(Crowns[i%6],p,P(r*1.35f,r*.78f,r*1.42f),6,4);
                if(!distant)
                {
                    Ball(Crowns[(i+2)%6],p+Z*r*.74f+X*.28f,P(r,.72f*r,r),5,3);
                    Ball(Crowns[(i+4)%6],p-Z*r*.63f+X*.35f,P(r*.81f,.51f*r,r),5,3);
                }
                if(!distant && i%3==0)Grass(p+X*.43f,.82f);
            }
        }

        void Ledge(float z,float d,float r,float bottom,float h,int key)
        {
            // Stay inside the actual collision profile at every sample, even on slanted banks.
            V Corner(int j,int tier)
            {
                float a=(j%6)*PI/3+key*.171f;
                float scale=tier<2?1:.73f;
                float along=z+r*scale*Sin(a);
                float depth=d+r*(1.04f-scale*Cos(a))+.25f*(tier==2?1:0);
                float y=tier==0?-1.7f:bottom+h*(tier==1?.31f:.89f+.15f*Cos(a+key));
                return P(BankLine.East(along)-depth,y,along);
            }
            V peak=P(BankLine.East(z)-d-r,bottom+h,z);
            int stone=key%3==0?0x827a6d:key%3==1?0x726f67:0x938f84;
            for(int k=0;k<6;k++)
            {
                V a=Corner(k,1),b=Corner(k+1,1),c=Corner(k,2),e=Corner(k+1,2);
                soil=Soil.Rock;
                Quad(key%4==1?0x485033:0x414946,Corner(k,0),a,b,Corner(k+1,0));
                Quad(Shade(stone,.76f+.09f*(k%4)),a,c,e,b);
                Tri(stone,c,peak,e);
                soil=Soil.Plain;
            }
        }
    }
}

using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Needle Sound above the water. Unindexed triangles in world metres, one list for each colour.
    public sealed class NeedleArt
    {
        public const string Lamp="FFD588"; // Colour of everything that glows.
        public const string Grass="667345";  // Turf, the only colour with soft shading. Rocks and buildings keep hard edges.
        const string Basalt="47494C",Dark="393B3F",Wet="26292B",Guano="A9A99B",
            Concrete="77766F",Barn="8E3A2E",Roof="34393D",White="DEDCD0",Ochre="C98F35",Timber="6B5A46";
        const float Step=12;               // Size of a ground square, metres.
        public readonly Dictionary<string,List<V>> Faces=new Dictionary<string,List<V>>();
        static V P(float e,float n)=>ChartedWater.P(e,n);
        // A steady number from 0 to 1 for two whole numbers.
        static float Hash(int a,int b)
        {
            uint n=unchecked((uint)a*374761393u+(uint)b*668265263u);n=unchecked((n^(n>>13))*1274126177u);
            return ((n^(n>>16))&0xffff)/65535f;
        }
        // Smooth noise from 0 to 1. x,y: a point, one bump about every whole number.
        public static float Noise(float x,float y)
        {
            int i=(int)Floor(x),j=(int)Floor(y);float u=x-i,v=y-j;
            u=u*u*(3-2*u);v=v*v*(3-2*v);
            float a=Hash(i,j),b=Hash(i+1,j),c=Hash(i,j+1),d=Hash(i+1,j+1);
            return a+(b-a)*u+(c-a)*v+(a-b-c+d)*u*v;
        }
        void Tri(string paint,V a,V b,V c)
        {
            if(!Faces.TryGetValue(paint,out var list))Faces[paint]=list=new List<V>();
            list.Add(a);list.Add(b);list.Add(c);
        }
        void Quad(string paint,V a,V b,V c,V d){Tri(paint,a,b,c);Tri(paint,a,c,d);}

        // Height of the ground at a chart point, metres. Below zero in the water. Low around the pier, cliffs elsewhere.
        public static float Ground(float e,float n)
        {
            var p=P(e,n);float inland=float.MinValue; // Metres inside the nearest coast.
            for(int i=0;i<3;i++)inland=Max(inland,-BellWater.Gap(p,NeedleSound.Map.Land[i]));
            if(inland<=0)return Max(-8,inland*1.3f);
            // Coves and buttresses cut into the straight coast lines, never out over the water.
            inland=Max(.1f,inland-9*Noise(e*.031f,n*.031f)-4*Noise(e*.09f+7,n*.09f));
            float cliff=10+34*Noise(e*.0042f+3,n*.0042f);          // Height of the cliff top along the coast.
            float rise=Math.Clamp(inland/(12+22*Noise(e*.013f,n*.013f+5)),0,1);
            float hill=Min(inland,320)*(.06f+.24f*Noise(e*.0035f+11,n*.0035f)); // Ground climbing behind the cliffs.
            float bumps=Min(inland*.1f,9)*(Noise(e*.017f,n*.017f)-.4f)+Min(inland*.05f,3)*(Noise(e*.05f,n*.05f+9)-.5f);
            float high=cliff*rise*rise*(3-2*rise)+hill+bumps;
            float town=Math.Clamp((Sqrt((e-135)*(e-135)+(n-300)*(n-300))-105)/130,0,1); // 0 at the pier, 1 out of town.
            return Max(.4f,Min(inland*.5f,1.6f)*(1-town)+high*town);
        }
        public NeedleArt(){Land();foreach(var s in NeedleSound.Map.Stacks)Needle(s);Light();Works();}

        void Land()
        {
            const int wide=234,deep=184; // Squares east and north, 400 m past the chart on each side.
            var grid=new V[wide+1,deep+1];
            for(int i=0;i<=wide;i++)for(int j=0;j<=deep;j++)
            {
                float e=-400+i*Step,n=-350+j*Step,h=Ground(e,n);
                // Rough up the cliffs, and move every corner a little so that no grid shows.
                float next=Ground(e+Step*.6f,n),slope=Abs(next-h)/(Step*.6f);
                if(h>6)h+=Min(3.5f,2+slope*2)*(Hash(i,j)-.5f);
                grid[i,j]=P(e+(h>4?6*(Hash(i,j+500)-.5f):0),n+(h>4?6*(Hash(i+500,j)-.5f):0))+V.UnitY*h;
            }
            void Face(V a,V b,V c,int i,int j)
            {
                float top=Max(a.Y,Max(b.Y,c.Y));
                if(top<-2)return; // Never seen.
                var n=V.Normalize(V.Cross(b-a,c-a));
                float shade=Hash(i+7,j-3);
                Tri(n.Y>.8f && top>(V.Distance(a,P(135,300))<330?1.2f:6)?Grass:top<2.2f?Wet:shade>.4f?Basalt:Dark,a,b,c);
            }
            for(int i=0;i<wide;i++)for(int j=0;j<deep;j++)
            {
                V a=grid[i,j],b=grid[i,j+1],c=grid[i+1,j+1],d=grid[i+1,j];
                if((i+j)%2==0){Face(a,b,c,i,j);Face(a,c,d,i,j+999);}
                else{Face(a,b,d,i,j);Face(b,c,d,i,j+999);}
            }
        }
        // A six-sided column from y=low to y=high. lean: how far its top moves, metres. cut: slope of its broken top.
        void Column(V at,float radius,float low,float high,V lean,string side,string cap,float cut=0)
        {
            var bottom=new V[6];var top=new V[6];
            for(int k=0;k<6;k++)
            {
                var arm=Soundings.Unit(k*60+at.X*3)*radius;
                bottom[k]=at+arm+V.UnitY*low;top[k]=at+arm*.93f+lean+V.UnitY*(high+cut*arm.X);
            }
            for(int k=0;k<6;k++)
            {
                int m=(k+1)%6;
                Quad(k%2==0?side:Dark,bottom[m],top[m],top[k],bottom[k]);
                if(k>0 && k<5)Tri(cap,top[0],top[k],top[k+1]);
            }
        }
        // A broken bundle of thin columns, with a leaning peak, a lower shoulder and fallen blocks at the foot.
        void Needle(ChartedWater.Stack s)
        {
            const int count=150;                                     // Columns in the bundle.
            int id=(int)(s.Tall*7+s.Radius);                         // Makes each needle different.
            float turn=360*Hash(id,1);                               // Side the peak leans to, degrees.
            V peak=Soundings.Unit(turn)*s.Radius*.2f,shoulder=Soundings.Unit(turn+120+80*Hash(id,2))*s.Radius*.42f;
            for(int k=0;k<count;k++)
            {
                float away=Sqrt((k+.3f)/count);                      // 0 in the middle, 1 at the waterline.
                V arm=Soundings.Unit(k*137.508f+turn)*s.Radius*.9f*away;
                float main=1-(arm-peak).Length()/(s.Radius*1.08f),side=1-(arm-shoulder).Length()/(s.Radius*.6f); // 1 on each top, 0 at its foot.
                float high=s.Tall*Max(Pow(Max(main,0),.85f)*1.12f,.52f*Pow(Max(side,0),.5f));
                high*=.8f+.34f*Hash(k,id);                           // Broken ends.
                if(Hash(k,id+9)>.86f)high*=.62f;                     // A column that has fallen out.
                high+=1+2.5f*Hash(k,id+3);
                V lean=peak*.5f*(high/s.Tall)+Soundings.Unit(360*Hash(k,id+4))*.5f;
                Column(s.Point+arm,s.Radius*(.085f+.05f*Hash(k,id+5)),-7,high,lean,high<4?Wet:Hash(k,id+6)>.5f?Basalt:Dark,
                    high>s.Tall*.6f && Hash(k,id+7)>.35f?Guano:high<4?Wet:Basalt,Hash(k,id+8)-.5f);
            }
        }
        // A box standing on y=low. e,n: chart middle. w,l: metres east and north.
        void Box(string paint,float e,float n,float low,float w,float l,float h,string top=null)
        {
            V a=P(e-w/2,n-l/2),b=P(e-w/2,n+l/2),c=P(e+w/2,n+l/2),d=P(e+w/2,n-l/2),y=V.UnitY*low,z=V.UnitY*(low+h);
            Quad(paint,a+y,a+z,d+z,d+y);Quad(paint,d+y,d+z,c+z,c+y);Quad(paint,c+y,c+z,b+z,b+y);Quad(paint,b+y,b+z,a+z,a+y);
            Quad(top??paint,a+z,b+z,c+z,d+z);
        }
        // A house with a ridge running north. rise: height of the ridge above the walls.
        void House(string paint,float e,float n,float low,float w,float l,float h,float rise)
        {
            Box(paint,e,n,low,w,l,h);
            V y=V.UnitY*(low+h),r=V.UnitY*(low+h+rise);float x=w/2+.5f,z=l/2+.5f;
            V a=P(e-x,n-z)+y,b=P(e-x,n+z)+y,c=P(e+x,n+z)+y,d=P(e+x,n-z)+y,s=P(e,n-z)+r,t=P(e,n+z)+r;
            Quad(Roof,a,b,t,s);Quad(Roof,d,s,t,c);Tri(paint,a,s,d);Tri(paint,b,c,t);
        }
        void Light()
        {
            var at=NeedleSound.Lighthouse;var en=ChartedWater.EN(at);float g=Ground(en.X,en.Z)-1;
            Column(at,4.6f,g,g+3,V.Zero,Concrete,Concrete);
            Column(at,3,g+3,g+15,V.Zero,White,White);
            Column(at,2.75f,g+15,g+18,V.Zero,Barn,Barn);
            Column(at,3.6f,g+18,g+18.5f,V.Zero,Roof,Roof);
            Column(at,1.7f,g+18.5f,g+21,V.Zero,Lamp,Lamp);
            Column(at,2.1f,g+21,g+21.8f,V.Zero,Barn,Barn);
            House(White,en.X+15,en.Z,Ground(en.X+15,en.Z)-1.5f,7,10,4,2.4f);
        }
        void Works()
        {
            // The pier, a little below the harbor's own quay so the two never flicker.
            Box(Concrete,171.8f,300,-7,83.6f,34,7.6f);
            House(Barn,176,307,.6f,22,17,7,4);House(White,150,309,.6f,16,13,5,3);House(Ochre,152,292,.6f,13,10,4,2.4f);
            for(int k=0;k<3;k++)Box(Lamp,187.05f,301.5f+k*5.5f,3.2f,.12f,2,1.4f);
            for(int k=0;k<9;k++)Box(k%3==0?Ochre:Timber,195+k%3*1.7f,288+k/3*1.7f,.6f,1.4f,1.4f,1+Hash(k,1)*1.3f);
            // Cabins round the bay, wherever the ground is low and dry.
            string[] paints={Barn,Ochre,White,Barn,Timber};int built=0;
            for(int k=0;k<60 && built<13;k++)
            {
                float e=20+110*Hash(k,11),n=215+190*Hash(k,12),g=Ground(e,n);
                if(g<1.2f || g>9 || Ground(e+7,n)<.9f || Abs(n-300)<26 && e>105)continue;
                House(paints[built%5],e,n,g-1.5f,6+2*Hash(k,13),7+3*Hash(k,14),5,2.6f);built++;
            }
        }
        // Outline of a stack at the waterline, for its collision wall.
        public static V[] Rim(ChartedWater.Stack s)
        {
            var ring=new V[12];
            for(int k=0;k<12;k++)ring[k]=s.Point+Soundings.Unit(k*30)*s.Radius;
            return ring;
        }
    }
}

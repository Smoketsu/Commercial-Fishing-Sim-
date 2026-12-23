using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Metres east, up, north from the chart datum. Shared by practice, validation and offline review.
    // The inherited buyer, its physical face and all four markers stay in BoatBuilder.Harbor.
    public sealed partial class BellPort
    {
        // Undersides of the quay's lanterns, where the main game puts real light. Metres east, up and north, as in the boxes below.
        public static readonly V[] Lanterns={At(204,6.3f,285),At(204,6.3f,315),At(190.9f,6.3f,285),At(190.9f,6.3f,297),At(186.9f,6.3f,300),At(186.9f,6.3f,314)};
        public readonly Dictionary<string,List<V>> Faces=new Dictionary<string,List<V>>();
        const string Red="A13B2B",Gold="D6A33F",Tin="536979",Tar="292E33",Lime="E4E3CE",
            Glass="203846",Rust="87462D",Beam="594539",Metal="96A1A1",Lamp="FFD588",Blue="235979";
        static readonly V X=V.UnitX,Y=V.UnitY,Z=V.UnitZ;
        static V At(float e,float h,float n)=>new V(e,h,n);
        void Tri(string c,V a,V b,V d)
        {
            if(!Faces.TryGetValue(c,out var list))Faces[c]=list=new List<V>();
            list.Add(a);list.Add(b);list.Add(d);
        }
        void Face(string c,V a,V b,V d,V f){Tri(c,a,b,d);Tri(c,a,d,f);}
        void Slab(string c,V p,V u,V v,V w)
        {
            // Half extents in a right-handed basis.
            for(int i=0;i<3;i++)
            {
                Face(c,p+u-v-w,p+u+v-w,p+u+v+w,p+u-v+w);
                Face(c,p-u-v-w,p-u-v+w,p-u+v+w,p-u+v-w);
                (u,v,w)=(v,w,u);
            }
        }
        void Box(string c,float e,float h,float n,float length,float height,float width)=>
            Slab(c,At(e,h,n),X*(length*.5f),Y*(height*.5f),Z*(width*.5f));
        void Bar(string c,V a,V b,float width,float depth=0)
        {
            var u=V.Normalize(b-a);
            var v=V.Normalize(V.Cross(Abs(u.Y)>.98f?Z:Y,u));
            Slab(c,(a+b)*.5f,(b-a)*.5f,v*(width*.5f),V.Cross(u,v)*((depth>0?depth:width)*.5f));
        }
        void Round(string c,float e,float h,float n,float r,float height,float top=0)
        {
            V a=At(e,h,n),b=a+height*Y;
            V Dir(int i)=>At(Cos(i*PI/10),0,Sin(i*PI/10));
            for(int j=0;j<20;j++)
            {
                V d=Dir(j),f=Dir(j+1),u=a+r*d,v=a+r*f,w=b+(top>0?top:r)*f,t=b+(top>0?top:r)*d;
                Face(c,u,t,w,v);Tri(c,a,u,v);Tri(c,b,w,t);
            }
        }
        void Window(float e,float h,float n,bool lit,bool divided)
        {
            Box(Lime,e,h,n,.13f,1.8f,1.64f);
            Box(lit?Lamp:Glass,e+.073f,h,n,.04f,1.57f,1.39f);
            if(!divided)return;
            Box(Lime,e+.1f,h,n,.06f,1.66f,.075f);
            Box(Lime,e+.1f,h,n,.06f,.075f,1.5f);
            Box(Lime,e+.14f,h-.88f,n,.23f,.12f,1.83f);
        }
        // Front gable faces the water. The two long walls run inland.
        void Shed(float e,float n,float y,float length,float span,float height,float pitch,
                  string paint,string roof,bool yard=false)
        {
            float a=n-span/2,b=n+span/2,h=y+height,l=e-length;
            Box(paint,e-length/2,y+height/2,n,length,height,span);
            Tri(paint,At(e,h,a),At(e,h+pitch,n),At(e,h,b));
            Tri(paint,At(l,h,b),At(l,h+pitch,n),At(l,h,a));
            foreach(int s in new[]{-1,1})
            {
                var edge=At(e,h,n+s*span/2);
                var peak=At(e,h+pitch,n);
                var slope=V.Normalize(edge-peak);
                var mid=(peak+edge)/2-X*length/2+slope*.17f;
                Slab(roof==Tar?"374044":roof,mid,X*(length/2+.29f),V.Cross(slope,X)*.13f,slope*(V.Distance(peak,edge)/2+.17f));
                if(!yard)continue;
                Bar(Lime,peak+.3f*X,edge+.3f*X+slope*.34f,.16f,.32f);
                Box(Lime,e+.035f,y+height/2,edge.Z,.15f,height,.22f);
                for(float i=l+1;i<e-.5f;i+=.74f)
                    Bar(Tin,peak+(i-e)*X+Y*.13f,edge+(i-e)*X+Y*.13f,.055f);
                for(float i=l+2;i<e-1;i+=3.2f)
                {
                    Box(Lime,i,h-2,edge.Z+s*.06f,1.87f,1.9f,.12f);
                    Box(Glass,i,h-2,edge.Z+s*.14f,1.68f,1.69f,.06f);
                    Box(Lime,i,h-2,edge.Z+s*.19f,.075f,1.72f,.065f);
                }
            }
            if(!yard)
            {
                Window(e,y+2,n-2,false,false);Window(e,y+2,n+2,(int)e%7==0,false);
                Box(Tar,e+.04f,y+1.23f,n,.14f,2.46f,1.3f);
                Box(Beam,l+2,h+pitch,n-1,.7f,2,.7f);return;
            }
            for(float z=a+.32f;z<b;z+=.34f)
            {
                float rise=height+pitch*(1-2*Abs(n-z)/span);
                Box(paint==Red?"802E24":Tin,e+.01f,y+rise/2,z,.06f,rise,.047f);
            }
            Box(Tar,e+.05f,y+.24f,n,.15f,.48f,span);
            Window(e+.07f,h+pitch*.39f,n,false,true);
            for(int i=-1;i<=1;i++)
            {
                Window(e+.07f,h-1.67f,n+i*span*.294f,i==1,true);
                if(paint==Red)Window(e+.07f,y+2.35f,n+i*span*.294f,false,true);
            }
            if(paint==Red)return;
            Box(Tar,e+.08f,y+2,n,.18f,4,5);
            for(int i=0;i<8;i++)Box(Metal,e+.2f,y+4-i*.21f,n,.14f,.19f,5.1f);
            Box(Lamp,e+.32f,y+4.34f,n,.27f,.23f,2.1f);
        }
        void Works()
        {
            Shed(190,291,.65f,31,13,7.5f,4.6f,Red,Tar,true);
            Shed(186,307,.65f,26,15,9,3,"607E8C",Tar,true);
            Shed(139,275,2.6f,21,14,6,3,Gold,Tar,true);
            Shed(139,312,2.6f,37,17,9.5f,4,Tin,Metal,true);
            Shed(146,337,2.6f,35,19,7,3,"607E8C",Tin,true);
            // Soot-stained kiln, two lime bands and inspection ladder.
            Round(Tar,154,.65f,315,2.35f,35,1.35f);
            for(int i=0;i<8;i++)
                Round(i==6||i==7?Lime:Beam,154,3+4*i+(i>=6?1.65f:0),315,2.36f-i*.1143f-(i>=6?.05f:0),i>=6?1.1f:.23f);
            Round(Tar,154,35.4f,315,1.57f,.6f);
            foreach(int s in new[]{-1,1})
                Bar(Metal,At(156.48f,2,315+s*.32f),At(155.56f,36,315+s*.32f),.07f);
            for(int j=0;j<90;j++)Box(Metal,156.48f-j*.0102f,2+.38f*j,315,.06f,.06f,.68f);
            // Enclosed ice conveyor exits above the old shutter. Cart travels below the outlet.
            V feed=At(185,7.2f,306),outlet=At(198,3.35f,306);
            Bar(Metal,feed,outlet,2.1f,1.32f);
            for(int i=0;i<7;i++)
            {
                var p=V.Lerp(feed,outlet,i/7f);Bar(Tin,p,p+.14f*V.Normalize(outlet-feed),2.21f,1.42f);
            }
            Box(Tin,198,3.02f,306,1.5f,1.57f,1.6f);
            foreach(int s in new[]{-1,1})
                Box(Tar,196,2.36f,306+1.24f*s,.23f,3.5f,.23f);
            for(int i=0;i<2;i++)Box(Gold,201.9f,.675f,304.55f+i*2.9f,13,.025f,.08f);
        }
        void Apron()
        {
            // Posts and edge paint down both sides, j posts at four metre steps.
            for(int j=0;j<14;j++)
            {
                float e=157+j*4;
                foreach(int side in new[]{-1,1})
                {
                    float z=300+side*16.78f;
                    Box(Beam,e,.13f,z,.41f,1.87f,.42f);
                    Box(Tar,e,-.2f,z,.44f,.62f,.44f);
                    Box(j%2==0?Gold:Tar,e,.72f,z,3.95f,.14f,.3f);
                }
            }
            for(int i=0;i<4;i++)
            for(int j=0;j<2;j++)
            for(int k=0;k<1+(i+j)%3;k++)
            {
                float e=194+1.62f*i,y=1.13f+k*.86f,z=286+j*4;
                Box(k==2?Blue:Lime,e,y,z,1.38f,.76f,1.11f);
                Box(Metal,e,y+.35f,z,1.48f,.12f,1.19f);
                Box(Beam,e,y-.41f,z,1.3f,.1f,1);
                Box(Tin,e+.695f,y+.19f,z,.03f,.085f,.4f);
            }
            foreach(float z in new[]{285,315})
            {
                Box(Tar,204,3.65f,z,.18f,6,.18f);
                Box(Tar,204,6.55f,z,1.8f,.23f,.62f);
                Box(Lamp,204,6.41f,z,1.72f,.12f,.56f);
            }
            Round(Tar,202,.65f,312,1,1);
            Round(Gold,202,1.65f,312,.63f,2.76f);
            V hinge=At(202,4,312),elbow=At(201,8,307),tip=At(206,6,310);
            Bar(Gold,hinge,elbow,.73f,.93f);Bar(Gold,elbow,tip,.48f,.62f);
            Bar(Tar,hinge-X*.32f,elbow-X*.41f,.19f);
            Bar(Metal,hinge+Z,elbow+Z*.12f,.25f);
            // The hoist is rigged by BellShift.
            Round(Tar,201,7.7f,307,.54f,.65f);
        }
        void Slip()
        {
            // Laid up on keel blocks, bow north. Longitudinal sections with a rising sheer.
            const float e=181;
            foreach(int s in new[]{-1,1})
            {
                Box(Tar,e+s*1.65f,.72f,338,.26f,.17f,22);
                for(int i=0;i<4;i++)Box(Beam,e+s*1.65f,1.38f,331+4*i,.33f,1.26f,.5f);
            }
            float[] z={329,331,340,344,347,348},w={2.1f,2.96f,3,2.5f,1,.09f};
            float[] h={4.1f,4,4.1f,4.5f,5.2f,5.5f};
            V Hull(int i,int s,int row)=>At(e+s*w[i]*(row==0?.43f:1),
                row==0?1.08f:row==1?2:row==2?h[i]-.16f:h[i],z[i]);
            for(int i=1;i<z.Length;i++)
            {
                for(int j=0;j<3;j++)
                {
                    string c=j==0?Rust:j==1?Blue:Lime;
                    foreach(int s in new[]{-1,1})
                    {
                        int a=s>0?i-1:i,b=s>0?i:i-1;
                        Face(c,Hull(a,s,j),Hull(a,s,j+1),Hull(b,s,j+1),Hull(b,s,j));
                    }
                }
                Face(Tin,Hull(i-1,-1,3),Hull(i,-1,3),Hull(i,1,3),Hull(i-1,1,3));
            }
            foreach(int i in new[]{0,z.Length-1})
            for(int j=0;j<3;j++)
            {
                int s=i==0?1:-1;
                Face(j==0?Rust:Blue,Hull(i,s,j),Hull(i,-s,j),Hull(i,-s,j+1),Hull(i,s,j+1));
            }
            Box(Lime,e,5.3f,341,4.52f,2.8f,5.3f);
            Box(Glass,e,6.12f,341,4.62f,.89f,5.43f);
            Box(Lime,e,6.93f,341,4.99f,.35f,5.82f);
            for(int i=-2;i<=2;i++)Box(Lime,e,6.16f,341+i*1.1f,4.7f,1,.115f);
            Box(Tar,e,8.72f,339,.24f,9.58f,.24f);
            Box(Lime,e,11.36f,339,4,.18f,.21f);
            foreach(int s in new[]{-1,1})
                Bar(Tar,At(e,12,339),At(e+s*2.41f,4,330),.056f);
            for(int i=0;i<6;i++)Round(i%3==0?Gold:Tar,e,4+i*.315f,334,2.08f,.31f);
        }
        void Town()
        {
            string[] tints={Lime,Tin,Red,"547267",Gold,Metal};
            var rng=new Random(61);
            for(int j=0;j<5;j++)
            {
                float e=17+j*20;
                Box("595D59",e+3,2.622f,290,5,.04f,210);
                for(int k=0;k<16;k++)
                {
                    if(rng.Next(9)==0)continue;
                    float n=185+k*15+rng.Next(2);
                    if(BellWater.Gap(BellWater.P(e+2,n),BellWater.Land[0])>-10)continue;
                    Shed(e,n,2.6f,10+rng.Next(4),8+rng.Next(3),3.6f+rng.Next(4),3,
                        tints[rng.Next(tints.Length)],rng.Next(4)==0?Red:Tar);
                }
            }
        }
        void Frontage()
        {
            // Three grades of repair over the old pile line, then a darker high-water mark.
            for(int i=0;i<14;i++)
            {
                float e=154.4f+4*i;
                Box(i%4==0?Metal:Tin,e,.38f,283.06f,3.9f,.54f,.1f);
                Box("383F38",e,.01f,283.04f,3.92f,.29f,.07f);
                Bar(Beam,At(e-1.4f,-.21f,283.09f),At(e+1.4f,.65f,283.09f),.14f);
            }
            // Wet timber, flaking paint, a boarded gate, flashing and extractor cowls.
            for(int i=0;i<33;i++)
            {
                float n=285+.36f*i;
                Box(i%4==0?Beam:Rust,190.095f,1.27f,n,.06f,.12f+.38f*Abs(Sin(i*13)),.12f);
            }
            Box(Beam,182,2.33f,284.36f,4,3.34f,.23f);
            for(int i=0;i<6;i++)Box(Rust,182,.9f+.54f*i,284.23f,3.88f,.49f,.11f);
            Bar(Beam,At(180,1,284.16f),At(184,3.72f,284.16f),.17f);
            Box(Beam,174.5f,4.61f,284.37f,31,.17f,.22f);
            foreach(float e in new[]{161,171,181})
            {
                Round(Metal,e,11,307,.41f,3.1f);
                Round(Tar,e,14.1f,307,.8f,.38f,.26f);
            }
            foreach(float n in new[]{328,337,346})
            {
                Round(Metal,152,2.6f,n,3.42f,6);
                Round(Tin,152,8.6f,n,3.45f,.72f,.71f);
                Round(Tar,152,9.32f,n,.71f,.3f);
            }
            // Short switchbacks connect the flat yard and the industrial street.
            Box("595D59",115,2.64f,240,5,.08f,80);
            Box("595D59",115,2.64f,371,5,.08f,42);
            Box("595D59",59,2.665f,253.5f,117,.06f,4);
            Box("595D59",59,2.665f,358.5f,117,.06f,4);
            Box("595D59",105,2.64f,315,6,.08f,75);
            Box(Tin,143,2.62f,299,21,.09f,5);
            Bar(Tin,At(153,2.6f,299),At(167,.68f,299),4,.19f);
        }
        // Shores 9..13 keep the original collision and waterline. Only the dry cap steps back.
        public static V[] DryCap()
        {
            var ring=(V[])BellWater.Land[0].Clone();
            ring[9]-=X*6;ring[10]-=X*5+Z*3;ring[11]-=X*6+Z*2;
            ring[12]-=X*4+Z*3;ring[13]-=X*6+Z*7;
            return ring;
        }
        void Strand()
        {
            V[] lower=BellWater.Land[0],upper=DryCap();
            V Edge(int k)=>BellWater.EN(lower[k]);
            V Top(int k)=>BellWater.EN(upper[k])+Y*2.6f;
            for(int k=9;k<13;k++)
            {
                int steps=(int)(V.Distance(Edge(k),Edge(k+1))/2.15f);
                V Point(int i,int j)
                {
                    float u=i/(float)steps;
                    V foot=V.Lerp(Edge(k),Edge(k+1),u),crest=V.Lerp(Top(k),Top(k+1),u);
                    if(j==0)return foot-Y*1.1f;
                    if(j==4)return crest;
                    float seed=(i==steps?k+1:k)+.037f*(i%steps);
                    float rough=Cos(162*seed+7*j)*.44f+Sin(72*seed+4*j)*.47f;
                    return V.Lerp(foot,crest,j*.25f+.095f*rough)+Y*(.35f+rough*(j==3?1.13f:.65f));
                }
                for(int i=0;i<steps;i++)for(int j=0;j<4;j++)
                {
                    V a=Point(i,j),b=Point(i+1,j),c=Point(i+1,j+1),d=Point(i,j+1);
                    Tri(j==0?"343B3E":i%3==0?"555953":"454A49",a,b,c);
                    Tri(j==3?"595E48":j==0?"343B3E":"555953",a,c,d);
                }
                // Terminate each end against the unmodified coast wall.
                if(k==9||k==12)
                {
                    int i=k==9?0:steps;
                    V anchor=Edge(k==9?k:k+1)+Y*2.6f;
                    for(int j=0;j<4;j++)
                    {
                        var a=Point(i,j);var b=Point(i,j+1);
                        Tri("454A49",a,b,anchor);Tri("454A49",b,a,anchor);
                    }
                }
            }
        }
        void Wall()
        {
            // Nested glacial valleys, talus slopes, basalt benches and snow in the ravines.
            const int half=112,levels=39;
            var points=new V[half*2+1,levels+1];
            for(int i=-half;i<=half;i++)
            for(int j=0;j<=levels;j++)
            {
                float t=j/(float)levels,z=10f*i;
                float a=z*.006f+.085f*Sin(t*5+z*.009f);
                float ridge=Sin(a*3)+.4f*Cos(8*a)+.25f*Sin(18*a+.9f*t)+.09f*Sin(35*a);
                float valley=Exp(-Pow((z-55)/213,2));
                float peak=349-166*valley+47*Sin(1.7f*a)+30*ridge+18*Cos(6*a);
                float recess=Abs(Sin(4*a+.13f*Sin(11*a)));
                float rattle=Cos(i*132.17f+j*20.26f)+.4f*Sin(j*352.7f+i*24);
                float x=3-t*(680+220*valley-79*ridge+39*recess+13*rattle);
                float h=2.6f+peak*(.47f*t+.53f*t*t)+t*(8*Sin(t*46+ridge)+3*rattle);
                points[i+half,j]=At(x,h,300+z+t*(16*Sin(a*2)+2*rattle));
            }
            for(int i=0;i<half*2;i++)for(int j=0;j<levels;j++)
            {
                V a=points[i,j],b=points[i+1,j],c=points[i,j+1],d=points[i+1,j+1];
                void Rock(V p,V q,V r)
                {
                    V up=V.Normalize(V.Cross(q-p,r-p));
                    float z=(p.Z+q.Z+r.Z)/3-300;
                    float h=(p.Y+q.Y+r.Y)/3;
                    float snow=302+43*Sin(z*.008f)+33*Cos(z*.021f)-66*Pow(Abs(Cos(z*.035f+h*.004f)),9);
                    float bands=Sin(h*.26f+.003f*z);
                    string col=up.Y<.31f?"343B3E":up.Y<.57f?"454A49":
                        up.Y<.72f||h>204?bands<-.4f?"454A49":"555953":
                        h<88?"566238":bands>.05f?"696D44":"595E48";
                    if(h>snow&&up.Y>.61f)col="C8D3D3";
                    Tri(col,p,q,r);
                }
                Rock(a,c,d);Rock(a,d,b);
            }
        }
        void Details()
        {
            // Abrasion rings, paired hydraulic hoses, swivels and the reeved sheave.
            for(int i=0;i<3;i++)Round(Tar,202,1.82f+i*.85f,312,.69f,.105f);
            foreach(int side in new[]{-1,1})
            {
                V offset=Z*(side*.315f);
                V p=At(201,8.54f,307)+offset;
                Bar(Tar,At(201.67f,4.6f,312)+offset,p,.092f);
                Bar(Tar,p,At(206,6.4f,310)+offset,.092f);
                Box(Gold,206,6.03f,310+side*.24f,.65f,.79f,.1f);
            }
            Box(Tar,206,6,310,.53f,.6f,.51f);
            // Raised access walk beside the conveyor with handrails and stairs.
            Box(Tin,192,3.45f,308.12f,11,.18f,1.58f);
            foreach(float z in new[]{307.4f,308.84f})
            {
                for(int j=0;j<=6;j++)
                    Box(Metal,186.5f+j*1.82f,3.84f,z,.09f,1.64f,.09f);
                Box(Gold,192,4.61f,z,11.2f,.09f,.09f);
                Box(Metal,192,4.16f,z,11.2f,.07f,.07f);
                Bar(Tar,At(197.45f,3.45f,z),At(200.48f,.68f,z),.16f,.2f);
                Bar(Gold,At(197.45f,4.61f,z),At(200.48f,1.84f,z),.09f);
                Box(Gold,200.48f,1.24f,z,.08f,1.18f,.08f);
            }
            for(int j=0;j<11;j++)Box(Metal,197.62f+.27f*j,3.27f-.238f*j,308.12f,.32f,.09f,1.43f);
            foreach(float x in new[]{189,194,197})Box(Tar,x,2.05f,308.13f,.22f,2.8f,.23f);
            // Spare floats, net drum hoops and handrail around the dry-docked seiner.
            for(int j=0;j<14;j++)
            {
                float a=j*PI/7;
                Box(Gold,181+2.1f*Sin(a),5.83f,334+2.1f*Cos(a),.29f,.34f,.29f);
            }
            foreach(int side in new[]{-1,1})
            {
                float x=181+side*2.86f;
                for(int i=0;i<7;i++)Box(Lime,x,4.5f,331+i*1.49f,.058f,1,.058f);
                Box(Lime,x,4.95f,335.5f,.09f,.09f,9.1f);
                Bar(Tar,At(x,4.1f,337),At(181,12.8f,339),.055f);
            }
            // Power and wash-down pipes between tanks and the plant.
            for(int j=0;j<3;j++)
            {
                Box(Metal,155.6f,4.5f+j*.45f,331,.24f,.24f,30);
                Box(Rust,155.6f,3.5f,328+j*9,.31f,4,.31f);
            }
            for(int j=0;j<3;j++)
            {
                Box(Tar,155.6f,5.06f,321+8*j,.34f,1.57f,.09f);
                Box(Tar,155.6f,3.37f,321+8*j,.18f,1.6f,.18f);
            }
            // Rubber tire fenders chained inside the existing southern apron.
            for(int j=0;j<10;j++)
            {
                V centre=At(167+4*j,.42f,283.19f);
                V Rim(int i)=>centre+.54f*At(Cos(PI*i/6),Sin(PI*i/6),0);
                for(int i=0;i<12;i++)Bar("191E22",Rim(i),Rim(i+1),.27f,.24f);
                Bar(Metal,centre+Y*.46f,centre+Y*.75f+Z*.19f,.075f);
            }
        }
        // Site office and two storehouses.
        void Stores()
        {
            Shed(121,232,2.6f,19,12,5.2f,3.3f,"547267","374044");
            Shed(151,223,2.6f,22,11,4.5f,2.2f,"607E8C","374044");
            Shed(128,366,2.6f,10,8,4,2.2f,Red,"374044");
        }
        void Yard()
        {
            // Raised drain grates and parallel guide stripes on the dirty side.
            foreach(float e in new[]{193.5f,202.4f})
            {
                Box("191E22",e,.665f,297,.49f,.025f,8);
                for(int i=0;i<39;i++)Box(Metal,e,.682f,293.14f+i*.2f,.41f,.018f,.058f);
            }
            // Wall-side services leave the central apron open.
            foreach(float n in new[]{285,297,300,314})
            {
                float e=n<299?190.45f:186.45f;
                Box(Tar,e,3.77f,n,.15f,6.21f,.15f);
                Box(Tar,e,6.65f,n,.75f,.19f,.64f);
                Box(Lamp,e+.19f,6.5f,n,.32f,.17f,.45f);
                for(int i=0;i<3;i++)Box(Metal,e-.11f,1.1f+i*2.21f,n,.72f,.08f,.21f);
            }
            foreach(float n in new[]{302,311.8f})
            {
                Box(Tar,186.18f,2.04f,n,.26f,2.78f,1.61f);
                Box("374044",186.32f,2.04f,n,.09f,2.6f,1.44f);
                Box(Glass,186.39f,2.61f,n,.07f,.73f,1.14f);
                Box(Metal,186.42f,1.94f,n-.5f,.08f,.065f,.34f);
            }
            // Galvanized service sign with a simple enamel herring.
            Box(Tar,190.22f,4.97f,291,.26f,1.51f,4.47f);
            Box(Blue,190.37f,4.97f,291,.07f,1.31f,4.3f);
            V c=At(190.42f,4.97f,291);
            Tri(Lime,c-1.63f*Z,c+Y*.39f,c+Z*.98f);
            Tri(Lime,c-1.63f*Z,c+Z*.98f,c-Y*.39f);
            Tri(Lime,c+Z*.86f,c+Z*1.54f+Y*.42f,c+Z*1.54f-Y*.42f);
            Box(Tar,190.43f,5.03f,290.04f,.04f,.105f,.105f);
            // Pallet stack, a wash-down hose and careworn curb on the north apron.
            for(int i=0;i<8;i++)
            {
                Box(Beam,193,.72f+i*.19f,313,2.13f,.12f,1.65f);
                foreach(int s in new[]{-1,1})Box(Rust,193,.82f+i*.19f,313+s*.65f,2,.09f,.18f);
            }
            for(int i=0;i<4;i++)
            for(int j=0;j<16;j++)
            {
                V Coil(int k)=>At(196,.72f+.103f*i,313)+At(Cos(PI*k/8),0,Sin(PI*k/8))*.82f;
                Bar("264050",Coil(j),Coil(j+1),.11f);
            }
            for(int j=0;j<9;j++)Box(j%2==0?Gold:Tar,213.02f,.759f,285+j*2,.36f,.22f,1.96f);
            // Broken-up paint along the lower siding, biased toward exposed corners.
            var rng=new Random(84);
            for(int i=0;i<185;i++)
            {
                float z=284.62f+(float)rng.NextDouble()*12.64f;
                float h=1.17f+Pow((float)rng.NextDouble(),3)*6.8f;
                Box(i%3==0?"87462D":"C3AC8D",190.066f,h,z,.022f,.03f+.132f*(float)rng.NextDouble(),.025f+.09f*(float)rng.NextDouble());
            }
        }
        public BellPort(){Works();Apron();Slip();Town();Frontage();Strand();Wall();Details();Stores();Yard();}
        // The working gear on the apron and slip without buildings, town or land, which BellArt draws instead.
        // gear: only there to tell this constructor from the others.
        BellPort(string gear){Apron();Slip();Details();Yard();}
        public static BellPort Gear()=>new BellPort("gear");
    }
}

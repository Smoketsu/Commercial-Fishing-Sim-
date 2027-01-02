using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        // Local to the seaward edge of the village. Positive u runs inland to the west.
        static V Bank=>P(-30,0,-96);
        static float Grade(float u,float z)
        {
            float edge=Inlet.Ease(0,17,Min(35-z,z+62));
            float fold=1.22f*Sin(.102f*z+.06f*u)+1.5f*Sin(.11f*u-.046f*z)+.45f*Sin(.27f*z);
            float pier=Inlet.Ease(63,57,u)*Inlet.Ease(15,23,z);
            return 1.06f-pier*Inlet.Ease(23,30,z)*3.2f+edge*(1-pier)*(Inlet.Ease(6,86,u)*23+fold*Inlet.Ease(6,35,u))+.16f*Sin(z*.45f+u*.92f);
        }
        void Village()
        {
            Begin("Low water • split ledges",Bank);
            int n=44; // Exact shared elevation samples along the mainland seam.
            V Point(int i,int j)
            {
                float u=107f*i/n,z=-62+97f*j/n;
                return P(-u,Grade(u,z),z);
            }
            for(int i=0;i<n;i++)
            for(int j=0;j<n;j++)
            {
                soil=i<4?Soil.Heath:Soil.Turf;
                Quad(Shade(i<4?0x8f836b:0x5f6741,.92f+.04f*((i*7+j)%5)),
                     Point(i,j),Point(i+1,j),Point(i+1,j+1),Point(i,j+1));
            }
            soil=Soil.Plain;
            // Close the full perimeter below the waves, with a dark intertidal strip.
            void Edge(V a,V b)
            {
                V pa=P(a.X,Min(a.Y-.03f,.23f),a.Z),pb=P(b.X,Min(b.Y-.03f,.23f),b.Z);
                Quad(0x6c6354,b,pb,pa,a);Quad(0x313e39,pb,pb+Y*Deep,pa+Y*Deep,pa);
            }
            for(int i=0;i<n;i++)
            {
                Edge(Point(0,i),Point(0,i+1));Edge(Point(n,i+1),Point(n,i));
                Edge(Point(i+1,0),Point(i,0));Edge(Point(i,n),Point(i+1,n));
            }
            // West and north cuts are skirted by boulder aprons and sea grass.
            var r=new Random(141);
            float Pick(float a,float b)=>a+(float)r.NextDouble()*(b-a);
            for(int i=0;i<124;i++)
            {
                float u=Pick(1.5f,105),z=i<93?35-Pick(1.42f,5):-62+Pick(1.7f,4.2f);
                float d=Min(1.8f,Min(35-z,z+62)*.94f);
                if(u<=63 && z>=0)continue;
                float elevation=Grade(u,z)+Pick(.24f,1.4f);
                if(!distant || i%3==0)
                    Rock(P(-u,0,z),Min(1.8f,u*.89f),elevation,d,0,distant?5:7);
            }
            for(int i=0;i<39;i++)
            {
                float z=-60+i*2.41f;
                if(z>23)break;
                B(0x423f36,-.09f,.39f,z,.26f,1.86f,2.43f);
                if(distant)continue;
                for(int k=0;k<4;k++)
                    Box(Shade(0x847963,.76f+.08f*((i+3*k)%6)),P(-.01f,k*.31f+.085f,z),
                        P(.32f,.298f,2.385f));
            }
            homes=Begin("Village houses",Bank); // Every Cottage goes here, apart from what stands around it.
            rooms.Clear();
            Begin("Net Loft Row • tide houses",Bank);
            // The public walk faces the north approach. Regular post spacing is
            // interrupted at the two stairs and by projecting loading platforms.
            for(int i=0;i<6;i++)
            {
                float u=5.6f+i*10.2f;
                float h=1.75f+(i%3)*.16f;
                float depth=i%2==0?11:9.6f;
                float z=34.96f-depth*.5f-(i%3==0?0:.55f);
                for(int k=0;k<3;k++)
                    B(k==1?0x56463a:0x423930,-u,h-.39f-k*.125f,z+depth*.5f-.14f,10.16f,.115f,.21f);
                B(0x5e5243,-u,h-.22f,z,10.14f,.44f,depth);
                for(int j=0;j<5;j++)
                {
                    V foot=P(-u+4.56f-j*2.27f,-1,z+depth*.5f-.13f);
                    Pole(0x49392b,foot,foot+Y*(h+1.78f),.133f,7);
                    if(distant)continue;
                    Pole(0x293731,foot,foot+Y*1.46f,.147f,7);
                    Pole(0x261f1d,foot+Y*1.46f,foot+Y*1.54f,.144f,7);
                    Pole(0x372b25,foot-Z*3.6f,foot-Z*3.6f+Y*(h+1),.166f);
                    if(j%3==0)Loop(iron,foot+P(0,1.98f,.23f),Y*.33f,X*.33f,.089f);
                    Pole(0xa69476,foot+Y*(h+1.78f),foot+Y*(h+1.86f),.14f,7);
                    if(j<4)
                    {
                        Pole(wood,foot+Y*.99f,foot-X*2.27f+Y*(h+.87f),.075f,5);
                        Pole(salt,foot+Y*(h+1.52f),foot-X*2.27f+Y*(h+1.52f),.038f,5);
                    }
                }
                if(!distant)
                {
                    for(int s=-1;s<=1;s+=2)
                        Pole(iron,P(-u+s*4.54f,h,z+depth*.5f-.16f),P(-u+s*4.54f,h+3.3f,z+depth*.5f-.16f),.058f);
                    for(int j=-6;j<6;j++)
                        Pole(iron,Festoon(i,j),Festoon(i,j+1),.021f,4);
                    for(int j=0;j<4;j++)
                    {
                        V at=P(-u+3.5f-j*.35f,h+.27f,z+depth*.5f-.53f);
                        Pole(j%2==0?rust:teal,at,at+Y*.39f,.124f,7,.054f);
                        Pole(white,at-Y*.19f,at,.126f,7);
                    }
                    if(i==2)
                    {
                        for(int j=0;j<3;j++)
                        {
                            V pos=P(-u+2.19f-j*1.54f,h,z+1);
                            Pot(pos);Pot(pos+Y*.58f);
                        }
                    }
                }
                if(i==2)continue;
                int[] walls={0x8f4735,0x877b67,0x787f75,0xd4cdb1,0x586971,0xb6a381};
                Cottage(P(-u,h,z-1.55f),PI*-.5f,7.54f+(i%2)*.55f,6.92f,
                    i==3?7.48f:4.8f+(i%3)*.51f,walls[i]);
            }
            for(int i=0;i<7;i++)
            {
                // Gaps for the road up to the tank and for both working slips.
                if(i==4)continue;
                Cottage(P(-7.5f-i%3,1.42f,-54+i*10.6f),0,8.4f,9,i==5?7:5.45f,
                    i%2==0?0x7d7667:0x9f5544);
            }
            Begin("Upper lane • clapboards",Bank);
            for(int j=0;j<4;j++)for(int k=0;k<6;k++)
            {
                if((j==0 && (k==4||k==3)) || (j==2 && k==4) || (j==3 && k==0))continue;
                float u=21+j*13.4f+Pick(-1.6f,1.6f);
                float z=-49+k*12.3f+Pick(-.84f,.84f);
                int[] walls={0xdfd7bd,0x9f4932,0xb7b7a9,0xbba06c,0x64787a,0xe7dfcc,0x928875};
                float a=k>3 && (j+k)%3!=0?-PI/2:0;
                Cottage(P(-u,Grade(u,z)+.34f,z),a,Pick(6.7f,8.53f),Pick(8.1f,9.52f),
                    Pick(5.95f,8.21f),walls[(k+3*j)%7]);
            }
            Begin("Walk • festoons and porch lamps",Bank,InletMotion.Lamps,glow:true);
            for(int i=0;i<6;i++)
            {
                for(int j=-6;j<=6;j++)
                    Ball(0xffc26a,Festoon(i,j)-Y*.093f,new V(.088f),6,4);
                if(i==2)continue;
                float z=34.96f-(i%3==0?0:.55f)-(i%2==0?11:9.6f)*.5f+2.04f;
                for(int s=-1;s<=1;s+=2)
                {
                    // A few lit rooms behind the sash at the end of the shift.
                    if((i+s)%3!=0)
                        B(0xffb76b,-5.6f-i*10.2f+s*(7.54f+i%2*.55f)*.26f,
                          1.75f+i%3*.16f+.64f*(i==3?7.48f:4.8f+i%3*.51f),z+.113f,1.04f,1.24f,.02f);
                    B(0xffba67,-5.6f-i*10.2f+s*.98f,3.79f+i%3*.16f,z,.14f,.28f,.35f);
                }
            }
            // More lit rooms, on the fronts of the houses that are not on the pier.
            for(int plain=0;plain<2;plain++)          // 0: for the detailed models. 1: for the simple shapes, whose glass stands farther out.
            {
                if(plain==1)Begin("Village rooms • plain",Bank,InletMotion.Lamps,glow:true);
                for(int home=0;home<rooms.Count;home++)
                {
                    var (p,yaw,w,d,h,tall)=rooms[home];
                    shift=p;angle=yaw;
                    // outward: distance from the wall. Just clear of the glass, and behind the detailed model's glazing bars.
                    float outward=plain==1?.2f:.0147f*d+.006f;
                    for(int k=0;k<4;k++)              // The four front windows, low to high.
                        if((home*3+k*2)%5<2)
                            B(0xffb76b,d*.5f+outward,h*(k<2?.24f:.64f),(k%2*2-1)*w*.26f,.008f,1.24f*h/(tall?7.2f:5.5f),1.02f*w/8);
                }
            }
            shift=default;angle=0;
            Begin("Gull Hill • chapel",Bank);
            V church=P(-47,Grade(47,1)+.4f,1);
            Cottage(church,-PI/2,9,12,7.8f,0xe8e3d0);
            shift=church+Z*4.1f;
            B(white,0,6.2f,0,3.55f,12.4f,3.55f);
            B(iron,0,12.37f,0,4.05f,.28f,4.05f);
            B(0x606865,0,13.7f,0,2.86f,2.5f,2.86f);
            for(int i=-1;i<=1;i+=2)for(int j=-1;j<=1;j+=2)
                B(white,i*1.4f,13.75f,j*1.4f,.37f,2.7f,.37f);
            B(white,0,15,0,3.47f,.33f,3.47f);
            Pole(0x446467,Y*15.1f,Y*21.6f,2.08f,8,.1f);
            Ball(ochre,Y*21.65f,new V(.23f),7,4);
            shift=default;
            Trees();
        }
        static V Festoon(int i,int j)=>P(-5.6f-i*10.2f+.756f*j,4.19f+i%3*.16f+.023f*j*j,34.8f-(i%3==0?0:.55f));
        int homes;                                // Number of the part that holds the houses.
        // Every house except those on the pier, which have their own lit rooms. As in Cottage. tall: which of the two models.
        readonly List<(V P,float Yaw,float W,float D,float H,bool Tall)> rooms=new List<(V,float,float,float,float,bool)>();
        // Colours the houses come in. Siding: the wall colour, as in Tools/Quay/models.py. Id: picks the plain shape's porch,
        // canopy, roof and dormers in Cottage, to match the detailed model.
        static readonly (string Name,int Siding,int Id)[] Homes={("Red",0x97483a,2),("Cedar",0x85796a,1),("Slate",0x5f7078,3),("Pale",0xdcd5bf,0)};
        // p: middle of the floor. yaw: radians. w, d, h: width, depth and eaves height. siding: wanted wall colour, of which
        // the nearest in Homes is used.
        void Cottage(V p,float yaw,float w,float d,float h,int siding)
        {
            static V Rgb(int c)=>P(c>>16&255,c>>8&255,c&255);
            var home=Homes[0];                    // The nearest colour.
            foreach(var other in Homes)
                if((Rgb(other.Siding)-Rgb(siding)).LengthSquared()<(Rgb(home.Siding)-Rgb(siding)).LengthSquared())home=other;
            bool tall=h>6.1f;                     // Two models, so that windows are never stretched much.
            int id=home.Id;
            if(yaw>-1 || p.Z<20)rooms.Add((p,yaw,w,d,h,tall));
            siding=home.Name=="Pale" && !tall?0xb39b6c:home.Siding;
            angle=yaw;
            float baseH=Min(4,p.Y);
            shift=p;
            if(p.Z<20)B(0x726c5d,0,-baseH*.5f,0,d-.16f,baseH+.08f,w-.18f);
            var around=mesh;                      // The part being made, which gets the foundation but not the house.
            mesh=Parts[homes];
            // The model is 8 wide, 9 deep and 5.5 or 7.2 to the eaves.
            mesh.Models.Add(new Model("House"+(tall?"Tall":"Low")+home.Name,p,yaw*180/PI,P(d/9,h/(tall?7.2f:5.5f),w/8)));
            int roof=id%6==3?0x994831:id%3==1?0x334349:0x465358;
            Shed(p,w,d,h,siding,roof,false);
            shift=p;
            B(white,0,h-.09f,0,d+.18f,.16f,w+.19f);
            if(!distant)
            {
                float x=d*.5f;
                B(white,x+.063f,h+.65f,0,.17f,1.16f,.95f);
                B(glass,x+.16f,h+.65f,0,.042f,.94f,.77f);
                B(white,x+.202f,h+.65f,0,.043f,.95f,.063f);
                for(float y=.15f;y<h-.1f;y+=.27f)
                {
                    // Narrow lap shadows on both exposed walls.
                    int c=Shade(siding,.71f);
                    Quad(c,P(x+.012f,y,-w*.5f),P(x+.012f,y+.036f,-w*.5f),
                        P(x+.012f,y+.036f,w*.5f),P(x+.012f,y,w*.5f));
                    B(c,0,y,w*.5f,d,.027f,.04f);
                }
                for(int sign=-1;sign<=1;sign+=2)
                {
                    B(white,x+.14f,1.18f,sign*.81f,.12f,2.36f,.12f);
                    B(white,x+.09f,h*.64f-.79f,w*.26f*sign,.45f,.13f,1.57f);
                }
                if(id%3!=1)
                {
                    float canopy=Min(h*.61f,2.85f);
                    B(0x73604c,x+.86f,.097f,0,1.85f,.2f,w*.91f);
                    Box(id%2==0?teal:0x933f2e,P(x+.86f,canopy+.1f,0),P(2.04f,.17f,w*.93f),Q.CreateFromAxisAngle(Z,-.165f));
                    for(int i=-2;i<=2;i++)
                    {
                        if(i==0)continue;
                        float z=i*w*.203f;
                        B(white,x+1.56f,canopy*.5f,z,.102f,canopy,.102f);
                        B(white,x+1.56f,1.07f,z,.11f,.1f,w*.201f);
                        B(wood,x+1.56f,.44f,z,.1f,.07f,w*.201f);
                    }
                }
                if(h>6.1f && id%2==0)
                {
                    for(int side=-1;side<=1;side+=2)
                    {
                        B(siding,side*d*.25f,h+.76f,w*.28f,1.75f,1.82f,1.85f);
                        B(white,side*d*.25f,h+.86f,w*.28f+.96f,1.12f,1.35f,.12f);
                        B(glass,side*d*.25f,h+.86f,w*.28f+1.04f,.9f,1.12f,.09f);
                        B(roof,side*d*.25f,h+1.74f,w*.28f,2.12f,.19f,2.25f);
                    }
                }
            }
            angle=0;shift=default;mesh=around;
        }
    }
}

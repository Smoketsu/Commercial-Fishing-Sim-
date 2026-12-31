using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        // A local seed keeps trunk positions, heights and species identical at both detail levels.
        static int TreeKey(V p)=>Math.Abs((int)(p.X*737+p.Z*1289+p.Y*71));
        static readonly int[] Crowns={0x566b37,0x76813a,0x536839,0x394f30,0x69743b,0x667644,
            0x827e36,0xb57627,0xac5522,0xbbb343,0x73853d,0x3d5626};
        void Trees()
        {
            var r=new Random(71291);
            float Range(float a,float b)=>a+(b-a)*(float)r.NextDouble();
            for(int belt=0;belt<3;belt++)
            {
                for(int i=0;i<80;i++)
                {
                    float u=Range(68+belt*11,78+belt*11),z=Range(-58,30);
                    V p=P(-u,Grade(u,z)-1,z);
                    float h=Range(6,15.4f)+belt*1.45f;
                    if(i%4==0 || (z>6 && i%3==0))Crown(p,h*.89f);else Fir(p,h);
                }
            }
            for(int i=0;i<72;i++)
            {
                float u=Range(16,66),z=-43+12.3f*(i%6)+Range(-.85f,.85f);
                if(z>18 && u<58 || Abs(u-24)<4 && Abs(z+8)<6)continue;
                V p=P(-u,Grade(u,z)-.51f,z);
                if(i%4==2)Fir(p,Range(8,15));else Crown(p,Range(6.8f,12.7f));
            }
            for(int i=0;i<26;i++)
            {
                float u=Range(2,64),z=Range(16.7f,21.1f);
                V p=P(-u,Grade(u,z)-.36f,z);
                if(i%5==0)Fir(p,Range(8,13));
                else Crown(p,Range(5.8f,11.2f));
            }
            for(int i=0;i<18;i++)
            {
                float u=Range(57,73),z=Range(22,31);
                Crown(P(-u,Grade(u,z)-.54f,z),Range(4,9));
            }
            for(int i=0;i<8;i++)
            {
                float z=-49+i*10.6f;
                if(z>20)continue;
                Crown(P(-9,Grade(9,z)-.45f,z),Range(5.8f,10.4f));
            }
            Begin("Bank • bayberry and dune grass",Bank,range:210,fine:true);
            for(int i=0;i<90;i++)
            {
                float u=Range(60,104),z=Range(29,34.3f);
                V p=P(-u,Grade(u,z)-.1f,z);
                float h=Range(.51f,1.25f);
                Ball(Crowns[i%6],p,P(h,h*.76f,h*.67f),6,4);
                if(!distant)Grass(p+Z*.59f,.7f);
            }
        }
        void Grass(V p,float h)
        {
            for(int j=0;j<11;j++)
            {
                V a=p+P(.25f*Cos(j*2.4f),0,.24f*Sin(j*2.4f));
                V tip=a+P(.17f*Cos(j),h*(.7f+.26f*Sin(4*j)),.16f*Sin(j));
                V edge=P(.046f,0,.049f*Cos(j));
                int c=j%3==1?0xbcb063:0x919349;
                Tri(c,a-edge,tip,a+edge);Tri(c,a+edge,tip,a-edge);
            }
        }
        // Farthest leaf from the stem of each tree model in InletTrees.bytes, as a share of the tree's height. CanopyChecks compares them.
        public static readonly float[] Reach={.44f,.36f,.31f,.29f,.46f,.38f,.45f,.61f};
        const float Shortest=3;                   // Metres. A tree that has no room to be this tall is left out.
        // Keeps the trees out of the buildings: one that would grow into a wall or a roof gets lower until it fits.
        void Prune()
        {
            for(int i=Forest.Count-1;i>=0;i--)
            {
                var tree=Forest[i];
                float height=Math.Min(tree.height,Room(tree.root)/Reach[tree.model]); // As tall as it can be here, metres.
                if(height==tree.height)continue;
                if(height<Shortest)Forest.RemoveAt(i);else Forest[i]=(tree.root,height,tree.yaw,tree.model);
            }
        }
        // Metres from a stem at root to the nearest building, seen from above. Below 0 inside one.
        float Room(V root)
        {
            // at: middle of the building. yaw: degrees. d, w: its size along its own x and z. porch: how far that stands out in front, at +x. Metres.
            float Gap(V at,float yaw,float d,float w,float porch=0)
            {
                V q=V.Transform(root-at,Q.CreateFromAxisAngle(Y,-yaw*PI/180));
                float x=Abs(q.X-porch/2)-(d+porch)/2,z=Abs(q.Z)-w/2; // Metres outside its sides.
                return x>0 && z>0?Sqrt(x*x+z*z):Max(x,z);
            }
            const float eaves=.6f;                // How far a roof stands out, both sides together, metres.
            float near=Math.Min(Gap(Inlet.Tank,0,6.92f,6.92f),Math.Min(Gap(Inlet.Light+P(-2,0,5.35f),0,7+eaves,5.3f+eaves), // The light's store,
                Gap(Bank+P(-47,0,5.1f),0,4.05f,4.05f)));                                                                  // and the chapel's tower.
            foreach(var house in Parts[homes].Models)near=Math.Min(near,Gap(Bank+house.At,house.Yaw,9*house.Size.X+eaves,8*house.Size.Z+eaves,2));
            return near;
        }
        void Fir(V p,float h)=>Plant(Bank+p,h,TreeKey(p),false,false);
        void Crown(V p,float h)=>Plant(Bank+p,h,TreeKey(p),true,TreeKey(p)%5==0);
    }
}

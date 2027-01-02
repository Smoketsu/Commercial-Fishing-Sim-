using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow.Editor
{
    // Triangle streams in metres. Also consumed by the portable inspection renderer.
    public sealed partial class InletArt
    {
        public sealed class Part
        {
            public string Name;
            public int Parent,Id;
            public InletMotion Motion;
            public V Origin;
            public float Range;
            public bool Fine,Glow;
            // Detailed models that stand here, placed by InletArt.Quay. With any, or with Replaced, this part's own simple
            // shapes are drawn only from far away.
            public readonly List<Model> Models=new List<Model>();
            public bool Replaced;
            public string Bone;                           // Moving child of the parent part's model that this part turns, or null.
            public List<V> Points=new List<V>();
            public List<int> Paint=new List<int>();
            public readonly List<Soil> Soil=new List<Soil>(); // What each triangle is made of, see InletArt.Ground.cs.
        }
        public readonly List<Part> Parts=new List<Part>();
        readonly bool distant;
        Part mesh;
        V shift;
        float angle;
        readonly Random rng=new Random(717);
        float R(float a,float b)=>a+(b-a)*(float)rng.NextDouble();
        const int white=0xeee6cd, rust=0xa8482c, iron=0x26323a, glass=0x345561, pine=0x265447,
           teal=0x28716e, wood=0x896947, salt=0xb39e7b, ochre=0xe39a2f, red=0xb53e2e, blue=0x2278a6;
        static V P(float x,float y,float z)=>new V(x,y,z);
        static V X=>V.UnitX;
        static V Y=>V.UnitY;
        static V Z=>V.UnitZ;
        static int Shade(int c,float a)
        {
            int Byte(int v)=>Math.Clamp((int)((v&255)*a),0,255);
            return Byte(c>>16)*65536+Byte(c>>8)*256+Byte(c);
        }
        int Begin(string name,V pos=default,InletMotion motion=0,int id=0,int parent=-1,
            float range=2000,bool fine=false,bool glow=false)
        {
            shift=default;angle=0;soil=Soil.Plain;
            mesh=new Part{Name=name,Origin=pos,Motion=motion,Id=id,Parent=parent,Range=range,Fine=fine,Glow=glow};
            Parts.Add(mesh);return Parts.Count-1;
        }
        V Map(V v)=>shift+(angle==0?v:V.Transform(v,Q.CreateFromAxisAngle(Y,angle)));
        void Tri(int c,V a,V b,V d)
        {
            if(V.Cross(b-a,d-a).LengthSquared()<1e-16f)return;
            mesh.Points.Add(Map(a));mesh.Points.Add(Map(b));mesh.Points.Add(Map(d));mesh.Paint.Add(c);mesh.Soil.Add(soil);
        }
        void Quad(int c,V a,V b,V d,V e){Tri(c,a,b,d);Tri(c,d,e,a);}
        void Box(int c,V p,V dims,Q rot=default)
        {
            V Half(V v)=>rot==default ? v*.5f:V.Transform(v*.5f,rot);
            V a=Half(X*dims.X),b=Half(Y*dims.Y),d=Half(Z*dims.Z);
            void Side(V n,V u,V v)=>Quad(c,p+n-u-v,p+n+u-v,p+n+u+v,p+n-u+v);
            Side(a,b,d);Side(-a,d,b);Side(b,d,a);Side(-b,a,d);Side(d,a,b);Side(-d,b,a);
        }
        void B(int c,float x,float y,float z,float w,float h,float d)=>Box(c,P(x,y,z),P(w,h,d));
        void Pole(int c,V a,V b,float r,int n=7,float end=-1)
        {
            V axis=b-a;
            V u=V.Normalize(V.Cross(axis,Abs(axis.Y)>.85f*axis.Length()?X:Y));
            V v=V.Cross(V.Normalize(axis),u);
            if(end<0)end=r;
            V prev=u;
            for(int i=1;i<=n;i++)
            {
                float t=i*2*PI/n;
                V k=u*Cos(t)+v*Sin(t);
                Quad(c,a+prev*r,a+k*r,b+k*end,b+prev*end);
                Tri(c,b,b+prev*end,b+k*end);Tri(c,a,a+k*r,a+prev*r);
                prev=k;
            }
        }
        void Loop(int c,V center,V a,V b,float tube,int n=14)
        {
            V last=center+a;
            for(int i=1;i<=n;i++)
            {
                float t=i*2*PI/n;
                V p=center+a*Cos(t)+b*Sin(t);
                Pole(c,last,p,tube,5);last=p;
            }
        }
        void Ball(int c,V p,V r,int n=9,int m=6)
        {
            V At(int i,int j)
            {
                float a=2*PI*i/n,b=PI*(j/(float)m-.5f);
                return p+r*P(Cos(a)*Cos(b),Sin(b),Sin(a)*Cos(b));
            }
            for(int i=0;i<n;i++)for(int j=0;j<m;j++)
            {
                // Polar rings coincide. Avoid zero-area caps from floating point cos(pi/2).
                V a=At(i,j),d=At(i+1,j+1);
                if(j<m-1)Tri(c,a,At(i,j+1),d);
                if(j>0)Tri(c,d,At(i+1,j),a);
            }
        }
        const float Deep=-24; // Where rock ends under water, metres. Deep enough that the water hides it. See Docs/Water-Looks.md.
        void Rock(V p,float w,float h,float d,float lean=0,int n=9)
        {
            var prev=new V[n];
            for(int j=0;j<5;j++)
            {
                float y=j==0 ? Deep:j==1 ? .22f:j==2 ? .55f:j==3 ? h*.67f:h;
                float scale=j==0?.4f:j<3?1:j==3?.85f:.54f; // Drawn in at the bottom, so that its sides fade out.
                V[] ring=new V[n];
                for(int i=0;i<n;i++)
                {
                    float a=i*2*PI/n;
                    float r=scale*R(.88f,1.08f);
                    ring[i]=p+P(w*r*Cos(a)+lean*Max(0,y/h),y*(j<3?1:R(.86f,1.07f)),d*r*Sin(a));
                }
                for(int i=0;i<n;i++)
                {
                    int k=(i+1)%n;
                    soil=j>2?Soil.Rock:Soil.Plain;      // The wet foot and the pale tide line stay painted.
                    if(j>0)Quad(Shade(j==1?0x424e50:j==2?0xb7ad93:0x797871,R(.76f,1.18f)),prev[i],ring[i],ring[k],prev[k]);
                    if(j==4)Tri(0x83816e,ring[k],ring[i],p+P(lean,h*1.06f,0));
                }
                prev=ring;
            }
            soil=Soil.Plain;
        }
        // Gables face the working water (+X). Trim stands clear of the cladding.
        void Shed(V at,float w,float d,float h,int siding,int roof,bool detailed)
        {
            shift=at;
            float r=w*.31f;
            B(siding,0,h/2,0,d,h,w);
            foreach(int side in new[]{-1,1})
            {
                V a=P(side*d/2,h,-w/2),b=P(side*d/2,h,w/2),top=P(side*d/2,h+r,0);
                Tri(siding,side>0?b:a,side>0?a:b,top);
                Box(roof,P(0,h+r*.5f,side*w*.25f),P(d+.54f,.2f,w*.59f+.34f),Q.CreateFromAxisAngle(X,side*Atan2(2*r,w)));
                if(distant)continue;
                Pole(white,P(d/2+.29f,h+r,0),P(d/2+.29f,h-.09f,side*(w/2+.15f)),.082f);
                B(white,d/2,h*.5f,side*(w*.5f-.08f),.18f,h,.19f);
                for(int j=0;j<(detailed?1:2);j++)
                {
                    float y=h*(j==0?.64f:.24f),z=side*w*.26f;
                    B(white,d/2+.05f,y,z,.16f,1.46f,1.26f);
                    B(glass,d/2+.15f,y,z,.09f,1.26f,1.05f);
                    B(salt,d/2+.22f,y,z,.07f,.07f,1.1f);
                    B(white,d/2+.22f,y,z,.07f,1.22f,.06f);
                    for(int i=-1;i<=1;i++)
                    {
                        B(white,i*d*.3f,y,side*w/2,1.27f,1.48f,.16f);
                        B(glass,i*d*.3f,y,side*(w/2+.1f),1.09f,1.28f,.08f);
                    }
                }
            }
            if(distant){if(detailed)for(float z=-w*.5f;z<w*.5f-.19f;z+=.2f)R(.8f,1.1f);shift=default;return;}
            B(iron,d/2+.06f,1.19f,0,.12f,2.38f,1.55f);
            B(rust,-d*.26f,h+r,1,.74f,2,.74f);
            if(detailed)
            {
                for(float z=-w*.5f;z<w*.5f-.19f;z+=.2f)
                    B(Shade(siding,R(.8f,1.1f)),d/2+.021f,h/2,z+.1f,.04f,h,.182f);
                for(float x=-d/2;x<=d/2;x+=.44f)
                    for(int s=-1;s<=1;s+=2)Pole(Shade(roof,1.18f),P(x,h+r+.11f,0),P(x,h+.06f,s*w*.5f),.035f,5);
                if(at.X!=-23.2f || at.Z!=0)B(teal,d/2+.83f,2.58f,0,1.92f,.18f,3.2f);
            }
            shift=default;
        }
        public InletArt(bool distant=false){this.distant=distant;Coast();if(!distant){Wharf();Animals();Replace();}}
    }
}

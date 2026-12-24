using System;
using System.Collections.Generic;
using UV=System.Numerics.Vector2;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow.Editor
{
    // Shared by the editor bake and offline geometry checks. All distances are metres.
    // A group becomes one render mesh with a submesh per finish. Moving groups have a pivot.
    internal sealed partial class Loft
    {
        internal sealed class Group
        {
            public V Pivot;
            public readonly List<UV> LiveryUV=new List<UV>();
            public readonly List<System.Numerics.Vector2> PrintUV=new List<System.Numerics.Vector2>();
            public readonly List<System.Numerics.Vector2> FenderUV=new List<System.Numerics.Vector2>();
            public readonly Dictionary<string,V[]> Normals=new Dictionary<string,V[]>();
            public readonly Dictionary<string,System.Numerics.Vector2[]> UVs=new Dictionary<string,System.Numerics.Vector2[]>();

            internal void Enamel(string finish,int x)
            {
                if(!Faces.TryGetValue(finish,out var src)) return;
                var dst=Faces[Finishes.Livery];
                for(int i=0;i<src.Count;i+=3)
                {
                    V a=src[i],b=src[i+1],c=src[i+2];
                    V normal=V.Normalize(V.Cross(b-a,c-a));
                    for(int j=i;j<i+3;j++)
                    {
                        // Give each triangle a valid tangent basis within a solid swatch.
                        var q=Finishes.UV(finish,src[j]-a,normal)*12;
                        if(Abs(q.X)>31 || Abs(q.Y)>27) throw new System.InvalidOperationException("Enamel UV overflow");
                        dst.Add(src[j]);
                        LiveryUV.Add(new UV((x+q.X)/1024,(37+q.Y)/512));
                    }
                }
                Faces.Remove(finish);
            }

            // Preserve hard chines, caps and gaskets. Smooth the wall of each tube and the
            // longitudinal hull surface even when a finish boundary splits their vertices.
            public void Prepare()
            {
                var neighbours=new Dictionary<(int,int,int),List<V>>();
                (int,int,int) Key(V p)=>((int)Round(p.X*50000),(int)Round(p.Y*50000),(int)Round(p.Z*50000));
                foreach(var batch in Faces)
                {
                    var v=batch.Value;
                    var normals=Normals[batch.Key]=new V[v.Count];
                    var uv=UVs[batch.Key]=new System.Numerics.Vector2[v.Count];
                    for(int i=0;i<v.Count;i+=3)
                    {
                        V n=V.Normalize(V.Cross(v[i+1]-v[i],v[i+2]-v[i]));
                        for(int j=i;j<i+3;j++)
                        {
                            var id=Key(v[j]);
                            if(!neighbours.TryGetValue(id,out var near)) neighbours[id]=near=new List<V>();
                            if(!near.Contains(n)) near.Add(n);
                            normals[j]=n;
                            uv[j]=batch.Key==Finishes.Livery ? LiveryUV[j] :
                                batch.Key==Finishes.Print ? PrintUV[j] :
                                batch.Key==Finishes.Fender ? FenderUV[j] : Finishes.UV(batch.Key,v[j]+Pivot,n);
                        }
                    }
                }
                foreach(var batch in Faces)
                {
                    var normals=Normals[batch.Key];
                    for(int i=0;i<normals.Length;i++)
                    {
                        V sum=V.Zero;
                        foreach(var n in neighbours[Key(batch.Value[i])])
                            if(V.Dot(normals[i],n)>.665f) sum+=n;
                        normals[i]=V.Normalize(sum);
                    }
                }
            }

            public readonly Dictionary<string,List<V>> Faces=new Dictionary<string,List<V>>();
        }
        internal readonly Dictionary<string,Group> Parts=new Dictionary<string,Group>();
        Group current;
        const string Alloy="ADBBC0", Light="DBDFDA", Plate="819299", Steel="526572",
            Dark="193342", Rubber="14212A", Red="DB412A", Stripe="EC5C23", Gold="FFB625",
            Floor="495E62", Glass="30617B", Teal="138F92", White="F7F1DB", Blue="164F66";
        static readonly V X=V.UnitX,Y=V.UnitY,Z=V.UnitZ;
        static readonly int[] Sides={-1,1};
        static V P(float x,float y,float z)=>new V(x,y,z);
        void Start(string name,V pivot=default)
        {
            current=new Group{Pivot=pivot};
            Parts.Add(name,current);
        }
        public Loft()
        {
            Shell();
            House();
            Bridge();
            WorkDeck();
            LooseGear();
            PersonalEffects();
            foreach(var group in Parts.Values)
            {
                // Avoid a second material just for enamel plate edges and the radio surround.
                if(group.Faces.ContainsKey(Finishes.Livery))
                {
                    group.Enamel(Blue,628);
                    group.Enamel("80BA91",716);
                }
                group.Prepare();
            }
        }

        // Explicit outward direction keeps mirrored port and starboard faces consistent.
        void Tri(string paint,V outside,V a,V b,V c)
        {
            V n=V.Cross(b-a,c-a);
            if(n.LengthSquared()<1e-15f) return;
            if(V.Dot(outside,n)<0) (c,b)=(b,c);
            if(!current.Faces.TryGetValue(paint,out var list))
                current.Faces.Add(paint,list=new List<V>());
            list.Add(a-current.Pivot);list.Add(b-current.Pivot);list.Add(c-current.Pivot);
        }
        void Panel(string paint,V n,V a,V b,V c,V d)
        {
            Tri(paint,n,a,b,c);
            Tri(paint,n,a,c,d);
        }
        void Rect(string paint,V p,V u,V v,V normal)
            =>Panel(paint,normal,p-u-v,p-u+v,p+u+v,p+u-v);
        void Beam(string paint,V p,V u,V v,V w)
        {
            foreach(int s in Sides)
            {
                Rect(paint,p+s*u,v,w,s*u);
                Rect(paint,p+s*v,w,u,s*v);
                Rect(paint,p+s*w,u,v,s*w);
            }
        }
        void Box(string paint,float x,float y,float z,float w,float h,float d)
            =>Beam(paint,P(x,y,z),X*(w/2),Y*(h/2),Z*(d/2));

        // A mitred bevel catches light on exposed panel edges without changing the envelope.
        void Bevel(string paint,float x,float y,float z,float w,float h,float d,float r)
        {
            V centre=P(x,y,z);
            V e=P(w,h,d)*.5f;
            r=Min(r,.45f*Min(w,Min(h,d)));
            V inset=e-V.One*r;
            foreach(int a in Sides)
            {
                Rect(paint,centre+X*(a*e.X),Y*inset.Y,Z*inset.Z,X*a);
                Rect(paint,centre+Y*(a*e.Y),X*inset.X,Z*inset.Z,Y*a);
                Rect(paint,centre+Z*(a*e.Z),X*inset.X,Y*inset.Y,Z*a);
                foreach(int b in Sides)
                {
                    void Edge(V t,V u,V v)
                    {
                        V p=centre+inset*(u+v),delta=t*inset;
                        Panel(paint,u+v,p-delta+u*r,p+delta+u*r,p+delta+v*r,p-delta+v*r);
                    }
                    Edge(X,Y*a,Z*b); Edge(Y,X*a,Z*b); Edge(Z,X*a,Y*b);
                    foreach(int c in Sides)
                    {
                        V dir=P(a,b,c),p=centre+inset*dir;
                        Tri(paint,dir,p+X*(a*r),p+Y*(b*r),p+Z*(c*r));
                    }
                }
            }
        }

        // Radius may differ at the ends, e.g. swaged collars. count: sides, 0 for as many as its thickness needs to look round.
        void Pipe(string paint,V a,V b,float r,int count=0,float end=-1)
        {
            if(count==0) count=r<.02f ? 8 : r<.032f ? 12 : r<.06f ? 16 : 20;
            V axis=V.Normalize(b-a);
            V u=V.Normalize(V.Cross(axis,Abs(axis.Y)<.95f ? Y : Z)),v=V.Cross(axis,u);
            V Dir(int i)=>u*Cos(2*PI*i/count)+v*Sin(2*PI*i/count);
            if(end<0) end=r;
            for(int j=0;j<count;j++)
            {
                V d=Dir(j),e=Dir(j+1);
                Panel(paint,e+d,a+d*r,a+e*r,b+e*end,b+d*end);
                Tri(paint,-axis,a,a+d*r,a+e*r);
                Tri(paint,axis,b,b+d*end,b+e*end);
            }
        }
        void Hoop(string paint,V centre,V u,V v,float radius,float bar,int sections=24)
        {
            V axis=V.Normalize(V.Cross(u,v));
            V Rim(int i)=>u*Cos(i*2*PI/sections)+v*Sin(i*2*PI/sections);
            V Radial(int i,int j)=>V.Normalize(Rim(i))*Cos(j*PI/5)+axis*Sin(j*PI/5);
            V Point(int i,int j)=>centre+radius*Rim(i)+bar*Radial(i,j);
            for(int i=0;i<sections;i++)
                for(int j=0;j<10;j++)
                    Panel(paint,Radial(i,j),Point(i,j),Point(i+1,j),Point(i+1,j+1),Point(i,j+1));
        }
        // Small raised stencil. A single stroke alphabet avoids font dependencies.

        // Assign an existing plate or cap to the opaque lettering atlas. Matching is
        // local to the current moving mesh and checked so changed fittings fail the bake.
        // A null finish denotes a single painted quad on a larger uninterrupted surface.
        void InkFace(string finish,V centre,V right,V up,int x,int y,int w,int h,int expected=2)
        {
            V origin=centre-current.Pivot, axis=V.Normalize(V.Cross(up,right));
            float U(V v)=>V.Dot(v-origin,right)/right.LengthSquared();
            float T(V v)=>V.Dot(v-origin,up)/up.LengthSquared();
            bool OnFace(V v)=>Abs(V.Dot(v-origin,axis))<.00005f &&
                Abs(U(v))<1.001f && Abs(T(v))<1.001f;
            if(!current.Faces.TryGetValue(Finishes.Livery,out var dst))
                current.Faces.Add(Finishes.Livery,dst=new List<V>());
            int start=dst.Count;
            if(finish==null)
                Rect(Finishes.Livery,centre,right,up,axis);
            else
            {
                var src=current.Faces[finish];
                for(int i=src.Count-3;i>=0;i-=3)
                {
                    if(!OnFace(src[i]) || !OnFace(src[i+1]) || !OnFace(src[i+2])) continue;
                    if(V.Dot(V.Cross(src[i+1]-src[i],src[i+2]-src[i]),axis)<=0) continue;
                    dst.AddRange(src.GetRange(i,3));
                    src.RemoveRange(i,3);
                }
                if(src.Count==0) current.Faces.Remove(finish);
            }
            if(dst.Count-start!=3*expected)
                throw new System.InvalidOperationException($"Livery tile {x},{y} at {centre} found {(dst.Count-start)/3} faces");
            for(int i=start;i<dst.Count;i++)
                current.LiveryUV.Add(new UV((x+.5f*w*(1+U(dst[i])))/1024,
                    1-(y+.5f*h*(1-T(dst[i])))/512));
        }
    }
}

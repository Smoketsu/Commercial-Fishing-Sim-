using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // What the coasts drawn from a scenery class share: their meshes, plain materials, and walls that stop hulls and swimmers.
    public abstract class CoastView : MonoBehaviour
    {
        // One mesh to be, with all the slow work done. Making one touches no Unity objects, so another thread can do it.
        internal sealed class Shard
        {
            public readonly string Surface;     // Name of its surface in the scenery class, or of the lamps.
            public readonly Vector3[] Points;   // Three for each triangle, world metres.
            public readonly Vector3[] Normals;  // Shading directions, one for each point.
            public readonly Vector2[] Uv;       // Texture places, one for each point.
            public readonly Vector4[] Along;    // Tangents, one for each point: which way the texture runs, and 1 or -1 for its other axis.
            // points, normals, uv: the same from a scenery class.
            public Shard(string surface,List<V> points,List<V> normals,List<UV> uv)
            {
                Surface=surface;Points=World(points);Normals=World(normals);Uv=new Vector2[uv.Count];Along=new Vector4[uv.Count];
                for(int i=0;i<uv.Count;i++)Uv[i]=new Vector2(uv[i].X,uv[i].Y);
                for(int i=0;i<uv.Count;i+=3)
                {
                    V a=points[i+1]-points[i],b=points[i+2]-points[i];UV p=uv[i+1]-uv[i],q=uv[i+2]-uv[i]; // Two sides, in metres and on the texture.
                    float turned=p.X*q.Y-q.X*p.Y<0?-1:1;                      // -1 where the texture is mirrored.
                    V right=(a*q.Y-b*p.Y)*turned,over=(b*p.X-a*q.X)*turned;   // Ways that the texture's two axes run.
                    for(int k=i;k<i+3;k++)
                    {
                        V n=normals[k],t=right-n*V.Dot(n,right);              // Laid flat on the surface.
                        if(!(t.LengthSquared()>1e-12f))t=V.Cross(n,System.MathF.Abs(n.Y)<.9f?V.UnitY:V.UnitX); // No texture direction here, so any will do.
                        t=V.Normalize(t);
                        Along[k]=new Vector4(t.X,t.Y,t.Z,V.Dot(V.Cross(n,t),over)<0?-1:1);
                    }
                }
            }
        }
        readonly List<Object> made=new List<Object>(); // Meshes and materials made here, freed with the coast.
        protected Transform under;                     // Parent of the scenery and walls. Null for the coast itself.
        Material lamp,bare;                            // For lamps, and for a surface whose texture is missing.
        // Makes a coast. After an error nothing stays behind, because half a coast would have walls missing.
        // title: the object's name. build: fills in the new coast.
        protected static T Raise<T>(string title,System.Action<T> build) where T:CoastView
        {
            var view=new GameObject(title).AddComponent<T>();
            try{build(view);return view;}
            catch{view.gameObject.SetActive(false);Destroy(view.gameObject);throw;} // Unity destroys it only at the end of the frame, so hide it first.
        }
        // glow: the lamps' color, as RRGGBB. Call it before Part.
        protected void Paint(string glow)
        {
            // color: base colour. light: light it gives off, nits.
            Material Plain(Color color,float light)
            {
                var paint=new Material(Shader.Find("HDRP/Lit"));made.Add(paint);
                paint.SetColor("_BaseColor",color);paint.SetFloat("_Smoothness",.2f);
                if(light>0)paint.SetColor("_EmissiveColor",color*light);
                return paint;
            }
            ColorUtility.TryParseHtmlString("#"+glow,out Color warm);
            lamp=Plain(warm,2500);bare=Plain(new Color(.2f,.21f,.22f),0); // Reads as a lit window by day and in a storm, and plain rock.
        }
        // One piece of scenery. at: place of its surface in surfaces, or -1 for a lamp. The three lists have an entry for each corner.
        protected Mesh Part(string surface,int at,Material[] surfaces,List<V> points,List<V> normals,List<UV> uv)
        {
            var map=new Vector2[uv.Count]; // Texture repeats.
            for(int i=0;i<map.Length;i++)map[i]=new Vector2(uv[i].X,uv[i].Y);
            return Part(surface,at,surfaces,World(points),World(normals),map,null);
        }
        // The same from a piece whose slow work is done.
        internal Mesh Part(Shard piece,int at,Material[] surfaces)=>Part(piece.Surface,at,surfaces,piece.Points,piece.Normals,piece.Uv,piece.Along);
        // The same from Unity's own lists. along: each corner's tangent, or null to have Unity work them out, which is slow.
        protected Mesh Part(string surface,int at,Material[] surfaces,Vector3[] points,Vector3[] normals,Vector2[] uv,Vector4[] along)
        {
            var mesh=Shape(points);
            mesh.normals=normals;mesh.uv=uv;
            if(along!=null)mesh.tangents=along;else mesh.RecalculateTangents();
            var go=new GameObject("Coast "+surface);go.transform.SetParent(under?under:transform,false);
            go.AddComponent<MeshFilter>().sharedMesh=mesh;
            go.AddComponent<MeshRenderer>().sharedMaterial=at<0?lamp:surfaces!=null && at<surfaces.Length && surfaces[at]?surfaces[at]:bare;
            return mesh;
        }
        // The same numbers as Unity's own vectors.
        protected static Vector3[] World(List<V> from)
        {
            var to=new Vector3[from.Count];
            for(int i=0;i<to.Length;i++)to[i]=from[i].U();
            return to;
        }
        // vertices: three for each triangle, world metres.
        protected Mesh Shape(Vector3[] vertices)
        {
            var ids=new int[vertices.Length];
            for(int i=0;i<ids.Length;i++)ids[i]=i;
            var mesh=new Mesh{name=name,indexFormat=IndexFormat.UInt32,vertices=vertices,triangles=ids};
            made.Add(mesh);
            return mesh;
        }
        // An unseen two-sided wall round an outline, from 6 m under the water up to height metres.
        protected void Wall(V[] outline,float height)
        {
            var faces=new List<V>();
            V low=V.UnitY*-6,high=V.UnitY*height,a=outline[outline.Length-1];
            foreach(var b in outline)
            {
                int parts=(int)Mathf.Ceil(V.Distance(a,b)/100); // Physics is unreliable with triangles over 500 m.
                for(int i=0;i<parts;i++)
                {
                    V c=V.Lerp(a,b,(float)i/parts),d=V.Lerp(a,b,(i+1f)/parts); // One piece of the wall.
                    faces.AddRange(new[]{c+low,d+low,d+high, c+low,d+high,c+high, d+high,d+low,c+low, c+high,d+high,c+low});
                }
                a=b;
            }
            var go=new GameObject("Shore wall");go.transform.SetParent(under?under:transform,false);
            var mesh=Shape(World(faces));
            if(under && !under.gameObject.activeInHierarchy)Physics.BakeMesh(mesh.GetInstanceID(),false); // Unity would leave this work until the coast is shown.
            go.AddComponent<MeshCollider>().sharedMesh=mesh;
        }
        void OnDestroy(){foreach(var o in made)Destroy(o);}
    }
}

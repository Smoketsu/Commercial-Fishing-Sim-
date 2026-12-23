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
        readonly List<Object> made=new List<Object>(); // Meshes and materials made here, freed with the coast.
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
            var mesh=Shape(points);
            var up=new Vector3[points.Count];var map=new Vector2[up.Length]; // Unit normals, and texture repeats.
            for(int i=0;i<up.Length;i++){up[i]=normals[i].U();map[i]=new Vector2(uv[i].X,uv[i].Y);}
            mesh.normals=up;mesh.uv=map;mesh.RecalculateTangents();
            var go=new GameObject("Coast "+surface);go.transform.SetParent(transform,false);
            go.AddComponent<MeshFilter>().sharedMesh=mesh;
            go.AddComponent<MeshRenderer>().sharedMaterial=at<0?lamp:surfaces!=null && at<surfaces.Length && surfaces[at]?surfaces[at]:bare;
            return mesh;
        }
        // points: three for each triangle, world metres.
        protected Mesh Shape(List<V> points)
        {
            var vertices=new Vector3[points.Count];var ids=new int[points.Count];
            for(int i=0;i<ids.Length;i++){vertices[i]=points[i].U();ids[i]=i;}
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
            var go=new GameObject("Shore wall");go.transform.SetParent(transform,false);
            go.AddComponent<MeshCollider>().sharedMesh=Shape(faces);
        }
        void OnDestroy(){foreach(var o in made)Destroy(o);}
    }
}

using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Needle Sound's coast in the main game: NeedleArt's pieces as meshes, and walls that stop hulls and swimmers.
    public sealed class NeedleView : MonoBehaviour
    {
        readonly List<Object> made=new List<Object>(); // Meshes and materials made here, freed with the coast.
        // surfaces: one material for each of NeedleArt.Surfaces, in that order. Null in scenes generated before there were any.
        public static NeedleView Visit(Material[] surfaces)
        {
            var view=new GameObject("Needle Sound").AddComponent<NeedleView>();
            view.Build(surfaces);
            return view;
        }
        void Build(Material[] surfaces)
        {
            // color: base colour. glow: light it gives off, nits.
            Material Plain(Color color,float glow)
            {
                var paint=new Material(Shader.Find("HDRP/Lit"));made.Add(paint);
                paint.SetColor("_BaseColor",color);paint.SetFloat("_Smoothness",.2f);
                if(glow>0)paint.SetColor("_EmissiveColor",color*glow);
                return paint;
            }
            ColorUtility.TryParseHtmlString("#"+NeedleArt.Lamp,out Color warm);
            Material lamp=Plain(warm,2500),bare=Plain(new Color(.2f,.21f,.22f),0); // Reads as a lit window by day and in a storm, and plain rock.
            var art=new NeedleArt();
            foreach(var at in art.Lamps)Floodlight.Hang(transform,at.U(),new Vector3(at.X,NeedleArt.Deck,at.Z),Floodlight.DockLux);
            foreach(var piece in art.Pieces)
            {
                int at=System.Array.IndexOf(NeedleArt.Surfaces,piece.Surface); // Place in surfaces. -1 for the lamps.
                var go=new GameObject("Coast "+piece.Surface);go.transform.SetParent(transform,false);
                go.AddComponent<MeshFilter>().sharedMesh=Shape(piece);
                go.AddComponent<MeshRenderer>().sharedMaterial=at<0?lamp:surfaces!=null && at<surfaces.Length && surfaces[at]?surfaces[at]:bare;
            }
            foreach(var shore in NeedleSound.Map.Land)Wall(shore,shore==NeedleSound.Pier?.55f:2.6f);
            foreach(var stack in NeedleSound.Map.Stacks)Wall(NeedleArt.Rim(stack),6);
        }
        Mesh Shape(NeedleArt.Piece piece)
        {
            var mesh=Shape(piece.Points);
            var normals=new Vector3[piece.Points.Count];var uv=new Vector2[normals.Length]; // Unit vectors, and texture repeats.
            for(int i=0;i<normals.Length;i++){normals[i]=piece.Normals[i].U();uv[i]=new Vector2(piece.Uv[i].X,piece.Uv[i].Y);}
            mesh.normals=normals;mesh.uv=uv;mesh.RecalculateTangents();
            return mesh;
        }
        // points: three for each triangle, world metres.
        Mesh Shape(List<V> points)
        {
            var vertices=new Vector3[points.Count];var ids=new int[points.Count];
            for(int i=0;i<ids.Length;i++){vertices[i]=points[i].U();ids[i]=i;}
            var mesh=new Mesh{name="Needle Sound",indexFormat=IndexFormat.UInt32,vertices=vertices,triangles=ids};
            made.Add(mesh);
            return mesh;
        }
        // An unseen two-sided wall round an outline, from 6 m under the water up to height metres.
        void Wall(V[] outline,float height)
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

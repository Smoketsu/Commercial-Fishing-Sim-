using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Needle Sound's coast in the main game: NeedleArt's triangles as meshes, and walls that stop hulls and swimmers.
    public sealed class NeedleView : MonoBehaviour
    {
        readonly List<Object> made=new List<Object>(); // Meshes, materials and the texture, freed with the coast.
        public static NeedleView Visit()
        {
            var view=new GameObject("Needle Sound").AddComponent<NeedleView>();
            view.Build();
            return view;
        }
        void Build()
        {
            var lit=Shader.Find("HDRP/Lit");var grain=Grain();
            foreach(var part in new NeedleArt().Faces)
            {
                var paint=new Material(lit);made.Add(paint);
                ColorUtility.TryParseHtmlString("#"+part.Key,out Color color);
                paint.SetColor("_BaseColor",color);paint.SetFloat("_Smoothness",.2f);
                paint.SetTexture("_BaseColorMap",grain);
                if(part.Key==NeedleArt.Lamp)paint.SetColor("_EmissiveColor",color*2500); // Reads as a lit window by day and in a storm.
                var go=new GameObject("Coast "+part.Key);go.transform.SetParent(transform,false);
                go.AddComponent<MeshFilter>().sharedMesh=Shape(part.Value,part.Key==NeedleArt.Grass);
                go.AddComponent<MeshRenderer>().sharedMaterial=paint;
            }
            foreach(var shore in NeedleSound.Map.Land)Wall(shore,shore==NeedleSound.Pier?.55f:2.6f);
            foreach(var stack in NeedleSound.Map.Stacks)Wall(NeedleArt.Rim(stack),6);
        }
        // Light and dark patches laid over every colour, so that large faces don't look like plastic. Tiles every 64 m.
        Texture2D Grain()
        {
            const int size=256;
            var dots=new Color32[size*size];
            // One octave of noise that meets itself at the edges. wave: bumps across the texture.
            float Wrap(int x,int y,int wave)
            {
                float u=(float)x/size,v=(float)y/size;
                float At(float a,float b)=>NeedleArt.Noise(a*wave+wave*31,b*wave);
                return Mathf.Lerp(Mathf.Lerp(At(u,v),At(u-1,v),u),Mathf.Lerp(At(u,v-1),At(u-1,v-1),u),v);
            }
            for(int y=0;y<size;y++)for(int x=0;x<size;x++)
            {
                byte light=(byte)(255*(.62f+.38f*(.4f*Wrap(x,y,7)+.35f*Wrap(x,y,23)+.25f*Wrap(x,y,90))));
                dots[y*size+x]=new Color32(light,light,light,255);
            }
            var texture=new Texture2D(size,size,TextureFormat.RGBA32,true){name="Needle grain",wrapMode=TextureWrapMode.Repeat,anisoLevel=4};
            texture.SetPixels32(dots);texture.Apply(true,true);made.Add(texture);
            return texture;
        }
        // points: three for each triangle. soft: blend the light across neighbouring triangles, otherwise each face stays flat.
        Mesh Shape(List<V> points,bool soft=false)
        {
            var vertices=new Vector3[points.Count];var ids=new int[points.Count];var uv=new Vector2[points.Count];
            for(int i=0;i<ids.Length;i++){vertices[i]=points[i].U();ids[i]=i;}
            var mesh=new Mesh{name="Needle Sound",indexFormat=IndexFormat.UInt32,vertices=vertices,triangles=ids};
            mesh.RecalculateNormals();
            var normals=mesh.normals;
            for(int i=0;i<uv.Length;i++) // Look at each face from the side it faces most.
            {
                Vector3 p=vertices[i]/64,n=normals[i];
                uv[i]=Mathf.Abs(n.y)>.6f?new Vector2(p.x,p.z):Mathf.Abs(n.x)>Mathf.Abs(n.z)?new Vector2(p.z,p.y):new Vector2(p.x,p.y);
            }
            mesh.uv=uv;
            if(soft)
            {
                var sum=new Dictionary<Vector3,Vector3>(); // Normals of all the faces that meet at a point, added up.
                for(int i=0;i<ids.Length;i++){sum.TryGetValue(vertices[i],out var n);sum[vertices[i]]=n+normals[i];}
                for(int i=0;i<ids.Length;i++)normals[i]=sum[vertices[i]].normalized;
                mesh.normals=normals;
            }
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

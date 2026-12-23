using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Object=UnityEngine.Object;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Ice Strait's shores, harbor and icebergs. IceArt and IceCoast have the shapes, and IceStrait decides where a boat can go.
    // The colliders here only stop the hull and stay on the charted outlines.
    sealed class IceScenery
    {
        readonly Transform root;                                 // Parent of everything below.
        readonly List<Material> paints=new List<Material>();     // Made here, destroyed in Dispose.
        readonly List<Mesh> meshes=new List<Mesh>();             // The same.
        public bool Shown=>root && root.gameObject.activeSelf;

        // surfaces: one material for each of IceArt.Surfaces, in that order. Null in scenes generated before there were any.
        public IceScenery(Material[] surfaces)
        {
            root=new GameObject("Ice Strait • world").transform;
            var lit=Shader.Find("HDRP/Lit");
            Material Paint(string name,Color tint,float smooth)
            {
                var m=NetRigView.Paint(paints,lit,name,tint,0);
                if(m.HasProperty("_Smoothness"))m.SetFloat("_Smoothness",smooth);
                return m;
            }
            var berg=Paint("Berg ice",new Color(.66f,.84f,.92f),.7f);
            var bare=Paint("Untextured shore",new Color(.6f,.64f,.68f),.2f);
            ColorUtility.TryParseHtmlString("#"+IceArt.Lamp,out Color warm);
            var glow=Paint("Lit window",warm,.4f);glow.SetColor("_EmissiveColor",new Color(2900,1310,410)); // Linear, nits, the same as Bell Quay's.
            foreach(bool far in new[]{false,true}) // The harbor and the cove head, then the rest of the coast.
                foreach(var piece in new IceArt(far).Pieces)
                {
                    int at=System.Array.IndexOf(IceArt.Surfaces,piece.Surface); // Place in surfaces. -1 for the lamps.
                    var mesh=Skin("Coast "+piece.Surface,root,piece.Points,at<0?glow:surfaces!=null && at<surfaces.Length && surfaces[at]?surfaces[at]:bare).sharedMesh;
                    var normals=new Vector3[piece.Points.Count];var uv=new Vector2[normals.Length]; // Unit vectors, and texture repeats.
                    for(int i=0;i<normals.Length;i++){normals[i]=piece.Normals[i].U();uv[i]=new Vector2(piece.Uv[i].X,piece.Uv[i].Y);}
                    mesh.normals=normals;mesh.uv=uv;mesh.RecalculateTangents();
                }
            for(int i=0;i<IceStrait.Land.Length;i++) // Unseen walls along the charted outlines, the pier's included.
            {
                var wall=new List<V>();IceCoast.Foot(i,wall,new List<V>());
                var face=Skin("Shore "+i,root,wall,bare);
                face.GetComponent<MeshRenderer>().enabled=false;
                face.gameObject.AddComponent<MeshCollider>().sharedMesh=face.sharedMesh;
            }
            for(int i=0;i<IceStrait.Bergs.Length;i++)
            {
                var b=IceStrait.Bergs[i];
                var at=NetRigView.Group(root,"Iceberg "+(i+1),b.Point.U());
                Skin("Ice",at,IceCoast.Berg(i),berg);
                var solid=at.gameObject.AddComponent<CapsuleCollider>();
                solid.radius=b.Radius*.93f;solid.height=2*b.Radius+20; // The straight part covers the waterline.
            }
            for(int i=0;i<3;i++) // Light from the pier's lamps.
            {
                var lamp=NetRigView.Group(root,"Pier lamp",At(148+28*i,307.6f,6.1f)).gameObject.AddComponent<Light>();
                lamp.type=LightType.Point;lamp.color=new Color(1,.68f,.34f);lamp.intensity=780;lamp.range=14;lamp.shadows=LightShadows.None;
            }
        }
        // faces: three points a triangle, in the parent's space.
        MeshFilter Skin(string name,Transform parent,List<V> faces,Material paint)
        {
            var points=new Vector3[faces.Count];var ids=new int[points.Length];
            for(int i=0;i<points.Length;i++){points[i]=faces[i].U();ids[i]=i;}
            var mesh=new Mesh{name=name,indexFormat=points.Length>65000?IndexFormat.UInt32:IndexFormat.UInt16};
            mesh.vertices=points;mesh.triangles=ids;mesh.RecalculateNormals();meshes.Add(mesh);
            var go=NetRigView.Group(parent,name,Vector3.zero).gameObject;
            var filter=go.AddComponent<MeshFilter>();filter.sharedMesh=mesh;
            go.AddComponent<MeshRenderer>().sharedMaterial=paint;
            return filter;
        }
        // e, n: chart metres. y: height above the water, metres.
        static Vector3 At(float e,float n,float y)=>IceStrait.P(e,n).U()+Vector3.up*y;
        public void Show(bool on){if(root)root.gameObject.SetActive(on);}
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
            foreach(var m in meshes)Object.Destroy(m);
        }
    }
}

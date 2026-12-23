using System.Collections.Generic;
using System.Threading.Tasks;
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
        // One mesh of the coast, ready to hand to Unity.
        sealed class Part
        {
            public string Surface;           // Name from IceArt.Surfaces, or the lamps' own.
            public Vector3[] Points,Normals; // Three corners a triangle, world metres, and their unit normals.
            public Vector2[] Uv;             // Texture repeats.
        }
        static Task<List<Part>> drawing;     // The coast being worked out on another thread. Null until asked for, and again once it is built.
        // Starts working the coast out, which takes seconds, so a crew likely to come here does not wait for it. Safe to call again.
        public static void Prepare()=>drawing??=Task.Run(Draw);
        static List<Part> Draw()
        {
            var parts=new List<Part>();
            foreach(bool far in new[]{false,true}) // The harbor and the cove head, then the rest of the coast.
                foreach(var piece in new IceArt(far).Pieces)
                {
                    var p=new Part{Surface=piece.Surface,Points=World(piece.Points),Normals=World(piece.Normals),Uv=new Vector2[piece.Uv.Count]};
                    for(int i=0;i<p.Uv.Length;i++)p.Uv[i]=new Vector2(piece.Uv[i].X,piece.Uv[i].Y);
                    parts.Add(p);
                }
            return parts;
        }
        static Vector3[] World(List<V> from)
        {
            var to=new Vector3[from.Count];
            for(int i=0;i<to.Length;i++)to[i]=from[i].U();
            return to;
        }

        // surfaces: one material for each of IceArt.Surfaces, in that order. Null in scenes generated before there were any. pier: SeaTrial.icePier.
        public IceScenery(Material[] surfaces,GameObject pier)
        {
            // Waits here if nobody asked early enough. After an error the failed task stays, so the next frame does not spend seconds on it again.
            Prepare();var parts=drawing.Result;drawing=null;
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
            foreach(var part in parts)
            {
                int at=System.Array.IndexOf(IceArt.Surfaces,part.Surface); // Place in surfaces. -1 for the lamps.
                var mesh=Skin("Coast "+part.Surface,root,part.Points,at<0?glow:surfaces!=null && at<surfaces.Length && surfaces[at]?surfaces[at]:bare).sharedMesh;
                mesh.normals=part.Normals;mesh.uv=part.Uv;mesh.RecalculateTangents();
            }
            if(pier)Object.Instantiate(pier,Harbor.Berth.U(),Quaternion.identity,root);
            for(int i=0;i<IceStrait.Land.Length;i++) // Unseen walls along the charted outlines, the pier's included.
            {
                var wall=new List<V>();IceCoast.Foot(i,wall,new List<V>());
                var face=Skin("Shore "+i,root,World(wall),bare);
                face.GetComponent<MeshRenderer>().enabled=false;
                face.gameObject.AddComponent<MeshCollider>().sharedMesh=face.sharedMesh;
            }
            for(int i=0;i<IceStrait.Bergs.Length;i++)
            {
                var b=IceStrait.Bergs[i];
                var at=NetRigView.Group(root,"Iceberg "+(i+1),b.Point.U());
                Skin("Ice",at,World(IceCoast.Berg(i)),berg);
                var solid=at.gameObject.AddComponent<CapsuleCollider>();
                solid.radius=b.Radius*.93f;solid.height=2*b.Radius+20; // The straight part covers the waterline.
            }
            // Real light under IceArt's three yard lamps. lamp: chart metres east and north, straight under the lantern.
            foreach(var lamp in new[]{new Vector2(211.55f,285.1f),new Vector2(190.3f,314.9f),new Vector2(158.2f,285.08f)})
                Floodlight.Quay(root,At(lamp.x,lamp.y,5.3f),.65f);
        }
        // points: three a triangle, in the parent's space.
        MeshFilter Skin(string name,Transform parent,Vector3[] points,Material paint)
        {
            var ids=new int[points.Length];
            for(int i=0;i<ids.Length;i++)ids[i]=i;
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

using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Object=UnityEngine.Object;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Ice Strait's shores, icebergs and pier. IceCoast has the shapes and IceStrait decides where a boat can go.
    // The colliders here only stop the hull and stay on the charted outlines.
    sealed class IceScenery
    {
        readonly Transform root;                                 // Parent of everything below.
        readonly List<Material> paints=new List<Material>();     // Made here, destroyed in Dispose.
        readonly List<Mesh> meshes=new List<Mesh>();             // The same.
        readonly Material snow,rock,shelf,berg,timber,red,steel,glow; // Paints by surface.
        public bool Shown=>root && root.gameObject.activeSelf;

        public IceScenery()
        {
            root=new GameObject("Ice Strait • world").transform;
            var lit=Shader.Find("HDRP/Lit");
            Material Paint(string name,float r,float g,float b,float smooth)
            {
                var m=NetRigView.Paint(paints,lit,name,new Color(r,g,b),0);
                if(m.HasProperty("_Smoothness"))m.SetFloat("_Smoothness",smooth);
                return m;
            }
            snow=Paint("Snow",.84f,.89f,.94f,.2f);rock=Paint("Wet rock",.15f,.17f,.19f,.3f);
            shelf=Paint("Shore ice",.62f,.76f,.84f,.6f);berg=Paint("Berg ice",.66f,.84f,.92f,.7f);
            timber=Paint("Pier timber",.23f,.18f,.14f,.2f);red=Paint("Shed boards",.4f,.1f,.07f,.25f);
            steel=Paint("Galvanized",.42f,.46f,.49f,.45f);
            glow=Paint("Lit window",1,.72f,.38f,.4f);glow.SetColor("_EmissiveColor",new Color(2900,1310,410)); // As bright as Bell Quay's.

            var high=new List<V>();var bare=new List<V>(); // Snow and rock triangles.
            IceCoast.Mountains(high,bare);
            Skin("Snowfields",root,high,snow);Skin("Cliffs",root,bare,rock);
            for(int i=0;i<IceStrait.Land.Length;i++)
            {
                bool built=i>=3; // The pier and the shed's quay.
                var wall=new List<V>();var top=new List<V>();
                IceCoast.Foot(i,wall,top);
                var face=Skin("Shore "+i,root,wall,built?timber:shelf);
                face.gameObject.AddComponent<MeshCollider>().sharedMesh=face.sharedMesh;
                Skin("Shore top "+i,root,top,snow);
            }
            for(int i=0;i<IceStrait.Bergs.Length;i++)
            {
                var b=IceStrait.Bergs[i];
                var at=NetRigView.Group(root,"Iceberg "+(i+1),b.Point.U());
                Skin("Ice",at,IceCoast.Berg(i),berg);
                var solid=at.gameObject.AddComponent<CapsuleCollider>();
                solid.radius=b.Radius*.93f;solid.height=2*b.Radius+20; // The straight part covers the waterline.
            }
            Pier();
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
        void Box(Material paint,float e,float n,float y,float east,float up,float north)=>
            NetRigView.Part(root,PrimitiveType.Cube,paint,At(e,n,y),new Vector3(east,up,north));
        void Pier()
        {
            const float deck=.65f; // Top of the pier, the same as IceCoast.Foot gives it.
            // Trodden planks down the middle, snow left at the sides, and posts along the water.
            Box(timber,172,300,deck+.02f,82,.05f,9);
            for(float e=136;e<213;e+=7.5f)foreach(float n in new[]{283.4f,316.6f})
            {
                NetRigView.Part(root,PrimitiveType.Cylinder,timber,At(e,n,.2f),new Vector3(.5f,1.5f,.5f));
                NetRigView.Part(root,PrimitiveType.Sphere,snow,At(e,n,1.72f),new Vector3(.52f,.22f,.52f));
            }
            for(int i=0;i<3;i++)NetRigView.Part(root,PrimitiveType.Cylinder,steel,At(212.4f,290+10*i,deck+.3f),new Vector3(.4f,.3f,.4f)); // Bollards at the berth.
            for(int i=0;i<9;i++)Box(i%3==0?red:timber,150+4.6f*i,311+i%2,deck+.45f,1.6f,.9f,1.2f); // Fish boxes waiting under the snow.
            // The works, on the quay behind the pier.
            Box(red,157,338,deck+3,52,6,18);
            for(int side=-1;side<=1;side+=2)
            {
                NetRigView.Part(root,PrimitiveType.Cube,snow,At(157,338+side*4.9f,deck+7.6f),new Vector3(54,.45f,11)).localRotation=Quaternion.Euler(side*22,0,0); // Roof.
                Box(red,157+side*25.9f,338,deck+7.3f,.2f,3.2f,7);                                                                                            // Gable.
            }
            for(int i=0;i<5;i++)
            {
                Box(steel,137+10*i,328.9f,deck+1.7f,3.4f,3.4f,.2f); // Doors.
                Box(glow,142+10*i,328.9f,deck+3.6f,1.8f,1.2f,.2f);  // Windows between them.
            }
            for(int i=0;i<3;i++)
            {
                float e=148+28*i;
                NetRigView.Pipe(root,steel,At(e,308.5f,deck),At(e,308.5f,6.4f),.08f);
                Box(glow,e,308.1f,6.4f,.5f,.16f,.3f);
                var lamp=NetRigView.Group(root,"Pier lamp",At(e,307.6f,6.1f)).gameObject.AddComponent<Light>();
                lamp.type=LightType.Point;lamp.color=new Color(1,.68f,.34f);lamp.intensity=780;lamp.range=14;lamp.shadows=LightShadows.None;
            }
        }
        public void Show(bool on){if(root)root.gameObject.SetActive(on);}
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
            foreach(var m in meshes)Object.Destroy(m);
        }
    }
}

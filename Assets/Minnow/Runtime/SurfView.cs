using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Rendering;

namespace Minnow
{
    // Lays Surf's rows along a region's whole coast as one mesh that never changes. Surf.shader lifts it onto the waves and paints it.
    public sealed class SurfView
    {
        // Lines of corners along the coast. X: metres off the rock, below 0 inside it, which hides that part. Y: height on the sheet that climbs the rock,
        // 0 at the sea to 1 at its top, or -1 in the flat strip. The sheet comes last, so it is drawn over the strip.
        static readonly Vector2[] lanes={new Vector2(-3,-1),new Vector2(-1.2f,-1),new Vector2(0,-1),new Vector2(1,-1),new Vector2(2.2f,-1),new Vector2(3.6f,-1),
            new Vector2(5.6f,-1),new Vector2(8,-1),new Vector2(.3f,0),new Vector2(.45f,.4f),new Vector2(.7f,1)};
        static readonly int light=Shader.PropertyToID("_FoamLight"),sea=Shader.PropertyToID("_Sea");
        readonly Ocean ocean;
        GameObject root;               // Stays at the world's origin: the mesh is in world metres.
        Mesh mesh;
        Material paint;                // Surf.shader with the wake's own foam pictures.
        Task<List<Surf.Row>> work;     // Rows being worked out. Null when none are.
        RegionId wanted,built;         // Region asked for last, and the one the mesh shows. Both count only once root exists.

        public SurfView(Ocean ocean){this.ocean=ocean;}
        // region: whose coast is on show. visible: false behind the main menu. Call it every frame.
        public void Show(RegionId region,bool visible)
        {
            var foam=ocean.contact?ocean.contact.Foam:null; // The wake's material. Null in the first frame.
            if(!ocean.surf || !foam)return;                 // Scenes generated before there was surf have no shader for it.
            if(!root)
            {
                root=new GameObject("Surf");root.SetActive(false);
                mesh=new Mesh{name="Surf",indexFormat=IndexFormat.UInt32};
                paint=new Material(ocean.surf);
                foreach(var picture in new[]{"_Froth","_Lace"})paint.SetTexture(picture,foam.GetTexture(picture));
                root.AddComponent<MeshFilter>().sharedMesh=mesh;
                var draw=root.AddComponent<MeshRenderer>();
                draw.sharedMaterial=paint;
                draw.shadowCastingMode=ShadowCastingMode.Off;draw.receiveShadows=false;
                draw.motionVectorGenerationMode=MotionVectorGenerationMode.ForceNoMotion;
                Ask(region);
            }
            else if(region!=wanted)Ask(region);
            if(work!=null && work.IsCompleted)
            {
                if(work.IsFaulted)Debug.LogException(work.Exception);
                else {Build(work.Result);built=wanted;}
                work=null;
            }
            bool on=visible && built==region && mesh.vertexCount>0 && !ocean.Stock && ocean.water.SetGlobalTextures(); // The last one hands the shader HDRP's waves.
            if(root.activeSelf!=on)root.SetActive(on);
            if(!on)return;
            ocean.contact.LightFoam();
            paint.SetVector(light,foam.GetVector(light));
            paint.SetFloat(sea,ocean.Severity*.5f);
        }
        void Ask(RegionId region)
        {
            wanted=region;mesh.Clear();
            work=Task.Run(()=>Surf.Rows(region)); // An older one still running is forgotten.
        }
        void Build(List<Surf.Row> rows)
        {
            int across=lanes.Length;
            var points=new Vector3[rows.Count*across];
            var looks=new Vector4[points.Length];       // Per corner: metres off the rock, metres along the coast, strength, height on the sheet.
            var faces=new List<int>(points.Length*6);
            for(int r=0;r<rows.Count;r++)
            {
                var row=rows[r];
                for(int c=0;c<across;c++)
                {
                    int n=r*across+c;
                    points[n]=(row.At+row.Out*lanes[c].x).U();
                    looks[n]=new Vector4(lanes[c].x,row.Along,row.Strength,lanes[c].y);
                    if(c==0 || lanes[c].y==0 || row.First)continue; // Nothing joins the sheet to the strip.
                    faces.Add(n-across-1);faces.Add(n-across);faces.Add(n-1);
                    faces.Add(n-1);faces.Add(n-across);faces.Add(n);
                }
            }
            mesh.SetVertices(points);mesh.SetUVs(0,looks);mesh.SetTriangles(faces,0);
            var room=mesh.bounds;room.Expand(new Vector3(6,40,6));mesh.bounds=room; // The shader moves the corners with the waves.
        }
        public void Dispose()
        {
            if(!root)return;
            Object.Destroy(root);Object.Destroy(mesh);Object.Destroy(paint);
        }
    }
}

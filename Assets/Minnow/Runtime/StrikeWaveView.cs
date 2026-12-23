using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    // Draws StrikeWave: lifts the real water surface and lays the boat's own foam on it. No colliders, nothing networked.
    public sealed class StrikeWaveView
    {
        readonly StrikeWave wave=new StrikeWave();
        readonly GameObject root;                   // Holds the foam mesh and the lifted patches. Stays at the world's origin.
        readonly Mesh mesh;                         // White water and lip together, in world metres.
        readonly MeshRenderer draw;
        readonly WaterDecal[] lifts;                // One per lifted patch. Empty when this PC's settings have no water decals.
        readonly HullContact contact;               // Owner of the foam and ridge materials.
        readonly List<Vector3> points=new List<Vector3>();
        readonly List<Vector4> looks=new List<Vector4>(); // Per corner, the four values SailingFoam.shader reads.
        readonly List<int> faces=new List<int>();
        float shown;                                // 0 hidden to 1 full. Eases over a second when the wave starts or stops close to the boat.
        public bool Showing=>shown>0;
        // Last drawn: metres from the boat to the crest along world X, and which way it rolls, 1 or -1. Kept while it fades out.
        public float Offset {get;private set;}
        public float Way {get;private set;}

        // Build it once contact.Foam exists.
        public StrikeWaveView(HullContact contact)
        {
            this.contact=contact;
            root=new GameObject("Storm wave");
            mesh=new Mesh{name="Storm wave"};mesh.MarkDynamic();
            root.AddComponent<MeshFilter>().sharedMesh=mesh;
            draw=root.AddComponent<MeshRenderer>();
            draw.sharedMaterial=contact.Foam;
            draw.shadowCastingMode=ShadowCastingMode.Off;draw.receiveShadows=false;
            draw.motionVectorGenerationMode=MotionVectorGenerationMode.ForceNoMotion;
            // The boat's wake may use HullContact.Lifts of HDRP's decals. Take only what is left.
            var hd=GraphicsSettings.currentRenderPipeline as HDRenderPipelineAsset;
            int spare=contact.Ridge && hd && hd.currentPlatformRenderPipelineSettings.supportWaterDecals ?
                hd.currentPlatformRenderPipelineSettings.maximumWaterDecalCount-HullContact.Lifts:0;
            lifts=new WaterDecal[spare>=StrikeWave.Swells ? StrikeWave.Swells:0];
            for(int i=0;i<lifts.Length;i++)
            {
                var go=new GameObject("Lift "+i);
                go.SetActive(false);
                go.transform.SetParent(root.transform,false);
                var decal=lifts[i]=go.AddComponent<WaterDecal>();
                decal.material=contact.Ridge;
                decal.resolution=new Vector2Int(64,64); // Same as the wake's, so both share one picture.
            }
            root.SetActive(false);
        }
        // hull: the drawn boat. s: its size at the waterline. offset, way, clock: see StrikeWave.Step.
        public void Show(Frame hull,OceanSettings s,float offset,float way,float clock)
        {
            // A wave that is gone, or suddenly somewhere else, fades out where it was. Only then can another start.
            bool near=Mathf.Abs(offset)<StrikeWave.Reach && (shown<=0 || Mathf.Abs(offset-Offset)<6);
            if(near){Offset=offset;Way=way;}
            shown=Mathf.MoveTowards(shown,near ? 1:0,Time.deltaTime);
            if(shown<=0){Hide();return;}
            wave.Step(hull,s.halfBeam,s.stem,s.transom,Offset,Way,Mathf.SmoothStep(0,1,shown),clock,contact);
            for(int i=0;i<lifts.Length;i++)
            {
                var w=wave.Water[i];
                bool on=w.Lift>.02f;
                if(lifts[i].gameObject.activeSelf!=on)lifts[i].gameObject.SetActive(on);
                if(!on)continue;
                lifts[i].transform.position=w.At.U();
                lifts[i].regionSize=new Vector2(StrikeWave.Across,w.Long);
                lifts[i].amplitude=w.Lift;
                float white=Mathf.Clamp01(w.Lift/StrikeWave.Peak);
                lifts[i].surfaceFoamDimmer=.5f*white;lifts[i].deepFoamDimmer=.3f*white;
            }
            points.Clear();looks.Clear();faces.Clear();
            Sheet(wave.White,StrikeWave.Foams);
            Sheet(wave.Lip,StrikeWave.Lips);
            mesh.Clear();
            mesh.SetVertices(points);mesh.SetUVs(0,looks);mesh.SetTriangles(faces,0);
            if(!root.activeSelf)root.SetActive(true);
        }
        // grid: rows along the crest. across: points in each row.
        void Sheet(StrikeWave.Point[] grid,int across)
        {
            int start=points.Count;
            float flat=0; // Foam sits on the water that is really drawn, so it must not float when nothing lifts it.
            for(int n=0;n<grid.Length;n++)
            {
                var p=grid[n];
                if(lifts.Length==0)flat=wave.Lift(p.At);
                bool valid=wave.Valid[n/across];
                points.Add(valid ? p.At.U()+Vector3.down*flat:Vector3.zero);
                looks.Add(new Vector4(p.Across,p.Along,valid ? p.Foam:0,p.Kind));
                if(n<across || n%across==0 || !valid || !wave.Valid[n/across-1])continue;
                int a=start+n;
                faces.Add(a-across-1);faces.Add(a-across);faces.Add(a-1);
                faces.Add(a-1);faces.Add(a-across);faces.Add(a);
            }
        }
        // At once, for a change of scene.
        public void Hide()
        {
            shown=0;
            if(root && root.activeSelf)root.SetActive(false);
        }
        public void Dispose()
        {
            if(root)Object.Destroy(root);
            Object.Destroy(mesh);
        }
    }
}

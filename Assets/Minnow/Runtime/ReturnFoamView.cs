using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Minnow
{
    // Draws ReturnFoam in one mesh with the boat's own foam material.
    public sealed class ReturnFoamView
    {
        readonly ReturnFoam foam=new ReturnFoam();
        readonly HullContact contact;               // Owner of the foam material, and the drawn sea's height.
        readonly GameObject root;                   // Stays at the world's origin: the mesh is in world metres.
        readonly Mesh mesh;
        readonly List<Vector3> points=new List<Vector3>();
        readonly List<Vector4> looks=new List<Vector4>(); // Per corner, the four values SailingFoam.shader reads.
        readonly List<int> faces=new List<int>();

        // Build it once contact.Foam exists.
        public ReturnFoamView(HullContact contact)
        {
            this.contact=contact;
            root=new GameObject("Rescue foam");
            mesh=new Mesh{name="Rescue foam"};mesh.MarkDynamic();
            root.AddComponent<MeshFilter>().sharedMesh=mesh;
            var draw=root.AddComponent<MeshRenderer>();
            draw.sharedMaterial=contact.Foam;
            draw.shadowCastingMode=ShadowCastingMode.Off;draw.receiveShadows=false;
            draw.motionVectorGenerationMode=MotionVectorGenerationMode.ForceNoMotion;
        }
        // shot: the scene now. s: the boat's size at the waterline.
        public void Show(in Recovery shot,OceanSettings s)
        {
            contact.LightFoam(); // The boat's own wake, which does this at sea, is not drawn in these scenes.
            foam.Step(shot,s.halfBeam,s.stem,s.transom,contact);
            points.Clear();looks.Clear();faces.Clear();
            const int across=ReturnFoam.Across;
            for(int n=0;n<foam.Points.Length;n++)
            {
                var p=foam.Points[n];
                int row=n/across;
                points.Add(foam.Valid[row] ? p.At.U():Vector3.zero);
                looks.Add(new Vector4(p.Across,p.Along,p.Foam,p.Kind));
                if(n%across==0 || row%ReturnFoam.Rows==0 || !foam.Valid[row] || !foam.Valid[row-1])continue;
                faces.Add(n-across-1);faces.Add(n-across);faces.Add(n-1);
                faces.Add(n-1);faces.Add(n-across);faces.Add(n);
            }
            mesh.Clear();
            mesh.SetVertices(points);mesh.SetUVs(0,looks);mesh.SetTriangles(faces,0);
            root.SetActive(faces.Count>0);
        }
        public void Hide(){if(root)root.SetActive(false);}
        public void Dispose()
        {
            if(root)Object.Destroy(root);
            Object.Destroy(mesh);
        }
    }
}

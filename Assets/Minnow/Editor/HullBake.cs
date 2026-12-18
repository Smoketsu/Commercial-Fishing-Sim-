using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;
namespace Minnow.Editor
{
    // Reuse asset paths on regeneration. No mesh generation or material allocation at runtime.
    internal static class HullBake
    {
        static Material Finish(string hex)
        {
            string path=TrialBuilder.Dir+"/Hull-"+hex+".mat";
            var material=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(material) return material;
            material=new Material(Shader.Find("HDRP/Lit"));
            ColorUtility.TryParseHtmlString("#"+hex,out var colour);
            bool alloy=hex=="ADBBC0" || hex=="819299" || hex=="526572" || hex=="DBDFDA";
            bool window=hex=="30617B";
            if(window)
            {
                HDMaterial.SetSurfaceType(material,true);
                colour.a=.13f;
            }
            material.SetColor("_BaseColor",colour);
            material.SetFloat("_Metallic",alloy ? .62f : .06f);
            material.SetFloat("_Smoothness",window ? .91f : alloy ? .66f : .48f);
            HDMaterial.ValidateMaterial(material);
            AssetDatabase.CreateAsset(material,path);
            return material;
        }

        static Transform Bake(string name,Loft.Group part,Transform parent)
        {
            var root=new GameObject(name);
            root.transform.SetParent(parent,false);
            root.transform.localPosition=part.Pivot.U();
            string path=TrialBuilder.Dir+"/Minnow-"+name+".asset";
            var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if(mesh) mesh.Clear();
            else
            {
                mesh=new Mesh{name=name};
                AssetDatabase.CreateAsset(mesh,path);
            }
            var vertices=new List<Vector3>();
            var triangles=new List<int[]>();
            var materials=new List<Material>();
            foreach(var batch in part.Faces)
            {
                var indices=new int[batch.Value.Count];
                for(int j=0;j<indices.Length;j++)
                {
                    indices[j]=vertices.Count;
                    vertices.Add(batch.Value[j].U());
                }
                triangles.Add(indices);
                materials.Add(Finish(batch.Key));
            }
            mesh.indexFormat=vertices.Count>65535 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16;
            mesh.SetVertices(vertices);
            mesh.subMeshCount=triangles.Count;
            for(int i=0;i<triangles.Count;i++) mesh.SetTriangles(triangles[i],i,false);
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            EditorUtility.SetDirty(mesh);
            root.AddComponent<MeshFilter>().sharedMesh=mesh;
            root.AddComponent<MeshRenderer>().sharedMaterials=materials.ToArray();
            return root.transform;
        }

        internal static void Build(ShipView view)
        {
            foreach(var part in new Loft().Parts)
            {
                bool loose=part.Key=="Life ring" || part.Key=="Cargo tote 01";
                var t=Bake(part.Key,part.Value,loose ? view.transform : view.hull);
                switch(part.Key)
                {
                    case "Life ring": view.ring=t;break;
                    case "Cargo tote 01": view.tote=t;break;
                    case "Wheel": view.wheel=t;break;
                    case "Throttle": view.lever=t;break;
                    case "Speed": view.speedNeedle=t;break;
                    case "Engine": view.engineNeedle=t;break;
                    case "Rudder": view.rudderNeedle=t;break;
                    case "Service hatch": view.hatch=t;break;
                    case "Ice lid": view.iceLid=t;break;
                }
            }
        }
    }
}

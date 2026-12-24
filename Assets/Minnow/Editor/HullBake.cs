using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
namespace Minnow.Editor
{
    // Reuse asset paths on regeneration. No mesh generation or material allocation at runtime.
    internal static class HullBake
    {
        // Increment when the procedural artwork changes. Cached PNGs keep subsequent
        // regenerations cheap. Importing as a normal map lets Unity choose platform packing.
        const string Revision="08";
        static string PathFor(string key,string channel)=>TrialBuilder.Dir+"/Wear-"+key+"-"+channel+".png";
        static Texture2D Load(string key,string channel)=>
            AssetDatabase.LoadAssetAtPath<Texture2D>(PathFor(key,channel));

        static void Prepare(string key)
        {
            bool Ready(string channel)
            {
                if(!File.Exists(PathFor(key,channel))) return false;
                var importer=AssetImporter.GetAtPath(PathFor(key,channel)) as TextureImporter;
                return importer && importer.userData==Revision && Load(key,channel);
            }
            if(Ready("Colour") && Ready("Mask") && Ready("Normal")) return;
            var maps=new Finishes.Maps(key);
            void Save(string channel,byte[] bytes)
            {
                string path=PathFor(key,channel);
                var raw=new Texture2D(maps.Width,maps.Height,TextureFormat.RGBA32,false,true);
                try
                {
                    raw.LoadRawTextureData(bytes);
                    raw.Apply(false,false);
                    File.WriteAllBytes(path,raw.EncodeToPNG());
                }
                finally {Object.DestroyImmediate(raw);}
                AssetDatabase.ImportAsset(path,ImportAssetOptions.ForceSynchronousImport);
                var importer=(TextureImporter)AssetImporter.GetAtPath(path);
                importer.textureType=channel=="Normal" ? TextureImporterType.NormalMap : TextureImporterType.Default;
                importer.sRGBTexture=channel=="Colour";
                importer.alphaSource=channel=="Mask" ? TextureImporterAlphaSource.FromInput : TextureImporterAlphaSource.None;
                importer.alphaIsTransparency=false;
                importer.maxTextureSize=channel=="Mask" ? 2048:4096; // Shine and metal vary slowly, so half the size looks the same.
                importer.mipmapEnabled=true;
                importer.anisoLevel=4;
                importer.wrapMode=key=="Hardware" ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
                importer.userData=Revision;
                importer.SaveAndReimport();
            }
            Save("Colour",maps.Colour);
            Save("Mask",maps.Mask);
            Save("Normal",maps.Normal);
        }

        static Material Finish(string hex)
        {
            string path=TrialBuilder.Dir+"/Hull-"+hex+".mat";
            var material=AssetDatabase.LoadAssetAtPath<Material>(path);
            bool fresh=!material;
            if(fresh) material=new Material(Shader.Find("HDRP/Lit"));
            string key=Finishes.Map(hex);
            Color colour=Color.white;
            if(key=="Hardware" || key=="") ColorUtility.TryParseHtmlString("#"+hex,out colour);
            if(hex=="Helm")
            {
                material.SetTexture("_BaseColorMap",Texture2D.blackTexture);
                material.SetTexture("_EmissiveColorMap",Texture2D.blackTexture);
                material.SetColor("_EmissiveColor",Color.white*2f);
                material.SetFloat("_Smoothness",.15f);
                colour=Color.white;
            }
            else if(key=="")
            {
                HDMaterial.SetSurfaceType(material,true);
                colour.a=.23f;
                material.SetFloat("_Metallic",.06f);
                material.SetFloat("_Smoothness",.91f);
            }
            else if(key==Finishes.Print || key==Finishes.Livery)
            {
                string atlas="Assets/Minnow/Art/"+key+".png";
                var image=AssetDatabase.LoadAssetAtPath<Texture2D>(atlas);
                if(!image) throw new System.IO.FileNotFoundException("Missing crew artwork",atlas);
                material.SetTexture("_BaseColorMap",image);
                material.SetFloat("_Metallic",0);
                material.SetFloat("_Smoothness",.28f);
            }
            else
            {
                bool alloy=hex=="ADBBC0" || hex=="819299" || hex=="526572" || hex=="DBDFDA";
                material.SetTexture("_BaseColorMap",Load(key,"Colour"));
                material.SetTexture("_MaskMap",Load(key,"Mask"));
                material.SetTexture("_NormalMap",Load(key,"Normal"));
                material.SetFloat("_NormalScale",1);
                material.SetFloat("_MetallicRemapMin",0);
                material.SetFloat("_MetallicRemapMax",key=="Hardware" && !alloy ? .095f : 1);
                material.SetFloat("_SmoothnessRemapMin",hex=="A7CBD0" || hex=="B9D7DF" ? .62f:0);
                material.SetFloat("_SmoothnessRemapMax",hex=="14212A" ? .45f:1);
            }
            material.SetColor("_BaseColor",colour);
            HDMaterial.ValidateMaterial(material);
            if(fresh) AssetDatabase.CreateAsset(material,path);
            else EditorUtility.SetDirty(material);
            return material;
        }

        internal static Transform Bake(string name,Loft.Group part,Transform parent,Dictionary<string,Material> finishes)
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
            var normals=new List<Vector3>();
            var uv=new List<Vector2>();
            var shared=new Dictionary<(Vector3,Vector3,Vector2),int>();
            var triangles=new List<int[]>();
            var materials=new List<Material>();
            foreach(var batch in part.Faces)
            {
                var indices=new int[batch.Value.Count];
                for(int j=0;j<indices.Length;j++)
                {
                    var position=batch.Value[j].U();
                    var normal=part.Normals[batch.Key][j].U();
                    var mapped=part.UVs[batch.Key][j];
                    var coord=new Vector2(mapped.X,mapped.Y);
                    var corner=(position,normal,coord);
                    if(!shared.TryGetValue(corner,out int index))
                    {
                        index=vertices.Count;
                        shared.Add(corner,index);
                        vertices.Add(position);
                        normals.Add(normal);
                        uv.Add(coord);
                    }
                    indices[j]=index;
                }
                triangles.Add(indices);
                if(!finishes.TryGetValue(batch.Key,out var finish)) finishes[batch.Key]=finish=Finish(batch.Key);
                materials.Add(finish);
            }
            mesh.indexFormat=vertices.Count>65535 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16;
            mesh.SetVertices(vertices);
            mesh.subMeshCount=triangles.Count;
            for(int i=0;i<triangles.Count;i++) mesh.SetTriangles(triangles[i],i,false);
            mesh.SetNormals(normals);
            mesh.SetUVs(0,uv);
            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            EditorUtility.SetDirty(mesh);
            root.AddComponent<MeshFilter>().sharedMesh=mesh;
            root.AddComponent<MeshRenderer>().sharedMaterials=materials.ToArray();
            return root.transform;
        }

        // Lets one plain shape cast the shadow of some parts, instead of every finish of every part. names: parts of loft. pivot: their pivot.
        // owner: object that the shape moves and hides with. drawn: their renderers, which stop casting. finish: any solid material, as a shadow has no colour.
        static void Shade(string label,Loft loft,IEnumerable<string> names,System.Numerics.Vector3 pivot,Transform owner,IEnumerable<Renderer> drawn,Material finish)
        {
            string path=TrialBuilder.Dir+"/Minnow-Shadow-"+label+".asset";
            var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if(mesh) mesh.Clear();
            else AssetDatabase.CreateAsset(mesh=new Mesh{name="Shadow "+label},path);
            var places=new List<Vector3>();                       // each corner once
            var known=new Dictionary<Vector3,int>();              // its number in places
            var corners=new List<int>();
            foreach(var point in loft.Shadow(names,pivot))
            {
                Vector3 p=point.U();
                if(!known.TryGetValue(p,out int index)){known[p]=index=places.Count;places.Add(p);}
                corners.Add(index);
            }
            mesh.indexFormat=places.Count>65535 ? IndexFormat.UInt32 : IndexFormat.UInt16;
            mesh.SetVertices(places);
            mesh.SetTriangles(corners,0);                         // also sets the bounds
            mesh.RecalculateNormals();                            // the shadow pass may lean on them for its bias
            EditorUtility.SetDirty(mesh);
            var shape=new GameObject("Shadow "+label);
            shape.transform.SetParent(owner,false);
            shape.AddComponent<MeshFilter>().sharedMesh=mesh;
            var cast=shape.AddComponent<MeshRenderer>();
            cast.sharedMaterial=finish;
            cast.shadowCastingMode=ShadowCastingMode.ShadowsOnly;
            foreach(var part in drawn) part.shadowCastingMode=ShadowCastingMode.Off;
        }

        // Fittings modelled in Tools/Quay/minnow.py. Each is one mesh with one material. Written in boat metres, so they belong at the hull's origin.
        static readonly string[] fittings={"MinnowMast","MinnowWindlass"};

        internal static void Build(ShipView view)
        {
            foreach(string name in fittings) AstraModels.Place(name,view.hull,Vector3.zero);
            // The life ring is loose, so it keeps an object of its own. Its model faces east and hangs facing the bow. ring: that object.
            view.ring=new GameObject("Life ring").transform;
            view.ring.SetParent(view.transform,false);
            view.ring.localPosition=Deck.Rack.U();
            AstraModels.Place("MinnowRing",view.ring,Vector3.zero,-90);
            foreach(string map in new[]{"Plating",Finishes.Decking,Finishes.Paper,Finishes.Tub,"Hardware",Finishes.Fender})
                Prepare(map);
            var finishes=new Dictionary<string,Material>();
            var loft=new Loft();
            var still=new List<Renderer>();                       // renderers of the parts in Loft.Fixed
            foreach(var part in loft.Parts)
            {
                bool loose=part.Key=="Cargo tote 01";
                var t=Bake(part.Key,part.Value,loose ? view.transform : view.hull,finishes);
                var look=t.GetComponent<Renderer>();
                if(System.Array.IndexOf(Loft.Fixed,part.Key)>=0) still.Add(look);
                else if(part.Value.Faces.Count>1) Shade(part.Key,loft,new[]{part.Key},part.Value.Pivot,t,new[]{look},Finish("193342"));
                switch(part.Key)
                {
                    case "Cargo tote 01": view.tote=t;break;
                    case "Wheel": view.wheel=t;break;
                    case "Throttle": view.lever=t;break;
                    case "Helm glass":
                        view.panel=t.GetComponent<MeshRenderer>();
                        view.lettering=AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Minnow/Art/Marine.bytes");
                        if(!view.lettering) throw new FileNotFoundException("Missing marine glyphs");
                        break;
                    case "Service hatch": view.hatch=t;break;
                    case "Ice lid": view.iceLid=t;break;
                }
            }
            Shade("Fixed",loft,Loft.Fixed,default,view.hull,still,Finish("193342"));
        }
    }
}

using System.Collections.Generic;
using UnityEngine;
using UnityEditor;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    // Shared point-sampled colour and HDRP mask atlases keep each moving piece to one draw.
    internal sealed class TackleBake
    {
        const int Width=32;
        readonly Dictionary<string,int> slots=new Dictionary<string,int>();
        readonly Dictionary<string,Transform> models=new Dictionary<string,Transform>();
        readonly Material material;
        public TackleBake(Transform parent)
        {
            var source=Loft.Tackle();
            var colour=Palette("Colour",false);
            var mask=Palette("Mask",true);
            foreach(var part in source.Parts.Values)
            foreach(string key in part.Faces.Keys)
            {
                if(slots.ContainsKey(key)) continue;
                int i=slots.Count;
                if(i>=Width) throw new System.InvalidOperationException("Gear palette overflow");
                slots.Add(key,i);
                ColorUtility.TryParseHtmlString("#"+key,out var tint);
                var (metal,gloss)=Loft.GearFinish(key);
                colour.SetPixel(i,0,tint);
                mask.SetPixel(i,0,new Color(metal,1,0,gloss));
            }
            colour.Apply(); mask.Apply();
            EditorUtility.SetDirty(colour);
            EditorUtility.SetDirty(mask);
            string path=TrialBuilder.Dir+"/Tackle.mat";
            material=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!material)
            {
                material=new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(material,path);
            }
            material.SetColor("_BaseColor",Color.white);
            material.SetTexture("_BaseColorMap",colour);
            material.SetTexture("_MaskMap",mask);
            material.SetFloat("_MetallicRemapMin",0);
            material.SetFloat("_MetallicRemapMax",1);
            material.SetFloat("_SmoothnessRemapMin",0);
            material.SetFloat("_SmoothnessRemapMax",1);
            HDMaterial.ValidateMaterial(material);
            EditorUtility.SetDirty(material);
            foreach(var part in source.Parts)
            {
                // Map each finish into a stripe with enough UV variation for valid tangents.
                var joined=new Loft.Group();
                var verts=joined.Faces["Gear"]=new List<System.Numerics.Vector3>();
                var normals=new List<System.Numerics.Vector3>();
                var uv=new List<System.Numerics.Vector2>();
                foreach(var batch in part.Value.Faces)
                {
                    string key=batch.Key;
                    verts.AddRange(batch.Value);
                    normals.AddRange(part.Value.Normals[key]);
                    foreach(var p in part.Value.UVs[key])
                        uv.Add(new System.Numerics.Vector2((slots[key]+.5f+p.X*Loft.GearUVScale)/Width,.5f+p.Y*Loft.GearUVScale));
                }
                joined.Normals["Gear"]=normals.ToArray();
                joined.UVs["Gear"]=uv.ToArray();
                models[part.Key]=HullBake.Bake("Gear-"+part.Key,joined,parent,
                    new Dictionary<string,Material>{{"Gear",material}});
            }
        }

        static Texture2D Palette(string name,bool linear)
        {
            string path=TrialBuilder.Dir+"/Tackle-"+name+".asset";
            var texture=AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if(!texture)
            {
                texture=new Texture2D(Width,1,TextureFormat.RGBA32,false,linear);
                AssetDatabase.CreateAsset(texture,path);
            }
            texture.filterMode=FilterMode.Point;
            texture.wrapMode=TextureWrapMode.Clamp;
            return texture;
        }
        public Transform Copy(string key,Transform parent,Vector3 position=default)
        {
            var t=Object.Instantiate(models[key],parent,false);
            t.name=key;
            t.localPosition=position;
            return t;
        }
        public Transform Fish(Transform parent,Vector3 point,out Transform rear,out Transform fork)
        {
            var t=Copy("Mackerel",parent,point);
            rear=Copy("Peduncle",t,Vector3.back*RodMotion.TailJoint);
            fork=Copy("Fork",rear,Vector3.back*(RodMotion.FinJoint-RodMotion.TailJoint));
            return t;
        }
        public void Finish()
        {
            foreach(var model in models.Values) Object.DestroyImmediate(model.gameObject);
        }
    }
}

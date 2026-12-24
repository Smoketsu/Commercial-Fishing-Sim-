using System.Collections.Generic;
using UnityEngine;
using UnityEditor;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    // Shared point-sampled colour and HDRP mask atlases keep each moving piece to one draw.
    internal sealed class TackleBake
    {
        const int Slots=32, Width=256, Height=128, Band=16;
        readonly Dictionary<string,int> slots=new Dictionary<string,int>();
        readonly Dictionary<string,Transform> models=new Dictionary<string,Transform>();
        readonly Material material;
        public TackleBake(Transform parent)
        {
            var source=Loft.Tackle();
            var colour=Palette("Colour",false);
            var mask=Palette("Mask",true);
            // Keep one submesh per moving kit part. Read the authored atlas at bake time
            // without retaining a readable texture in the player. Lower band = paint chips.
            var raw=new Texture2D(2,2,TextureFormat.RGBA32,false);
            try
            {
                if(!raw.LoadImage(System.IO.File.ReadAllBytes("Assets/Minnow/Art/Livery.png")) ||
                    raw.width!=1024 || raw.height!=512) throw new System.IO.InvalidDataException("Livery dimensions");
                colour.SetPixels(raw.GetPixels(768,0,Width,Height));
            }
            finally { Object.DestroyImmediate(raw); }
            var ink=new Color[Width*Height];
            System.Array.Fill(ink,new Color(.05f,1,0,.28f));
            mask.SetPixels(ink);
            foreach(var part in source.Parts.Values)
            foreach(string key in part.Faces.Keys)
            {
                if(key==Finishes.Livery || slots.ContainsKey(key)) continue;
                int i=slots.Count;
                if(i>=Slots) throw new System.InvalidOperationException("Gear palette overflow");
                slots.Add(key,i);
                ColorUtility.TryParseHtmlString("#"+key,out var tint);
                var (metal,gloss)=Loft.GearFinish(key);
                for(int x=i*8;x<(i+1)*8;x++)
                for(int y=0;y<Band;y++)
                {
                    colour.SetPixel(x,y,tint);
                    mask.SetPixel(x,y,new Color(metal,1,0,gloss));
                }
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
                        uv.Add(key==Finishes.Livery ? Loft.GearInk(p) :
                            new System.Numerics.Vector2((slots[key]+.5f+p.X*Loft.GearUVScale)/Slots,
                                (.5f+p.Y*Loft.GearUVScale)*Band/Height));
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
                texture=new Texture2D(Width,Height,TextureFormat.RGBA32,false,linear);
                AssetDatabase.CreateAsset(texture,path);
            }
            else if((texture.width!=Width || texture.height!=Height) && !texture.Reinitialize(Width,Height))
                throw new System.InvalidOperationException("Cannot resize tackle palette");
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
        // One live mackerel, nose at point and toward +Z. light: the simple one, for schools under water.
        // rear, fork: tail stalk and tail fin, which the caller turns about Y. Their pivots are at RodMotion.TailJoint and FinJoint.
        public Transform Fish(Transform parent,Vector3 point,bool light,out Transform rear,out Transform fork)
        {
            var t=Unlinked(light?"LiveMackerelFar":"LiveMackerel",parent,point); // The tail fin must follow the stalk.
            rear=t.Find("Peduncle");
            fork=t.Find("Fork");
            fork.SetParent(rear,true);
            return t;
        }
        // Fills in one rod and reel under parent. Its origin is where the right hand holds it, and it points toward +Z.
        // rig: gets the seat, the rotor, the crank and the ten lengths of the rod. All pivots are those of RodMotion.
        public void Rod(Transform parent,FishView.Rig rig)
        {
            var joint=rig.grip=Unlinked("RodReel",parent,Vector3.zero); // What the next length of the rod turns with.
            rig.spool=rig.grip.Find("Rotor");
            rig.crank=rig.grip.Find("Crank");
            for(int k=0;k<rig.blank.Length;k++)
            {
                var next=rig.blank[k]=rig.grip.Find("Blank"+k);
                next.SetParent(joint,true);
                joint=next;
            }
        }
        // A detailed model as plain objects, because Unity refuses to move a part inside a linked prefab copy.
        // name: model. at: its origin, in the parent's metres.
        static Transform Unlinked(string name,Transform parent,Vector3 at)
        {
            var t=AstraModels.Place(name,parent,at);
            PrefabUtility.UnpackPrefabInstance(t.gameObject,PrefabUnpackMode.Completely,InteractionMode.AutomatedAction);
            return t;
        }
        public void Finish()
        {
            foreach(var model in models.Values) Object.DestroyImmediate(model.gameObject);
        }
    }
}

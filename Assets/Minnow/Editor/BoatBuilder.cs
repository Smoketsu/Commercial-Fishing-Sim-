using System.Collections.Generic;
using UnityEngine;
using UnityEditor;
namespace Minnow.Editor
{
    static partial class BoatBuilder
    {
        const string Trim="183749",
            Safety="FF6D20",White="E8E7CF",Black="13222B",Yellow="FFBC32";
        static readonly Dictionary<string,Material> colors=new Dictionary<string,Material>();
        static Material Paint(string hex)
        {
            if (colors.TryGetValue(hex,out var value) && value!=null) return value;
            string path=TrialBuilder.Dir+"/Paint-"+hex+".mat";
            var mat=AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat==null)
            {
                mat=new Material(Shader.Find("HDRP/Lit"));
                ColorUtility.TryParseHtmlString("#"+hex,out var color);
                mat.SetColor("_BaseColor",color);
                mat.SetFloat("_Metallic",.06f);
                mat.SetFloat("_Smoothness",.32f);
                AssetDatabase.CreateAsset(mat,path);
            }
            return colors[hex]=mat;
        }
        // Water lying on the deck: the quay's puddle picture, dark and shiny, with the deck showing through. Set up as BellBuilder's marks.
        static Material Wet()
        {
            string path=TrialBuilder.Dir+"/Wet-deck.mat";       // Kept between builds, so that its guid stays the same.
            var mat=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!mat){mat=new Material(Shader.Find("HDRP/Lit"));AssetDatabase.CreateAsset(mat,path);}
            var picture=AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Minnow/Art/BellDecals/Puddle.png"); // Its alpha is the puddle's shape.
            if(!picture)throw new System.InvalidOperationException("Missing Puddle.png");
            mat.SetTexture("_BaseColorMap",picture);
            mat.SetColor("_BaseColor",new Color(.5f,.62f,.66f)); // Times the picture's dark grey.
            mat.SetFloat("_Smoothness",.94f);
            mat.SetFloat("_SurfaceType",1);mat.SetFloat("_BlendMode",0); // See-through, with ordinary blending.
            mat.SetFloat("_EnableBlendModePreserveSpecularLighting",0);  // Otherwise the clear parts shine too.
            mat.SetFloat("_TransparentSortPriority",-48);                // Drawn before mist and rain.
            UnityEngine.Rendering.HighDefinition.HDMaterial.ValidateMaterial(mat);EditorUtility.SetDirty(mat);
            return mat;
        }
        static Transform Root(Transform parent,string name,Vector3 p)
        {
            var t=new GameObject(name).transform;
            t.SetParent(parent,false); t.localPosition=p; return t;
        }
        static Transform Part(Transform parent,string name,string color,Vector3 p,Vector3 size,PrimitiveType shape=PrimitiveType.Cube)
        {
            var go=GameObject.CreatePrimitive(shape);go.name=name;
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.transform.SetParent(parent,false);go.transform.localPosition=p;go.transform.localScale=size;
            go.GetComponent<Renderer>().sharedMaterial=Paint(color);
            return go.transform;
        }
        static Transform Box(Transform parent,string name,string color,float x,float y,float z,float w,float h,float d)
            =>Part(parent,name,color,new Vector3(x,y,z),new Vector3(w,h,d));
        static void Solid(Transform root,Vector3 p,Vector3 size)
        {
            var col=root.gameObject.AddComponent<BoxCollider>();col.center=p;col.size=size;
        }
        public static ShipView Build(Vessel vessel)
        {
            var root=new GameObject("Presentation").transform;
            var v=root.gameObject.AddComponent<ShipView>();
            var h=v.hull=Root(root,"Tin Minnow",new Vector3(0,.8f,0));
            HullBake.Build(v);
            v.fish=BuildInlet(root);
            v.seams=new Transform[2];
            for(int i=0;i<2;i++)
            {
                var seam=v.seams[i]=Root(h,"Weeping seam",Danger.Seam(i+1).U());
                var pool=Box(seam,"Wet deck","335D65",0,.0183f,0,1.1f,.0005f,.65f).GetComponent<Renderer>(); // Only its top shows the picture. RenderDanger sizes it.
                pool.sharedMaterial=Wet();pool.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                seam.gameObject.SetActive(false);
            }
            v.bilgeLevel=Box(h,"Bilge level","287B87",0,-.57f,Deck.Hatch.Z,.99f,.018f,.94f);
            v.bilgeLevel.gameObject.SetActive(false);
            Box(h,"Patch locker",Safety,.385f,-.126f,Deck.Hatch.Z+.29f,.2f,.13f,.27f);
            Box(h,"Locker latch",Black,.385f,-.058f,Deck.Hatch.Z+.25f,.072f,.014f,.055f);
            v.crest=new Transform[1]; // Never shown. SeaTrial.Spray.cs borrows its paint.
            for(int i=0;i<v.crest.Length;i++)
            {
                v.crest[i]=Part(root,"Breaking foam","D5E9E6",Vector3.zero,Vector3.one,PrimitiveType.Sphere);
                v.crest[i].gameObject.SetActive(false);
            }
            Solid(vessel.transform,new Vector3(0,-.76f,0),new Vector3(4.6f,1.52f,11));
            foreach(var block in Deck.Blocks) Solid(vessel.transform,block.Centre.U(),block.Size.U());
            var cabin=Root(h,"Bridge light",new Vector3(0,2.22f,2.68f)).gameObject.AddComponent<Light>();
            cabin.type=LightType.Point;cabin.range=2.8f;cabin.intensity=90;cabin.color=new Color(1,.86f,.67f);
            v.load=Box(h,"750 kg test load",Yellow,0,0,0,.92f,.8f,.92f);
            for(int i=-1;i<=1;i+=2) Box(v.load,"Tie",Black,i*.3f,0,0,.055f,1.02f,1.01f);
            v.load.gameObject.SetActive(false);
            v.warps=new Transform[2];
            for(int j=0;j<2;j++)
            {
                v.warps[j]=Box(root,"Mooring line","E6B86D",0,0,0,.045f,.045f,1);
                v.warps[j].GetComponent<Renderer>().sharedMaterial=AstraModels.Prefab("LaidRope").GetComponentInChildren<Renderer>().sharedMaterial;
                v.warps[j].gameObject.SetActive(false);
            }
            v.line=Box(root,"Lifeline",Yellow,0,0,0,.02f,.02f,1);
            v.workLight=Root(h,"Deck flood",new Vector3(0,2.28f,.58f)).gameObject.AddComponent<Light>();
            v.workLight.type=LightType.Point;v.workLight.range=10;v.workLight.intensity=4200;v.workLight.color=new Color(1,.74f,.39f);
            v.sailors=new Transform[6];
            string[] coats={Yellow,"3188B1",Safety,"329681","B14D55","825CA4"};
            for(int j=0;j<6;j++)
            {
                var t=v.sailors[j]=Root(root,"Deckhand "+(j+1),Vector3.zero);
                foreach (int side in new[]{-1,1})
                {
                    Box(t,"Boot",Black,.125f*side,.135f,.035f,.2f,.27f,.33f);
                    Box(t,"Bib",Trim,.125f*side,.47f,0,.215f,.51f,.24f);
                    var arm=Root(t,side<0 ? "Left shoulder" : "Right shoulder",new Vector3(.295f*side,1.28f,0));
                    Box(arm,"Sleeve",coats[j],0,-.28f,0,.14f,.56f,.26f);
                    Box(arm,"Glove",Black,0,-.56f,.045f,.14f,.17f,.19f);
                    var cuff=Root(arm,"Handling cuff",Vector3.zero);
                    Box(cuff,"Grip","008987",0,-.497f,0,.158f,.124f,.273f);
                    Box(cuff,"Band",Yellow,0,-.45f,0,.162f,.017f,.276f);
                    cuff.gameObject.SetActive(false);
                    Box(t,"Eye",Black,.065f*side,1.536f,.161f,.038f,.038f,.024f);
                }
                Box(t,"Parka",coats[j],0,1,0,.475f,.70f,.34f);
                Box(t,"Reflector",White,0,1.145f,0,.49f,.058f,.35f);
                Box(t,"Face","D39870",0,1.505f,0,.29f,.32f,.3f);
                Box(t,"Chin","603C33",0,1.404f,.055f,.3f,.13f,.235f);
                Box(t,"Nose","BB7751",0,1.49f,.18f,.076f,.07f,.085f);
                Box(t,"Watch cap",coats[j],0,1.699f,0,.34f,.165f,.35f);
            }
            v.closet=CrewArt.Closet();                         // Null keeps the box crew.
            // One hidden copy of each detailed model. The net, line and Northbound views copy them when that gear is aboard.
            v.gear=Root(h,"Gear models",Vector3.zero);
            v.gear.gameObject.SetActive(false);
            foreach(string name in ShipView.GearNames)
                AstraModels.Place(name,v.gear,Vector3.zero);
            FishBake.Still("LoosePollock","AtlanticPollock",v.gear);        // For the trawl. Not in GearNames, because FishBake lays them on their side.
            FishBake.Still("LooseAlaskaPollock","AlaskaPollock",v.gear);
            FishBake.Still("LooseTuna","Bluefin",v.gear,5,false);          // For the tuna gear, 2.4 m.
            FishBake.Still("LooseSalmon","Sockeye",v.gear,1.25f);           // For the ring net, 60 cm.
            FishBake.Still("LooseSkipjack","Skipjack",v.gear,1.25f);        // For the poles, 60 cm.
            v.Idle();
            return v;
        }
    }
}

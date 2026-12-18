using System.Collections.Generic;
using UnityEngine;
using UnityEditor;
namespace Minnow.Editor
{
    static class BoatBuilder
    {
        const string Metal="94A5AB",Hull="526674",Trim="183749",Decking="40555B",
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
                mat.SetFloat("_Metallic",hex==Metal || hex==Hull ? .58f : .06f);
                mat.SetFloat("_Smoothness",hex==Metal ? .6f : .32f);
                AssetDatabase.CreateAsset(mat,path);
            }
            return colors[hex]=mat;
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
        static Transform Hoop(Transform parent,Vector3 point,float radius,float thickness,bool rescue)
        {
            var t=Root(parent,rescue ? "Life ring" : "Wheel",point);
            for(int i=0;i<24;i++)
            {
                float a=i*Mathf.PI/12;
                string color=rescue ? (i%6<2 ? White:Safety):Black;
                Box(t,"Rim",color,radius*Mathf.Sin(a),0,radius*Mathf.Cos(a),radius*.29f,thickness,thickness)
                    .localRotation=Quaternion.Euler(0,i*15,0);
            }
            return t;
        }
        static void Solid(Transform root,Vector3 p,Vector3 size)
        {
            var col=root.gameObject.AddComponent<BoxCollider>();col.center=p;col.size=size;
        }
        public static ShipView Build(Vessel vessel)
        {
            var root=new GameObject("Presentation").transform;
            var v=root.gameObject.AddComponent<ShipView>();
            var h=v.hull=Root(root,"Tin Minnow",new Vector3(0,.8f,0));
            Box(h,"Keel",Trim,0,-1.25f,0,3.65f,.64f,10.45f);
            Box(h,"Aluminium",Hull,0,-.63f,0,4.53f,1.07f,10.94f);
            Box(h,"Non-slip deck",Decking,0,-.065f,0,4.6f,.13f,11);
            Solid(vessel.transform,new Vector3(0,-.76f,0),new Vector3(4.6f,1.52f,11));
            foreach (var b in Deck.Blocks)
            {
                Vector3 p=b.Centre.U(),size=b.Size.U();
                Solid(vessel.transform,p,size);
                // Split opaque parts around clear sealed window openings.
                if (b.Name=="Windscreen" || b.Name=="Cabin side")
                {
                    var low=size;low.y=1.03f;
                    Part(h,b.Name,Metal,new Vector3(p.x,.515f,p.z),low);
                    low.y=.21f;Part(h,"Header",White,new Vector3(p.x,2.295f,p.z),low);
                    for(int j=-1;j<=1;j++)
                        Box(h,"Mullion",Trim,p.x+j*(size.x-.1f)/2,1.61f,p.z+j*(size.z-.1f)/2,.11f,1.19f,.11f);
                }
                else if (b.Name.Contains("rail"))
                {
                    size.y=.55f; p.y=.275f;Part(h,"Bulwark",Metal,p,size);
                    size.y=.085f;p.y=.957f;Part(h,"Handhold",Trim,p,size);
                    int posts=size.z>5 ? 9 : size.x>3 ? 4 : 2;
                    for(int k=0;k<=posts;k++)
                        Box(h,"Stanchion",Metal,p.x+(size.x-.1f)*(k/(float)posts-.5f),.74f,
                            p.z+(size.z-.1f)*(k/(float)posts-.5f),.065f,.46f,.065f);
                }
                else Part(h,b.Name,b.Name=="Console" ? Trim : White,p,size);
            }
            Box(h,"Chart",Decking,-.84f,1.08f,3.73f,.65f,.04f,.57f);
            Box(h,"Chart paper",White,-.84f,1.11f,3.7f,.47f,.02f,.39f);
            Box(h,"Throttle",Safety,.72f,1.18f,3.53f,.11f,.25f,.11f);
            v.wheel=Hoop(h,new Vector3(0,1.13f,3.21f),.30f,.047f,false);
            for(int j=0;j<3;j++) Box(v.wheel,"Spoke",Metal,0,0,0,.034f,.025f,.58f).localRotation=Quaternion.Euler(0,60*j,0);
            v.wheel.localRotation=Quaternion.Euler(90,0,0);
            Box(h,"Switch",Yellow,-.81f,1.2f,1,.24f,.25f,.08f);
            Box(h,"Hatch",Hull,0,.012f,-3.33f,1,.024f,.85f);
            Box(h,"Mast",Metal,0,3.45f,1.25f,.1f,2.1f,.1f);
            Box(h,"Radar",White,0,3.91f,1.25f,1.45f,.15f,.33f);
            Box(h,"Beacon",Safety,0,4.55f,1.25f,.17f,.24f,.17f);
            foreach(int side in new[]{-1,1})
            {
                Box(h,"Ladder",Safety,side*.41f,-.58f,-5.59f,.074f,2.8f,.086f);
                Box(h,"Rub rail",Trim,side*2.29f,-.25f,0,.1f,.16f,10.94f);
                for(int j=0;j<3;j++)
                {
                    Box(h,"Rail station",Yellow,side*2.25f,1.01f,-.75f-j*1.68f,.12f,.035f,.34f);
                    Part(h,"Fender","C9402B",new Vector3(side*2.49f,-.08f,-3.8f+j*3.82f),new Vector3(.4f,.94f,.4f),PrimitiveType.Sphere);
                }
            }
            for(int j=0;j<6;j++) Box(h,"Rung",Metal,0,-j*.31f,-5.65f,.83f,.07f,.16f);
            // A single open work tote with moulded lips and high-visibility corner tabs.
            v.tote=Root(root,"Cargo tote 01",h.TransformPoint(Tote.Home.U()));
            const string plastic="149F98";
            Box(v.tote,"Floor",plastic,0,-.162f,0,.55f,.046f,.55f);
            foreach(int side in new[]{-1,1})
            {
                Box(v.tote,"Side",plastic,.252f*side,0,0,.031f,.335f,.53f);
                Box(v.tote,"End",plastic,0,0,.25f*side,.51f,.335f,.035f);
                Box(v.tote,"Lip",Trim,0,.16f,.25f*side,.56f,.048f,.06f);
                Box(v.tote,"Lip",Trim,.25f*side,.16f,0,.06f,.048f,.48f);
                Box(v.tote,"Grip",Yellow,0,.075f,.27f*side,.2f,.055f,.02f);
                Box(v.tote,"Grip",Yellow,.27f*side,.075f,0,.02f,.055f,.2f);
                for (int k=-1;k<=1;k+=2)
                {
                    Box(v.tote,"Rib",plastic,.265f*side,-.005f,.17f*k,.025f,.29f,.026f);
                    Box(v.tote,"Rib",plastic,.17f*k,-.005f,.265f*side,.026f,.29f,.025f);
                }
            }
            v.load=Box(h,"750 kg test load",Yellow,0,0,0,.92f,.8f,.92f);
            for(int i=-1;i<=1;i+=2) Box(v.load,"Tie",Black,i*.3f,0,0,.055f,1.02f,1.01f);
            v.load.gameObject.SetActive(false);
            v.ring=Hoop(root,h.TransformPoint(Deck.Rack.U()),.345f,.115f,true);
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
                    Box(t,"Eye",Black,.065f*side,1.536f,.161f,.038f,.038f,.024f);
                }
                Box(t,"Parka",coats[j],0,1,0,.475f,.70f,.34f);
                Box(t,"Reflector",White,0,1.145f,0,.49f,.058f,.35f);
                Box(t,"Face","D39870",0,1.505f,0,.29f,.32f,.3f);
                Box(t,"Chin","603C33",0,1.404f,.055f,.3f,.13f,.235f);
                Box(t,"Nose","BB7751",0,1.49f,.18f,.076f,.07f,.085f);
                Box(t,"Watch cap",coats[j],0,1.699f,0,.34f,.165f,.35f);
            }
            v.Idle();
            return v;
        }
    }
}

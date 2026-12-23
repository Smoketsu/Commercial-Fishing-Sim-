using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    // Pictures of the crew for the desk. Each is taken once, by a camera of its own that looks at a stand-in high over the sea,
    // where the harbor's sun reaches and nothing else is in view. Guide: Docs/Menus.md.
    public sealed partial class SeaTrial
    {
        static readonly Vector3 Studio=new Vector3(0,400,-2000); // World metres. Out of sight of the quay.
        const int ShotWide=628,ShotHigh=580;    // Pixels, twice the size on the card.
        const int SettleFrames=12;              // Frames the camera needs before its picture is steady.
        readonly Dictionary<(ulong look,int place),RenderTexture> mugshots=new Dictionary<(ulong,int),RenderTexture>();
        bool shooting;                          // A picture is being taken.

        // The picture of a crew member, or null until it is taken. id: their network key. seat: in the company, for those who never chose a look.
        Texture Mugshot(ulong id,int seat)
        {
            var closet=view.closet;
            if(!closet || !closet.wardrobe)return null;
            var peer=crew.FirstOrDefault(p=>p.Key==id);
            int place=0;                        // Their place in the crew, which picks their usual look.
            for(int i=0;i<6;i++)if(latest.At(i).Id==id)place=i;
            var key=(peer?peer.Look.Value:id==Me?CrewWardrobe.Mine:0,place);
            if(mugshots.TryGetValue(key,out var shot))return shot;
            if(!shooting && Event.current.type==EventType.Repaint)StartCoroutine(Shoot(key,closet));
            return null;
        }
        IEnumerator Shoot((ulong look,int place) key,CrewCloset closet)
        {
            shooting=true;
            mugshots[key]=null;                 // Tried once. If it fails, the card stays without a picture instead of trying every frame.
            var root=new GameObject("Mugshot");root.transform.position=Studio;
            RenderTexture shot=null;
            try
            {
                // The sun comes from in front of them, a little to one side.
                var sun=RenderSettings.sun?RenderSettings.sun.transform.forward:new Vector3(0,-1,-1); // Which way its light goes.
                root.transform.rotation=Quaternion.LookRotation(new Vector3(-sun.x,0,-sun.z).normalized,Vector3.up)*Quaternion.Euler(0,30,0);
                var stand=CrewCreator.Stand(root.transform);
                int[] worn=closet.Clothes.Worn(key.look,key.place);
                var figure=CrewFigure.Dress(stand,closet,worn);
                float face=closet.Clothes.Shapes[worn[closet.Clothes.Find("body")]].Face.y*figure.transform.localScale.y; // Height of the face, metres.
                shot=new RenderTexture(ShotWide,ShotHigh,24,RenderTextureFormat.ARGB32){name="Mugshot",hideFlags=HideFlags.HideAndDontSave};
                var lens=new GameObject("Lens").AddComponent<Camera>();
                lens.transform.SetParent(root.transform,false);
                lens.transform.localPosition=new Vector3(0,face+.02f,2.3f);lens.transform.localRotation=Quaternion.Euler(0,180,0);
                lens.fieldOfView=26;lens.nearClipPlane=.1f;lens.farClipPlane=6;lens.targetTexture=shot;
                var hd=lens.gameObject.AddComponent<HDAdditionalCameraData>();
                hd.clearColorMode=HDAdditionalCameraData.ClearColorMode.Color;hd.backgroundColorHDR=new Color(.62f,.69f,.71f);
                for(int i=0;i<SettleFrames && inDesk;i++)yield return null;
                lens.targetTexture=null;
                if(inDesk){mugshots[key]=shot;shot=null;}
            }
            finally
            {
                shooting=false;
                if(shot){shot.Release();Destroy(shot);}
                Destroy(root);
            }
        }
    }
}

#if UNITY_EDITOR
using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    // Copy this fixture and its pose file to both revisions. It intentionally
    // uses only the public APIs already available before the contact pass.
    public sealed class ContactImages
    {
        static float Blend(float a,float b,float t)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,t));
        static void Pose(Camera cam,Frame hull,bool helm,float t)
        {
            var heading=Quaternion.Euler(0,hull.Heading,0);
            if(helm)
            {
                float pan=t<12 ? 64*Blend(3,6,t) : t<16 ? 61-3*Blend(12,16,t) : t<19 ? -61:176;
                float pitch=t<12 ? 7+5*Blend(3,6,t) : t<16 ? 10 : t<19 ? 11:9;
                cam.fieldOfView=t<12 ? 44-12*Blend(3,7,t) : t<16 ? 32 : t<19 ? 33:42;
                var tilt=Quaternion.Slerp(heading,hull.Rotation.U(),.12f);
                cam.transform.SetPositionAndRotation(hull.World(Deck.Pilot+V.UnitY*Deck.Eye(1)).U(),
                    tilt*Quaternion.Euler(pitch,pan,0));
                return;
            }
            float azimuth,elevation,distance,z,y,lens;
            if(t<4)
            {
                azimuth=-21-15*Blend(0,4,t);elevation=24;distance=12.4f;z=-4.5f;y=.35f;lens=52;
            }
            else if(t<9)
            {
                azimuth=-141+18*Blend(4,9,t);elevation=20;distance=18.2f;z=1;y=1.48f;lens=51;
            }
            else if(t<12)
            {
                azimuth=-118+19*Blend(9,12,t);elevation=11;distance=10.8f;z=4.25f;y=.4f;lens=45;
            }
            else if(t<19)
            {
                float u=Blend(12,19,t);
                azimuth=135-82*u;elevation=16+15*u;distance=18.9f;z=0;y=1.14f;lens=54;
            }
            else
            {
                azimuth=-37+24*Blend(19,25,t);elevation=38;distance=11;z=-5.9f;y=.34f;lens=48;
            }
            var look=Quaternion.Euler(elevation,hull.Heading+azimuth,0);
            var focus=hull.Origin.U()+Vector3.up*y+heading*Vector3.forward*z;
            cam.fieldOfView=lens;
            cam.transform.SetPositionAndRotation(focus-look*Vector3.forward*distance,look);
        }

        [UnityTest] public IEnumerator Helm()=>Capture(true);
        [UnityTest] public IEnumerator Exterior()=>Capture(false);

        // The integrated inlet stages its animal models at (0,0,0). This
        // fixture disables SeaTrial before its first wildlife update. Only
        // hide unplaced actors during the replay. Leave the course unchanged.
        static void ParkAnimals(List<GameObject> hidden)
        {
            var inlet=GameObject.Find("Gull Inlet • world");
            if(!inlet)return; // The standalone ocean branch has no inlet.
            foreach(Transform part in inlet.transform)
            {
                if(!part.gameObject.activeSelf || part.position.sqrMagnitude>.0001f)continue;
                string id=part.name;
                if(id!="Minke" && id!="Downwind spout" && id!="Surface rings" && id!="Cormorant" &&
                    !id.StartsWith("Harbour porpoise ") && !id.StartsWith("Harbour seal ") &&
                    !id.StartsWith("Herring gull "))continue;
                hidden.Add(part.gameObject);
                part.gameObject.SetActive(false);
            }
            Debug.Log($"Contact replay parked {hidden.Count} wildlife roots at the origin");
        }

        static IEnumerator Capture(bool helm)
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)
                Assert.Ignore("Requires graphics and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            var hidden=new List<GameObject>();
            var ocean=trial.ocean;
            var fx=ocean.contact;
            var hull=trial.view.hull;
            var cam=trial.eyes;
            var cameraPosition=cam.transform.position;
            var cameraRotation=cam.transform.rotation;
            var position=hull.position;
            var rotation=hull.rotation;
            float fov=cam.fieldOfView,dt=Time.captureDeltaTime;
            var target=cam.targetTexture;
            int w=helm?1536:768,h=helm?432:864;
            var rt=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32);
            var image=new Texture2D(w,h,TextureFormat.RGB24,false);
            string name=helm?"Helm":"Exterior";
            string folder=Path.Combine(Application.temporaryCachePath,"MinnowContact-"+System.Guid.NewGuid().ToString("N"));
            try
            {
                Directory.CreateDirectory(folder);
                Debug.Log(name+" comparison frames in "+folder);
                trial.enabled=false;
                ParkAnimals(hidden);
                Time.captureDeltaTime=.04f;
                cam.targetTexture=rt;
                using var file=new BinaryReader(File.OpenRead(Path.Combine(Application.dataPath,"Minnow/PlayTests/ContactCourse.bytes")));
                Assert.That(file.BaseStream.Length,Is.EqualTo(850*80));
                V Vec()=>new V(file.ReadSingle(),file.ReadSingle(),file.ReadSingle());
                int captures=0,misses=0,missStart=0;
                for(int line=0;line<850;line++)
                {
                    int shot=file.ReadInt32(),i=file.ReadInt32();
                    float clock=file.ReadSingle(),lever=file.ReadSingle();
                    var origin=Vec();
                    var q=new Q(file.ReadSingle(),file.ReadSingle(),file.ReadSingle(),file.ReadSingle());
                    var pose=new Frame(origin,q,Vec(),Vec(),Vec());
                    if(i==-150)
                    {
                        ocean.Set(shot==1?1:0,1,0);
                        ocean.Follow(clock-.8f,true);
                        for(int k=0;k<20;k++)yield return null;
                        missStart=ocean.DisplayMisses;
                    }
                    int tick=(shot==0?0:shot==1?300:475)+i/2;
                    hull.SetPositionAndRotation(origin.U(),q.U());
                    Pose(cam,pose,helm,Mathf.Max(0,tick)*.04f);
                    fx.Show(pose,shot+1,clock,lever,cam,false);
                    yield return null;
                    if(i<0)continue;
                    if(tick==299 || tick==474 || tick==624)misses+=ocean.DisplayMisses-missStart;
                    if(tick!=70 && tick!=150 && tick!=227 && tick!=274 && tick!=350 && tick!=398 && tick!=540)continue;
                    var active=RenderTexture.active;
                    try
                    {
                        RenderTexture.active=rt;
                        image.ReadPixels(new Rect(0,0,w,h),0,0);
                        image.Apply(false);
                        File.WriteAllBytes(Path.Combine(folder,$"{name}-{tick:D3}.png"),image.EncodeToPNG());
                        captures++;
                    }
                    finally {RenderTexture.active=active;}
                }
                Assert.That(captures,Is.EqualTo(7));
                Assert.That(misses,Is.Zero,"Check contact projection failures");
            }
            finally
            {
                foreach(var animal in hidden)if(animal)animal.SetActive(true);
                Time.captureDeltaTime=dt;
                fx.Clear();
                ocean.Set(0,1,0);
                hull.SetPositionAndRotation(position,rotation);
                cam.targetTexture=target;
                cam.fieldOfView=fov;
                cam.transform.SetPositionAndRotation(cameraPosition,cameraRotation);
                trial.enabled=true;
                rt.Release();
                Object.Destroy(rt);
                Object.Destroy(image);
            }
        }
    }
}
#endif

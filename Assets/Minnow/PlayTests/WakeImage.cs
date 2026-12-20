using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A visual fixture only. Copy this test unchanged to the previous revision
    // to exercise the same camera, path and lever with either HullContact.
    public sealed class WakeImage
    {
        // One-second samples of X, Z, heading (degrees) from the 50 Hz port trial.
        static readonly Vector3[] path={
            new Vector3(0,201.980f,0),new Vector3(0,208.174f,0),new Vector3(0,214.402f,0),
            new Vector3(0,220.594f,0),new Vector3(0,226.797f,0),new Vector3(0,233.007f,0),
            new Vector3(.195f,239.215f,-7.173f),new Vector3(-.181f,245.331f,-20.956f),
            new Vector3(-1.869f,251.086f,-36.622f),new Vector3(-4.946f,256.009f,-52.631f),
            new Vector3(-9.198f,259.869f,-68.567f),new Vector3(-14.302f,262.418f,-84.369f),
            new Vector3(-19.887f,263.316f,-93.572f),new Vector3(-25.684f,263.169f,-96.604f),
            new Vector3(-31.603f,262.613f,-97.603f),new Vector3(-37.586f,261.878f,-97.932f),
            new Vector3(-43.637f,261.090f,-98.040f),new Vector3(-49.003f,260.337f,-98.076f),
            new Vector3(-53.349f,259.715f,-98.087f),new Vector3(-56.936f,259.177f,-98.091f),
            new Vector3(-59.97f,258.75f,-98.093f)
        };
        static Vector3 Track(float t)
        {
            if(t<0)return path[0]+Vector3.up*(6.204f*t);
            int k=Mathf.FloorToInt(t);
            return Vector3.Lerp(path[k],path[k+1],t-k);
        }
        static float Blend(float a,float b,float t)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,t));

        [UnityTest]
        public IEnumerator CalmPortTurn()
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)
                Assert.Ignore("Requires a graphics device and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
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
            const int w=960,h=1080;
            var rt=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32);
            var image=new Texture2D(w,h,TextureFormat.RGB24,false);
            string folder=Path.Combine(Application.temporaryCachePath,"MinnowWake-"+System.Guid.NewGuid().ToString("N"));
            try
            {
                Directory.CreateDirectory(folder);
                Debug.Log("Wake camera captures in "+folder);
                trial.enabled=false;
                Time.captureDeltaTime=.04f;
                ocean.Set(0,1,0);
                ocean.Follow(19,true);
                cam.targetTexture=rt;
                cam.fieldOfView=51;
                for(int i=0;i<25;i++)yield return null;
                Assert.That(fx && fx.overlay && fx.overlay.isSupported,Is.True);
                int misses=ocean.DisplayMisses;
                for(int tick=-625;tick<500;tick++)
                {
                    float t=tick*.04f;
                    var p=Track(t);
                    var rate=(p-Track(t-.04f))*25;
                    var origin=new V(p.x,0,p.y);
                    origin.Y=ocean.DisplayHeight(origin)+.8f;
                    var q=Quaternion.Euler(0,p.z,0);
                    var frame=new Frame(origin,q.N(),new V(rate.x,0,rate.y),
                        V.UnitY*(rate.z*Mathf.Deg2Rad),origin-V.UnitY*.85f);
                    hull.SetPositionAndRotation(origin.U(),q);
                    float hi=Blend(4,12,t),end=Blend(15,19.8f,t);
                    var angle=Quaternion.Euler(34+29*hi-12*end,
                        -29+13*Blend(0,5,t)+p.z*(1-.57f*hi),0);
                    var focus=hull.position+Vector3.up+hull.forward*(-5.65f-13*hi+10*end)
                        -Vector3.forward*(9*hi*(1-end));
                    cam.transform.SetPositionAndRotation(focus-angle*Vector3.forward*(23.5f+53*hi-36*end),angle);
                    fx.Show(frame,1,45+t,t<16?.7f:0,cam,false);
                    yield return null;
                    if(tick!=30 && tick!=255 && tick!=317 && tick!=475)continue;
                    Assert.That(fx.Stations,Is.GreaterThan(10));
                    var active=RenderTexture.active;
                    try
                    {
                        RenderTexture.active=rt;
                        image.ReadPixels(new Rect(0,0,w,h),0,0);
                        image.Apply(false);
                        File.WriteAllBytes(Path.Combine(folder,$"Exterior-{tick:D3}.png"),image.EncodeToPNG());
                    }
                    finally {RenderTexture.active=active;}
                }
                Assert.That(ocean.DisplayMisses,Is.EqualTo(misses),"Inspect display projections");
            }
            finally
            {
                Time.captureDeltaTime=dt;
                if(fx)fx.Clear();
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

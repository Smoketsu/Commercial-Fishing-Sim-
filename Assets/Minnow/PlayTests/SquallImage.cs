using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    public sealed class SquallImage
    {
        // Sample broad patches of sky 7-12 degrees above the horizon. The old
        // mushroom reached the centre patch but missed the two outside patches.
        static float Difference(Color32[] clear,Color32[] storm,int w,int h,int percent)
        {
            long sum=0;
            int count=0;
            for(int y=h*50/100;y<h*58/100;y++)
            for(int x=w*(percent-5)/100;x<w*(percent+5)/100;x++)
            {
                int i=y*w+x;
                var a=clear[i];var b=storm[i];
                sum+=Mathf.Abs(a.r-b.r)+Mathf.Abs(a.g-b.g)+Mathf.Abs(a.b-b.b);
                count++;
            }
            return sum/(count*3f);
        }

        [UnityTest]
        public IEnumerator SquallFillsHorizon()
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            var bank=trial.ocean.bank;
            Assert.That(bank && bank.shader && bank.shader.isSupported,Is.True,"Regenerate Sea Trial and inspect shader imports.");
            // Use the generated camera, sky, exposure, Water and frame settings.
            // Keep the lobby camera controller from overriding this one pose.
            var cam=trial.eyes;
            var position=cam.transform.position;
            var rotation=cam.transform.rotation;
            float fov=cam.fieldOfView;
            var original=cam.targetTexture;
            const int w=1152,h=648;
            var rt=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32);
            var image=new Texture2D(w,h,TextureFormat.RGB24,false);
            string folder=Path.Combine(Application.temporaryCachePath,"MinnowSquall-"+System.Guid.NewGuid().ToString("N"));
            Color32[] Capture(string name)
            {
                var previous=RenderTexture.active;
                try
                {
                    RenderTexture.active=rt;
                    image.ReadPixels(new Rect(0,0,w,h),0,0);
                    image.Apply(false);
                    File.WriteAllBytes(Path.Combine(folder,name+".png"),image.EncodeToPNG());
                    return image.GetPixels32();
                }
                finally {RenderTexture.active=previous;}
            }
            try
            {
                Directory.CreateDirectory(folder);
                Debug.Log("Squall camera captures in "+folder);
                trial.enabled=false;
                cam.targetTexture=rt;
                cam.fieldOfView=51;
                cam.transform.SetPositionAndRotation(new Vector3(0,3,33),Quaternion.Euler(-7.6f,90,0));
                bank.Hide();
                for(int i=0;i<16;i++)yield return null;
                var clear=Capture("Clear");
                const int until=6364;
                var front=new StormFront(StormFront.PracticeSeed,until);
                bank.Show(front,until,new System.Numerics.Vector3(0,3,33));
                for(int i=0;i<16;i++)yield return null;
                var storm=Capture("Front-560m");
                foreach(int x in new[]{20,50,80})
                {
                    float change=Difference(clear,storm,w,h,x);
                    Assert.That(change,Is.GreaterThan(9f),"Front missing at "+x+"% of the frame. Inspect "+folder);
                }
                // Check inside the same box, where a front-face-only mesh vanishes.
                bank.Show(new StormFront(StormFront.PracticeSeed,0),0,new System.Numerics.Vector3(0,3,33));
                for(int i=0;i<16;i++)yield return null;
                var inside=Capture("Inside");
                Assert.That(Difference(clear,inside,w,h,50),Is.GreaterThan(9f),"No rain volume inside. Inspect "+folder);
            }
            finally
            {
                bank.Hide();
                cam.targetTexture=original;
                cam.fieldOfView=fov;
                cam.transform.SetPositionAndRotation(position,rotation);
                trial.enabled=true;
                rt.Release();
                Object.Destroy(rt);
                Object.Destroy(image);
            }
        }
    }
}

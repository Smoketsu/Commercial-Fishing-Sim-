#if UNITY_EDITOR
using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    /// <summary>Stands the art-style study of the fisherman on Tin Minnow's deck and photographs him in the game's own light.</summary>
    public sealed class CrewLookImage
    {
        const string Art="Assets/Minnow/Art/Crew/Look/";         // Model and textures from the style study.

        // name: Head or Body, the start of the three texture names.
        static Material Paint(string name)
        {
            var m=new Material(Shader.Find("HDRP/Lit"));
            Texture2D Map(string kind)=>AssetDatabase.LoadAssetAtPath<Texture2D>(Art+name+"-"+kind+".png");
            m.SetTexture("_BaseColorMap",Map("Colour"));
            m.SetTexture("_NormalMap",Map("Normal"));
            m.SetTexture("_MaskMap",Map("Mask"));
            m.SetFloat("_MetallicRemapMin",0);m.SetFloat("_MetallicRemapMax",1);
            m.SetFloat("_SmoothnessRemapMin",0);m.SetFloat("_SmoothnessRemapMax",1);
            HDMaterial.ValidateMaterial(m);
            return m;
        }

        [UnityTest]
        public IEnumerator FishermanOnDeck()
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device and HDRP.");
            var model=AssetDatabase.LoadAssetAtPath<GameObject>(Art+"Fisherman.fbx");
            Assert.That(model,Is.Not.Null,"Missing "+Art+"Fisherman.fbx");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            var cam=trial.eyes;
            string folder=Path.Combine(Application.temporaryCachePath,"MinnowCrewLook-"+System.Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            Debug.Log("Crew look captures in "+folder);
            const int w=1600,h=1000;                             // Picture size in pixels.
            var rt=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32);
            var image=new Texture2D(w,h,TextureFormat.RGB24,false);
            trial.inlet.scrub=true;                         // Let this test pick the time of day.
            // The scene is saved with every loose part showing. Put away the cargo, hull leaks, bilge water and tackle.
            trial.view.Idle();
            trial.view.fish.Hide();
            trial.view.bilgeLevel.gameObject.SetActive(false);
            foreach(var seam in trial.view.seams)seam.gameObject.SetActive(false);
            var hull=trial.view.hull;
            for(int i=0;i<60;i++)yield return null;              // The lobby sets the sky and sea first.
            var man=Object.Instantiate(model,hull,false).transform;
            foreach(var part in man.GetComponentsInChildren<Renderer>())
            {
                Assert.That(part.sharedMaterials.Length,Is.EqualTo(2),"head and body surfaces");
                part.sharedMaterials=new[]{Paint("Head"),Paint("Body")}; // In the order the study exports them.
            }
            cam.targetTexture=rt;
            // hour: share of the fishing day gone by. side: degrees he is turned from the bow, both toward the sun.
            foreach(var (hour,side) in new[]{(.22f,150),(.22f,195),(0f,150)})
            foreach(bool face in new[]{false,true})
            {
                trial.enabled=true;                              // It moves the sun, and the camera with it.
                trial.inlet.seconds=hour*InletSun.Span;
                for(int i=0;i<30;i++)yield return null;
                trial.enabled=false;                             // Now the camera stays where it is put.
                man.localPosition=new Vector3(0,0,-1.2f);         // Middle of the open deck, metres from the hull's origin.
                man.localRotation=Quaternion.Euler(0,side,0);
                var target=man.TransformPoint(0,face ? 1.36f:.85f,0);
                cam.fieldOfView=face ? 30:44;
                cam.transform.position=man.TransformPoint(face ? .35f:.5f,face ? 1.45f:1.5f,face ? 1.7f:3.1f);
                cam.transform.LookAt(target);
                for(int i=0;i<40;i++)yield return null;          // Let exposure and reflections settle.
                var previous=RenderTexture.active;
                RenderTexture.active=rt;
                image.ReadPixels(new Rect(0,0,w,h),0,0);image.Apply(false);
                RenderTexture.active=previous;
                File.WriteAllBytes(Path.Combine(folder,(face ? "Face-":"Body-")+(hour>0 ? "Morning-":"Dawn-")+side+".png"),image.EncodeToPNG());
            }
            cam.targetTexture=null;
            rt.Release();Object.Destroy(rt);Object.Destroy(image);
        }
    }
}
#endif

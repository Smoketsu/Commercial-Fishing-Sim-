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
    /// <summary>Stands the art-style study's three crew on Tin Minnow's deck and photographs them in the game's own light.</summary>
    public sealed class CrewLookImage
    {
        const string Art="Assets/Minnow/Art/Crew/Look/";         // One folder per character: a model and six textures.

        // who: the character's folder. name: Head or Body, the start of the three texture names.
        static Material Paint(string who,string name)
        {
            var m=new Material(Shader.Find("HDRP/Lit"));
            Texture2D Map(string kind)=>AssetDatabase.LoadAssetAtPath<Texture2D>(Art+who+"/"+name+"-"+kind+".png");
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
            var names=new[]{"Beanpole","Fisherman","Nugget"};    // Left to right as the camera sees them.
            var heads=new[]{1.70f,1.36f,.98f};                   // Height of each face, metres.
            var crew=new Transform[names.Length];
            for(int n=0;n<names.Length;n++)
            {
                string file=Art+names[n]+"/"+names[n]+".fbx";
                var model=AssetDatabase.LoadAssetAtPath<GameObject>(file);
                Assert.That(model,Is.Not.Null,"Missing "+file);
                crew[n]=Object.Instantiate(model,hull,false).transform;
                foreach(var part in crew[n].GetComponentsInChildren<Renderer>())
                {
                    Assert.That(part.sharedMaterials.Length,Is.EqualTo(2),"head and body surfaces");
                    part.sharedMaterials=new[]{Paint(names[n],"Head"),Paint(names[n],"Body")}; // In the order the study exports them.
                }
            }
            cam.targetTexture=rt;
            // hour: share of the fishing day gone by. one: who is alone on deck, or -1 for all three. face: close up.
            foreach(var (hour,one,face) in new[]{(.22f,-1,false),(0f,-1,false),(.22f,0,false),(.22f,0,true),(.22f,1,false),(.22f,1,true),(.22f,2,false),(.22f,2,true)})
            {
                trial.enabled=true;                              // It moves the sun, and the camera with it.
                trial.inlet.seconds=hour*InletSun.Span;
                for(int i=0;i<30;i++)yield return null;
                trial.enabled=false;                             // Now the camera stays where it is put.
                var turn=Quaternion.Euler(0,one<0 ? 165:150,0);   // From the bow toward the morning sun, which is astern.
                var middle=new Vector3(0,0,one<0 ? -1.45f:-1.2f);// Open deck, metres from the hull's origin.
                for(int n=0;n<crew.Length;n++)
                {
                    crew[n].gameObject.SetActive(one<0 || one==n);
                    crew[n].localPosition=middle+(one<0 ? turn*Vector3.right*new[]{1.0f,0,-1.05f}[n]:Vector3.zero);
                    crew[n].localRotation=turn;
                }
                float head=one<0 ? 1.36f:heads[one];
                var target=middle+turn*new Vector3(0,one<0 ? 1.08f:face ? head:head*.66f,0);
                var eye=middle+turn*(one<0 ? new Vector3(0,1.5f,4.0f):face ? new Vector3(.35f,head+.09f,1.7f):new Vector3(.5f,head+.14f,1.4f+head*1.25f));
                cam.fieldOfView=one<0 ? 38:face ? 32:44;
                cam.transform.position=hull.TransformPoint(eye);
                cam.transform.LookAt(hull.TransformPoint(target));
                for(int i=0;i<40;i++)yield return null;          // Let exposure and reflections settle.
                var previous=RenderTexture.active;
                RenderTexture.active=rt;
                image.ReadPixels(new Rect(0,0,w,h),0,0);image.Apply(false);
                RenderTexture.active=previous;
                string shot=(one<0 ? "All":names[one])+(face ? "-Face":"-Body")+(hour>0 ? "-Morning":"-Dawn");
                File.WriteAllBytes(Path.Combine(folder,shot+".png"),image.EncodeToPNG());
            }
            cam.targetTexture=null;
            rt.Release();Object.Destroy(rt);Object.Destroy(image);
        }
    }
}
#endif

#if UNITY_EDITOR
using System.Collections;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    /// <summary>Tries on every piece of the crew's wardrobe, and photographs the crew on deck and the character creation screen.</summary>
    public sealed class CrewLookImage
    {
        static string Folder()
        {
            string folder=Path.Combine(Application.temporaryCachePath,"MinnowCrewLook-"+System.Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            Debug.Log("Crew look captures in "+folder);
            return folder;
        }

        [UnityTest]
        public IEnumerator CrewOnDeck()
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            var cam=trial.eyes;
            var closet=trial.view.closet;
            Assert.That(closet,Is.Not.Null,"Generate Sea Trial again");
            string folder=Folder();
            const int w=1600,h=1000;                             // Picture size in pixels.
            var rt=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32);
            var image=new Texture2D(w,h,TextureFormat.RGB24,false);
            trial.inlet.scrub=true;                              // Let this test pick the time of day.
            // The scene is saved with every loose part showing. Put away the cargo, hull leaks, bilge water and tackle.
            trial.view.Idle();
            trial.view.fish.Hide();
            trial.view.bilgeLevel.gameObject.SetActive(false);
            foreach(var seam in trial.view.seams)seam.gameObject.SetActive(false);
            var hull=trial.view.hull;
            for(int i=0;i<60;i++)yield return null;              // The lobby sets the sky and sea first.
            trial.inlet.seconds=.22f*InletSun.Span;              // Mid morning.
            for(int i=0;i<30;i++)yield return null;
            trial.enabled=false;                                 // Now the camera stays where it is put.
            cam.targetTexture=rt;
            var turn=Quaternion.Euler(0,165,0);                  // From the bow toward the morning sun, which is astern.
            var middle=new Vector3(0,0,-1.45f);                  // Open deck, metres from the hull's origin.
            var stands=Enumerable.Range(0,3).Select(n=>CrewCreator.Stand(hull)).ToArray();
            var figures=new CrewFigure[3];
            // name: file name. first: usual look of the first of the three. pose: 0 standing, 1 working, 2 looking down, 3 crouched and looking up. close: whose face fills the picture, or -1.
            foreach(var (name,first,pose,close) in new[]{("Deck-1",0,0,-1),("Deck-2",3,0,-1),("Deck-working",0,1,-1),("Fit-down-1",0,2,-1),("Fit-down-2",3,2,-1),("Fit-up-1",0,3,-1),("Fit-up-2",3,3,-1),("Face-1",0,0,0),("Face-2",0,0,1),("Face-3",0,0,2),("Face-4",3,0,0),("Face-5",3,0,1),("Face-6",3,0,2)})
            {
                for(int n=0;n<3;n++)
                {
                    if(figures[n])figures[n].Remove();
                    var stand=stands[n];
                    stand.localPosition=middle+turn*Vector3.right*(1-n)*1.05f;stand.localRotation=turn;
                    stand.localScale=new Vector3(1,pose==3 || pose==1 && n==1 ? .62f:1,1); // The game squashes the boxes to crouch.
                    foreach(Transform box in stand)if(box.name.EndsWith("shoulder"))
                        box.localRotation=pose!=1 ? Quaternion.identity:Quaternion.Euler(n==0 ? -150:n==1 ? -80:box.name[0]=='L' ? -30:30,0,0); // Reaching up, holding out, walking.
                    figures[n]=CrewFigure.Dress(stand,closet,closet.Clothes.Worn(0,first+n));
                    figures[n].Feel(new Sailor{Pitch=pose==2 ? 45:pose==3 ? -40:0},false); // Beards, long hair and brims must clear the clothes.
                }
                yield return null;
                float face=close<0 ? 0:hull.InverseTransformPoint(figures[close].GetComponentsInChildren<Transform>().First(b=>b.name=="Face").position).y;
                var at=close<0 ? middle:stands[close].localPosition;
                cam.fieldOfView=close<0 ? 38:32;
                cam.transform.position=hull.TransformPoint(at+turn*(close<0 ? new Vector3(0,1.5f,4.1f):new Vector3(.35f,face+.09f,1.6f)));
                cam.transform.LookAt(hull.TransformPoint(at+Vector3.up*(close<0 ? 1.0f:face)));
                for(int i=0;i<40;i++)yield return null;          // Let exposure and reflections settle.
                var previous=RenderTexture.active;
                RenderTexture.active=rt;
                image.ReadPixels(new Rect(0,0,w,h),0,0);image.Apply(false);
                RenderTexture.active=previous;
                File.WriteAllBytes(Path.Combine(folder,name+".png"),image.EncodeToPNG());
            }
            // What six crew cost: the same view without anyone, then with all six usual looks.
            foreach(var old in figures)old.Remove();
            cam.fieldOfView=38;
            cam.transform.position=hull.TransformPoint(middle+turn*new Vector3(0,1.5f,4.1f));
            cam.transform.LookAt(hull.TransformPoint(middle+Vector3.up));
            int sync=QualitySettings.vSyncCount;                 // Put back below. Waiting for the screen would hide the cost.
            QualitySettings.vSyncCount=0;
            var cost=new float[2];                               // Average frame in milliseconds, without and with the crew.
            for(int k=0;k<2;k++)
            {
                if(k==1)for(int n=0;n<6;n++)
                {
                    var stand=CrewCreator.Stand(hull);
                    stand.localPosition=middle+turn*new Vector3((n%3-1)*.8f,0,n/3*-.8f);stand.localRotation=turn;
                    CrewFigure.Dress(stand,closet,closet.Clothes.Worn(0,n));
                }
                for(int i=0;i<30;i++)yield return null;
                float start=Time.realtimeSinceStartup;           // Seconds.
                for(int i=0;i<200;i++)yield return null;
                cost[k]=(Time.realtimeSinceStartup-start)*5;     // Over 200 frames, in milliseconds each.
            }
            QualitySettings.vSyncCount=sync;
            Debug.Log($"Crew cost: {cost[0]:F2} ms a frame without crew, {cost[1]:F2} ms with six");
            cam.targetTexture=null;
            rt.Release();Object.Destroy(rt);Object.Destroy(image);
        }

        [UnityTest]
        public IEnumerator CreationScreen()
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device and HDRP.");
            const string path="Assets/MinnowGenerated/TrialMenu.unity";
            if(!File.Exists(path))Assert.Ignore("Run Minnow/Make the main menu scene first.");
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(path,new LoadSceneParameters(LoadSceneMode.Single));
            yield return null;
            var menu=Object.FindFirstObjectByType<TrialMenu>();
            var creator=menu.creator;
            Assert.That(creator,Is.Not.Null,"The menu has no creation screen");
            string folder=Folder();
            ulong before=CrewWardrobe.Mine;                      // This computer's own choice, put back even when the test fails.
            try
            {
                creator.Show();
                var clothes=creator.closet.Clothes;
                // Every item of every slot goes on, and each one brings a mesh with it.
                for(int slot=0;slot<clothes.Slots.Length;slot++)
                    for(int item=0;item<clothes.Slots[slot].Items.Length;item++)
                    {
                        creator.Change(slot,1);
                        string key=clothes.Slots[slot].Key,name=clothes.Slots[slot].Items[creator.Worn[slot]];
                        var shown=creator.Figure.GetComponentsInChildren<SkinnedMeshRenderer>().Select(m=>m.name.Split('~')[0]).ToArray();
                        foreach(string must in new[]{"body_neck","outfit_","eyes_","mouth_","nose_"})Assert.That(shown.Any(n=>n.StartsWith(must)),must+" with "+name);
                        if(key!="body" && key!="skin" && key!="dye" && name!="none")Assert.That(shown,Does.Contain(key+"_"+name));
                        foreach(var mesh in creator.Figure.GetComponentsInChildren<SkinnedMeshRenderer>())Assert.That(mesh.sharedMaterial,Is.Not.Null,mesh.name);
                        if(item==0)yield return null;
                    }
                IEnumerator Shot(string name)
                {
                    for(int i=0;i<90;i++)yield return null;          // The camera glides into place.
                    yield return new WaitForEndOfFrame();
                    var shot=ScreenCapture.CaptureScreenshotAsTexture();
                    File.WriteAllBytes(Path.Combine(folder,name+".png"),shot.EncodeToPNG());
                    Object.Destroy(shot);
                }
                yield return Shot("Creator-face");
                creator.Shuffle();
                yield return Shot("Creator-body");
                int[] picked=(int[])creator.Worn.Clone();
                creator.Keep();
                Assert.That(clothes.Worn(CrewWardrobe.Mine,3),Is.EqualTo(picked),"The saved look");
                Assert.That(creator.Open,Is.False);
                yield return Shot("Menu");
                menu.enabled=false;                              // Its solid background would hide them.
                creator.Greet();
                creator.eye.transform.position=creator.transform.TransformPoint(new Vector3(0,1.3f,4.4f));
                creator.eye.transform.LookAt(creator.transform.TransformPoint(Vector3.up));
                yield return Shot("Greeting");
                creator.Leave();
                Assert.That(creator.Figure.gameObject.activeInHierarchy,Is.False,"Nobody is left behind the menu");
                // On a boat the camera's parent moves while the screen is open.
                var boat=new GameObject("Boat").transform;
                var eye=creator.eye.transform;eye.SetParent(boat,false);
                eye.SetLocalPositionAndRotation(new Vector3(1,2,3),Quaternion.Euler(10,20,0));
                creator.Show();
                yield return null;
                boat.SetPositionAndRotation(new Vector3(50,1,-30),Quaternion.Euler(0,90,5));
                yield return null;
                Assert.That(Vector3.Distance(eye.localPosition,new Vector3(1,2,3)),Is.GreaterThan(1),"The screen moved the camera");
                creator.Leave();
                Assert.That(Vector3.Distance(eye.position,boat.TransformPoint(new Vector3(1,2,3))),Is.LessThan(.001f),"Camera place after the boat moved");
                Assert.That(Quaternion.Angle(eye.rotation,boat.rotation*Quaternion.Euler(10,20,0)),Is.LessThan(.1f),"Camera turn after the boat moved");
            }
            finally{CrewWardrobe.Mine=before;}
        }
    }
}
#endif

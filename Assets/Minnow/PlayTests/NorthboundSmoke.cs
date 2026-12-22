#if UNITY_EDITOR
using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using Minnow.Northbound;

namespace Minnow
{
    public sealed class NorthboundSmoke
    {
        const string Scene="Assets/MinnowGenerated/Northbound/NorthboundWalk.unity";
        NorthboundWalk walk;   // the player under test

        IEnumerator Open()
        {
            if(!File.Exists(Scene))Assert.Ignore("Generate the walkable Northbound first.");
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(Scene,new LoadSceneParameters(LoadSceneMode.Single));
            yield return null;
            walk=Object.FindFirstObjectByType<NorthboundWalk>();
            Assert.IsNotNull(walk);
        }

        // Walks every deck, the three stairs and both ladders with real collision, about 90 seconds.
        [UnityTest,Timeout(300000)] public IEnumerator WholeShipTour()
        {
            yield return Open();
            walk.StartTour();
            while(walk.Touring)yield return null;
            Assert.AreEqual("",walk.Fault);
            Assert.AreEqual(walk.Layout.tour.Length,walk.Leg);
        }

        // Takes and leaves each crew post, and saves a picture from it when there is a screen.
        [UnityTest,Timeout(120000)] public IEnumerator CrewPosts()
        {
            yield return Open();
            bool screen=SystemInfo.graphicsDeviceType!=UnityEngine.Rendering.GraphicsDeviceType.Null&&!Application.isBatchMode;
            string folder=Path.Combine(Application.temporaryCachePath,"NorthboundPosts");
            Directory.CreateDirectory(folder);
            foreach(var post in walk.Layout.posts){
                walk.Take(post);
                Assert.AreSame(post,walk.Post);
                var figure=post.figure==""?null:walk.Ship.Find(post.figure);
                if(post.figure!="")Assert.IsFalse(figure.gameObject.activeSelf,post.name);
                for(int i=0;i<30;i++)yield return null;                // let lighting settle
                if(screen){
                    yield return new WaitForEndOfFrame();
                    var shot=ScreenCapture.CaptureScreenshotAsTexture();
                    File.WriteAllBytes(Path.Combine(folder,post.name+".png"),shot.EncodeToPNG());
                    Object.Destroy(shot);
                }
                walk.Use();
                Assert.IsNull(walk.Post);
                if(figure)Assert.IsTrue(figure.gameObject.activeSelf,post.name);
            }
            if(screen)Debug.Log("Northbound post pictures in "+folder);
        }
    }
}
#endif

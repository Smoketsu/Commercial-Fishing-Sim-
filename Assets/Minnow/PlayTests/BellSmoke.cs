#if UNITY_EDITOR
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEditor.SceneManagement;
namespace Minnow
{
    public sealed class BellSmoke
    {
        // Run explicitly in the Editor with a visible, graphics-backed Game view.
        [UnityTest,Explicit] public IEnumerator FullLighthouseSweep()
        {
            const string path="Assets/MinnowGenerated/BellBank.unity";
            if(SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null||Application.isBatchMode)
                Assert.Ignore("The helm capture needs an interactive HDRP Game view.");
            if(!System.IO.File.Exists(path))Assert.Ignore("Build Bell Bank first.");
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(path,new LoadSceneParameters(LoadSceneMode.Single));
            yield return null;
            var b=Object.FindFirstObjectByType<BellPractice>();
            Assert.IsNotNull(b);
            float step=Time.captureDeltaTime;
            yield return b.CaptureFromHelm(true);
            Assert.AreEqual(step,Time.captureDeltaTime,1e-6f);
            Assert.IsFalse(b.NightReturn);
            string folder=b.LastSweepFolder;
            Assert.IsNotNull(folder);
            var lines=System.IO.File.ReadAllLines(System.IO.Path.Combine(folder,"bearings.csv"));
            Assert.AreEqual(301,lines.Length);
            for(int i=0;i<300;i++)
            {
                var image=new System.IO.FileInfo(System.IO.Path.Combine(folder,$"Helm-{i:000}.png"));
                Assert.IsTrue(image.Exists&&image.Length>0);
                float bearing=float.Parse(lines[i+1].Split(',')[2],System.Globalization.CultureInfo.InvariantCulture);
                Assert.Less(Mathf.Abs(Mathf.DeltaAngle(350+1.2f*i,bearing)),.2f,$"Frame {i}");
            }
            Debug.Log("Check frames 154–164 for the kiln crossing. Game view sequence in "+folder);
        }

        [UnityTest] public IEnumerator SeparateBank()
        {
            const string path="Assets/MinnowGenerated/BellBank.unity";
            if(!System.IO.File.Exists(path))Assert.Ignore("Build Bell Bank first.");
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(path,new LoadSceneParameters(LoadSceneMode.Single));
            yield return null;
            var b=Object.FindFirstObjectByType<BellPractice>();
            Assert.IsNotNull(b);
            Assert.IsNull(Object.FindFirstObjectByType<SeaTrial>());
            Assert.IsNull(Object.FindFirstObjectByType<InletView>());
            Assert.IsNotNull(Resources.Load<AudioClip>("BellBank/Pair"));
            Assert.AreEqual(Harbor.DayTicks,b.Session.Left);
            Assert.IsNotNull(b.portSurfaces);
            Assert.IsTrue(b.pier && System.Array.Exists(b.GetComponentsInChildren<Transform>(true),t=>t.name=="QuayDeckA"),"the pier's detailed front");
            Assert.AreEqual(b.view.closet && b.view.closet.wardrobe?BellShift.Workers:0,b.GetComponentsInChildren<CrewFigure>(true).Length,"workers drawn as crew models");
            Assert.AreEqual(BellFinish.Kinds.Length+BellArt.Surfaces.Length,b.portSurfaces.Length);
            foreach(var surface in b.portSurfaces)
            {
                Assert.IsNotNull(surface.GetTexture("_BaseColorMap"));
                Assert.IsNotNull(surface.GetTexture("_NormalMap"));
                Assert.IsNotNull(surface.GetTexture("_MaskMap"));
            }
            Assert.IsTrue(b.airShader && b.airShader.isSupported && b.airNoise && b.airCube);
            var gulls=b.GetComponentInChildren<InletGulls>();
            Assert.AreEqual(BellAir.Birds,gulls.birds.Length);
            Assert.AreEqual(8,gulls.calls.Length);
            int coast=0,flocks=0; // Meshes of the coast and of the diving gulls.
            foreach(var filter in b.GetComponentsInChildren<MeshFilter>(true))
            {
                var m=filter.sharedMesh;
                if(!m)continue;
                if(m.name=="Bell coast")
                {
                    coast++;
                    string surface=filter.GetComponent<MeshRenderer>().sharedMaterial.name; // A missing texture falls back to a plain colour.
                    Assert.IsTrue(surface.StartsWith("BellArt-")||filter.name.EndsWith(" "+BellArt.Lamp),filter.name+" uses "+surface);
                    Assert.IsTrue(m.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.Tangent));
                }
                if(m.name=="Diving gulls")flocks++;
            }
            var art=new BellArt();
            int drawn=0; // Pieces with triangles, so one mesh each.
            foreach(var part in new[]{art.Pieces,art.Lighthouse,art.Buoys[0],art.Buoys[1]})foreach(var piece in part)if(piece.Points.Count>0)drawn++;
            Assert.AreEqual(drawn,coast);
            Assert.AreEqual(4,flocks);
            Assert.AreEqual(1,Object.FindObjectsByType<UnityEngine.Rendering.HighDefinition.WaterSurface>(
                FindObjectsSortMode.None).Length);
            var tender=b.transform.Find("Tender 0");
            Assert.IsNotNull(tender);
            Assert.IsNull(tender.GetComponentInChildren<Collider>());
            var start=tender.position;
            int batches=0;
            Mesh motion=null;
            foreach(var filter in b.GetComponentsInChildren<MeshFilter>())
            {
                var mesh=filter.sharedMesh;
                if(mesh&&mesh.name=="Quay shift")motion=mesh;
                if(!mesh||mesh.name!="Bell waterfront")continue;
                batches++;
                Assert.Greater(mesh.vertexCount,0);
                Assert.IsTrue(mesh.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.TexCoord0));
                Assert.IsTrue(mesh.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.Tangent));
                Assert.Less(mesh.vertexCount,65536);
                Assert.IsNull(filter.GetComponent<Collider>());
                Assert.IsTrue(filter.GetComponent<MeshRenderer>().enabled);
                Assert.Less(Vector3.Distance(filter.transform.position,new Vector3(-225,0,-396)),.01f);
            }
            Assert.AreEqual(BellPort.Gear().Faces.Count,batches);
            Assert.IsNotNull(motion);
            var initial=motion.vertices;
            yield return new WaitForSeconds(.3f);
            Assert.Greater(Vector3.Distance(start,tender.position),.1f);
            CollectionAssert.AreNotEqual(initial,motion.vertices);
            Assert.AreEqual(Harbor.DayTicks,b.Session.Left);
            Assert.IsFalse(b.FogRun);
            b.SetFogRun(true);
            Assert.IsTrue(b.FogRun);
            var panel=b.view.panel;
            var original=new MaterialPropertyBlock();
            panel.GetPropertyBlock(original);
            var material=panel.sharedMaterial;
            b.StartNightReturn();
            Assert.IsTrue(b.NightReturn);
            Assert.IsFalse(b.FogRun);
            Assert.AreEqual(6,b.Session.Boxes);
            Assert.AreEqual(24,b.Session.Fish);
            var station=b.transform.Find("Bell Point light");
            Assert.IsTrue(station.gameObject.activeInHierarchy);
            var optic=station.Find("Rotating optic");
            yield return null;
            Assert.AreEqual(12.6f-BellNight.Stops,b.ocean.CameraEV,.01f,"The camera must open up at night");
            Assert.IsTrue(b.view.workLight.enabled,"The deck flood must be on at night");
            var mast=b.view.hull.Find("Night mast flood"); // Lights the aft deck.
            Assert.IsTrue(mast.gameObject.activeInHierarchy,"The mast flood must be on at night");
            var lanterns=System.Array.FindAll(b.GetComponentsInChildren<Transform>(true),t=>t.name=="Night lantern"); // One on each bell buoy.
            Assert.AreEqual(2,lanterns.Length);
            foreach(var lantern in lanterns)Assert.IsTrue(lantern.gameObject.activeInHierarchy,"The buoys carry lamps at night");
            var mount=b.view.hull.Find("Night helm downlight");
            Assert.IsNotNull(mount);
            var downlight=mount.GetComponent<Light>();
            Assert.IsTrue(downlight.enabled && downlight.intensity>0);
            Assert.AreEqual(LightType.Spot,downlight.type);
            Assert.AreEqual(0f,downlight.GetComponent<UnityEngine.Rendering.HighDefinition.HDAdditionalLightData>().volumetricDimmer);
            foreach(var target in new[]{b.view.wheel,panel.transform})
            {
                var delta=target.position-mount.position;
                Assert.Less(delta.magnitude,downlight.range);
                Assert.Less(Vector3.Angle(mount.forward,delta),downlight.spotAngle*.5f);
            }
            Assert.Less(mount.localPosition.z+downlight.range,4.38f,"Keep off front panes");
            var props=new MaterialPropertyBlock();
            panel.GetPropertyBlock(props);
            Assert.AreSame(material,panel.sharedMaterial);
            Assert.Greater(props.GetVector("_EmissiveColor").x,original.GetVector("_EmissiveColor").x);
            Assert.IsNotNull(props.GetTexture("_EmissiveColorMap"));
            Assert.AreSame(original.GetTexture("_EmissiveColorMap"),props.GetTexture("_EmissiveColorMap"));
            b.helmDimmer=0;
            yield return null;
            Assert.IsFalse(downlight.enabled);
            panel.GetPropertyBlock(props);
            Assert.AreEqual(original.GetVector("_EmissiveColor"),props.GetVector("_EmissiveColor"));
            b.helmDimmer=1;
            yield return null;
            Assert.IsTrue(downlight.enabled);
            var lamp=optic.GetComponent<Light>();
            Assert.IsTrue(lamp.enabled);
            Assert.Greater(lamp.intensity,0);
            var axis=optic.forward;
            yield return new WaitForSeconds(.25f);
            Assert.Greater(Vector3.Angle(axis,optic.forward),1);
            // At 30 degrees per second, 4.5 s advances past the former shore cutoff.
            yield return new WaitForSeconds(4.5f);
            Assert.Greater(lamp.intensity,0,"The lamp must stay lit over the works");
            Assert.Less(b.Session.Left,410*50);
            Assert.AreEqual(1,Object.FindObjectsByType<UnityEngine.Rendering.HighDefinition.WaterSurface>(
                FindObjectsSortMode.None).Length);
            b.SendMessage("ResetPier");
            Assert.IsFalse(b.NightReturn);
            Assert.IsFalse(downlight.enabled);
            panel.GetPropertyBlock(props);
            Assert.AreEqual(original.GetVector("_EmissiveColor"),props.GetVector("_EmissiveColor"));
            Assert.AreSame(original.GetTexture("_BaseColorMap"),props.GetTexture("_BaseColorMap"));
            Assert.IsFalse(station.gameObject.activeSelf);
            foreach(var lantern in lanterns)Assert.IsFalse(lantern.gameObject.activeSelf);
            Assert.IsFalse(mast.gameObject.activeSelf);
            Assert.AreEqual(0,b.Session.Boxes);
            Assert.AreEqual(Harbor.DayTicks,b.Session.Left);
            Assert.IsTrue(b.FogRun);
            b.Depart();
            b.SetFogRun(false);
            Assert.IsTrue(b.FogRun,"The exercise is selected at the pier.");
            for(int i=0;i<12;i++)yield return new WaitForFixedUpdate();
            Assert.Less(b.Session.Left,Harbor.DayTicks);
            Assert.IsTrue(Harbor.Inside(b.ship.Pose));
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode("Assets/MinnowGenerated/SeaTrial.unity",new LoadSceneParameters(LoadSceneMode.Single));
            yield return null;
            Assert.IsNull(Object.FindFirstObjectByType<BellPractice>());
            Assert.IsNotNull(Object.FindFirstObjectByType<SeaTrial>());
        }
    }
}
#endif

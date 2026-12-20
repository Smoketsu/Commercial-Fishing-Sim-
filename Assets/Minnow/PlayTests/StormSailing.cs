#if UNITY_EDITOR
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
    // Run individually on a graphics machine. The trial uses live PhysX and
    // native projections. Only throttle, initial pose and the cameras are set.
    public sealed class StormSailing
    {
        [UnityTest,Explicit] public IEnumerator Helm()=>Run(true);
        [UnityTest,Explicit] public IEnumerator Exterior()=>Run(false);

        static void View(Camera cam,Frame pose,bool helm)
        {
            var heading=Quaternion.Euler(0,pose.Heading,0);
            cam.fieldOfView=helm?58:48;
            if(helm)
            {
                cam.transform.SetPositionAndRotation(pose.World(Deck.Pilot+V.UnitY*Deck.Eye(1)).U(),
                    Quaternion.Slerp(heading,pose.Rotation.U(),.12f)*Quaternion.Euler(6,0,0));
                return;
            }
            var look=Quaternion.Euler(19,pose.Heading-52,0);
            cam.transform.SetPositionAndRotation(pose.Origin.U()+Vector3.up-look*Vector3.forward*21,look);
        }

        static IEnumerator Run(bool helm)
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)Assert.Ignore("Requires graphics and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            var cam=trial.eyes;
            var ocean=trial.ocean;
            var fx=ocean.contact;
            var boat=trial.vessel;
            var hull=trial.view.hull;
            var mode=Physics.simulationMode;
            var previous=cam.targetTexture;
            var cp=cam.transform.position;
            var cr=cam.transform.rotation;
            var hp=hull.position;
            var hr=hull.rotation;
            float fov=cam.fieldOfView,dt=Time.captureDeltaTime;
            const int w=1280,h=720;
            var rt=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32);
            var image=new Texture2D(w,h,TextureFormat.RGB24,false);
            var folder=Path.Combine(Application.temporaryCachePath,"Storm-"+(helm?"Helm-":"Exterior-")+System.Guid.NewGuid().ToString("N"));
            bool movie=System.Environment.GetEnvironmentVariable("MINNOW_STORM_MOVIE")=="1";
            var origin=new V(0,0,150);
            try
            {
                Directory.CreateDirectory(folder);
                Debug.Log("Storm trial output in "+folder);
                trial.enabled=false;
                Physics.simulationMode=SimulationMode.Script;
                Time.captureDeltaTime=Motor.Dt;
                cam.targetTexture=rt;
                ocean.Set(2,1,2);
                ocean.Follow(31,true);
                cam.transform.SetPositionAndRotation(origin.U()+Vector3.up*7,Quaternion.Euler(16,0,0));
                for(int i=0;i<30;i++)yield return null;
                Assert.That(ocean.EncounterEnabled && boat.seaSettings && !boat.StockDrive,Is.True);
                var foam=fx.GetComponent<MeshRenderer>().sharedMaterial;
                Assert.That(foam.GetTexture("_Froth").name,Is.EqualTo("MinnowFoam001"));
                Assert.That(foam.GetTexture("_Lace").name,Is.EqualTo("MinnowFoam003"));
                Assert.That(foam.GetTexture("_Spume").name,Is.EqualTo("MinnowSpume"));
                // Resolve the sign of the native spectrum from an unoccupied
                // fixed station. Use the same two reciprocal courses in both runs.
                float a=ocean.settings.direction*Mathf.Deg2Rad;
                V axis=new V(Mathf.Cos(a),0,Mathf.Sin(a));
                float flux=0,last=ocean.DisplayHeight(origin);
                int displayStart=ocean.DisplayMisses;
                for(int i=0;i<350;i++)
                {
                    yield return null;
                    float y=ocean.DisplayHeight(origin);
                    flux-=(ocean.DisplayHeight(origin+axis*3)-ocean.DisplayHeight(origin-axis*3))*(y-last);
                    last=y;
                }
                Assert.That(ocean.DisplayMisses,Is.EqualTo(displayStart));
                Assert.That(Mathf.Abs(flux),Is.GreaterThan(.001f),"No measurable native travel");
                if(flux<0)axis=-axis;
                int misses=ocean.Misses;
                float ahead=0,astern=0;
                foreach(bool following in new[]{false,true})
                foreach(bool legacy in new[]{true,false})
                {
                    string name=(following?"Astern":"Ahead")+(legacy?"Before":"After");
                    var watch=new Watch{Throttle=.52f};
                    boat.ResetAtSea(false);
                    ocean.LegacyHandling=legacy;
                    ocean.Follow(18,true);
                    for(int i=0;i<20;i++)yield return null;
                    var direction=following?axis:-axis;
                    boat.ResetAtSea(true);
                    boat.body.rotation=Quaternion.LookRotation(direction.U());
                    boat.body.position=origin.U()+Vector3.up*(.8f+ocean.DisplayHeight(origin));
                    boat.body.linearVelocity=direction.U()*5.14f;
                    int hits=0,spikes=ocean.Spikes;
                    float peak=0,ride=0;
                    using var csv=new StreamWriter(Path.Combine(folder,name+".csv"));
                    csv.WriteLine("tick,clock,x,y,z,heading,pitch,roll,speed_kn,slam_mps2,strike,following,stern_mps2,rudder,prop_wet,misses,spikes");
                    for(int i=-250;i<800;i++)
                    {
                        boat.Drive(watch,ocean);
                        Physics.Simulate(Motor.Dt);
                        var pose=boat.Pose;
                        var e=boat.Encounter;
                        hull.SetPositionAndRotation(pose.Origin.U(),pose.Rotation.U());
                        View(cam,pose,helm);
                        float clock=fx.CaptureWaterTime;
                        fx.Show(pose,1,clock,watch.Throttle,cam,false);
                        if(i>=0)
                        {
                            if(e.Strike)hits++;
                            peak=Mathf.Max(peak,e.Slam);
                            ride+=e.Following/800;
                            Vector3 up=pose.Direction(V.UnitY).U();
                            Assert.That(up.y,Is.GreaterThan(.45f),"Unstable rotation");
                            var angles=pose.Rotation.U().eulerAngles;
                            float pitch=Mathf.DeltaAngle(0,angles.x),roll=Mathf.DeltaAngle(0,angles.z);
                            float speed=Fishery.Flat(pose.Velocity).Length()*1.94384f;
                            csv.WriteLine(System.FormattableString.Invariant($"{i},{clock:F4},{pose.Origin.X:F3},{pose.Origin.Y:F3},{pose.Origin.Z:F3},{pose.Heading:F3},{pitch:F3},{roll:F3},{speed:F3},{e.Slam:F4},{(e.Strike?1:0)},{e.Following:F4},{e.Stern:F4},{e.Rudder:F4},{boat.PropWet:F4},{ocean.Misses-misses},{ocean.Spikes-spikes}"));
                        }
                        yield return null;
                        if(i<0 || (movie?i%2!=0:i%100!=0 && !e.Strike))continue;
                        var active=RenderTexture.active;
                        try
                        {
                            RenderTexture.active=rt;
                            image.ReadPixels(new Rect(0,0,w,h),0,0);
                            image.Apply(false);
                            File.WriteAllBytes(Path.Combine(folder,$"{name}-{i:D4}.jpg"),image.EncodeToJPG(92));
                        }
                        finally{RenderTexture.active=active;}
                    }
                    Debug.Log($"Storm {name} flux={flux:F3} follow={ride:F3} strikes={hits} peak={peak:F3} spikes={ocean.Spikes-spikes} misses={ocean.Misses-misses}");
                    if(legacy)Assert.That(peak+ride,Is.Zero);
                    else if(following)astern=ride;
                    else ahead=ride;
                }
                Assert.That(astern,Is.GreaterThan(ahead),"Review course sign, water clock and GPU readback");
                Assert.That(ocean.Misses,Is.EqualTo(misses));
                Assert.That(ocean.DisplayMisses,Is.EqualTo(displayStart));
            }
            finally
            {
                Physics.simulationMode=mode;
                Time.captureDeltaTime=dt;
                ocean.LegacyHandling=false;
                boat.ResetAtSea(false);
                ocean.Set(0,1,0);
                ocean.Follow(0,true);
                fx.Clear();
                cam.targetTexture=previous;
                cam.fieldOfView=fov;
                hull.SetPositionAndRotation(hp,hr);
                cam.transform.SetPositionAndRotation(cp,cr);
                trial.enabled=true;
                rt.Release();
                Object.Destroy(rt);
                Object.Destroy(image);
            }
        }
    }
}
#endif

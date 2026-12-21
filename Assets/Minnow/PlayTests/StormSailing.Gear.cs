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

namespace Minnow
{
    public sealed partial class StormSailing
    {
        // The ocean branch predates the commercial net. Only this explicit
        // Editor test binds to that module. Never substitute dummy gear.
        [UnityTest,Explicit]
        public IEnumerator TurnsAndReverse()=>GearTake(false);

        [UnityTest,Explicit]
        public IEnumerator CaptainAndDeckhand()=>GearTake(true);

        IEnumerator GearTake(bool crewView)
        {
            var host=typeof(SeaTrial).GetMethod("HostNetTrial");
            if(host==null)Assert.Ignore("Requires integrated 1.1 commercial net practice.");
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)Assert.Ignore("Requires HDRP graphics.");
            string folder=Path.Combine(Application.temporaryCachePath,"GearWake-"+System.Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            Debug.Log("Storm wake folder "+folder);
            string[] views=crewView ? new[]{"Captain","Deckhand"} : new[]{"Exterior","Transom"};
            string course=crewView ? "CrewWake":"StormWake";
            float scale=Time.timeScale,dt=Time.captureDeltaTime,port=0,starboard=0;
            int shots=0,noGear=0,reverse=0,longest=0,hostLoss=0,displayLoss=0;
            int brakeFrames=0,missingMate=0;
            try
            {
                Time.timeScale=1;
                Time.captureDeltaTime=Motor.Dt;
                yield return SceneManager.LoadSceneAsync(Scene);
                var trial=SeaTrial.Active;
                host.Invoke(trial,null);
                for(int i=0;i<500 && trial.Latest.Tick<50;i++)yield return null;
                Assert.That(trial.Latest.Tick,Is.GreaterThanOrEqualTo(50));
                var ocean=trial.ocean;
                ocean.Set(2,1,2);
                ocean.Follow(18,true);
                for(int i=0;i<20;i++)yield return null;
                var main=trial.eyes;
                var original=main.targetTexture;
                var close=Object.Instantiate(main);
                close.tag="Untagged";
                close.name=views[1]+" inspection";
                if(close.TryGetComponent<AudioListener>(out var listener))listener.enabled=false;
                var targets=new[]{new RenderTexture(W,H,24,RenderTextureFormat.ARGB32),
                    new RenderTexture(W,H,24,RenderTextureFormat.ARGB32)};
                var image=new Texture2D(W,H,TextureFormat.RGBA32,false);
                int wideFrame=-1,closeFrame=-1;
                void Position(ScriptableRenderContext context,List<Camera> cameras)
                {
                    if(crewView)
                    {
                        if(cameras.Contains(close))trial.PlaceWinchCamera(close);
                        return;
                    }
                    if(cameras.Contains(main))trial.PlaceWakeCamera(main,false);
                    if(cameras.Contains(close))trial.PlaceWakeCamera(close,true);
                }
                void Rendered(ScriptableRenderContext context,Camera camera)
                {
                    if(camera==main)wideFrame=Time.frameCount;
                    if(camera==close)closeFrame=Time.frameCount;
                }
                try
                {
                    main.targetTexture=targets[0];close.targetTexture=targets[1];
                    RenderPipelineManager.beginContextRendering+=Position;
                    RenderPipelineManager.endCameraRendering+=Rendered;
                    int lost=ocean.Misses,miss=ocean.DisplayMisses,retries=ocean.DisplayRetries;
                    int wide=ocean.WideSearches,saved=ocean.WideRecovered,limited=ocean.WideLimited;
                    var watch=trial.StartGearTake(crewView);
                    var rig=typeof(Watch).GetProperty("NetRig")?.GetValue(watch);
                    Assert.That(rig,Is.Not.Null,"Missing integrated winch");
                    var request=typeof(Watch).GetMethod("NetRequest");
                    var orderType=request.GetParameters()[1].ParameterType;
                    var revision=rig.GetType().GetProperty("Revision");
                    var length=rig.GetType().GetProperty("Length");
                    var load=rig.GetType().GetProperty("Load");
                    var count=rig.GetType().GetProperty("Count");
                    foreach(string order in new[]{"Claim","Pay"})
                    {
                        var args=new object[]{SeaTrial.PracticeId,System.Enum.Parse(orderType,order),revision.GetValue(rig)};
                        Assert.That((bool)request.Invoke(watch,args),Is.True,"Winch "+order);
                    }
                    Assert.That(ocean.EncounterEnabled && !trial.vessel.StockDrive,Is.True);
                    int first=trial.Latest.Tick;
                    float heading=0;
                    using var csv=new StreamWriter(Path.Combine(folder,course+".csv"));
                    csv.WriteLine("step,tick,frame,water_s,x,z,heading,signed_kn,throttle,rudder,net_m,load_n,nodes,mesh,stations,wash,host_misses,display_misses,retries,wide,recovered,limited,brake_foam");
                    yield return null;
                    for(int i=-WakeCourse.Payout;i<WakeCourse.Steps;i++)
                    {
                        var snap=trial.Latest;
                        Assert.That(snap.Tick,Is.EqualTo(first+i+WakeCourse.Payout+1),"Skipped or duplicated host step");
                        Assert.That(snap.Pilot,Is.Not.Zero,"Lost helm");
                        Assert.That(watch.Risk.Storm,Is.True,"Left the storm");
                        var f=snap.Hull;
                        float speed=V.Dot(Fishery.Flat(f.Velocity),V.Normalize(Fishery.Flat(f.Direction(V.UnitZ))));
                        float change=Mathf.DeltaAngle(heading,f.Heading);
                        heading=f.Heading;
                        if(i>=WakeCourse.Port && i<WakeCourse.Starboard)port-=change;
                        if(i>=WakeCourse.Starboard && i<WakeCourse.Straight)starboard+=change;
                        reverse=i>=WakeCourse.Reverse && snap.Throttle<0 && speed< -1 &&
                            ocean.contact.CaptureWash<-.1f && ocean.contact.Stations>0 ? reverse+1:0;
                        longest=Mathf.Max(longest,reverse);
                        if(i>=0 && snap.Get(SeaTrial.PracticeId).Id!=SeaTrial.PracticeId)missingMate++;
                        if(i>=WakeCourse.Reverse && i%2==0 && Mathf.Abs(speed)<1 &&
                            ocean.contact.CaptureWash<-.1f && ocean.contact.CaptureBrakeFoam>0)
                            brakeFrames++;
                        var wet=trial.view.hull.Find("Port net station/Wet net");
                        bool visible=wet && wet.gameObject.activeInHierarchy && wet.GetComponent<MeshRenderer>().enabled
                            && wet.GetComponent<MeshFilter>().sharedMesh.vertexCount>0;
                        float metres=(float)length.GetValue(rig);
                        int nodes=(int)count.GetValue(rig);
                        if(i>=0 && (!visible || metres<5 || nodes<3))noGear++;
                        int frame=Time.frameCount;
                        csv.WriteLine(System.FormattableString.Invariant($"{i},{snap.Tick},{frame},{ocean.contact.CaptureWaterTime:F4},{f.Origin.X:F3},{f.Origin.Z:F3},{heading:F3},{speed*1.94384f:F3},{snap.Throttle:F3},{snap.Rudder:F3},{metres:F2},{(float)load.GetValue(rig):F0},{nodes},{(visible?1:0)},{ocean.contact.Stations},{ocean.contact.CaptureWash:F4},{ocean.Misses-lost},{ocean.DisplayMisses-miss},{ocean.DisplayRetries-retries},{ocean.WideSearches-wide},{ocean.WideRecovered-saved},{ocean.WideLimited-limited},{ocean.contact.CaptureBrakeFoam:F4}"));
                        // Read the completed pair on the next update, before
                        // the next render. Both views must be from this tick.
                        yield return null;
                        if(i<0 || i%2!=0)continue;
                        Assert.That(wideFrame,Is.EqualTo(frame),views[0]+" render");
                        Assert.That(closeFrame,Is.EqualTo(frame),views[1]+" render");
                        for(int j=0;j<2;j++)
                        {
                            var active=RenderTexture.active;
                            try
                            {
                                RenderTexture.active=targets[j];
                                image.ReadPixels(new Rect(0,0,W,H),0,0,false);
                                image.Apply(false);
                                File.WriteAllBytes(Path.Combine(folder, $"{course}-{views[j]}-{shots:D4}.jpg"),image.EncodeToJPG(92));
                            }
                            finally{RenderTexture.active=active;}
                        }
                        shots++;
                    }
                    hostLoss=ocean.Misses-lost;displayLoss=ocean.DisplayMisses-miss;
                    Debug.Log($"Storm gear port={port:F1} starboard={starboard:F1} continuous reverse={longest*Motor.Dt:F2}s gear gaps={noGear} braking frames={brakeFrames} host misses={hostLoss} display misses={displayLoss} wide={ocean.WideSearches-wide} recovered={ocean.WideRecovered-saved} limited={ocean.WideLimited-limited}");
                }
                finally
                {
                    RenderPipelineManager.beginContextRendering-=Position;
                    RenderPipelineManager.endCameraRendering-=Rendered;
                    close.enabled=false;close.targetTexture=null;main.targetTexture=original;
                    trial.StopStormTake();
                    if(SystemInfo.supportsAsyncGPUReadback)AsyncGPUReadback.WaitAllRequests();
                    foreach(var rt in targets){rt.Release();Object.Destroy(rt);}
                    Object.Destroy(close.gameObject);Object.Destroy(image);
                }
                yield return Disconnect();
            }
            finally{Time.timeScale=scale;Time.captureDeltaTime=dt;}
            foreach(string view in views)yield return StormMovies.Encode(folder,course,view,W,H,shots,false);
            Assert.That(shots,Is.EqualTo(WakeCourse.Steps/2));
            Assert.That(noGear,Is.Zero,"Missing deployed net");
            Assert.That(missingMate,Is.Zero,"Lost winch operator");
            Assert.That(brakeFrames,Is.GreaterThan(0),"No captured braking boil near zero speed");
            Assert.That(port,Is.GreaterThan(12f),"Port turn");
            Assert.That(starboard,Is.GreaterThan(12f),"Starboard turn");
            Assert.That(longest,Is.GreaterThanOrEqualTo(75),"Need sustained sternway with reverse wash and a wake trail");
            Assert.That(hostLoss,Is.Zero,"Host water search failure");
            Assert.That(displayLoss,Is.Zero,"Wake water search failure");
        }
    }
}
#endif

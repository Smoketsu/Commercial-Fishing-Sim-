using UnityEngine;
using static Minnow.BellWater;

namespace Minnow
{
    // All night lighting and the practice catch belong to the generated scene.
    public sealed partial class BellPractice
    {
        public bool NightReturn {get;private set;}
        Transform station;
        Light sweep;
        Texture2D beamDepth;
        Texture3D beamScatter;
        Color dayColor;
        Quaternion dayAngle;
        int previousRoute;
        bool previousFog,previousRun;

        void BuildStation()
        {
            station=Root("Bell Point light",P(0,0));
            foreach(var batch in BellPort.Lighthouse().Faces)
            {
                var obj=new GameObject("Light station "+batch.Key);
                obj.transform.SetParent(station,false);
                int n=batch.Value.Count;
                var vertices=new Vector3[n];var order=new int[n];
                for(int i=0;i<n;i++){vertices[i]=batch.Value[i].U();order[i]=i;}
                var mesh=new Mesh{name="Bell waterfront",vertices=vertices,triangles=order};
                MapSurface(mesh,vertices,batch.Key,false);
                obj.AddComponent<MeshFilter>().sharedMesh=mesh;
                obj.AddComponent<MeshRenderer>().sharedMaterial=Finish(batch.Key);
            }
            var lens=new GameObject("Rotating optic");
            lens.transform.SetParent(station,false);
            lens.transform.position=BellNight.Lens.U();
            sweep=lens.AddComponent<Light>();
            sweep.type=LightType.Spot;sweep.spotAngle=7;sweep.range=510;
            // Start shadow casting outside the lantern glazing. The lamp stays on through north.
            sweep.shadowNearPlane=2.5f;sweep.shadows=LightShadows.Soft;
            sweep.color=new Color(1,.9f,.73f);sweep.intensity=48000;
            if(skyLayer)
            {
                beamDepth=new Texture2D(BellNight.Columns,BellNight.Rows,TextureFormat.RFloat,false,true);
                beamDepth.name="Bell Point static range";
                var ranges=BellNight.BeamDepth(new BellPort());
                beamDepth.SetPixelData(ranges,0);
                beamDepth.Apply(false,true);
                skyLayer.SetTexture("_BeamDepth",beamDepth);
                beamScatter=new Texture3D(BellNight.FogColumns,BellNight.Rows,BellNight.FogSlices,TextureFormat.R8,false)
                {
                    name="Bell Point atmospheric coverage",filterMode=FilterMode.Bilinear,
                    wrapModeU=TextureWrapMode.Repeat,wrapModeV=TextureWrapMode.Clamp,wrapModeW=TextureWrapMode.Clamp
                };
                beamScatter.SetPixelData(BellNight.BeamScatter(ranges),0);
                beamScatter.Apply(false,true);
                skyLayer.SetTexture("_BeamScatter",beamScatter);
            }
            var flood=new GameObject("Tower flood");
            flood.transform.SetParent(station,false);
            flood.transform.position=BellNight.Lens.U()+new Vector3(7,-17,0);
            var light=flood.AddComponent<Light>();light.type=LightType.Point;
            light.color=new Color(.87f,.88f,1);light.intensity=1800;light.range=24;
            light.shadows=LightShadows.None;
            station.gameObject.SetActive(false);
        }

        public void StartNightReturn()
        {
            if(sailing||trip==null)return;
            var loaded=BellNight.Prepare();
            if(!station)BuildStation();
            previousRoute=route;previousFog=fog;previousRun=fogRun;
            dayAngle=ocean.sun.transform.rotation;dayColor=ocean.sun.color;
            fogRun=fog=false;mist=0;route=1;report=default;
            NightReturn=true;station.gameObject.SetActive(true);
            trip=loaded;safe=BellNight.Home[0];localClock=0;
            chart=Plotter.Bank(view.lettering.bytes);
            var yaw=Soundings.Bearing(BellNight.Home[1]-safe);
            ship.body.rotation=Quaternion.Euler(0,yaw,0);
            Depart();
            ocean.LocalSea(.34f);
            ocean.sun.transform.rotation=Quaternion.LookRotation(new Vector3(.38f,-.177f,-.91f));
            ocean.sun.color=new Color(.48f,.68f,1);
            Announce("Outer Rib   /   24 herring secured   /   Follow the return bends");
        }

        void LeaveNight()
        {
            if(!NightReturn)return;
            NightReturn=false;station.gameObject.SetActive(false);
            route=previousRoute;fog=previousFog;fogRun=previousRun;
            ocean.sun.transform.rotation=dayAngle;ocean.sun.color=dayColor;
            if(skyLayer)skyLayer.SetVector("_LightStation",Vector4.zero);
        }

#if UNITY_EDITOR
        // Capture the actual HDRP Game view. Use the normal optic clock throughout the full turn.
        float? captureBearing;
        public string LastSweepFolder {get;private set;}

        [ContextMenu("Capture kiln crossing (Play Mode at pier)")]
        void CaptureKiln()=>StartCoroutine(CaptureFromHelm(false));

        [ContextMenu("Capture full lighthouse sweep (Play Mode at pier)")]
        void CaptureSweep()=>StartCoroutine(CaptureFromHelm(true));

        public System.Collections.IEnumerator CaptureFromHelm(bool full)
        {
            if(!Application.isPlaying||!isActiveAndEnabled||trip==null||sailing||captureBearing.HasValue||!skyLayer||Time.timeScale!=1)
            {
                Debug.LogWarning("Start Bell Bank in Play Mode with the sky shader active at normal speed and remain at the pier.");
                yield break;
            }
            LastSweepFolder=null;
            string folder=System.IO.Path.Combine(Application.temporaryCachePath,"BellPoint-"+System.Guid.NewGuid().ToString("N"));
            System.IO.Directory.CreateDirectory(folder);
            float fov=eyes.fieldOfView,previousStep=Time.captureDeltaTime;
            var endFrame=new WaitForEndOfFrame();
            var report=new System.Text.StringBuilder("frame,clock,bearing\n");
            string prefix=full?"Helm":"Kiln";
            try
            {
                if(full)Time.captureDeltaTime=1f/25;
                StartNightReturn();
                // Reposition only this throwaway exercise. Keep the live ocean and normal helm camera.
                safe=P(303.32f,321.45f);
                ship.body.position=safe.U()+Vector3.up*.8f;
                ship.body.rotation=Quaternion.Euler(0,220.5f,0);
                eyes.fieldOfView=45.6f;
                localClock=full?345.16f:351f;
                for(int i=-20;i<(full?300:51);i++)
                {
                    yield return null;
                    if(!NightReturn)yield break;
                    external=scan=false;glance=52.35f;lean=.334f;
                    if(!full)captureBearing=150+1.2f*i;
                    // Align the start once, before LateUpdate advances the clock.
                    else if(i==0)localClock=346f-Time.deltaTime;
                    yield return endFrame;
                    if(i<0)continue;
                    report.AppendLine(System.FormattableString.Invariant($"{i},{localClock:F5},{sweep.transform.eulerAngles.y:F4}"));
                    var frame=ScreenCapture.CaptureScreenshotAsTexture();
                    try
                    {
                        System.IO.File.WriteAllBytes(System.IO.Path.Combine(folder,$"{prefix}-{i:000}.png"),frame.EncodeToPNG());
                    }
                    finally{Destroy(frame);}
                }
                System.IO.File.WriteAllText(System.IO.Path.Combine(folder,"bearings.csv"),report.ToString());
                if(full)LastSweepFolder=folder;
                Debug.Log("Bell Point "+prefix+" frames saved in "+folder);
            }
            finally
            {
                if(full)Time.captureDeltaTime=previousStep;
                captureBearing=null;
                if(eyes)eyes.fieldOfView=fov;
                if(this&&isActiveAndEnabled&&NightReturn)ResetPier();
            }
        }
#endif

        void LightStation()
        {
            var lens=BellNight.Lens.U();
            float angle=BellNight.Bearing(localClock);
#if UNITY_EDITOR
            angle=captureBearing??angle;
#endif
            sweep.transform.rotation=Quaternion.Euler(.92f,angle,0);
            if(!skyLayer)return;
            var axis=sweep.transform.forward;
            skyLayer.SetVector("_LightStation",new Vector4(lens.x,lens.y,lens.z,1));
            skyLayer.SetVector("_SweepAxis",new Vector4(axis.x,axis.y,axis.z,0));
        }
    }
}

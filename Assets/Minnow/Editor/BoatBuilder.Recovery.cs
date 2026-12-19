using System.Collections.Generic;
using UnityEngine;

namespace Minnow.Editor
{
    static partial class BoatBuilder
    {
        public static void BuildRecovery(SeaTrial trial)
        {
            var buoy=trial.practiceBuoy=Root(trial.view.transform,"Practice pot buoy",Vector3.zero);
            Part(buoy,"Float",Safety,Vector3.zero,new Vector3(.48f,.72f,.48f),PrimitiveType.Sphere);
            Box(buoy,"Stem",White,0,.53f,0,.042f,.81f,.042f);
            Box(buoy,"Flag",Yellow,.14f,.84f,0,.32f,.21f,.048f);
            buoy.gameObject.SetActive(false);
            var root=Root(trial.view.transform,"Return to port",Vector3.zero);
            var rain=Root(root,"Driving rain",Vector3.zero).gameObject;
            trial.streaks=rain.AddComponent<MeshFilter>();
            var renderer=rain.AddComponent<MeshRenderer>();
            renderer.sharedMaterial=Paint("ACC5CF");
            renderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            rain.SetActive(false);
            trial.tug=HullBake.Bake("Pier 07",Loft.HarborTug().Parts["Pier 07"],root,
                new Dictionary<string,Material>());
            trial.beacon=Root(trial.tug,"Amber beacon",new Vector3(0,7.84f,.71f)).gameObject.AddComponent<Light>();
            trial.beacon.type=LightType.Point;
            trial.beacon.color=new Color(1,.34f,.045f);
            trial.beacon.range=8;
            trial.tug.gameObject.SetActive(false);
            trial.hawser=new Transform[16];
            for(int i=0;i<trial.hawser.Length;i++)
            {
                var t=trial.hawser[i]=Box(root,"Towline","E9B764",0,0,0,.109f,.109f,1);
                t.gameObject.SetActive(false);
            }
        }
    }
}

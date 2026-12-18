using System;
using System.Collections;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace Minnow.Editor
{
    // Optional Play Mode measurement. Uses the existing host, camera and water queries.
    internal static class SeaTrialProfile
    {
        const string Menu="Minnow/3  Profile three seas (solo host)";
        const int Frames=300;
        static SeaTrial active;

        // Nearest-rank percentile, after sorting the captured frame intervals.
        static float Percentile(float[] sorted,int percent)=>sorted[(percent*sorted.Length+99)/100-1];

        static bool Solo(SeaTrial t)=>t && t.isActiveAndEnabled && t.net && t.net.IsHost &&
            t.net.ConnectedClientsIds.Count==1 && t.ocean && t.ocean.sun;

        [MenuItem(Menu,true)]
        static bool Available()=>EditorApplication.isPlaying && !active && Solo(SeaTrial.Active);

        [MenuItem(Menu)]
        static void Profile()
        {
            if(!Available()) return;
            var trial=SeaTrial.Active;
            trial.StartCoroutine(Measure(trial));
        }

        static IEnumerator Measure(SeaTrial t)
        {
            active=t;
            var ocean=t.ocean;
            int sea=ocean.SeaState,weather=ocean.Weather;
            float gain=ocean.Gain;
            var csv=new StringBuilder("preset,width,height,sun_intensity,frames,median_ms,p95_ms,p99_ms,queries,misses\n");
            var times=new float[Frames];
            string[] names={"Calm","Swell","Storm"};
            try
            {
                for(int preset=0;preset<names.Length;preset++)
                {
                    ocean.Set(preset,1,preset);
                    Debug.Log("Minnow profiling "+names[preset]+". Keep the same view and preset.");
                    int samples=0,misses=0;
                    // Skip shader/sea transitions, then collect one interval per frame.
                    for(int i=-90;i<Frames;i++)
                    {
                        if(i==0) {samples=ocean.Samples;misses=ocean.Misses;}
                        yield return null;
                        if(!Solo(t) || ocean.SeaState!=preset || ocean.Weather!=preset || ocean.Gain!=1)
                        {
                            Debug.LogWarning("Minnow profile cancelled. Keep one host and leave presets unchanged.");
                            yield break;
                        }
                        if(i>=0) times[i]=1000*Time.unscaledDeltaTime;
                    }
                    Array.Sort(times);
                    int queries=ocean.Samples-samples,failed=ocean.Misses-misses;
                    if(queries==0 || failed>=.05f*queries)
                        Debug.LogWarning($"Check {names[preset]} water sampling. {failed} fallbacks in {queries} queries.");
                    float median=(times[(Frames-1)/2]+times[Frames/2])*.5f;
                    csv.AppendLine(FormattableString.Invariant(
                        $"{names[preset]},{Screen.width},{Screen.height},{ocean.sun.intensity:F1},{Frames},{median:F3},{Percentile(times,95):F3},{Percentile(times,99):F3},{queries},{failed}"));
                }
                string folder=Path.Combine(Application.persistentDataPath,"MinnowProfiles");
                Directory.CreateDirectory(folder);
                string path=Path.Combine(folder,$"SeaTrial-{DateTime.UtcNow:yyyyMMdd-HHmmss-fff}.csv");
                File.WriteAllText(path,csv.ToString());
                Debug.Log($"Minnow Editor frame timings saved to {path}\n{csv}");
            }
            finally
            {
                active=null;
                if(ocean && ocean.sun && t && t.net && t.net.IsHost) ocean.Set(sea,gain,weather);
            }
        }
    }
}

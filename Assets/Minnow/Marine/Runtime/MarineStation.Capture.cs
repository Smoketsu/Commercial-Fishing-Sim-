using System;
using System.Collections;
using System.Globalization;
using System.IO;
using UnityEngine;
namespace Minnow.Marine
{
    public sealed partial class MarineStation
    {
        // Manual review capture only. Read the local Game view after the HUD.
        // No changes to simulation time, camera selection or crew input.
        bool filming;
        StreamWriter frames;
        void ToggleFilm(){
            if(filming){filming=false;return;}
            if(frames==null&&!Application.isBatchMode)StartCoroutine(Film());
        }
        IEnumerator Film(){
            string folder=Path.Combine(Application.persistentDataPath,"MarineEvidence",
                DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fff",CultureInfo.InvariantCulture)+"-"+Guid.NewGuid().ToString("N").Substring(0,6));
            Directory.CreateDirectory(folder);
            File.WriteAllText(Path.Combine(folder,"capture.txt"),
                $"Unity {Application.unityVersion}    {Screen.width} x {Screen.height}\nScene {gameObject.scene.path}\nManual Game view, silent.\n");
            frames=new StreamWriter(Path.Combine(folder,"frames.csv"));
            frames.WriteLine("frame,seconds,tick,seat,mode,area,season,event,count,load,pull,camera");
            Debug.Log("Marine Game view capture started. Press F7 again to finish. "+folder);
            filming=true;
            int frame=0;
            var end=new WaitForEndOfFrame();
            double start=Time.realtimeSinceStartupAsDouble,next=start;
            try{
                while(filming){
                    yield return end;
                    double now=Time.realtimeSinceStartupAsDouble;
                    if(!filming||now-start>=60)break;
                    if(now<next)continue;
                    next=now+.05;
                    var v=Net.IsListening?State:null;
                    var camera=v?.Event==Practice.Tracking&&closeView?"hook":comparison!=0?"comparison":"station";
                    var image=ScreenCapture.CaptureScreenshotAsTexture();
                    if(!image)throw new IOException("Game view returned no pixels");
                    try{File.WriteAllBytes(Path.Combine(folder,$"{frame:D5}.jpg"),image.EncodeToJPG(92));}
                    finally{Destroy(image);}
                    frames.WriteLine(FormattableString.Invariant($"{frame},{now-start:F6},{v?.Tick},{seat},{v?.Mode},{v?.Area},{v?.Season},{v?.Event},{v?.Count},{v?.Load:F4},{v?.Pull:F4},{camera}"));
                    if(frame++%20==0)frames.Flush();
                }
            }finally{
                EndFilm();
                Debug.Log($"Marine capture ended. {frame} frames in {folder}");
            }
        }
        void EndFilm(){filming=false;frames?.Dispose();frames=null;}
        void OnDisable(){EndFilm();}
    }
}

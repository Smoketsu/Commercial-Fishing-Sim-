using UnityEngine;

namespace Minnow
{
    // Whoever drives sees the sonar without leaving the wheel.
    public sealed partial class SeaTrial
    {
        Plotter helmSonar;       // Draws it. Separate from the chart, which keeps its own picture.
        Texture2D sonarScreen;
        float sonarDue;          // When to draw it again, seconds. About six times a second, like the chart.
        bool showSonar=true;     // The player's own setting, in the menu.
        // Moving fish only. The chart has to have arrived, and the trip summary uses the same corner.
        bool SonarAtHelm(bool pilot,bool summary)=>showSonar && pilot && !menu && !summary && !wheel &&
            latest.Fishing.Port.Moving && plot.Epoch==latest.Epoch && plot.Tick>0;
        // Its place, bottom right, above the captions. w, h: size of the screen in HUD units.
        static Rect SonarBox(float w,float h)
        {
            float width=Mathf.Clamp(w*.24f,230,330),high=width*Plotter.SonarH/Plotter.SonarW;
            return new Rect(w-width-18,h-76-high,width,high);
        }
        void DrawSonar(float w,float h)
        {
            if(helmSonar==null)
            {
                helmSonar=new Plotter(view.lettering.bytes);
                sonarScreen=new Texture2D(Plotter.SonarW,Plotter.SonarH,TextureFormat.RGBA32,false)
                    {name="Helm sonar",wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Bilinear};
            }
            if(Time.unscaledTime>=sonarDue)
            {
                sonarDue=Time.unscaledTime+.16f;
                var p=plot;                           // p.Cone, p.Reach: the sonar's width and depth. Zero before the first scan.
                if(p.Cone==0){p.Cone=64;p.Reach=120;}
                helmSonar.Sonar(latest.Hull,p);
                sonarScreen.LoadRawTextureData(helmSonar.SonarPixels);sonarScreen.Apply(false,false);
            }
            GUI.DrawTexture(SonarBox(w,h),sonarScreen);
        }
    }
}

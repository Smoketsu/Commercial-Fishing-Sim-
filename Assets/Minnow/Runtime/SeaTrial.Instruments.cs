using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        HelmReadout readings;
        HelmFace artwork;
        Texture2D marine;
        float nextRefresh;
        bool compact;
        ulong operatorId;
        int shownEpoch;
        HelmReadout painted;
        // Avoid re-uploading an identical screen at rest. A change to an alarm,
        // a boundary or the remaining flood clock always bypasses this filter.
        static bool Unchanged(HelmReadout p,HelmReadout r)=>
            p.Degrees==r.Degrees && p.Motion==r.Motion &&
            Mathf.RoundToInt(p.Knots*10)==Mathf.RoundToInt(r.Knots*10) &&
            Mathf.Abs(p.NeedleKnots-r.NeedleKnots)<.02f && Mathf.Abs(p.Rpm-r.Rpm)<2 &&
            p.Throttle==r.Throttle && p.Rudder==r.Rudder && p.Engine.Heat==r.Engine.Heat &&
            p.Water.Total==r.Water.Total;
        bool ShowingHelm=>!menu && marine && display.Epoch==latest.Epoch && operatorId==latest.Pilot &&
            HelmReadout.Visible(Me,latest.Pilot,latest.Get(Me).Mode,ScreenState,
                local!=null && local.IsSpawned && net.IsListening && !net.ShutdownInProgress,exterior);

        MaterialPropertyBlock dayPanel,litPanel;
        float panelLevel;
        void PanelLight(float level)
        {
            if(panelLevel==level || !view.panel)return;
            panelLevel=level;
            if(level==0)
            {
                view.panel.SetPropertyBlock(dayPanel);
                return;
            }
            // Preserve the live texture and its warning colours, even when
            // the readings are static and the normal repaint is skipped.
            litPanel.SetVector("_EmissiveColor",new Vector4(2+340*level,2+310*level,2+270*level,1));
            view.panel.SetPropertyBlock(litPanel);
        }

        MaterialPropertyBlock dayPanel,litPanel;
        float panelLevel;
        void PanelLight(float level)
        {
            if(panelLevel==level || !view.panel)return;
            panelLevel=level;
            if(level==0)
            {
                view.panel.SetPropertyBlock(dayPanel);
                return;
            }
            // Preserve the live texture and its warning colours, even when
            // the readings are static and the normal repaint is skipped.
            litPanel.SetVector("_EmissiveColor",new Vector4(2+340*level,2+310*level,2+270*level,1));
            view.panel.SetPropertyBlock(litPanel);
        }

        void ClearGauges()
        {
            PanelLight(0);
            operatorId=0;
            readings=default;
            nextRefresh=0;
            if(view.panel && view.panel.enabled) view.panel.enabled=false;
        }

        void RefreshGauges()
        {
            if(ScreenState!=PortView.Sailing) { ClearGauges(); return; }
            if(!marine)
            {
                artwork=new HelmFace(view.lettering.bytes);
                marine=new Texture2D(HelmFace.Width,HelmFace.Height,TextureFormat.RGBA32,false)
                    {name="Minnow marine display",wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Bilinear};
                dayPanel=new MaterialPropertyBlock();
                dayPanel.SetTexture("_BaseColorMap",marine);
                dayPanel.SetTexture("_EmissiveColorMap",marine);
                view.panel.SetPropertyBlock(dayPanel);
                litPanel=new MaterialPropertyBlock();
                view.panel.GetPropertyBlock(litPanel);
                panelLevel=0;
            }
            PanelLight(view.HelmLevel);
            var before=readings;
            // Blend keeps latest velocity and discrete fields. Use the same unblended
            // berth boundary as the M prompt when the visual pose lags near the lamps.
            readings.Sample(display.Hull,display.Throttle,display.Rudder,display.Panel,
                display.Risk.Water,DockSkill,display.Epoch,Time.unscaledDeltaTime);
            readings.Inside=Harbor.Inside(latest.Hull);
            readings.Safe=Harbor.Safe(latest.Hull,DockSkill);
            bool urgent=operatorId!=display.Pilot || shownEpoch!=display.Epoch ||
                before.Safe!=readings.Safe || before.Inside!=readings.Inside || before.Limit!=readings.Limit ||
                before.Engine.Blocked!=readings.Engine.Blocked || before.Engine.Red!=readings.Engine.Red ||
                before.Engine.Forecast!=readings.Engine.Forecast || before.Water.Slow!=readings.Water.Slow ||
                before.Water.Alarm!=readings.Water.Alarm || before.Water.Pump!=readings.Water.Pump ||
                before.Water.Critical!=readings.Water.Critical;
            if(!urgent && Time.unscaledTime<nextRefresh) return;
            nextRefresh=Time.unscaledTime+.04f;
            if(!urgent && view.panel.enabled && Unchanged(painted,readings)) return;
            painted=readings;
            operatorId=display.Pilot;
            shownEpoch=display.Epoch;
            artwork.Paint(readings);
            marine.LoadRawTextureData(artwork.Pixels);
            marine.Apply(false,false);
            view.panel.enabled=true;
        }

        float GaugeWidth(float w)=>Mathf.Min(compact ? 370:478,w*.39f);
        void DrawGauges(float w,float h)
        {
            float size=GaugeWidth(w);
            GUI.DrawTexture(new Rect(16,h-18-size*HelmFace.Height/HelmFace.Width,size,
                size*HelmFace.Height/HelmFace.Width),marine);
        }
    }
}

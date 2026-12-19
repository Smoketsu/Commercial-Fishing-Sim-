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
        bool ShowingHelm=>!menu && marine && display.Epoch==latest.Epoch && operatorId==latest.Pilot &&
            HelmReadout.Visible(Me,latest.Pilot,latest.Get(Me).Mode,ScreenState,
                local!=null && local.IsSpawned && net.IsListening && !net.ShutdownInProgress);

        void ClearGauges()
        {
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
                var block=new MaterialPropertyBlock();
                block.SetTexture("_BaseColorMap",marine);
                block.SetTexture("_EmissiveColorMap",marine);
                view.panel.SetPropertyBlock(block);
            }
            var before=readings;
            // Blend keeps latest velocity and discrete fields. Guard the berth boundary
            // against the host position as well as the interpolated visual pose.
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

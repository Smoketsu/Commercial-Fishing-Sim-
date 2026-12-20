using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        public void SafetyRequest(ulong sender,SafetyAction action,int revision,int seenEpoch)
        {
            if(net.IsServer && Sailing && epoch==seenEpoch)
                sim.Safety(sender,action,revision,vessel.Pose);
        }

        // Host-only shortcuts operate on the unsaved watch. No damage arguments cross the wire.
        public bool Drill(bool flood,bool moving=false)
        {
            if(returnClock.Active || !net.IsHost || company!=null || local==null || sim.Risk.End!=Loss.None) return false;
            sim.Risk.Practice(moving);
            if(flood)
            {
                sim.Risk.Until=-3000;
                sim.Risk.Water.Holes=3;
                ocean.Set(0,1,0);
            }
            else if(!moving)ocean.Set(1,1,1);
            return true;
        }
        void SetFront()
        {
            var risk=sim.Risk;
            if(risk.Enabled==0) return;
            if(risk.Spatial)
            {
                var cell=risk.Plan(sim.Fishing.TripSeed);
                var p=vessel.Pose.Origin;
                float swell=cell.Swell(p),rain=cell.Rain(p);
                ocean.Set(swell<.24f ? 0:swell<.72f ? 1:2,1,rain<.1f ? 0:rain<.7f ? 1:2);
                ocean.LocalSea(swell,rain*cell.Exposure(p));
                return;
            }
            if(risk.Alert) ocean.Set(1,1,1);
            else if(risk.Storm) ocean.Set(2,1,2);
            else if(risk.Easing) ocean.Set(1,1,1);
            else if(risk.Until==-2750) ocean.Set(0,1,0);
        }
        void DamageInput(Keyboard k,Sailor s)
        {
            if(net.IsHost && company==null)
            {
                if(k.f2Key.wasPressedThisFrame)
                {
                    ReturnDrill(k.leftShiftKey.isPressed ? ReturnKind.Wipe:k.leftCtrlKey.isPressed ? ReturnKind.Late:ReturnKind.Sinking);
                    return;
                }
                if(k.f4Key.wasPressedThisFrame) Drill(false);
                if(k.f5Key.wasPressedThisFrame) Drill(true);
            }
            var risk=latest.Risk;
            if(risk.Enabled==0) return;
            void Send(SafetyAction action)=>local.SafetyRpc(action,s.Revision,latest.Epoch);
            if(s.Mode==Mode.Ghost)
            {
                if(k.tKey.wasPressedThisFrame) Send(SafetyAction.Signal);
            }
            else if(s.Mode==Mode.Helm && k.pKey.wasPressedThisFrame)
                Send(risk.Auto==0 ? SafetyAction.HoldCourse:SafetyAction.ReleaseCourse);
            else if(s.Mode==Mode.Deck && latest.Hatch!=0 && Danger.AtLocker(s.Pos))
            {
                if(k.pKey.wasPressedThisFrame) Send(risk.Water.Pump==0 ? SafetyAction.PumpOn:SafetyAction.PumpOff);
                if(k.tKey.wasPressedThisFrame && s.Patch==0) Send(SafetyAction.TakePatch);
            }
        }

        void Pin(float height,V point,string text)
        {
            var p=eyes.WorldToScreenPoint(display.Hull.World(point).U());
            if(p.z>.05f) GUI.Box(new Rect(p.x/GUI.matrix.m00-88,height-p.y/GUI.matrix.m11-14,176,26),text);
        }
        void DangerHud(Sailor self,float width,float height)
        {
            var risk=latest.Risk;
            if(risk.Enabled==0 || menu) return;
            var water=risk.Water;
            bool ghost=self.Mode==Mode.Ghost;
            var old=GUI.color;
            if(ghost)
            {
                GUI.color=new Color(.68f,.81f,.86f,.13f);
                GUI.DrawTexture(new Rect(0,0,width,height),Texture2D.whiteTexture);
                GUI.color=old;
            }
            float eta=risk.Alert && risk.Spatial ? risk.Plan(latest.Fishing.TripSeed).Eta(latest.Hull):risk.Until*Motor.Dt;
            string banner="";
            if(risk.End!=Loss.None) banner=$"Drill ended    /    {risk.End}    /    Host F8 to reset";
            else if(water.Critical>0) banner=$"SINKING IN {(Bilge.Grace-water.Critical)*.02f:F1}s    /    "+
                (water.Holes==3 ? "Seal a seam and pump below 100":"Pump below 100");
            else if(risk.Alert)
            {
                float turn=Danger.Delta(risk.Bearing,latest.Hull.Heading);
                string helm=Harbor.Speed(latest.Hull)<=5 ? "Speed safe":
                    Mathf.Abs(turn)<=45 ? "Bow aligned":(turn<0 ? "Turn port":"Turn starboard")+" or slow to 5 kn";
                int seconds=Mathf.CeilToInt(eta);
                banner=risk.Spatial ? $"CORE IN {seconds}s   /   FROM {risk.Bearing:000}°   /   Alter course or brace (Q)":
                    $"SQUALL   {seconds}s    {risk.Bearing:000}°    {helm}    /    Q brace";
            }
            else if(water.Alarm) banner="FLOOD ALARM    /    Start pump and patch open seams";
            else if(risk.Storm) banner=risk.Spatial && !risk.Spent ? "Rain band    /    Clear of core":"Squall overhead    /    Check stern bilge";
            else if(risk.Easing) banner="Sea easing";
            string gauge="";
            if(water.Total>0 || water.Holes!=0 || water.Pump!=0 || latest.Hatch!=0)
            {
                string leaks=water.Holes==3 ? "BOTH SEAMS":water.Holes==1 ? "PORT LEAK":
                    water.Holes==2 ? "STBD LEAK":"SEALED";
                gauge=$"Bilge {water.Points:F1}    {leaks}    Pump {(water.Pump==0 ? "OFF":"ON")}"+
                    (water.Slow ? "    Reduced thrust":"");
            }
            int alive=0;
            string distress="";
            for(int i=0;i<6;i++)
            {
                var s=latest.At(i);
                if(s.Id==0) continue;
                if(s.Mode!=Mode.Ghost) alive++;
                if(Danger.Wet(s.Mode))
                {
                    string timer=$"{(ExposureFor(s.Id)-s.Exposed)*.02f:F1}s"+
                        (s.Mode==Mode.Towed && risk.Hauling!=0 ? " paused":"");
                    if(s.Id==Me) distress="OVERBOARD   "+timer+"   /   Swim to the stern ladder or catch the ring";
                    else if(distress.Length==0)
                    {
                        var to=Fishery.Flat(s.Pos-latest.Hull.Origin);
                        float bearing=Mathf.Repeat(Mathf.Atan2(to.X,to.Z)*Mathf.Rad2Deg,360);
                        distress=$"OVERBOARD    {NameOf(s.Id)}    {timer}    {to.Length():F0} m at {bearing:000}°";
                    }
                }
                if(s.Mark==Signal.Port || s.Mark==Signal.Starboard)
                {
                    var side=s.Mark==Signal.Port ? Bilge.Port:Bilge.Starboard;
                    if(water.Open(side)) Pin(height,Danger.Seam(side)+V.UnitY*1.3f,"KNOCK    /    "+s.Mark);
                }
                if(s.Mark==Signal.Tote && display.Box.Mode==ToteMode.Deck)
                    Pin(height,display.Box.Point+V.UnitY*.65f,"KNOCK    /    Loose tote");
            }
            if(stats)
                GUI.Box(new Rect(16,440,395,42),
                    $"Bilge    Port {water.Left/50f:F1}    Starboard {water.Right/50f:F1}    Valve {(water.Pump==0 ? "off":"bilge")}\n"+
                    $"Open seams {(water.Holes==3 ? 2:water.Holes==0 ? 0:1)}    Living {alive}    Course hold {(risk.Auto==0 ? "off":"on")}");
            if(water.Holes!=0)
            {
                for(int side=1;side<=2;side++)
                    if(water.Open(side) && (ghost || self.Patch!=0))
                        Pin(height,Danger.Seam(side)+V.UnitY*.6f,side==1 ? "Port seam":"Starboard seam");
                if(!ghost && self.Patch==0) Pin(height,Deck.Hatch+V.UnitY*.4f,"Pump & patches");
            }
            string action="";
            if(ghost) action=self.SignalTicks>0 ? $"Ghost   /   Signal ready in {self.SignalTicks*.02f:F1}s" :
                "Ghost   /   Move near an open seam or loose tote and tap T to signal";
            else if(self.Mode==Mode.Deck && Danger.AtLocker(self.Pos))
                action=latest.Hatch==0 ? "E   Open stern service hatch" :
                    (water.Pump==0 ? "P   Start pump":"P   Stop pump")+
                    (self.Patch!=0 ? "   /   Patch ready":water.Holes!=0 ? "   /   T   Take patch":"");
            else if(self.Mode==Mode.Deck && self.Patch!=0 && water.Holes!=0)
                action=water.Open(Danger.Nearby(self.Pos)) ? $"Hold Q + T    /    Sealing {self.Repair*100/Danger.Seal}%" :
                    "Patch ready   /   Stand at the marked seam";
            else if(self.Mode==Mode.Helm && alive==1)
                action=risk.Auto==0 ? "Last survivor   /   P   Hold this heading":"Heading hold   /   P or steer to cancel";
            else if(water.Holes!=0) action="Stern hatch   /   E open    P pump    T patch";
            if(risk.Auto!=0 && self.Mode!=Mode.Helm) action+="    ·    Course held";
            int row=0;
            void Notice(string line,bool urgent)
            {
                if(string.IsNullOrEmpty(line)) return;
                GUI.color=urgent ? new Color(1,.54f,.34f):old;
                GUI.Box(new Rect(width/2-276,(board==null ? 145:148)+row++*26,552,25),line);
                GUI.color=old;
            }
            if(water.Critical>0 || risk.Alert)
            {
                float remain=water.Critical>0 ? 1-water.Critical/(float)Bilge.Grace:eta/(Motor.Dt*Danger.Warning);
                float y=board==null ? 139:142;
                GUI.color=Color.black;
                GUI.DrawTexture(new Rect(width/2-276,y,552,4),Texture2D.whiteTexture);
                GUI.color=water.Critical>0 ? new Color(1,.26f,.12f):new Color(1,.77f,.26f);
                GUI.DrawTexture(new Rect(width/2-276,y,552*Mathf.Clamp01(remain),4),Texture2D.whiteTexture);
                GUI.color=old;
            }
            Notice(banner,water.Alarm || risk.Alert);
            Notice(distress,true);
            Notice(gauge,water.Alarm);
            Notice(action,false);
        }
    }
}

using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        public void SafetyRequest(ulong sender,SafetyAction action,int revision,int seenEpoch)
        {
            if(trialPower!=null && (action==SafetyAction.PumpOn || action==SafetyAction.PumpOff))return;
            if(net.IsServer && Sailing && epoch==seenEpoch)
                sim.Safety(sender,action,revision,vessel.Pose);
        }

        // Host-only shortcuts operate on the unsaved watch. No damage arguments cross the wire.
        public bool Drill(bool flood,bool moving=false)
        {
            if(returnClock.Active || !net.IsHost || company!=null && !company.Book.Testing || local==null || sim.Risk.End!=Loss.None) return false;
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
            // Wave height where the boat is. Guests get it as the snapshot's Gain, so every screen draws the same sea.
            float calm=Shoals.Calm(vessel.Pose.Origin,sim.Bottom);
            if(risk.Spatial)
            {
                var cell=risk.Plan(sim.Fishing.TripSeed);
                var p=vessel.Pose.Origin;
                float swell=cell.Sea(p),rain=cell.Rain(p);
                ocean.Set(swell<.24f ? 0:swell<.72f ? 1:2,calm,rain<.1f ? 0:rain<.7f ? 1:2);
                ocean.LocalSea(swell,rain*cell.Exposure(p));
                return;
            }
            if(risk.Alert) ocean.Set(1,calm,1);
            else if(risk.Storm) ocean.Set(2,calm,2);
            else if(risk.Easing) ocean.Set(1,calm,1);
            else if(risk.Until==-2750) ocean.Set(0,calm,0);
            else if(company!=null) ocean.Set(ocean.SeaState,calm,ocean.Weather); // Practice keeps the F1 wave slider.
        }
        void DamageInput(Keyboard k,Sailor s)
        {
            if(net.IsHost && company==null)
            {
                if(k.f2Key.wasPressedThisFrame)
                {
                    ReturnDrill(k.leftCtrlKey.isPressed ? ReturnKind.Late:ReturnKind.Sinking);
                    return;
                }
                if(k.f4Key.wasPressedThisFrame) Drill(false);
                if(k.f5Key.wasPressedThisFrame) Drill(true);
            }
            if(k.oKey.wasPressedThisFrame) CallTow();
            var risk=latest.Risk;
            if(net.IsServer && sim.Path!=null && s.Mode==Mode.Helm && k.pKey.wasPressedThisFrame)
            {
                sim.DropPath(PathEnd.Helm);return; // Takes over the wheel. The throttle stays where it is.
            }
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
                if(!Powered && k.pKey.wasPressedThisFrame) Send(risk.Water.Pump==0 ? SafetyAction.PumpOn:SafetyAction.PumpOff);
                if(k.tKey.wasPressedThisFrame && s.Patch==0) Send(SafetyAction.TakePatch);
            }
        }

        // Seconds until the game puts swimmer s back on deck. lead: the words in front of the number.
        string TimeLeft(Sailor s,string lead=" · ")=>$"{lead}{Mathf.Max(0,ExposureFor(s.Id)-s.Exposed+49)/50}s"+
            (s.Mode==Mode.Towed && latest.Risk.Hauling!=0?" paused":"");

        int DangerHud(Sailor self,float width,float height,out int others)
        {
            var r=latest.Risk;
            var water=r.Water;
            int living=0;others=0;
            float span=Mathf.Min(548,width-(menu?690:650)),left=menu?312:(width-span)*.5f,y=16;
            void Notice(string text,Color tint,float fill=-1)
            {
                float wide=Mathf.Min(span,TextWidth(text,19)+56); // The words, their icon and the space around them, in the middle.
                Tile(left+(span-wide)/2,y,wide,40,text,tint,DeckIcon.Alert,19,fill);
                y+=45;
            }
            if(Danger.Wet(self.Mode))
                Notice((self.Mode==Mode.Towed?"On line":"Overboard · Swim to stern ladder")+TimeLeft(self," · Back on deck in "),signalRed);
            DepthNotice(Notice);
            if(water.Critical>0)
                Notice($"Sinking in {(Bilge.Grace-water.Critical+49)/50}s · Pump below 100"+(water.Holes==3?" and patch":""),signalRed,1-water.Critical/(float)Bilge.Grace);
            Sailor first=default;
            for(int i=0;i<6;i++)
            {
                var s=latest.At(i);
                if(s.Id==0)continue;
                if(s.Mode!=Mode.Ghost)living++;
                if(s.Id!=Me && Danger.Wet(s.Mode))
                {
                    if(first.Id==0 || ExposureFor(s.Id)-s.Exposed<ExposureFor(first.Id)-first.Exposed)first=s;
                    others++;
                }
            }
            if(others>0)
                Notice(NameOf(first.Id)+(first.Mode==Mode.Towed?" on line":" overboard")+" · "+DeckDisplay.Side(latest.Hull,first.Pos)+TimeLeft(first)+
                    (others>1?$"   +{others-1}":""),signalRed);
            if(r.Alert)
            {
                float turn=Danger.Delta(r.Bearing,latest.Hull.Heading);
                string response=self.Mode!=Mode.Helm?"Brace · Q":Harbor.Speed(latest.Hull)<=5?"Speed safe":
                    Mathf.Abs(turn)<=45?"Bow aligned":(turn<0?"Turn port":"Turn starboard")+" or slow to 5 kn";
                float eta=r.Spatial ? r.Plan(latest.Fishing.TripSeed).Eta(latest.Hull):r.Until*Motor.Dt;
                int seconds=Mathf.CeilToInt(eta);
                Notice(r.Spatial ? $"Squall core in {seconds}s · from {r.Bearing:000}° · Alter course or brace · Q":
                    $"Squall {seconds}s · {r.Bearing:000}° · {response}",honey,eta/(Motor.Dt*Danger.Warning));
            }
            string menace=ThreatNotice(out float remains);
            if(menace!=null)Notice(menace,honey,remains);
            if(Powered && others==0)
            {
                var supply=bench.Power;
                if(supply.Warning>0)Notice($"{supply.Requested} requested / 6 available · {supply.Demand&~supply.Granted} waiting · {supply.NextTrip} trip in {(150-supply.Warning+49)/50}s",signalRed);
                else if(bench.Held)Notice($"Cutter · {bench.CutStatus} · Hand route open",honey);
            }
            if(water.Holes!=0 || water.Alarm || water.Pump!=0 || water.Total>0)
            {
                string leak=water.Holes==3?"Both seams":water.Holes==1?"Port leak":water.Holes==2?"Starboard leak":"Sealed";
                Notice((water.Alarm?"Flood alarm · ":"")+$"{leak} · Bilge {(int)water.Points} · Pump "+(water.Pump!=0?"on":Powered && bench.Pump?"waiting":"off")+
                    (water.Holes==3 || water.Holes!=0 && water.Pump==0?" · Rising":water.Pump!=0 && water.Total>0?" · Falling":"")+
                    (water.Slow?" · Slow":""),water.Alarm?signalRed:honey);
            }
            if(latest.Panel.Red!=0 || latest.Panel.Blocked!=0 || latest.Panel.Forecast>0)
                Notice(latest.Panel.Red!=0?"Redline · Half speed":latest.Panel.Forecast>0?$"Redline in {latest.Panel.Forecast}s":"Intake fouled · Service hatch",honey);
            if(r.End!=Loss.None)Notice("Drill ended · "+r.End+(net.IsHost?" · F8 to reset":""),honey);
            if(net.IsServer && sim.Path!=null)Notice(sim.Path.Status(sim.NetRig),seaGlass);
            else if(net.IsServer && sim.PathOver!=PathEnd.None && sim.PathOverFor<300)Notice(Autopilot.Words(sim.PathOver),honey); // For six seconds.
            if(r.Auto!=0)Notice($"Course held · {r.Course:000}°",seaGlass);
            if(latest.Anchored!=AnchorState.Up)Notice(latest.Anchored==AnchorState.Holding?"Anchor holding":"Anchor going down",seaGlass);
            if(menu)return living;
            if(stats)GUI.Box(new Rect(16,430,425,44),
                $"Port {water.Left/50f:F1}    Starboard {water.Right/50f:F1}    Valve {(water.Pump==0?"off":"bilge")}\n"+
                $"Living {living}    Course hold {(r.Auto==0?"off":"on")}    Holes {water.Holes}");
            return living;
        }

        void DangerPins(Sailor self,int others)
        {
            var water=latest.Risk.Water;
            if(ThreatNotice(out _)!=null && sharks!=null && sharks.Spot(eyes.transform,out var fin))
                PinWorld(fin,"Sharks",honey); // fin: just above the one nearest the middle of the view.
            for(int i=0;i<6;i++)
            {
                var s=latest.At(i);
                if(s.Id==0)continue;
                if(s.Id!=Me && Danger.Wet(s.Mode))
                    PinWorld(s.Pos.U()+Vector3.up,Tagged(s.Id,$" · {V.Distance(s.Pos,self.World(latest.Hull)):F0} m"+TimeLeft(s),284),signalRed);
                if(s.Mark==Signal.Port || s.Mark==Signal.Starboard)
                {
                    int side=s.Mark==Signal.Port?1:2;
                    if(water.Open(side))PinWorld(display.Hull.World(Danger.Seam(side)+V.UnitY).U(),"Knock · "+s.Mark,honey);
                }
                if(s.Mark==Signal.Tote && display.Box.Mode==ToteMode.Deck)
                    PinWorld(display.Hull.World(display.Box.Point).U(),"Knock · Loose tote",honey);
            }
            bool free=DeckDisplay.Free(self,latest.Fishing,latest.Box.Owner,latest.Line.User);
            if(others>0 && free && latest.Line.State==RingMode.Rack)
                PinWorld(display.Hull.World(Deck.Rack).U(),"Life ring",signalRed);
            if(water.Holes!=0 && (free || self.Mode==Mode.Ghost))
            {
                if(self.Patch==0 && self.Mode!=Mode.Ghost && latest.Panel.Bare(water))PinWorld(display.Hull.World(Deck.Hatch).U(),"Pump and patches",honey);
                else for(int side=1;side<=2;side++)
                    if(water.Open(side))PinWorld(display.Hull.World(Danger.Seam(side)).U(),side==1?"Port seam":"Starboard seam",honey);
            }
        }
    }
}

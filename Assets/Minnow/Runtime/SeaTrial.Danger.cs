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
            if(returnClock.Active || !net.IsHost || company!=null && !company.Book.Testing || local==null || sim.Risk.End!=Loss.None || sim.Kraken.Here) return false; // The kraken is trouble enough.
            sim.Risk.Practice(moving,vessel.Pose.Origin);
            if(flood)
            {
                sim.Risk.Until=-3000;
                sim.Risk.Water.Holes=3;
                ocean.Set(0,1,0);
            }
            else if(!moving)ocean.Set(1,1,1);
            return true;
        }
        // The region of this trip is known. A guest learns it from the company's report, and the boat's place can arrive before that.
        // Book revision 0 is a practice. Generation is the number of the trip, so a report left over from the trip before does not count.
        bool Charted=>latest.BookRevision==0 || board!=null && board.Stage==TripStage.Sailing && (byte)board.Generation==latest.BookGeneration;
        bool wasCharted; // Charted at the guest's last update.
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
                ocean.LocalSea(swell,cell.Wind(p));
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
                if(k.f4Key.wasPressedThisFrame)
                {
                    if(k.leftCtrlKey.isPressed)KrakenDrill();else Drill(false);
                }
                if(k.f5Key.wasPressedThisFrame) Drill(true);
            }
            if(k.oKey.wasPressedThisFrame) CallTow();
            if(k.vKey.wasPressedThisFrame) hand?.Order();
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

        // Swimmer s has waited long enough, but the kraken still has the boat in the air.
        bool WaitsForBoat(Sailor s)=>KrakenNow.Carries && s.Exposed>=ExposureFor(s.Id);
        // Seconds until the game puts swimmer s back on deck.
        string TimeLeft(Sailor s)=>WaitsForBoat(s)?"":$"  {Mathf.Max(0,ExposureFor(s.Id)-s.Exposed+49)/50}s"+
            (s.Mode==Mode.Towed && latest.Risk.Hauling!=0?" paused":"");

        readonly DangerLines dangers=new DangerLines(); // What to show at the top of the view this frame.
        // The worst two dangers, each with what to do about it. Returns how many players still live. others: how many are in the water.
        int DangerHud(Sailor self,float width,float height,out int others)
        {
            var r=latest.Risk;
            var water=r.Water;
            int living=0;others=0;
            float span=Mathf.Min(548,width-(menu?690:650)),left=menu?312:(width-span)*.5f,y=16;
            dangers.Clear();
            if(Danger.Wet(self.Mode))
                dangers.Add(DangerKind.Swim,Urgency.Now,(WaitsForBoat(self)?"Back aboard when the boat lands":self.Mode==Mode.Towed?"Hold on to the line":"Swim to the stern ladder")+TimeLeft(self));
            DepthNotice();
            dangers.Flood(water,Powered && bench.Pump && water.Pump==0);
            Sailor first=default;
            for(int i=0;i<6;i++)
            {
                var s=latest.At(i);
                if(s.Id==0)continue;
                if(s.Player && s.Mode!=Mode.Ghost)living++;
                if(s.Id!=Me && Danger.Wet(s.Mode))
                {
                    if(first.Id==0 || ExposureFor(s.Id)-s.Exposed<ExposureFor(first.Id)-first.Exposed)first=s;
                    others++;
                }
            }
            if(others>0)
                dangers.Add(DangerKind.Overboard,Urgency.Now,NameOf(first.Id)+(first.Mode==Mode.Towed?" on the line: haul":
                    $" overboard, {DeckDisplay.Side(latest.Hull,first.Pos)}"+(latest.Line.State==RingMode.Rack && !KrakenNow.Carries?": throw the ring":""))+TimeLeft(first)+(others>1?$"  +{others-1}":""));
            if(r.Alert)
            {
                float eta=r.Spatial ? r.Plan(latest.Fishing.TripSeed).Eta(latest.Hull):r.Until*Motor.Dt; // Seconds until it is here.
                dangers.Squall(eta,self.Mode==Mode.Helm,self.Braced!=0 || Danger.InCabin(self.Pos),Harbor.Speed(latest.Hull),
                    Danger.Delta(r.Bearing,latest.Hull.Heading),eta/(Motor.Dt*Danger.Warning));
            }
            KrakenNotice(self);PelicanNotice();
            string menace=ThreatNotice(out float remains);
            dangers.Add(DangerKind.Sharks,Urgency.Soon,menace,remains);
            if(Powered)
            {
                var supply=bench.Power;
                if(supply.Warning>0)dangers.Add(DangerKind.Power,Urgency.Now,"Overloaded: switch a machine off",1-supply.Warning/150f);
                else if(bench.Held && bench.Jam)dangers.Add(DangerKind.Power,Urgency.Soon,"Cutter jammed: use the hand route");
            }
            var engine=latest.Panel;
            if(engine.Red!=0 || engine.Forecast>0)
                dangers.Add(DangerKind.Engine,Urgency.Soon,engine.Red!=0?"Engine too hot: throttle down to cool it":$"Engine too hot in {engine.Forecast}s: throttle down");
            else if(engine.Blocked!=0)dangers.Intake(latest.Hatch!=0,clearing || engine.Engineer!=0,Weed.Strands-Weed.Strand(engine.Clear));
            if(Region.Shoal(latest.Hull.Origin))dangers.Add(DangerKind.Shore,Urgency.Soon,"Close to shore: turn away");
            if(r.End!=Loss.None)dangers.Add(DangerKind.Status,Urgency.Soon,"Drill ended"+(net.IsHost?"    F8  Start over":""));
            if(net.IsServer && sim.Path!=null)dangers.Add(DangerKind.Status,Urgency.Calm,sim.Path.Status(sim.NetRig));
            else if(net.IsServer && sim.PathOver!=PathEnd.None && sim.PathOverFor<300)dangers.Add(DangerKind.Status,Urgency.Soon,Autopilot.Words(sim.PathOver)); // For six seconds.
            if(r.Auto!=0)dangers.Add(DangerKind.Status,Urgency.Calm,$"Holding course  {r.Course:000}°");
            if(latest.Anchored!=AnchorState.Up)dangers.Add(DangerKind.Status,Urgency.Calm,latest.Anchored==AnchorState.Holding?"Anchor holding":"Anchor going down");
            for(int i=0;i<dangers.Count;i++)
            {
                var line=dangers.At(i);
                float wide=Mathf.Min(span,LineWidth(line.Text,19)+56); // The words, their icon and the space around them, in the middle.
                Tile(left+(span-wide)/2,y,wide,40,line.Text,line.Level==Urgency.Now?signalRed:line.Level==Urgency.Soon?honey:seaGlass,
                    line.Level==Urgency.Calm?DeckIcon.Check:DeckIcon.Alert,19,line.Fill);
                y+=45;
            }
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
            if(HarpoonKit && Menace.About && Menace.Harpooner==0 && Menace.Flight==0 && HarpoonHands(self))
                PinWorld(display.Hull.World(SharkHarpoon.Rack).U(),"Harpoon",honey);
            for(int i=0;i<6;i++)
            {
                var s=latest.At(i);
                if(s.Id==0)continue;
                if(s.Id!=Me && Danger.Wet(s.Mode))
                    PinWorld(s.Pos.U()+Vector3.up,Tagged(s.Id,$"  {V.Distance(s.Pos,self.World(latest.Hull)):F0} m"+TimeLeft(s),284),signalRed);
                if(s.Mark==Signal.Port || s.Mark==Signal.Starboard)
                {
                    int side=s.Mark==Signal.Port?1:2;
                    if(water.Open(side))PinWorld(display.Hull.World(Danger.Seam(side)+V.UnitY).U(),side==1?"Knock, left":"Knock, right",honey);
                }
                if(s.Mark==Signal.Tote && display.Box.Mode==ToteMode.Deck)
                    PinWorld(display.Hull.World(display.Box.Point).U(),"Knock, loose tote",honey);
            }
            bool free=DeckDisplay.Free(self,latest.Fishing,latest.Box.Owner,latest.Line.User);
            if(others>0 && free && latest.Line.State==RingMode.Rack && !KrakenNow.Carries)
                PinWorld(display.Hull.World(Deck.Rack).U(),"Life ring",signalRed);
            if(water.Holes!=0 && (free || self.Mode==Mode.Ghost))
            {
                if(self.Patch==0 && self.Mode!=Mode.Ghost && latest.Panel.Bare(water))PinWorld(display.Hull.World(Deck.Hatch).U(),"Pump and patches",honey);
                else for(int side=1;side<=2;side++)
                    if(water.Open(side))PinWorld(display.Hull.World(Danger.Seam(side)).U(),side==1?"Left leak":"Right leak",honey);
            }
        }
    }
}

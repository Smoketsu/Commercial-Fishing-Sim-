using UnityEngine;
using UnityEngine.InputSystem;
using Box=Minnow.DeckLayout.Box;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        float cancelledUntil;
        void ReadyType() // Makes the readouts' text style on first use. Only works inside OnGUI.
        {
            if(type!=null)return;
            var font=Resources.Load<Font>("LilitaOne"); // The menu's lettering. The menu warns when it is missing.
            type=new GUIStyle(GUI.skin.label){font=font,fontStyle=font?FontStyle.Normal:FontStyle.Bold,
                alignment=TextAnchor.MiddleLeft,wordWrap=false,richText=false,clipping=TextClipping.Clip,padding=new RectOffset(),margin=new RectOffset()};
        }
        const string WheelPref="minnow.wheeltaught"; // How often the wheel's keys were shown, kept on this computer.
        const int WheelLessons=3;                    // Times at the wheel that show its keys.
        const float WheelSeconds=10;                 // How long they stay each time.
        float wheelSince=-1;                         // When this time at the wheel first showed its keys, or -1 before that.
        // The wheel's keys while they are still a lesson, or empty.
        string WheelPrompt()=>(wheelSince<0?PlayerPrefs.GetInt(WheelPref,0)<WheelLessons:Time.unscaledTime-wheelSince<WheelSeconds)?Watch.Steering:"";
        void DeckHud(Sailor self,float w,float h)
        {
            if(Event.current.type!=EventType.Repaint)return;
            ReadyType();
            layout.Begin(w,h);
            var fish=latest.Fishing;
            int rail=fish.Owned(Me);
            var rod=fish.At(rail);
            bool focus=rail>=0 && (rod.Phase==RodPhase.Dip || rod.Phase==RodPhase.Fighting);
            bool pilot=self.Mode==Mode.Helm && latest.Pilot==Me;
            if(wheel)layout.Reserve(new Box(w/2-224,h/2-90,448,180));
            else if(clearing)layout.Reserve(new Box(w/2-RepairDial.Width/2,h/2-RepairDial.Height+10,RepairDial.Width,RepairDial.Height+90));
            else layout.Reserve(new Box(w/2-25,h/2-25,50,50)); // 0.9.6 charge arc
            if(focus && !menu)
            {
                layout.Reserve(new Box(w/2-210,h-264,420,250));
                float offset=Mathf.Min(w*.225f,h*.34f);
                for(int d=-1;d<=1;d+=2) layout.Reserve(new Box(w/2+d*offset-30,h*.4f-39,60,78));
                layout.Reserve(DeckDisplay.Meter(w,h));
            }
            bool showGauges=ShowingHelm;
            if(showGauges)
            {
                float size=GaugeWidth(w),high=size*HelmFace.Height/HelmFace.Width;
                layout.Reserve(new Box(16,h-18-high,size,high));
            }

            if(stats && !menu)layout.Reserve(new Box(16,250,430,312));
            bool summary=!menu && Keyboard.current!=null && Keyboard.current.tabKey.isPressed;
            bool sonar=SonarAtHelm(pilot,summary);
            if(sonar){var s=SonarBox(w,h);layout.Reserve(new Box(s.x,s.y,s.width,s.height));}
            int alive=DangerHud(self,w,h,out int swimmers);
            string dock=TripHud(self,summary);
            if(!menu)SlapHud(w,h);
            if(!menu)VoiceHud(w);
            if(!menu)
            {
                var target=Focus(self);
                bool rescue=CrewRules.Rescue(target);
                bool free=DeckDisplay.Free(self,fish,latest.Box.Owner,latest.Line.User);
                var station=Deck.Nearby(self.Pos,self.Mode,latest.Cargo);
                string hint=Watch.Prompt(self,latest.Hull,latest.Line,latest.Cargo,latest.Pilot,latest.Hatch!=0,latest.Ice!=0);
                if(latest.Box.Owner==Me)hint="LMB  Throw tote     G  Put down";
                else if(latest.Box.CanTake(self,latest.Cargo,latest.Line))
                    hint=station==Fixture.None?"E  Take tote":hint+"     F  Take tote";
                string steer=pilot?WheelPrompt():""; // The wheel's keys, or empty once the player knows them.
                if(pilot)hint=steer;
                else wheelSince=-1;
                if(station==Fixture.Hatch && latest.Hatch!=0 && !Deck.Big)hint="E  Close hatch";
                if(station==Fixture.Chart && free && !rescue)hint=TableAction(self);
                else hint=CrewPrompt(self,hint);
                if(self.Mode!=Mode.Ghost)hint=FishingPrompt(self,w,h,hint);
                var risk=latest.Risk;var water=risk.Water;
                bool service=DeckDisplay.OfferService(self,free,rescue,risk,latest.Hatch!=0);
                string repair=RepairHint(self,out float progress);  // What to do at the intake or the plate, or null.
                bool sealing=repair!=null;
                if(self.Mode==Mode.Ghost)
                {
                    int side=Danger.Nearby(self.Pos);
                    bool mark=side!=0 && water.Open(side) || latest.Box.Mode==ToteMode.Deck && V.DistanceSquared(self.Pos,latest.Box.Point)<2.25f;
                    hint=self.SignalTicks>0?$"Signal in {(self.SignalTicks+49)/50}s":mark?"T  Signal crew":"Ghost · Find a leak or loose tote";
                }
                else if(!focus && !rescue && !self.Holding && (self.Mode==Mode.Deck || pilot))
                {
                    if(sealing)hint=repair;
                    else if(service)
                    {
                        hint=Powered?"Pump switch is on the right":water.Pump==0?"P  Start pump":"P  Stop pump";
                        hint+=self.Patch==0 && latest.Panel.Bare(water)?"     T  Take patch":Deck.Big?"":"     E  Close hatch";
                    }
                    else if(pilot && net.IsServer && sim.Path!=null)hint="P  Take the wheel";
                    else if(pilot && steer=="" && Watch.HelmPrompt(latest.Anchored,latest.Throttle,Fishery.Flat(latest.Hull.Velocity).Length()) is var way && way!="")hint=way;
                    else if(pilot && steer=="" && risk.Enabled!=0 && alive==1)hint=risk.Auto!=0?"P  Stop holding course":"P  Hold course";
                    if(!sealing && water.Total==0 && water.Holes==0 && CanClear(self))hint="B  Clear intake";
                    if(dock!=null && (saleHeld>0 || !service && !sealing && !fish.Busy(Me)))
                    {hint=dock;if(saleHeld>0)progress=saleHeld/SaleSeconds;}
                }
                if(!focus && !wheel)
                {
                    if(!pilot && self.Mode!=Mode.Ghost && !clearing)
                    {
                        Solid(w/2-3,h/2-3,6,6,deep);
                        Solid(w/2-2,h/2-2,4,4,paper);
                    }
                    if(NetAboard && !rescue && !sealing)hint=NetHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=HaulHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=LineHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=ShipHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=IceHint(self,hint);
                    if(sealing && !rescue)DrawRepairs(self,w,h);
                    bool drawn=ActionHint(hint,progress);
                    if(drawn && pilot && wheelSince<0 && hint==Watch.Steering) // Only a lesson that was really shown counts.
                    {
                        wheelSince=Time.unscaledTime;PlayerPrefs.SetInt(WheelPref,PlayerPrefs.GetInt(WheelPref,0)+1);
                    }
#if DEVELOPMENT_BUILD
                    if(groundsCrew!=null && drawn && hint==Plotter.OpenTable)
                        promptFrame=Time.frameCount;
#endif
                    if(!rescue && !sealing && free && dock==null)
                    {if(Powered && nearStation>=0)BoardHud(w,h);else WorkHud(self,w,h);}
                }
                if(NetAboard && !summary){NetHud(self,w,rescue);HaulHud(w);}
                if(!summary){LineHud(w,h);if(Deck.Big)ShipHud(w,h);IceHud(w);}
                if(showGauges)DrawGauges(w,h);
                if(sonar)DrawSonar(w,h);
                if(!focus && !wheel && !chartOpen){Guidance(w,h);ViceHud(self,w,h);}
                if(!wheel && !chartOpen && !summary)GuideCard(w);
                // Fixed readouts and the live action claim their space before projected labels.
                DangerPins(self,swimmers);
                if(showBuyer)PinWorld(Harbor.Berth.U()+Vector3.up*5,$"Below {Harbor.DockLimit(DockSkill):F1} kn",honey);
                if(fish.Hold.Carrier==Me && fish.Hold.Slots<6)
                    PinWorld(display.Hull.World(Deck.Pad(fish.Hold.Slots)).U(),"Pad "+(fish.Hold.Slots+1),seaGlass);
                OrderHud(w,h);
                if(captions && Time.unscaledTime<captionEnd)
                    Tile(w-334,h-64,316,40,caption,seaGlass,DeckIcon.Speaker,18);
                else if(self.Protected>0 || Time.unscaledTime<rulesUntil)
                    Tile(w-334,h-64,316,40,self.Protected>0?$"Protected  {(self.Protected+49)/50}s":
                        (latest.Pranks==0?"Rescues only":"Crew pranks on")+"   ·   F1  Controls",seaGlass,DeckIcon.Check,17);
                if(!wheel)CrewNames();
            }
        }
        void CrewNames()
        {
            ulong target=SlapTarget();          // Crewmate who could be asked for rock paper scissors.
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id==0 || s.Id==Me || s.Mode==Mode.Ghost || Danger.Wet(s.Mode))continue;
                PinWorld(s.World(display.Hull).U()+Vector3.up*(s.Height+.14f),NameOf(s.Id)+(s.Protected>0?" · Safe":"")+SlapTag(s.Id,target),seaGlass,false);
            }
        }
        static bool LegToBuyer(Frame hull)=>Soundings.Leg(hull.Origin,Harbor.Berth);
        bool showBuyer;
        string TripHud(Sailor self,bool summary)
        {
            showBuyer=false;
            var h=latest.Fishing.Hold;
            if(board==null || latest.DayClock<=0)
            {
                if(summary)Tile(16,16,320,40,$"Practice   ·   {h.Total} fish   ·   {h.Slots}/6 stowed",seaGlass,DeckIcon.Box);
                return null;
            }
            var f=latest.Hull;
            int seconds=(latest.DayClock+49)/50;
            int eta=DeckDisplay.Eta(f,out float raw);
            var to=Harbor.Offset(f);
            bool inside=Harbor.Inside(f);
            bool returning=board.Lines!=0 && (inside || eta>=0 && (to.Length()<=130 || seconds<=180));
            bool sentHome=Guided && GuideStep==TripStep.Home; // The first trip guide says to steer by these lines, however far out.
            bool urgent=seconds<=120 || raw>=seconds;
            var accent=seconds<=30?signalRed:urgent||seconds<=180?honey:seaGlass;
            Tile(16,16,222,49,$"DAY {board.Last.Day}    {seconds/60:00}:{seconds%60:00}",accent,DeckIcon.Time,23);
            string reminder=seconds<=30?"Last call":seconds<=120?"Return now":raw>=seconds?"Little time":seconds<=180?"Plan return":null;
            if(reminder==null && Region.Shoal(f.Origin))reminder="Shoal water · Turn away";
            if(board.Tied && seconds>30)reminder="Tied · Clock running";
            if(reminder!=null)Tile(16,71,255,34,reminder,accent,DeckIcon.Alert,18);
            if(board.Lines==0)
            {
                Tile(16,112,306,36,"Look for diving gulls or use the chart",seaGlass,DeckIcon.Arrow,17);
                if(!summary)return null;
            }
            if(returning || sentHome || summary || seconds<=180 || urgent)
            {
                float y=reminder!=null?111:71;
                if(board.Lines==0)y=154;
                int bearing=(Mathf.RoundToInt(Mathf.Atan2(to.X,to.Z)*Mathf.Rad2Deg)+360)%360;
                string limit=$"Below {Harbor.DockLimit(DockSkill):F1} kn";
                bool direct=!latest.Fishing.Port.Moving || LegToBuyer(f);
                string route=$"Buyer    {to.Length():F0} m    {bearing:000}°";
                if(inside)
                {
                    bool safe=Harbor.Safe(f,DockSkill);
                    bool near=Mathf.Abs(Harbor.Speed(f)-Harbor.DockLimit(DockSkill))<.05f;
                    route=safe?"Inside berth":"Slow · "+limit;
                    if(near)route=safe?"Inside · "+DeckDisplay.SpeedText(f,DockSkill):"Too fast · "+limit;
                }
                Tile(16,y,274,35,route,accent,DeckIcon.Home,19);
                if(!inside && direct)
                {
                    int spare=seconds-eta;
                    string time=eta<0?limit:$"Est. {eta/60:00}:{eta%60:00}    {Mathf.Abs(spare)} s "+(spare>=0?"spare":"late");
                    Tile(16,y+=40,274,35,time,accent,DeckIcon.None,18);
                    showBuyer=!menu && to.Length()<350;
                }
                else if(!inside)Tile(16,y+=40,274,35,"Land between · Plot around it",accent,DeckIcon.None,18);
                Tile(16,y+=40,294,35,$"Banked ${board.Banked}    Owed ${board.Owed}",paper,DeckIcon.None,18);
                Tile(16,y+=40,294,35,$"Secured est. ${Harbor.Secured(h)+board.CargoValue(false)} · Sell to count",honey,DeckIcon.Box,17);
                if(summary || inside || h.Count>0 || latest.Fishing.Pending>0)
                {
                    Tile(16,y+=40,294,35,$"Loose ${Harbor.Price(h.CurrentCents,false)+board.CargoValue(true)} at risk · {latest.Fishing.Pending} pending",honey,DeckIcon.None,17);
                    Tile(16,y+=40,294,35,$"If late ${Harbor.Secured(h,true)+board.CargoValue(false,true)} cash · No credit",paper,DeckIcon.None,17);
                }
                if(summary)
                {
                    if(board.LoadCount>0)
                        Tile(16,y+=40,294,35,$"Commercial {board.LoadCount} fish · {board.LoadGrams/1000f:F1} kg",paper,DeckIcon.Box,17);
                    Tile(16,y+=40,294,35,$"{h.Slots}/{6-h.ReservedSlots} rod boxes · {h.Count}/4 in tub",paper,DeckIcon.None,17);
                    if(h.NextGradeTicks>=0 && h.Stage==Pack.Filling && h.Count>0)
                        Tile(16,y+=40,294,35,$"Next price drop in {(h.NextGradeTicks+49)/50}s",honey,DeckIcon.None,17);
                    if(!latest.Fishing.Port.Moving && h.FirstLanding>0 && h.Slots<6 && self.Mode!=Mode.Ghost)
                    {
                        Vector3 d=latest.Fishing.Centre(2).U()-f.Origin.U();
                        Tile(16,y+40,294,35,$"Larger school   {d.magnitude:F0} m    {Mathf.Repeat(Mathf.Atan2(d.x,d.z)*Mathf.Rad2Deg,360):000}°",paper,DeckIcon.None,17);
                    }
                }
            }
            if(board.Lines==0 || !inside || !Harbor.Safe(f,DockSkill))return null;
            if(!board.Tied)return "M  Tie up";
            if(saleHeld>0)return $"Hold H  Sell ${DeckDisplay.Estimate(h)+board.CargoValue(false)+board.CargoValue(true)}     Let go to stop";
            return Time.unscaledTime<cancelledUntil?"Sale stopped     Hold H  Try again":$"Hold H  Sell ${DeckDisplay.Estimate(h)+board.CargoValue(false)+board.CargoValue(true)}, end day     M  Cast off";
        }
    }
}

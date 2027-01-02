using System.Linq;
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
            layout.Begin(w,h);GlassHud(w,h);junkOffer=danceOffer=lidOffer=false;boxOffer=-1;
            Keys.Lend(null);                // Nothing is offered until a prompt is drawn below.
            var fish=latest.Fishing;
            int rail=fish.Owned(Me);
            var rod=fish.At(rail);
            bool focus=rail>=0 && (rod.Phase==RodPhase.Dip || rod.Phase==RodPhase.Fighting);
            bool pilot=self.Mode==Mode.Helm && latest.Pilot==Me;
            if(wheel)layout.Reserve(new Box(w/2-224,h/2-90,448,180));
            else if(clearing)layout.Reserve(new Box(w/2-RepairDial.Width/2,h/2-RepairDial.Height-34,RepairDial.Width,RepairDial.Height+134));
            else if(tuning)layout.Reserve(new Box(w/2-210,h/2-200,590,440));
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
            string dock=menu?null:TripHud(self,summary); // The Esc menu covers this corner.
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
                bool grab=false;                // E grabs the crewmate in front of them, so a rod or a fish is on R.
                if(target.Id!=0 && !rescue && free && PromptLine.OnUse(hint,out string second)!=null && second=="R") // second: the key that E would stand in for.
                    {grab=true;hint+="     "+GrabWords(target);}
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
                        // The first of two actions goes on E, so a second press takes a patch and doesn't stop the pump again.
                        if(self.Patch==0 && latest.Panel.Bare(water))hint=water.Pump==0 || Powered?hint+"     T  Take patch":"T  Take patch     "+hint;
                        else if(!Deck.Big)hint+="     E  Close hatch";
                    }
                    else if(pilot && net.IsServer && sim.Path!=null)hint="P  Take the wheel";
                    else if(pilot && steer=="" && Watch.HelmPrompt(latest.Anchored,latest.Throttle,Fishery.Flat(latest.Hull.Velocity).Length()) is var way && way!="")hint=way;
                    else if(pilot && steer=="" && risk.Enabled!=0 && alive==1)hint=risk.Auto!=0?"P  Stop holding course":"P  Hold course";
                    if(!sealing && water.Total==0 && water.Holes==0 && CanClear(self))hint="B  Clear intake";
                    if(dock!=null && (saleHeld>0 || !service && !sealing && !fish.Busy(Me)))
                    {
                        string catchWork=saleHeld>0?null:CatchWork(hint,fish.Hold); // What is left to do with the catch right here. It comes first, because E only does what is shown.
                        hint=catchWork==null?dock:catchWork+"     "+dock;if(saleHeld>0)progress=saleHeld/SaleSeconds;
                    }
                }
                if(!focus && !wheel)
                {
                    if(!pilot && self.Mode!=Mode.Ghost && !clearing && !tuning)
                    {
                        Solid(w/2-3,h/2-3,6,6,deep);
                        Solid(w/2-2,h/2-2,4,4,paper);
                    }
                    if(NetAboard && !rescue && !sealing)hint=NetHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=HaulHint(self,hint);
                    if((dock==null || saleHeld==0 && TunaNow?.Stage>TunaStage.None) && !rescue && !sealing)hint=TunaHint(self,SquidHint(self,hint));
                    if(dock==null && !rescue && !sealing)hint=HarpoonHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=GillHint(self,LineHint(self,hint));
                    if((dock==null || self.Mode==Mode.InPot) && !rescue && !sealing)hint=ShipHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=IceHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=TuneHint(self,hint);
                    if(dock==null && !rescue && !sealing)hint=JunkHint(self,hint);
                    if(self.Mode==Mode.Ski)hint=SkiHint(self,w);
                    TuneHud(w,h);hint=LookoutHint(self,hint);hint=TrailHint(self,hint,w);
                    if(!rescue && !sealing)hint=PelicanHint(self,KrakenHint(self,hint,ref progress));
                    if(sealing && !rescue)DrawRepairs(self,w,h);
                    int mine=fish.Owned(Me);        // Rod whose fish this player may hold, -1 for none.
                    // A held fish lies where the keys usually are, so they go under the hands. Drawn back for a throw, it is lower and leaves that place free.
                    bool under=mine>=0 && fish.At(mine).Phase==RodPhase.Held && windRail!=mine;
                    string lent=null;               // The key that E stands in for. At the wheel E always leaves it.
                    string shown=pilot || grab && hint.StartsWith("R  Pick up fish")?hint:PromptLine.OnUse(hint,out lent); // Beside the buyer's words there is no room to show the grab, but E still does it.
                    bool drawn=under?ActionHint(shown,progress,1-eyes.WorldToViewportPoint(eyes.transform.TransformPoint(new Vector3(0,-.3f,.55f))).y):ActionHint(shown,progress,AtTable?.84f:.66f);
                    if(!drawn)lent=null;
                    Keys.Lend(lent);
                    if(drawn && latest.Ice!=0)
                    {
                        boxRevision=fish.Hold.Revision;
                        for(int i=0;i<boxJobs.Length;i++)if(PromptLine.Offers(shown,"E",boxJobs[i].Words))boxOffer=i;
                        lidOffer=PromptLine.Offers(shown,"R",LidWords);
                    }
                    if(drawn && pilot && wheelSince<0 && hint==Watch.Steering) // Only a lesson that was really shown counts.
                    {
                        wheelSince=Time.unscaledTime;PlayerPrefs.SetInt(WheelPref,PlayerPrefs.GetInt(WheelPref,0)+1);
                    }
#if DEVELOPMENT_BUILD
                    if(groundsCrew!=null && drawn && hint==Plotter.OpenTable)
                        promptFrame=Time.frameCount;
#endif
                    if(!rescue && !sealing && free && dock==null)
                    {if(Powered && nearStation>=0)BoardHud(w,h);else WorkHud(self,w,h,lent=="B"?"E":"B");}
                }
                if(!wheel && !chartOpen && !summary)TutorialHud(w);
                if(NetAboard){NetHud(self,w,rescue,summary);HaulHud(w,summary);}
                LineHud(w,summary);SquidHud(w,summary);TunaHud(w,summary);GillHud(w,summary);
                if(!summary){if(Deck.Big)ShipHud(w,h);IceHud(w);}
                if(showGauges)DrawGauges(w,h);
                if(sonar)DrawSonar(w,h);
                if(!focus && !wheel && !chartOpen){Guidance(w,h);ViceHud(self,w,h);}
                if(!wheel && !chartOpen && !summary)GuideCard(w);
                // Fixed readouts and the live action claim their space before projected labels.
                DangerPins(self,swimmers);KrakenPins();BirdPins();JunkHud(w,h);
                if(showBuyer)PinWorld(Harbor.Berth.U()+Vector3.up*5,
                    Harbor.Speed(latest.Hull)<Harbor.DockLimit(DockSkill)?"Buyer":$"Buyer, below {Harbor.DockLimit(DockSkill):0.#} kn",honey);
                if(fish.Hold.Carrier==Me && fish.Hold.Pad<6)
                    PinWorld(display.Hull.World(Deck.Pad(fish.Hold.Pad)).U(),"Pad "+(fish.Hold.Pad+1),seaGlass);
                FishTip();
                OrderHud(w,h);if(!summary)HandHud(w,h,sonar);
                if(captions && Time.unscaledTime<captionEnd)
                    Tile(w-334,h-64,316,40,caption,seaGlass,DeckIcon.Speaker,18);
                else if(self.Protected>0 || Time.unscaledTime<rulesUntil)
                    Tile(w-334,h-64,316,40,self.Protected>0?$"Protected  {(self.Protected+49)/50}s":
                        (latest.Pranks==0?"Rescues only":"Crew pranks on")+"   ·   F1  Controls",seaGlass,DeckIcon.Check,17);
                if(!wheel)CrewNames();
            }
        }
        int pickFish=-1;                    // Rod whose fish on deck E would pick up now, -1 for none. FishingPrompt sets it.
        // Size and freshness over the fish this player looks at, or else the one E would pick up, or else those in their hands.
        void FishTip()
        {
            int n=pickFish;pickFish=-1;
            if(wheel)return;
            string words=view.Sights.Read(eyes.transform,out var at,out int grade,out bool aimed); // at: where they go. grade: picks the colour, see FishMark.
            bool pick=!aimed && n>=0;
            if(pick)
            {
                var r=latest.Fishing.At(n);var mark=latest.Fishing.Mark(r);
                words=mark.Label(latest.Fishing.Kind(r));grade=mark.Grade;
                at=display.Hull.World(r.Point).U()+Vector3.up*.17f;
            }
            if(words!=null)PinWorld(at,words,grade==0?seaGlass:grade==1?honey:signalRed,pick);
        }
        void CrewNames()
        {
            ulong target=SlapTarget();          // Crewmate who could be asked for rock paper scissors.
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id==0 || s.Id==Me || s.Mode==Mode.Ghost || Danger.Wet(s.Mode) || Vice.Get(s.Id).Away>0)continue; // Away: behind Madam Pearl's door.
                PinWorld(s.World(display.Hull).U()+Vector3.up*(s.Height+.14f),NameOf(s.Id)+(s.Protected>0?" · Safe":"")+SlapTag(s.Id,target),seaGlass,false);
            }
        }
        static bool LegToBuyer(Frame hull)=>Soundings.Leg(hull.Origin,Harbor.Berth);
        bool showBuyer;
        // The clock, the way home when it is time to go and, while Tab is held, the money. Returns the prompt for tying up or selling, or null.
        // summary: Tab is held.
        string TripHud(Sailor self,bool summary)
        {
            showBuyer=false;
            var h=latest.Fishing.Hold;
            if(board==null || latest.DayClock<=0)
            {
                if(summary)Tile(16,16,320,40,$"Practice   ·   {h.Total} {(h.Total==1?"line":"lines")} of fish   ·   {h.Slots}/6 stowed",seaGlass,DeckIcon.Box);
                return null;
            }
            var f=latest.Hull;
            int seconds=(latest.DayClock+49)/50;
            int eta=DeckDisplay.Eta(f); // Below 0 while she is not closing on the berth.
            float home=DeckDisplay.Home(f,Course.Planned(latest.Panel.Red!=0,latest.Sea,latest.Fishing.Hold.Total+board.LoadCount)); // Seconds the way home takes under engine.
            var to=Harbor.Offset(f);
            bool inside=Harbor.Inside(f);
            bool returning=board.Lines!=0 && (inside || eta>=0 && (to.Length()<=130 || seconds<=180));
            bool sentHome=Guided && GuideStep==TripStep.Home; // The first trip guide says to steer by these lines, however far out.
            bool urgent=seconds<=120 || home>=seconds;
            var accent=seconds<=30?signalRed:urgent||seconds<=180?honey:seaGlass;
            Tile(16,16,222,49,$"DAY {board.Last.Day}    {seconds/60:00}:{seconds%60:00}",accent,DeckIcon.Time,23);
            float y=71; // Top of the next line in this corner.
            bool hurry=!board.Tied && (seconds<=180 || urgent); // Time to go home.
            if(board.Lines!=0 && (returning || sentHome || summary || hurry))
            {
                int bearing=(Mathf.RoundToInt(Mathf.Atan2(to.X,to.Z)*Mathf.Rad2Deg)+360)%360;
                bool clear=!latest.Fishing.Port.Moving || LegToBuyer(f); // No land between the boat and the buyer.
                string way=DangerLines.WayHome(inside,Harbor.Speed(f),Harbor.DockLimit(DockSkill),to.Length(),bearing,eta<0?null:seconds-Mathf.CeilToInt(home),clear,hurry);
                if(way!=null){Tile(16,y,350,35,way,inside?honey:accent,DeckIcon.Home,19);y+=40;}
                showBuyer=!inside && clear && to.Length()<350;
            }
            if(board.Lines==0){Tile(16,112,306,36,"Look for diving gulls or use the chart",seaGlass,DeckIcon.Arrow,17);y=154;}
            if(summary) // Money and counts, only while Tab is held.
            {
                void Row(string text,Color tint,DeckIcon icon=DeckIcon.None){Tile(16,y,310,35,text,tint,icon,17);y+=40;}
                Row($"Banked ${board.Banked}    Owed ${board.Owed}",paper);
                if(board.Contract.Strict)Row($"Target: only {MenuWords.Fish(board.Contract.Fish).ToLowerInvariant()} counts",paper);
                Row($"Stored fish ${Harbor.Secured(h)+board.CargoValue(false)}",honey,DeckIcon.Box);
                Row($"Loose fish ${Harbor.Price(h.CurrentCents,false)+board.CargoValue(true)}, can be lost"+(latest.Fishing.Pending>0?$" · {latest.Fishing.Pending} pending":""),honey,DeckIcon.Fish);
                Row($"If you get home late ${Harbor.Secured(h,true)+board.CargoValue(false,true)}",paper);
                if(board.LoadCount>0)Row($"Net and pots {Prices.Say(board.Freight.Sum(b=>b.Count*Prices.Pack(b.Kind,board.Contract.List)))} fish",paper,DeckIcon.Box);
                Row($"Rod boxes {h.Slots}/{6-h.ReservedSlots}    In the tub {h.Count}/4",paper);
                if(h.NextGradeTicks>=0 && h.Stage==Pack.Filling && h.Count>0)Row($"Price drops in {(h.NextGradeTicks+49)/50}s",honey);
                if(!latest.Fishing.Port.Moving && h.FirstLanding>0 && h.Slots<6 && self.Mode!=Mode.Ghost)
                {
                    Vector3 d=latest.Fishing.Centre(2).U()-f.Origin.U(); // From the boat to the larger school.
                    Row($"Larger school  {d.magnitude:F0} m  {Mathf.Repeat(Mathf.Atan2(d.x,d.z)*Mathf.Rad2Deg,360):000}°",paper);
                }
            }
            if(board.Lines==0 || KrakenNow.Here || RaidNow.Busy || !inside || !Harbor.Safe(f,DockSkill))return null;
            if(!board.Tied)return "M  Tie up";
            string fish=TunaNow is {} t?TunaGuide.Sale(t.Stage):null; // What the sale does with a tuna that isn't packed.
            if(saleHeld>0)return $"Hold H  Sell ${DeckDisplay.Estimate(h)+board.CargoValue(false)+board.CargoValue(true)}{fish}     Let go to stop";
            return Time.unscaledTime<cancelledUntil?"Sale stopped     Hold H  Try again":$"Hold H  Sell ${DeckDisplay.Estimate(h)+board.CargoValue(false)+board.CargoValue(true)}{fish??", end day"}     M  Cast off";
        }
    }
}

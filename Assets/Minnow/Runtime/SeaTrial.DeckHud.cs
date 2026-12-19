using UnityEngine;
using UnityEngine.InputSystem;
using Box=Minnow.DeckLayout.Box;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        float cancelledUntil;
        void DeckHud(Sailor self,float w,float h)
        {
            if(Event.current.type!=EventType.Repaint)return;
            if(type==null)type=new GUIStyle(GUI.skin.label){fontStyle=FontStyle.Bold,
                alignment=TextAnchor.MiddleLeft,wordWrap=false,richText=false,clipping=TextClipping.Clip,padding=new RectOffset()};
            layout.Begin(w,h);
            var fish=latest.Fishing;
            int rail=fish.Owned(Me);
            var rod=fish.At(rail);
            bool focus=rail>=0 && (rod.Phase==RodPhase.Dip || rod.Phase==RodPhase.Fighting);
            bool pilot=self.Mode==Mode.Helm && latest.Pilot==Me;
            if(wheel)layout.Reserve(new Box(w/2-224,h/2-90,448,180));
            else layout.Reserve(new Box(w/2-25,h/2-25,50,50)); // 0.9.6 charge arc
            if(focus && !menu)
            {
                layout.Reserve(new Box(w/2-210,h-264,420,250));
                float offset=Mathf.Min(w*.225f,h*.34f);
                for(int d=-1;d<=1;d+=2) layout.Reserve(new Box(w/2+d*offset-30,h*.4f-39,60,78));
                // Also keep the requested enlarged right-side meter clear for the fishing update.
                layout.Reserve(new Box(w*.7f-110,h-286,220,278));
            }
            if(pilot && !menu)layout.Reserve(new Box(16,h-224,Mathf.Min(478,w*.39f),210));

            if(stats && !menu)layout.Reserve(new Box(16,250,430,312));
            bool summary=!menu && Keyboard.current!=null && Keyboard.current.tabKey.isPressed;
            int alive=DangerHud(self,w,h,out int swimmers);
            string dock=TripHud(self,summary);
            if(!menu)VoiceHud(w);
            if(!menu)
            {
                var target=Focus(self);
                bool rescue=CrewRules.Rescue(target);
                bool free=DeckDisplay.Free(self,fish,latest.Box.Owner,latest.Line.User);
                var station=Deck.Nearby(self.Pos,self.Mode,latest.Cargo);
                string hint=Watch.Prompt(self,latest.Hull,latest.Line,latest.Cargo,latest.Pilot,latest.Hatch!=0,latest.Ice!=0);
                if(latest.Box.Owner==Me)hint="G  Drop tote     LMB  Throw";
                else if(latest.Box.CanTake(self,latest.Cargo,latest.Line))
                    hint=station==Fixture.None?"E  Take cargo tote":hint+"     F  Take tote";
                if(pilot)hint="";
                if(station==Fixture.Chart && free)hint="";
                if(station==Fixture.Hatch && latest.Hatch!=0)hint="E  Close hatch";
                hint=CrewPrompt(self,hint);
                if(self.Mode!=Mode.Ghost)hint=FishingPrompt(self,w,h,hint);
                var risk=latest.Risk;var water=risk.Water;
                bool service=DeckDisplay.OfferService(self,free,rescue,risk,latest.Hatch!=0);
                bool sealing=free && !rescue && self.Patch!=0 && water.Open(Danger.Nearby(self.Pos)) && Danger.Nearby(self.Pos)!=0;
                float progress=-1;
                if(self.Mode==Mode.Ghost)
                {
                    int side=Danger.Nearby(self.Pos);
                    bool mark=side!=0 && water.Open(side) || latest.Box.Mode==ToteMode.Deck && V.DistanceSquared(self.Pos,latest.Box.Point)<2.25f;
                    hint=self.SignalTicks>0?$"Signal in {(self.SignalTicks+49)/50}s":mark?"T  Signal crew":"Ghost · Find a leak or loose tote";
                }
                else if(!focus && !rescue && !self.Holding && (self.Mode==Mode.Deck || pilot))
                {
                    if(sealing){hint="Hold Q+T  Seal seam";progress=self.Repair/(float)Danger.Seal;}
                    else if(service)
                    {
                        hint=water.Pump==0?"P  Start pump":"P  Stop pump";
                        hint+=self.Patch==0 && water.Holes!=0?"     T  Take patch":"     E  Close hatch";
                    }
                    else if(pilot && risk.Enabled!=0 && alive==1)hint=risk.Auto!=0?"P  Release course":"P  Hold heading";
                    if(dock!=null && (saleHeld>0 || !service && !sealing && !fish.Busy(Me)))
                    {hint=dock;if(saleHeld>0)progress=saleHeld/SaleSeconds;}
                }
                if(!focus && !wheel)
                {
                    if(!pilot && self.Mode!=Mode.Ghost)
                    {
                        Solid(w/2-3,h/2-3,6,6,deep);
                        Solid(w/2-2,h/2-2,4,4,paper);
                    }
                    ActionHint(hint,progress);
                    if(!rescue && !sealing && free && dock==null)WorkHud(self,w,h);
                }
                if(pilot)
                {
                    // Compact fallback for integrated main. 0.9.5 replaces just this call with DrawGauges.
                    PilotFallback(w,h);
                }
                // Fixed readouts and the live action claim their space before projected labels.
                DangerPins(self,swimmers);
                if(showBuyer)PinWorld(Harbor.Berth.U()+Vector3.up*5,$"Below {Harbor.DockLimit(DockSkill):F1} kn",honey);
                if(fish.Hold.Carrier==Me && fish.Hold.Slots<6)
                    PinWorld(display.Hull.World(Deck.Pad(fish.Hold.Slots)).U(),"Pad "+(fish.Hold.Slots+1),seaGlass);
                OrderHud(w,h);
                if(captions && Time.unscaledTime<captionEnd)
                    Tile(w-334,h-64,316,40,caption,seaGlass,Icon.Speaker,18);
                else if(self.Protected>0 || Time.unscaledTime<rulesUntil)
                    Tile(w-334,h-64,316,40,self.Protected>0?$"Protected  {(self.Protected+49)/50}s":
                        (latest.Pranks==0?"Rescues only":"Crew pranks on")+"   ·   F1  Controls",seaGlass,Icon.Check,17);
                if(!wheel)CrewNames();
            }
        }
        void PilotFallback(float w,float h)
        {
            var f=latest.Hull;
            float dir=Mathf.Repeat(Mathf.Round(f.Heading),360);
            var p=latest.Panel;
            string speed=Harbor.Inside(f)?DeckDisplay.SpeedText(f,DockSkill):$"{Harbor.Speed(f):F1} kn";
            string throttle=latest.Throttle<-.01f?"ASTERN":latest.Throttle>.01f?"AHEAD":"IDLE";
            Panel(new Box(16,h-105,380,47),$"{speed}    {dir:000}°     {throttle} {Mathf.Abs(latest.Throttle):P0}",seaGlass,Icon.None,0,20);
            string rudder=latest.Rudder<-.02f?"Port":latest.Rudder>.02f?"Starboard":"Midships";
            Panel(new Box(16,h-58,380,40),$"{rudder} {Mathf.Abs(latest.Rudder):P0}    Heat {p.Heat}%    C View    E Leave",p.Red!=0?signalRed:honey,Icon.None,0,17);
        }
        void CrewNames()
        {
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id==0 || s.Id==Me || s.Mode==Mode.Ghost || Danger.Wet(s.Mode))continue;
                PinWorld(s.World(display.Hull).U()+Vector3.up*(s.Height+.14f),NameOf(s.Id)+(s.Protected>0?" · Safe":""),seaGlass,false);
            }
        }
        bool showBuyer;
        string TripHud(Sailor self,bool summary)
        {
            showBuyer=false;
            var h=latest.Fishing.Hold;
            if(board==null || latest.DayClock<=0)
            {
                if(summary)Tile(16,16,320,40,$"Practice   ·   {h.Total} fish   ·   {h.Slots}/6 stowed",seaGlass,Icon.Box);
                return null;
            }
            var f=latest.Hull;
            int seconds=(latest.DayClock+49)/50;
            int eta=DeckDisplay.Eta(f,out float raw);
            var to=Harbor.Offset(f);
            bool inside=Harbor.Inside(f);
            bool returning=board.Lines!=0 && (inside || eta>=0 && (to.Length()<=130 || seconds<=180));
            bool urgent=seconds<=120 || raw>=seconds;
            var accent=seconds<=30?signalRed:urgent||seconds<=180?honey:seaGlass;
            Tile(16,16,222,49,$"DAY {board.Last.Day}    {seconds/60:00}:{seconds%60:00}",accent,Icon.Time,25);
            string reminder=seconds<=30?"Last call":seconds<=120?"Return now":raw>=seconds?"Little time":seconds<=180?"Plan return":null;
            if(board.Tied && seconds>30)reminder="Tied · Clock running";
            if(reminder!=null)Tile(16,71,255,34,reminder,accent,Icon.Alert,18);
            if(board.Lines==0)
            {
                Tile(16,112,306,36,"Leave lamps · Grounds 96 m N",seaGlass,Icon.Arrow,17);
                if(!summary)return null;
            }
            if(returning || summary || seconds<=180 || urgent)
            {
                float y=reminder!=null?111:71;
                if(board.Lines==0)y=154;
                int bearing=(Mathf.RoundToInt(Mathf.Atan2(to.X,to.Z)*Mathf.Rad2Deg)+360)%360;
                string limit=$"Below {Harbor.DockLimit(DockSkill):F1} kn";
                string route=inside?(Harbor.Safe(f,DockSkill)?"Inside berth":$"Slow · {limit}"):$"Buyer    {to.Length():F0} m    {bearing:000}°";
                Tile(16,y,274,35,route,accent,Icon.None,19);
                if(!inside)
                {
                    int spare=seconds-eta;
                    string time=eta<0?limit:$"Est. {eta/60:00}:{eta%60:00}    {Mathf.Abs(spare)} s "+(spare>=0?"spare":"late");
                    Tile(16,y+=40,274,35,time,accent,Icon.None,18);
                    showBuyer=!menu && to.Length()<350;
                }
                Tile(16,y+=40,294,35,$"Banked ${board.Banked}    Owed ${board.Owed}",paper,Icon.None,18);
                Tile(16,y+=40,294,35,$"Secured est. ${Harbor.Secured(h)} · Sell to count",honey,Icon.Box,17);
                if(summary || inside || h.Count>0 || latest.Fishing.Pending>0)
                {
                    Tile(16,y+=40,294,35,$"Loose ${Harbor.Price(h.CurrentCents,false)} at risk · {latest.Fishing.Pending} pending",honey,Icon.None,17);
                    Tile(16,y+=40,294,35,$"Late tow ${Harbor.Secured(h,true)} cash · No credit",paper,Icon.None,17);
                }
                if(summary)
                {
                    Tile(16,y+=40,294,35,$"{h.Slots}/6 boxes · {h.Count}/4 in tub",paper,Icon.None,17);
                    if(h.NextGradeTicks>=0 && h.Stage==Pack.Filling && h.Count>0)
                        Tile(16,y+=40,294,35,$"Next price drop in {(h.NextGradeTicks+49)/50}s",honey,Icon.None,17);
                    if(h.FirstLanding>0 && h.Slots<6 && self.Mode!=Mode.Ghost)
                    {
                        Vector3 d=latest.Fishing.Centre(2).U()-f.Origin.U();
                        Tile(16,y+40,294,35,$"Larger school   {d.magnitude:F0} m    {Mathf.Repeat(Mathf.Atan2(d.x,d.z)*Mathf.Rad2Deg,360):000}°",paper,Icon.None,17);
                    }
                }
            }
            if(board.Lines==0 || !inside || !Harbor.Safe(f,DockSkill))return null;
            if(!board.Tied)return "M  Tie up";
            if(saleHeld>0)return $"Hold H  Sell ${DeckDisplay.Estimate(h)} · Release to cancel";
            return Time.unscaledTime<cancelledUntil?"Sale cancelled · Hold H to retry":$"Hold H  Sell ${DeckDisplay.Estimate(h)} · End day     M  Cast off";
        }
    }
}

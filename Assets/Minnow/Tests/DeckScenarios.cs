using System;
using System.Numerics;
using Box=Minnow.DeckLayout.Box;
namespace Minnow
{
    public static partial class Scenarios
    {
        static void HudBounds()
        {
            var l=new DeckLayout();
            foreach(var res in new[]{(1280,720),(1920,1080),(2560,1440),(2560,1080)})
            foreach(var scale in new[]{.9f,1,1.24f})
            {
                float factor=DeckDisplay.Scale(res.Item1,res.Item2,scale);
                float w=res.Item1/factor,h=res.Item2/factor;
                l.Begin(w,h);
                l.Reserve(new Box(w/2-210,h-264,420,250));
                l.Reserve(DeckDisplay.Meter(w,h));
                l.Reserve(new Box(w/2-224,h/2-90,448,180));
                for(int i=0;i<3;i++)Check(l.Place(w/2-250,16+i*45,500,40,out _),"No alarm lane");
                for(int i=0;i<6;i++)Check(l.Place(w-314,16+i*39,298,34,out _),"Lost speaker");
                for(int i=0;i<5;i++)Check(l.Place(-600,h*2,242,33,out _),"Lost swimmer");
                for(int i=3;i<l.Count;i++)
                {
                    var p=l.At(i);
                    Check(p.X>=12 && p.Y>=12 && p.X+p.W<=w-11 && p.Y+p.H<=h-11,"Off screen");
                    for(int j=0;j<i;j++)Check(!p.Meets(l.At(j)),"Overlapping cards");
                }
            }
        }
        static void PanelIcons()
        {
            const int n=DeckGlyphs.Pixels;
            int Sample(byte[] mask,float x,float y)
            {
                int col=(int)((DeckGlyphs.Size/2+x)*n/DeckGlyphs.Size);
                int row=(int)((DeckGlyphs.Size/2+y)*n/DeckGlyphs.Size);
                return mask[(n-1-row)*n+col];
            }
            Check(DeckGlyphs.EndsInClock("DAY 3    04:30") && DeckGlyphs.EndsInClock("04:30"),"A day clock was not seen as one");
            foreach(var words in new[]{"Waiting for Nate to roll for $20  ·  12s","","4:30","-1:-5"})
                Check(!DeckGlyphs.EndsInClock(words),"Words were taken for a clock: "+words);
            for(int slot=1;slot<DeckGlyphs.Count;slot++)
            {
                var mask=DeckGlyphs.Raster(slot);
                Check(mask.Length==n*n && Array.IndexOf(mask,(byte)255)>=0,"Empty panel icon");
                for(int i=0;i<n;i++)
                    Check((mask[i]|mask[n*(n-1)+i]|mask[i*n]|mask[i*n+n-1])==0,"Clipped icon");
            }
            for(int d=0;d<8;d++)
            {
                float x=MathF.Sin(d*MathF.PI/4),y=-MathF.Cos(d*MathF.PI/4);
                var arrow=DeckGlyphs.Raster(DeckGlyphs.Slot(DeckIcon.Arrow,d));
                Check(Sample(arrow,2*x-8*y,2*y+8*x)>200 && Sample(arrow,-2*x-8*y,-2*y+8*x)==0,
                    "Wrong arrow bearing "+d);
            }
            var clock=DeckGlyphs.Raster(DeckGlyphs.Slot(DeckIcon.Time));
            Check(Sample(clock,0,-6)>200 && Sample(clock,4,3)>200 && Sample(clock,0,6)==0,"Clock hands");
            foreach(var res in new[]{(1280,720),(1920,1080),(2560,1440),(3440,1440),(3840,2160)})
            foreach(var pref in new[]{.9f,1f,1.24f})
            {
                float s=DeckDisplay.Scale(res.Item1,res.Item2,pref);
                float cx=(16+DeckGlyphs.Centre)*s,cy=(16+49*.5f)*s;
                for(int i=0;i<360;i++)
                {
                    float a=i*MathF.PI/180;
                    float px=MathF.Floor(cx+10*s*MathF.Cos(a))+.5f;
                    float py=MathF.Floor(cy+10*s*MathF.Sin(a))+.5f;
                    Check(px>20*s && px<(16+DeckGlyphs.TextLeft)*s && py>16*s && py<65*s,"Clock escaped panel");
                    Check(Sample(clock,(px-cx)/s,(py-cy)/s)>80,"Broken clock ring");
                }
            }
        }
        // Prompts split into keys and words, and the pictures of the keys.
        static void PromptPictures()
        {
            // A prompt written back as [key] and words, one bar between two actions.
            string Show(System.Collections.Generic.List<PromptPart> parts)=>string.Join("|",parts.ConvertAll(p=>
                (p.Before+" "+string.Concat(Array.ConvertAll(p.Keys,k=>"["+k+"]"))+" "+p.Words).Trim()));
            foreach(var (text,want) in new[]{("E  Take wheel","[E] Take wheel"),("LMB   Strike now","[LMB] Strike now"),("Hold LMB + RMB  Tip the pot","Hold [LMB][RMB] Tip the pot"),
                ("Hold Q+T  Seal seam","Hold [Q][T] Seal seam"),(Watch.Steering,"[W][A][S][D] Engine and steering|Hold [H] Horn|[E] Leave"),("Carry to pad 3     G  Put down","Carry to pad 3|[G] Put down"),
                ("The fish is back in the sea    R  Take rod again","The fish is back in the sea|[R] Take rod again"),("Rescues only   ·   F1  Controls","Rescues only|[F1] Controls"),("     F  Take tote","[F] Take tote"),
                ("Hands up    /    Grip gloves","Hands up|Grip gloves"),("A strong squall","A strong squall"),("LINE   Link lost","LINE   Link lost"),("",""),(null,"")})
                Check(Show(PromptLine.Read(text))==want,text+" gave "+Show(PromptLine.Read(text)));
            Check(Show(PromptLine.Middle("Full    E  Take wheel     Hold E  Grab Mate 1    RMB  Shove"))=="Full|[E] Take wheel|Hold [E] Grab Mate 1","two actions at most");
            Check(Show(PromptLine.Middle(Watch.Steering))=="[W][A][S][D] Engine and steering|Hold [H] Horn|[E] Leave","the lesson at the wheel lost an action");
            Check(PromptLine.HasKeys(PromptLine.Read("Wait    G  Put down")) && !PromptLine.HasKeys(PromptLine.Read("Heat 40% / Normal")),"which lines have keys");
            // An action counts as offered only if it is one of the two that are drawn, on that key.
            string chest="E  Add ice to this batch     R  Close ice chest",ice="Add ice to this batch"; // The prompt at the open chest, and its first action.
            Check(PromptLine.Offers(chest,"E",ice) && PromptLine.Offers(chest,"R","Close ice chest") && !PromptLine.Offers(chest,"R",ice) && !PromptLine.Offers("Hold H  Sell","E",ice) &&
                !PromptLine.Offers("LMB  Cast     G  Put down     "+chest,"E",ice) && !PromptLine.Offers(null,"E",ice),"what the prompt offers");
            // In the buyer's berth the chest's job and the way to sell fit side by side. dock: the buyer's words, before and after tying up.
            foreach(string dock in new[]{"M  Tie up","Hold H  Sell $225, end day     M  Cast off","Sale stopped     Hold H  Try again"})
            {
                string both="E  "+ice+"     "+dock;
                string fish=PromptLine.OnUse("R  Pick up fish     "+dock,out var pick); // The same for a loose fish. pick: the key that E stands in for.
                Check(PromptLine.Offers(both,"E",ice) && PromptLine.Middle(both).Exists(p=>p.Keys.Length>0 && p.Keys[0]==(dock[0]=='M'?"M":"H")) && pick=="R" && PromptLine.Offers(fish,"E","Pick up fish"),"in the berth: "+both);
            }
            // E stands in for the first key that may move, but only while nothing else in the prompt is on E.
            foreach(var (text,want,lent) in new[]{("R  Take rod 3","E  Take rod 3","R"),("LMB  Cast     B  Bait (Strip)","LMB  Cast     E  Bait (Strip)","B"),("Hold N  Scan ahead","Hold E  Scan ahead","N"),
                ("P  Start pump     T  Take patch","E  Start pump     T  Take patch","P"),("T  Take patch     P  Stop pump","E  Take patch     P  Stop pump","T"),("     F  Take tote","     E  Take tote","F"),
                ("Fish on! / R  Take rod","Fish on! / E  Take rod","R"),("E  Open ice chest     F  Take tote","E  Open ice chest     F  Take tote",null),("R  Take rod 3     Hold E  Grab Mate","R  Take rod 3     Hold E  Grab Mate",null),
                ("Carry to pad 3     G  Put down","Carry to pad 3     G  Put down",null),("LMB + RMB  Untangle     X  Cut the line","LMB + RMB  Untangle     X  Cut the line",null),("M  Tie up","M  Tie up",null),("Rig R  works","Rig R  works",null),("","",null),(null,null,null)})
                Check(PromptLine.OnUse(text,out var key)==want && key==lent,text+" gave "+PromptLine.OnUse(text,out _)+" for "+key);
            // How orange a spot is, from the middle of a picture in readout units, y down. It is the red byte less the blue one.
            int Orange(KeyShape shape,float x,float y)
            {
                int w=KeyArt.Wide(shape)*KeyArt.Scale,col=(int)((KeyArt.Wide(shape)*.5f+x)*KeyArt.Scale),row=(int)((KeyArt.High*.5f-y)*KeyArt.Scale);
                var image=KeyArt.Raster(shape);int at=(row*w+col)*4; // First byte of the pixel.
                return image[at+3]<250?-1:image[at]-image[at+2];
            }
            Check(Orange(KeyShape.Left,-5,-9)>150 && Orange(KeyShape.Left,5,-9)<60,"left button");
            Check(Orange(KeyShape.Right,5,-9)>150 && Orange(KeyShape.Right,-5,-9)<60,"right button");
            Check(Orange(KeyShape.Middle,0,-9)>150 && Orange(KeyShape.Middle,-7,-9)<60 && Orange(KeyShape.Middle,7,-9)<60,"wheel button");
            Check(Orange(KeyShape.Cap,0,-3)<60 && Orange(KeyShape.Cap,0,-19.9f)<0 && KeyArt.Raster(KeyShape.Cap)[3]==0,"key");
        }
        static void DangerWords()
        {
            var lines=new DangerLines();
            // The lines on screen, worst first, one bar between them.
            string Show(){string s="";for(int i=0;i<lines.Count;i++)s+=(i>0?"|":"")+lines.At(i).Text;return s;}
            lines.Add(DangerKind.Status,Urgency.Calm,"calm");lines.Add(DangerKind.Sharks,Urgency.Soon,"sharks");
            Check(Show()=="sharks|calm","urgent first");
            lines.Add(DangerKind.Ground,Urgency.Now,"ground");lines.Add(DangerKind.Overboard,Urgency.Now,"crew");lines.Add(DangerKind.Squall,Urgency.Soon,"squall");lines.Add(DangerKind.Swim,Urgency.Now,null);
            Check(Show()=="crew|ground","the worst two "+Show());
            // The one line for a hull with these holes, water in points out of 100, pump and seconds under.
            string Flood(int holes,int points,int pump,bool waiting=false,int under=0)
            {
                lines.Clear();lines.Flood(new Bilge{Holes=(byte)holes,Left=points*50,Pump=(byte)pump,Critical=(ushort)(under*50)},waiting);
                return Show();
            }
            foreach(var (got,want) in new[]{(Flood(0,0,0),""),(Flood(0,0,1),""),(Flood(3,20,0),"Flooding: start the pump, patch both sides"),(Flood(3,20,0,true),"Flooding: power the pump, patch both sides"),(Flood(1,20,0),"Flooding: start the pump"),(Flood(3,20,1),"Flooding: patch both sides"),(Flood(1,20,1),"Flooding: patch the left side"),
                (Flood(2,20,1),"Flooding: patch the right side"),(Flood(2,20,0,true),"Flooding: free power for the pump"),(Flood(0,20,0),"Water aboard: start the pump"),(Flood(0,20,1),"Pumping out the last water"),
                (Flood(3,100,0,false,2),"Sinking in 8s: start the pump, patch both sides"),(Flood(0,100,1,false,1),"Sinking in 9s: keep pumping")})Check(got==want,got+" instead of "+want);
            lines.Clear();lines.Add(DangerKind.Overboard,Urgency.Now,"crew");lines.Add(DangerKind.Ground,Urgency.Now,"ground");
            lines.Flood(new Bilge{Holes=1,Left=4000,Pump=1},false);
            Check(Show()=="Flooding: patch the left side|crew","a red leak is never hidden");
            string Squall(bool helm,bool safe,float knots,float turn,float seconds=20){lines.Clear();lines.Squall(seconds,helm,safe,knots,turn,1);return Show();}
            Check(Squall(true,false,9,-90)=="Squall in 20s: turn left or slow down" && Squall(true,false,9,90)=="Squall in 20s: turn right or slow down","which way to turn");
            Check(Squall(true,false,9,30)=="Squall in 20s: hold this course" && Squall(true,false,4,90)=="Squall in 20s: stay slow","helm is ready");
            Check(Squall(false,true,9,90)=="Squall in 20s: hold on" && PromptLine.HasKeys(PromptLine.Read(Squall(false,false,9,90))),"crew on deck");
            Check(Squall(false,false,9,90,8)!="" && lines.At(0).Level==Urgency.Now && Squall(false,true,9,90,8)!="" && lines.At(0).Level==Urgency.Soon,"red only while there is something to do");
            string Intake(bool open,bool busy,int left){lines.Clear();lines.Intake(open,busy,left);return Show();} // The weed line in each state.
            Check(Intake(false,false,3)=="Weed in the intake: open the hatch" && Intake(true,false,3)=="Weed in the intake: clear it at the hatch" &&
                Intake(true,true,3)=="Weed in the intake: 3 strands left" && Intake(true,true,1)=="Weed in the intake: one strand left","weed follows the work");
            lines.Clear();lines.Pelicans(12.2f,2,.3f);Check(Show()=="Pelicans after the catch: 13s, 2 stolen" && lines.At(0).Level==Urgency.Soon,"pelicans");
            string Depth(float under,float ahead){lines.Clear();lines.Depth(under,ahead);return Show();}
            Check(Depth(9,5)=="" && Depth(5,2)=="Shallow ahead: slow down" && Depth(5,.5f)=="Shore ahead: turn or stop" && Depth(2,2)=="Shallow: 2.0 m under the keel" && Depth(.5f,.5f)=="Very shallow: turn to deep water","depth");
            string Home(bool inside,float knots,int? spare,bool clear,bool hurry)=>DangerLines.WayHome(inside,knots,3,640,40,spare,clear,hurry);
            Check(Home(true,2.9f,9,true,true)==null && Home(true,4.12f,9,true,false)=="Slow down: 4.2 of 3 kn" && Home(true,3,9,true,false)=="Slow down: 3.1 of 3 kn","in the berth");
            Check(Home(false,8,39,true,true)=="Head home: 640 m   040°   39 s spare" && Home(false,8,-5,true,false)=="640 m   040°   5 s late" && Home(false,8,null,true,false)=="640 m   040°" &&
                Home(false,8,39,false,false)=="640 m   040°   land between","the way home");
        }
        static void ServicePriority()
        {
            var s=new Sailor{Mode=Mode.Deck,Id=1,Pos=Deck.Hatch};
            var r=Danger.Start(1,true);
            bool Offer(bool rescue,bool open,ulong owner)=>DeckDisplay.OfferService(s,DeckDisplay.Free(s,default,owner,0),rescue,r,open);
            Check(Offer(false,true,0) && !Offer(true,true,0) && !Offer(false,false,0) && !Offer(false,true,1),"Locker conflict");
            s.Pos=Deck.Pilot;
            Check(!Offer(false,true,0),"Stale service");
        }
        static void BuyerApproach()
        {
            for(int i=0;i<=4;i++)
            {
                float limit=Harbor.DockLimit(i);
                var low=Dock(0,(limit-.001f)/Harbor.MetresToKnots);
                var equal=Dock(0,limit/Harbor.MetresToKnots);
                var high=Dock(0,(limit+.001f)/Harbor.MetresToKnots);
                Check(Harbor.Safe(low,i) && DeckDisplay.SpeedText(low,i).StartsWith("<"),"False slow-down");
                // At rank zero the nearest m/s value maps just below 2.0. The next float maps above.
                if(i==0)Check(Harbor.Speed(equal)<limit && Harbor.Safe(equal,i) &&
                    !Harbor.Safe(Dock(0,BitConverter.Int32BitsToSingle(BitConverter.SingleToInt32Bits(equal.Velocity.X)+1)),i),"Adjacent floats");
                else Check(Harbor.Speed(equal)==limit && !Harbor.Safe(equal,i),"Strict limit");
                Check(!Harbor.Safe(high,i),"Above limit");
            }
            Check(DeckDisplay.Eta(Dock(96,-96f/28))==43 && 60-DeckDisplay.Eta(Dock(96,-96f/28))==17,"Dock allowance");
            Check(DeckDisplay.Eta(Dock(96,-96f/44.8f),out float raw)==60 && raw<60,"Rounding advanced the warning");
            Check(DeckDisplay.Eta(Dock(96,1))<0 && DeckDisplay.Eta(Dock(96,0))<0,"Invalid ETA");
            float cruise=Minnow.Course.Planned(false,0,0);
            Check(MathF.Abs(DeckDisplay.Home(Dock(1377,-.3f),cruise)-(1377/cruise+15))<.1f && DeckDisplay.Home(Dock(1377,-.3f),cruise)<19*60,"a slow drift home while hauling a net is no hurry");
            Check(DeckDisplay.Home(Dock(1377,1),cruise)==DeckDisplay.Home(Dock(1377),cruise) && DeckDisplay.Home(Dock(960,-9.6f),cruise)<116 && DeckDisplay.Home(Dock(),cruise)==0,"way home at speed");
            Check(Minnow.Course.Planned(true,0,0)<cruise && Minnow.Course.Planned(false,3,20)<cruise,"slower without power, in a sea or full");
        }
        static void CargoForecast()
        {
            using var old=new OldPrices();
            var book=new Company{Target=1200};
            book.Days.Add(new Receipt{Boxes=new[]{85000}});
            var t=new Trip();
            for(int k=0;k<4;k++)
            {
                t.Stand(0,0);t.Land();
                while(t.w.Fishing.Hold.Count<4)t.w.Fishing.Hold.Land();
                t.PackBox(0);t.w.Crew[0].Board(Deck.Pad(k));
                Check(t.Ask(0,FishAction.Stow,-1),"Stow estimate");
            }
            var h=t.w.Fishing.Hold;
            Check(DeckDisplay.Estimate(h)==400 && Harbor.Secured(h,true)==200 && book.Banked==850 && book.Owed==350,"Credit before sale");
            h.Land();
            Check(DeckDisplay.Estimate(h)==425 && Harbor.Secured(h)==400 && book.Owed==350,"Loose estimate");
        }
        static void SwimmerArrows()
        {
            var f=new Frame(Vector3.One,Quaternion.CreateFromAxisAngle(Vector3.UnitY,1.48f),default,default,default);
            foreach(int i in new[]{-1,1})
            {
                var person=f.World(new Vector3(12*i,0,-3));
                Check(DeckDisplay.Side(f,person)==(i<0?"left":"right"),"Hull side");
                Check(DeckDisplay.Arrow(i,0)!=DeckDisplay.Arrow(-i,0),"Viewer reversal");
            }
            Check(DeckDisplay.Arrow(0,-1)==4,"Behind camera");
        }
        static void TakeAudience()
        {
            var a=new Rod{Owner=1,Phase=RodPhase.Waiting};
            var b=new Rod{Owner=1,Phase=RodPhase.Dip};
            Check(DeckDisplay.OwnBite(1,a,b) && !DeckDisplay.OwnBite(2,a,b) && !DeckDisplay.OwnBite(1,b,b),"Audience or replay");
            b.Owner=2;
            Check(!DeckDisplay.OwnBite(2,a,b) && !DeckDisplay.OwnBite(1,a,b),"Grip transfer");
        }
        static void VoiceEnvelope()
        {
            Check(!DeckDisplay.AudibleRadio(true,true,1,3,1) && !DeckDisplay.AudibleRadio(true,false,0,3,1) &&
                !DeckDisplay.AudibleRadio(false,false,1,3,1),"Muted or local");
            var mix=new DeckMix();
            for(int i=0;i<200;i++)
            {
                float t=i*.01f;
                bool active=DeckDisplay.AudibleRadio(true,false,1,.6f,t) || DeckDisplay.AudibleRadio(true,false,1,1,t);
                mix.Step(.01f,.78f,false,0,false,active);
                if(i==45 || i==85)Check(Math.Abs(mix.RadioGain-.562f)<.001f,"Stacked reduction");
                if(i==102)Check(mix.RadioGain<.62f,"Release too fast");
            }
            Check(mix.RadioGain>.95f,"Duck stuck");
        }
        static void DieselAndHull()
        {
            var m=new DeckMix{Drive=.7f};
            float deck=m.BlockGain,pipe=m.ExhaustGain(.5f);
            Check(m.HullGain==1 && m.HullCutoff==18000 && m.ExhaustGain(1)>pipe,"Deck filter/load");
            m.Room=1;
            Check(m.HullGain>m.Outside && m.HullGain<1 && m.HullCutoff==1250,"Cabin impact path");
            Check(m.BlockGain>deck && m.ExhaustGain(.5f)<pipe,"Cabin machinery balance");
            m.Duck=1;
            Check(Math.Abs(m.RadioGain*m.HullGain-.3091f)<.001f,"Radio applied twice");
            m.Under=1;
            Check(m.HullCutoff==710 && m.HullGain<.15f,"Immersion");
            m=default;
            Check(m.Room==0 && m.HullGain==1 && m.RadioGain==1,"Stale filters");
        }
        static void SquallAudio()
        {
            var d=new DeckMix();
            var h=new DeckMix{Room=1};
            Check(d.WindHowl(0,1)+h.Roof(0)+h.Pane(0,1)==0,"Calm rain");
            Check(d.WindHowl(1,1)>h.WindHowl(1,1) && h.Roof(1)>d.Roof(1) &&
                h.Pane(1,1)>h.Pane(1,0) && h.BladeGain>d.BladeGain,"Storm perspective");
            float roof=h.Roof(1);
            h.Duck=1;
            Check(MathF.Abs(h.Roof(1)/roof-.562f)<.001f,"Double duck");
            h.Under=1;
            Check(h.Roof(1)+h.Pane(1,1)+h.BladeGain==0,"Submerged rain");
            foreach(int fps in new[]{15,30,50,60,144})
            {
                BladeMotion b=default;
                int count=0;
                for(int i=0;i<6*fps;i++)
                {
                    int tick=Math.Min(148,i*50/fps);
                    float x=.334f*(1-MathF.Cos(tick*2*MathF.PI/74));
                    int stroke=b.Observe(x,1f/fps);
                    if(stroke==0)continue;
                    Check(stroke==(count%2==0?1:-1),"Wrong stroke");
                    count++;
                }
                Check(count==4 && b.Observe(0,.02f)==0,"Parked or lost sweep");
                Check(b.Observe(.668f,.02f)==0 && b.Observe(0,.02f)==0 &&
                    b.Observe(.005f,.2f)==0,"Reset or gap");
            }
        }
        static void ResidentGulls()
        {
            var g=new GullCalls();
            Check(!g.Start(0,128,false) && !g.Start(10,128,false),"Cormorant called");
            Check(!g.Start(11,4,false) && g.Start(14,4,false) && g.Bird==2,"Single active gull");
            Check(!g.Start(80,127,true),"Overlapping voices");
            g.Silence();
            Check(g.Bird==-1 && !g.Start(81,127,false),"Stale call on re-entry");
            int used=0,heard=0,lastBird=-1,lastClip=-1;
            float last=81;
            for(int tick=0;tick<12600;tick++)
            {
                float now=81+tick*.1f;
                if(!g.Start(now,255,false))continue;
                Check(g.Bird>=0 && g.Bird<7 && g.Bird!=lastBird,"Wrong pivot or repeated bird");
                Check(lastClip!=(int)g.Clip && now-last>=1.19f,"Repeated clip or call burst");
                if(g.Clip==GullCalls.Take.Reply)Check(lastBird>=0 && now-last<3.3f,"Late answer");
                last=now;lastBird=g.Bird;lastClip=(int)g.Clip;
                used|=1<<lastClip;heard++;
            }
            Check(used==255 && heard>90 && heard<210,"Take coverage or cadence");
            Check(!g.Start(1500,0,false) && !g.Start(1600,3,false),"Replayed offshore call");
        }
        static void DeckLifecycle()
        {
            Check(!DeckDisplay.Continuous(0,1,1,1) && !DeckDisplay.Continuous(9,9,1,1) &&
                !DeckDisplay.Continuous(9,10,1,2) && !DeckDisplay.Continuous(9,50,1,1) && DeckDisplay.Continuous(9,11,1,1),"Historical events");
            var m=new DeckMix();
            for(int n=0;n<300;n++)m.Step(.02f,.6f,false,n>100?1:0,false,false);
            Check(Math.Abs(m.Pitch-1.276f)<.001f && m.Outside<.37f,"Cabin or load");
            m=default;
            Check(m.RadioGain==1 && m.Outside==1 && m.Drive==0,"Session reset");
        }
    }
}

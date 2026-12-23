using System;
using System.Linq;

namespace Minnow
{
    public static partial class Scenarios
    {
        // Keys trade places, every prompt follows them, and a saved map comes back the same.
        static void KeysTradePlaces()
        {
            var map=new KeyMap();
            string Plain(string key)=>key;                       // Writes a key by its own name.
            Func<string,bool> any=_=>true;                       // Every key exists on this keyboard.
            Check(!map.Changed && map.Say("E  Take helm",Plain)=="E  Take helm","standard keys");
            Check(map.Set("E","F") && map.For("E")=="F" && map.For("F")=="E","a taken key swaps");
            Check(map.Say("E  Take cargo tote     F  Take tote",Plain)=="F  Take cargo tote     E  Take tote","prompts swap once");
            Check(map.Set("E","LeftBracket") && map.For("E")=="LeftBracket" && map.For("F")=="E","a free key");
            var used=KeyMap.Rows.Select(r=>map.For(r.Name)).ToArray();
            Check(used.Distinct().Count()==used.Length,"no key does two jobs");
            Check(KeyMap.Load(map.Save(),any).Save()==map.Save(),"saved and read");
            Check(!KeyMap.Load("E=F;R=F",any).Changed && !KeyMap.Load("E=F",any).Changed && !KeyMap.Load("junk;=",any).Changed &&
                !KeyMap.Load("E=F;F=E",k=>k!="F").Changed && !KeyMap.Load(null,any).Changed,"damaged settings give the standard keys");
            Check(!map.Set("E","Escape") && !map.Set("E","F1") && !map.Set("E","Digit1") && !map.Set("E","Digit6") && !map.Set("E","None"),"menu keys stay put");
            Check(map.Set("E","E") && map.Set("F","F") && !map.Changed,"back to standard");
            map.Set("E","F");map.Set("E","G");map.Set("R","E");map.Clear();
            Check(!map.Changed && map.Save()=="","cleared");
            // Each row of texts: the prompt, and what it says once A, S, Q, H and Shift have moved.
            foreach(var (key,to) in new[]{("A","L"),("S","Semicolon"),("Q","Comma"),("H","Period"),("LeftShift","CapsLock")})Check(map.Set(key,to),key);
            foreach(var (text,want) in new[]{("A strong squall every day","A strong squall every day"),("W/S  Throttle     A/D  Rudder","W/Semicolon  Throttle     L/D  Rudder"),
                ("WASD  Move","W L Semicolon D  Move"),("Hold Q+T  Seal seam","Hold Comma+T  Seal seam"),("Hold H  Sell $125 · End day     M  Cast off","Hold Period  Sell $125 · End day     M  Cast off"),
                ("Shift + LMB  Slow","CapsLock + LMB  Slow"),("Q3 complete","Q3 complete"),("W and S set the engine, A and D steer.","W and Semicolon set the engine, L and D steer.")})
                Check(map.Say(text,Plain)==want,text+" gave "+map.Say(text,Plain));
            // A French keyboard with the standard keys: the letters are the ones printed on it.
            string French(string key)=>key=="W"?"Z":key=="A"?"Q":key=="Q"?"A":key;
            map.Clear();
            foreach(var (text,want) in new[]{("WASD  Move     Q  Brace","Z Q S D  Move     A  Brace"),("Tab  Trip summary     A strong squall","Tab  Trip summary     A strong squall")})
                Check(map.Say(text,French)==want,text+" gave "+map.Say(text,French));
            Check(map.Say("WASD  Move",Plain)=="WASD  Move","standard walking keys");
        }

        // The guide through a whole first day, step by step, on the same rules the game plays by.
        static void FirstTripSteps()
        {
            var t=new Trip();                                    // Two crew aboard with fish beside the boat.
            var p=new Payday(new Company(),_=>{},123);           // Their company.
            var away=Dock(200);                                  // The boat far from the buyer and from any fish.
            TripStep Now(Frame hull,int left=Harbor.DayTicks)=>FirstTrip.Step(p.Book,left,t.w.Fishing,hull);
            p.Join(Guid.NewGuid(),"Mate 1",1);
            Check(Now(Dock())==TripStep.Crew,"alone at the pier");
            p.Join(Guid.NewGuid(),"Mate 2",2);
            Check(Now(Dock())==TripStep.Sign,"two at the pier");
            Check(p.Depart(1,p.Book.Revision) && Now(away)==TripStep.Find,"out looking for fish");
            Check(Now(t.hull)==TripStep.Catch,"beside a school");
            t.Land();
            Check(Now(t.hull)==TripStep.Catch,"one fish iced, room for more");
            Check(Now(away,FirstTrip.HomeSeconds*50-1)==TripStep.Ice,"late, so close the box first");
            t.PackBox(0);
            Check(Now(t.hull)==TripStep.Ice,"carrying the box");
            t.w.Crew[0].Board(Deck.Pad(0));
            Check(t.Ask(0,FishAction.Stow,-1) && Now(t.hull)==TripStep.Catch,"box latched");
            Check(FirstTrip.Step(null,0,t.w.Fishing,t.hull)==TripStep.Done,"practice ends with a stowed box");
            Check(Now(away,FirstTrip.HomeSeconds*50-1)==TripStep.Home,"time to go home");
            // A boat against the quay is home, although it is too near land for a leg to be called clear.
            var quay=Harbor.Berth-System.Numerics.Vector3.UnitX*7;                    // In the berth, 7 m to its quay side.
            Check(!Soundings.Leg(quay,Harbor.Berth) && default(Course).Length(quay,out _,true),"no land on the way home from the berth");
            p.Observe(Dock(9));
            Check(Now(Dock())==TripStep.Sell,"between the lamps");
            Check(p.SetLines(1,p.Book.Generation,p.Book.Lines,Dock(),true) && Now(Dock())==TripStep.Sell,"tied up");
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),t.w.Fishing) && Now(Dock())==TripStep.Pay,"sold");
            Check(p.Pay(1,p.Book.Revision,new[]{0,0}) && Now(Dock())==TripStep.Done,"paid");
            // Every tip is short and names no key, whoever reads it and whatever their rod does.
            Check(FirstTrip.Titles.Length==(int)TripStep.Done,"titles");
            foreach(TripStep step in Enum.GetValues(typeof(TripStep)))foreach(bool pilot in new[]{true,false})
                for(int rod=-1;rod<=(int)RodPhase.Thrown;rod++)foreach(int loose in new[]{0,1})
                foreach(var hold in new[]{default,new CatchHold{Carrier=1},new CatchHold{Stage=Pack.Iced},new CatchHold{Stage=Pack.Closed}})foreach(bool mine in new[]{true,false})
                {
                    string tip=FirstTrip.Tip(step,pilot,pilot,rod<0?null:(RodPhase)rod,hold,loose>0,loose,false,mine);
                    Check(tip==null || tip.Split(' ').Length<=8 && !PromptLine.HasKeys(PromptLine.Read(tip)),"tip for "+step+": "+tip);
                }
            // step: the crew's. pilot: this player steers. rod: what theirs does. Someone always has the wheel.
            string Say(TripStep step,bool pilot,RodPhase? rod)=>FirstTrip.Tip(step,pilot,true,rod,default,false,0,false,false);
            foreach(var rod in new[]{RodPhase.Waiting,RodPhase.Dip,RodPhase.Fighting,RodPhase.Alongside})
                Check(FirstTrip.Own(TripStep.Ice,false,rod)==TripStep.Catch && FirstTrip.Own(TripStep.Ice,true,rod)==TripStep.Ice &&
                    FirstTrip.Own(TripStep.Home,false,rod)==TripStep.Home,"still fishing while a crewmate ices: "+rod);
            Check(FirstTrip.Own(TripStep.Ice,false,null)==TripStep.Ice && FirstTrip.Own(TripStep.Ice,false,RodPhase.Held)==TripStep.Ice,"hands free to ice");
            // learned: a step done on three trips. The tip for a player with a line out follows Catch, whatever they know about ice.
            bool Shown(TripStep learned)=>!new TripLessons{Marks=3<<2*(int)learned}.Known(FirstTrip.Own(TripStep.Ice,false,RodPhase.Waiting));
            Check(!Shown(TripStep.Catch) && Shown(TripStep.Ice),"a learned tip stays away, the other still shows");
            Check(Say(TripStep.Ice,false,RodPhase.Held).StartsWith("Put the fish") && Say(TripStep.Sell,true,null)!=null && Say(TripStep.Sell,false,null)==null,"only the skipper stops the boat");
            foreach(var step in new[]{TripStep.Crew,TripStep.Sign,TripStep.Pay})Check(FirstTrip.Advice(step,true,"Mate 1").Length>9 && FirstTrip.Advice(step,false,"Mate 1").Length>9,"advice for "+step);
            // open: the lid is up. loose: fish on the deck. count: fish in the box.
            string Ice(bool open,int loose,byte count=0)=>FirstTrip.Tip(TripStep.Ice,false,true,null,new CatchHold{Count=count},open,loose,false,false);
            Check(Ice(true,1,4).StartsWith("Add ice") && Ice(true,1,3).StartsWith("Pick up"),"a full box takes no fifth fish");
            Check(Ice(false,0).StartsWith("Open the ice chest") && Ice(true,0).StartsWith("Add ice") && Ice(false,1).StartsWith("Pick up"),"no fish to pick up, so see to the chest");
        }
        // A new company's first day with one box of four fish, looked at after every action, counts each step once.
        static void TipsRetire()
        {
            var t=new Trip();
            var p=new Payday(new Company(),_=>{},123);
            var away=Dock(200);                                  // Far from the buyer and from any fish.
            var l=new TripLessons();
            int trial=1;                                         // Goes up as in the game, when the company departs and when it sells.
            void See(Frame hull,int left=Harbor.DayTicks)=>l.See(FirstTrip.Step(p.Book,left,t.w.Fishing,hull),trial,p.Book,t.w.Fishing.Hold);
            p.Join(Guid.NewGuid(),"Mate 1",1);See(Dock());
            p.Join(Guid.NewGuid(),"Mate 2",2);See(Dock());
            Check(p.Depart(1,p.Book.Revision),"depart");trial++;See(away);
            for(int i=0;i<4;i++)
            {
                See(t.hull);t.Hook();See(t.hull);t.Reel(0);
                Check(t.Ask(0,FishAction.Lift),"lift");See(t.hull);
                t.Secure(0);See(t.hull);
                Check(l.Times(TripStep.Catch)==1 && l.Times(TripStep.Ice)==0,"fish "+(i+1));
            }
            t.PackBox(0);See(t.hull);Check(l.Times(TripStep.Ice)==0,"box not latched yet");
            t.w.Crew[0].Board(Deck.Pad(0));Check(t.Ask(0,FishAction.Stow,-1),"latch");See(t.hull);
            Check(l.Times(TripStep.Ice)==1,"box latched");
            int before=l.Marks;
            for(int i=0;i<5;i++){See(away);See(t.hull);}
            Check(l.Marks==before,"drifting along the edge of a school");
            See(away,FirstTrip.HomeSeconds*50-1);
            p.Observe(Dock(9));See(Dock());
            Check(p.SetLines(1,p.Book.Generation,p.Book.Lines,Dock(),true),"tie up");See(Dock());
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),t.w.Fishing),"sell");trial++;See(Dock());
            Check(p.Pay(1,p.Book.Revision,new[]{0,0}),"pay");See(Dock());
            for(var step=TripStep.Crew;step<TripStep.Done;step++)Check(l.Times(step)==1 && !l.Known(step),step+" counted "+l.Times(step));

            // Practice: each new trial is a new trip, and the third box is enough.
            l=new TripLessons();
            for(trial=1;trial<=5;trial++)
            {
                l.See(TripStep.Find,trial,null,default);l.See(TripStep.Catch,trial,null,default);l.See(TripStep.Ice,trial,null,default);l.See(TripStep.Done,trial,null,new CatchHold{Slots=1});
                Check(l.Times(TripStep.Find)==Math.Min(trial,3) && l.Known(TripStep.Ice)==trial>=3 && l.Known(TripStep.Done)==trial>=3 && l.Times(TripStep.Home)==0,"practice "+trial);
            }
            // A restart, a sinking or another company finishes nothing.
            var a=Company.Trial();var b=Company.Trial();
            int Marks(TripStep from,TripStep to,Company next,int trials,int commits)
            {
                l=new TripLessons();a.Generation=b.Generation=5;
                l.See(from,1,a,default);next.Generation+=commits;l.See(to,1+trials,next,default);
                return l.Marks;
            }
            Check(Marks(TripStep.Sell,TripStep.Pay,a,1,1)!=0 && Marks(TripStep.Sign,TripStep.Catch,a,1,1)!=0,"the two that carry on");
            Check(Marks(TripStep.Sign,TripStep.Catch,a,1,1)!=0 && l.Times(TripStep.Sign)==1 && l.Times(TripStep.Find)==1 && l.Times(TripStep.Catch)==0,"a trip that starts beside a school");
            Check(Marks(TripStep.Find,TripStep.Catch,a,1,1)==0 && Marks(TripStep.Sell,TripStep.Pay,a,1,0)==0 && Marks(TripStep.Catch,TripStep.Pay,a,1,1)==0 && Marks(TripStep.Catch,TripStep.Pay,a,0,0)==0,"restart and sinking");
            Check(Marks(TripStep.Find,TripStep.Sell,a,0,0)==0 && Marks(TripStep.Catch,TripStep.Sell,a,0,0)==0 && Marks(TripStep.Home,TripStep.Sell,a,0,0)!=0,"home without a fish");
            Check(Marks(TripStep.Sell,TripStep.Pay,b,1,1)==0 && Marks(TripStep.Sign,TripStep.Find,b,0,0)==0,"another company");
        }
    }
}

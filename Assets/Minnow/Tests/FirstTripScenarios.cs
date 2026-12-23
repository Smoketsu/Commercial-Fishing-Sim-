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
                {
                    string tip=FirstTrip.Tip(step,pilot,pilot,rod<0?null:(RodPhase)rod,default,loose>0,loose,pilot,pilot);
                    Check(tip==null || tip.Split(' ').Length<=8 && !PromptLine.HasKeys(PromptLine.Read(tip)),"tip for "+step+": "+tip);
                }
            foreach(var step in new[]{TripStep.Crew,TripStep.Sign,TripStep.Pay})Check(FirstTrip.Advice(step,true,"Mate 1").Length>9 && FirstTrip.Advice(step,false,"Mate 1").Length>9,"advice for "+step);
            // open: the lid is up. loose: fish on the deck. count: fish in the box.
            string Ice(bool open,int loose,byte count=0)=>FirstTrip.Tip(TripStep.Ice,false,true,null,new CatchHold{Count=count},open,loose,false,false);
            Check(Ice(true,1,4).StartsWith("Add ice") && Ice(true,1,3).StartsWith("Pick up"),"a full box takes no fifth fish");
            Check(Ice(false,0).StartsWith("Open the ice chest") && Ice(true,0).StartsWith("Add ice") && Ice(false,1).StartsWith("Pick up"),"no fish to pick up, so see to the chest");
            // A step done three times is learned. The others are not, and going back counts for nothing.
            int marks=0;
            for(int i=0;i<5;i++)
            {
                Check(FirstTrip.Learned(marks,TripStep.Catch)==Math.Min(i,FirstTrip.Lessons),"learned so far");
                foreach(var (from,to) in new[]{(TripStep.Find,TripStep.Find),(TripStep.Catch,TripStep.Find),(TripStep.Catch,TripStep.Ice),(TripStep.Ice,TripStep.Catch)})marks=FirstTrip.Mark(marks,from,to);
            }
            Check(FirstTrip.Learned(marks,TripStep.Ice)==3 && FirstTrip.Learned(marks,TripStep.Find)==0 && FirstTrip.Learned(marks,TripStep.Home)==0,"each step by itself");
        }
    }
}

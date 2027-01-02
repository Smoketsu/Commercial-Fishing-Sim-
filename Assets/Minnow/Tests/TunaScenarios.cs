using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Rod fishing for giant tuna: the slick, the bite, the chase, the harpoon, the bleeding and the ice. Only the hull is a stand-in for Unity's.
    public static partial class Scenarios
    {
        // A crew over a tuna ground with the gear aboard. Every script reads only what a guest is sent.
        sealed class TunaBoat
        {
            public readonly Watch W;
            public readonly TunaRig Rig;
            public readonly PathBoat Real;                    // Moves the boat with her own throttle and rudder. Null when Go does.
            public V At,Go;                                   // Where the boat is, and how she moves, world metres a second.
            public float Heading;                             // Degrees.
            public readonly Command[] Keys=new Command[6];
            public readonly int[] Walk=new int[6];            // Ticks each script still walks.
            public int Tick;
            public Action<TunaBoat> Script;                   // Runs before every tick when set.
            public Frame Hull=>Real!=null?Real.Hull:new Frame(At,System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitY,Heading*.017453293f),Go,V.Zero,At);
            public TunaState Seen=>TunaState.Read(TunaState.From(Rig,W,Hull,Tick,0).Write());
            public int Crew=>W.Crew.Count(s=>s.Id!=0);
            public TunaBoat(int crew,int seed=83)
            {
                W=new Watch();
                for(ulong id=1;id<=(ulong)crew;id++)W.Join(id);
                Check(W.FitTuna(true) && W.Fitted==RailKit.Tuna,"gear fits");
                W.EnableGrounds(seed);W.IceOpen=true;
                At=W.Grounds.Groups.First(g=>g.Species==TunaGround.Kind).Center+new V(8,.8f,0);
                Rig=new TunaRig(W);for(int i=0;i<6;i++)Stand(i,new V(0,0,-2+.5f*i));Run(1);
            }
            // One player on a boat that steers herself.
            public TunaBoat(PathBoat real)
            {
                Real=real;W=real.W;Check(W.FitTuna(true),"gear fits");W.EnableGrounds(83);W.IceOpen=true;Rig=new TunaRig(W);Stand(0,new V(0,0,-2));
            }
            public void Run(int ticks)
            {
                while(ticks-->0)
                {
                    Tick++;Script?.Invoke(this);
                    for(int i=0;i<6;i++)Keys[i].Seq=Tick;
                    if(Real!=null){Real.Keys=Keys[0];Real.Step();At=Real.Hull.Origin;}
                    else {At+=Go*Motor.Dt;W.Tick(Keys,Hull,Hull,sea);}
                    Rig.Step(Hull,Keys,sea);
                }
            }
            public void Until(Func<bool> done,int limit,string what){for(int i=0;i<limit && !done();i++)Run(1);Check(done(),what);}
            public void Stand(int slot,V at){W.Crew[slot].Board(at);Keys[slot]=default;}
            // One order, after a walk of two seconds to the place it is given from.
            public bool Do(int slot,TunaAct act,V at,int n=-1)
            {
                if(Fishery.Flat(W.Crew[slot].Pos-at).Length()>.2f){Stand(slot,at);Walk[slot]=100;return false;}
                return Rig.Request((ulong)slot+1,act,n);
            }
            // One press of a button this tick, let go the next.
            public void Press(int slot,Buttons b)=>Keys[slot].Keys=Keys[slot].Keys==0?b:0;
            // Baits both rods and builds the slick until a tuna is on.
            public void Hook()
            {
                foreach(int n in new[]{TunaRig.First,TunaRig.Second}){Stand(0,Deck.Casting(n));Check(Rig.Request(1,TunaAct.Bait,n),"bait "+n);}
                Stand(0,TunaRig.TubFeet);
                Until(()=>{if(Tick%80==0)Rig.Request(1,TunaAct.Chunk,-1);return Rig.Hooked!=null;},12000,"a bite");
            }
        }
        // Everything a crew does, by who is free. Slot 0 has the wheel and the bait. chase: she follows the fish.
        static Action<TunaBoat> TunaCrew(bool chase=true)
        {
            var last=new Buttons[6];                          // Button of each one's last pull on the rope, so their arms take turns.
            return b=>
            {
                var s=b.Seen;int crew=b.Crew,angler=crew-1,hand=crew>2?1:0; // The one on the rod, and the one with the harpoon.
                for(int i=0;i<crew;i++)if(b.Walk[i]>0)b.Walk[i]--;
                bool Free(int i)=>b.Walk[i]==0;
                b.Go=V.Zero;
                V rail=TunaRig.Held(s.Socket);rail=new V(MathF.Sign(rail.X)*1.88f,0,rail.Z); // Beside the fish.
                switch(s.Stage)
                {
                    case TunaStage.None:
                        if(s.Landed>=TunaRig.Limit)return;
                        for(int k=0;k<2;k++)if(s.Use[k]==RodUse.Ready){if(Free(angler))b.Do(angler,TunaAct.Bait,Deck.Casting(k==0?TunaRig.First:TunaRig.Second),k==0?TunaRig.First:TunaRig.Second);if(crew==1)return;break;}
                        if(Free(0) && b.Tick%80==0)b.Do(0,TunaAct.Chunk,TunaRig.TubFeet);
                        return;
                    case TunaStage.Fight:case TunaStage.Circle:
                        int other=1-s.Corner;
                        if(s.Use[other]==RodUse.Soak && s.Stage==TunaStage.Fight){if(Free(angler))b.Do(angler,TunaAct.Clear,Deck.Casting(other==0?TunaRig.First:TunaRig.Second),other==0?TunaRig.First:TunaRig.Second);return;}
                        if(chase && s.Stage==TunaStage.Fight)
                        {
                            // The captain keeps the fish off the rod's side of the bow and closes in at 7 knots.
                            V to=Fishery.Flat(s.At-b.At);float far=to.Length(),side=s.Corner==0?-1:1;
                            float want=MathF.Atan2(to.X,to.Z)*57.29578f-side*40,turn=((want-b.Heading)%360+540)%360-180;
                            b.Heading+=Math.Clamp(turn,-.3f,.3f);  // 15 degrees a second.
                            if(far>18)b.Go=new V(MathF.Sin(b.Heading*.017453293f),0,MathF.Cos(b.Heading*.017453293f))*3.6f;
                        }
                        if(!s.Winds(angler)){b.Keys[angler]=default;if(Free(angler))b.Do(angler,TunaAct.Rod,Deck.Casting(s.Socket),s.Socket);return;}
                        if(b.Tick%12<2)
                        {
                            if(s.Stage==TunaStage.Circle){if(s.Lifting || b.Keys[angler].Keys!=0)b.Press(angler,Buttons.Reel);}
                            else if(s.Running && !s.Light && s.Strain>1 || !s.Running && s.Light || s.Running && s.Light && s.Strength<.7f)b.Press(angler,Buttons.Ease);
                            else if(!s.Running || s.Loose)b.Press(angler,Buttons.Reel);
                            else b.Keys[angler].Keys=0;
                        }
                        else b.Keys[angler].Keys=0;
                        return;
                    case TunaStage.Side:
                        if(crew==1 && s.Winds(0)){b.Rig.Request(1,TunaAct.Rod,s.Socket);return;}
                        if(s.Harpooner!=hand+1){if(Free(hand))b.Do(hand,TunaAct.Harpoon,TunaRig.RackFeet);return;}
                        if(Fishery.Flat(b.W.Crew[hand].Pos-rail).Length()>.2f){b.Stand(hand,rail);b.Walk[hand]=100;return;}
                        V d=TunaRig.Shoulder(s.At)-(rail+V.UnitY*SortTable.Eye);d=V.Normalize(d);
                        b.Keys[hand].Yaw=MathF.Atan2(d.X,d.Z)*57.29578f;b.Keys[hand].Pitch=MathF.Asin(-d.Y)*57.29578f;
                        if(Free(hand) && !s.Flying)b.Press(hand,Buttons.Reel);
                        return;
                    case TunaStage.Dart:if(Free(hand))b.Do(hand,TunaAct.Gaff,rail);return;
                    case TunaStage.Gaffed:
                        int roper=crew==1?0:angler==hand?0:angler;
                        if(Free(roper))b.Do(roper,TunaAct.Rope,rail);return;
                    case TunaStage.Roped:
                        if(!s.Cut){if(Free(hand))b.Do(hand,TunaAct.Bleed,rail);return;}
                        if(s.Bled<1){if(crew>1)b.Go=new V(0,0,1.5f);return;} // The captain tows at 3 knots.
                        for(int i=0;i<crew;i++)
                        {
                            if(!s.Hauls(i)){if(Free(i))b.Do(i,TunaAct.Haul,TunaRig.Gate);continue;}
                            if((b.Tick+4*i)%16==0)b.Keys[i].Keys=last[i]=last[i]==Buttons.Reel?Buttons.Ease:Buttons.Reel;else if((b.Tick+4*i)%16==2)b.Keys[i].Keys=0;
                        }
                        return;
                    case TunaStage.Deck:
                        for(int i=0;i<crew;i++)
                        {
                            b.Keys[i]=default;
                            if(!Free(i))continue;
                            if(s.Guts<TunaRig.Cuts){if(i==0)b.Do(i,TunaAct.Gut,TunaRig.Bed);}
                            else if(s.HasIce(i))b.Do(i,TunaAct.Pack,TunaRig.Bed);
                            else b.Do(i,TunaAct.TakeIce,ChestFeet);
                        }
                        return;
                }
            };
        }

        // The grounds: deep, open, on the way out, and the same number of fish every day.
        static void TunaGrounds()
        {
            Check((byte)TunaGround.Kind==(byte)MarketFish.Tuna,"one number for tuna");
            foreach(var g in TunaGround.All)
            {
                for(int a=0;a<360;a+=15)for(int r=0;r<=150;r+=25)Check(Soundings.Depth(g.Point+Soundings.Unit(a)*r)>14,$"{g.Name} is open water {r} m off");
                Check(Inlet.Range(g.Point,Harbor.Berth)<650,g.Name+" is near enough for a day");
            }
            var day=new Population(9).WithTuna();
            Check(day.Groups.Count(s=>s.Species==TunaGround.Kind)==TunaGround.All.Length,"a school on each");
            var w=new Watch();Check(w.FitSquid(true) && !w.FitTuna(true),"one kit at a time");w.FitSquid(false);Check(w.FitTuna(true) && !w.FitLine(true) && !w.FitNet(true),"the other way round");
        }

        // Slick, baits and the bite.
        static void TunaSlick()
        {
            var b=new TunaBoat(2);
            Check(!b.Rig.Request(1,TunaAct.Chunk,-1),"not away from the tub");
            b.Stand(0,TunaRig.TubFeet);Check(b.Rig.Request(1,TunaAct.Chunk,-1),"a throw");
            float one=b.Rig.Slick;Check(!b.Rig.Request(1,TunaAct.Chunk,-1) && b.Rig.Slick==one,"a second handful at once is wasted");
            for(int i=0;i<40;i++){b.Run(TunaRig.ChunkGap);b.Rig.Request(1,TunaAct.Chunk,-1);}
            Check(b.Rig.Slick>.95f && b.Rig.Hooked==null,"a good slick, and no bite without a bait");
            b.Go=new V(0,0,3);b.Run(300);Check(b.Rig.Slick<.5f,"under way she leaves it behind");
            b.Go=V.Zero;b.Hook();
            Check(b.Rig.Hooked.Stage==TunaStage.Fight && b.Rig.At(b.Rig.Hooked.Rod).Use==RodUse.Fish && b.W.Grounds.Groups.Sum(g=>g.Species==TunaGround.Kind?g.Available:0)==14,"one fish, claimed once");
        }

        // The ways to lose a fish: a tight drag wound against the run, a line under the hull, a crossed line, and an empty reel.
        static void TunaLost()
        {
            TunaBoat On(bool clear=true)
            {
                var b=new TunaBoat(2);b.Hook();int other=b.Rig.Hooked.Rod==TunaRig.First?TunaRig.Second:TunaRig.First;
                if(clear){b.Stand(1,Deck.Casting(other));Check(b.Rig.Request(2,TunaAct.Clear,other),"cleared");}
                b.Stand(1,Deck.Casting(b.Rig.Hooked.Rod));Check(b.Rig.Request(2,TunaAct.Rod,b.Rig.Hooked.Rod),"take the rod");
                return b;
            }
            // Hands up for a catch take no rod until they are lowered. The game lowers them when E is pressed.
            var up=new TunaBoat(2);up.Hook();int rod=up.Rig.Hooked.Rod; // rod: socket of the rod with the fish.
            bool Hands(HandAction action,int seq)=>up.W.HandRequest(2,action,seq,up.W.Crew[1].Revision,-1,0,0,up.Hull); // seq: number of this order.
            up.Stand(1,Deck.Casting(rod));Check(Hands(HandAction.Raise,1) && !up.Rig.Request(2,TunaAct.Rod,rod),"no rod with raised hands");
            Check(Hands(HandAction.Cancel,2) && up.Rig.Request(2,TunaAct.Rod,rod),"the rod once they are down");
            var a=On();a.Until(()=>{if(a.Tick%12<2)a.Press(1,Buttons.Reel);return a.Rig.Lost>0;},TunaRig.HotRun,"winding against the first run parts the line");
            Check(a.Rig.Hooked==null && a.Seen.Use.Contains(RodUse.Rerig) && a.W.Grounds.Captured==0,"a new line, and the fish swims on");
            var c=On(clear:false);c.Rig.Hooked.Light=true;float before=0;
            c.Until(()=>{if(c.Rig.Hooked?.Since==TunaRig.CrossTicks)before=c.Rig.Hooked.Wear;return c.Rig.Lost>0 || c.Rig.Hooked.Since>TunaRig.CrossTicks+300;},3000,"wait");
            Check(c.Rig.Lost>0 || c.Rig.Hooked.Wear>before+.15f,"the other line saws at it");
            var d=On();d.Rig.Hooked.Light=true;d.Run(200);float wear=d.Rig.Hooked.Wear;
            V away=Fishery.Flat(d.Rig.Hooked.At-d.At);d.Heading=MathF.Atan2(away.X,away.Z)*57.29578f;d.Run(100);
            Check(d.Seen.Crossed && d.Rig.Hooked.Wear>wear+.05f,"a fish dead ahead drags the line under the hull");
            var e=On();e.Until(()=>{if(e.Rig.Hooked!=null){e.Rig.Hooked.Light=true;e.Rig.Hooked.Run=Math.Max(2,e.Rig.Hooked.Run);e.Rig.Hooked.Wear=0;}return e.Rig.Lost>0;},9000,"nobody follows, so the reel runs empty");
        }

        // The harpoon needs aim, two people tie it faster than one, and what is done to it afterwards decides the price.
        static void TunaSide()
        {
            TunaBoat Up(int crew){var b=new TunaBoat(crew);b.Hook();var f=b.Rig.Hooked;f.Stage=TunaStage.Side;f.Timer=TunaRig.SideTicks;b.Run(1);return b;}
            var a=Up(2);a.Stand(0,TunaRig.RackFeet);Check(a.Rig.Request(1,TunaAct.Harpoon,-1),"take it");
            float side=a.Rig.Hooked.Rod==TunaRig.First?-1:1;V rail=new V(side*1.88f,0,TunaRig.Held(a.Rig.Hooked.Rod).Z);
            a.Stand(0,rail);a.Keys[0].Yaw=side*90;a.Keys[0].Pitch=5;a.Keys[0].Keys=Buttons.Reel;a.Run(1);
            Check(a.Rig.Throws==1 && a.Rig.Hits==0 && a.Rig.Flight>0,"over its back");
            // A guest sees the fish late. A throw at what they saw half a second ago counts, wherever it swims and however she leans. One at two seconds ago does not.
            foreach(int n in new[]{TunaRig.First,TunaRig.Second})foreach(float lean in new[]{-.15f,0,.15f})for(int tick=0;tick<900;tick+=7)
            {
                var hull=new Frame(new V(0,.8f,0),System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitZ,lean),V.Zero,V.Zero,V.Zero); // Leans by lean radians.
                V At(int ago)=>TunaRig.Alongside(n,tick-ago,hull,sea);
                V eye=new V((n==TunaRig.First?-1:1)*1.88f,SortTable.Eye,-3);
                V Look(int ago)=>V.Normalize(TunaRig.Shoulder(At(ago))-eye);
                var places=Enumerable.Range(0,TunaRig.Behind+1).Select(At).ToArray();
                Check(TunaRig.Miss(places,eye,Look(0))<.01f && TunaRig.Miss(places,eye,Look(25))<.01f,"a throw at the fish on screen");
                if(MathF.Cos((tick-50)*.014f)>.9f)Check(TunaRig.Miss(places,eye,Look(100))>TunaRig.Aim,"long gone");
                Check(MathF.Abs(hull.World(At(0)).Y+TunaRig.Under)<.01f,"at the surface");
            }
            // Away from the rail or crouched, a throw does nothing.
            foreach(bool low in new[]{false,true})
            {
                var d=Up(1);d.Stand(0,TunaRig.RackFeet);Check(d.Rig.Request(1,TunaAct.Harpoon,-1),"take it");
                d.Stand(0,new V(rail.X*(low?1:.7f),0,rail.Z));if(low)d.W.Crew[0].Duck=1;
                d.Keys[0].Keys=Buttons.Reel|(low?Buttons.Duck:0);d.Run(1);Check(d.Rig.Throws==0 && d.Rig.Flight==0,"no throw into the bulwark");
            }
            // On the way in it stays above the sill.
            for(int i=0;i<=20;i++)
            {
                V middle=TunaRig.Slide(i*.05f,out float tilt);
                for(float t=-1.2f;t<=1.2f;t+=.05f)           // Along the fish, metres toward its nose.
                {
                    V p=middle-new V(0,MathF.Sin(tilt*.017453293f),MathF.Cos(tilt*.017453293f))*t;
                    Check(p.X==0 && (p.Z<-5.8f || p.Y>.1f),"clear of the posts and the sill");
                }
            }
            Check(!a.Rig.Request(2,TunaAct.Gaff,-1),"no gaff before the harpoon");
            a.Script=TunaCrew();a.Until(()=>a.Rig.Hits==1,TunaRig.SideTicks,"a hit");a.Script=null;
            a.Stand(0,rail);Check(a.Rig.Request(1,TunaAct.Gaff,-1) && !a.Rig.Request(1,TunaAct.Rope,-1),"the one with the gaff has no free hand");
            a.Stand(1,rail);Check(a.Rig.Request(2,TunaAct.Rope,-1),"a crewmate ropes it");
            var c=Up(1);c.Rig.Hooked.Stage=TunaStage.Dart;c.Stand(0,rail);Check(c.Rig.Request(1,TunaAct.Gaff,-1) && c.Rig.Request(1,TunaAct.Rope,-1),"alone, one does both");
            // Under way the gills wash out three times as fast. Not bled, it is a grade down.
            Check(c.Rig.Request(1,TunaAct.Bleed,-1),"cut");c.Run(100);float still=c.Rig.Hooked.Bled;c.Go=new V(0,0,1.5f);c.Run(100);
            Check(MathF.Abs((c.Rig.Hooked.Bled-still)/still-3)<.2f,"towed");
            // The screens of the host and a guest say it has bled out only when it has.
            float bled=c.Rig.Hooked.Bled;
            foreach(float share in new[]{.996f,.99999f,1f})
            {
                c.Rig.Hooked.Bled=share;var host=TunaState.From(c.Rig,c.W,c.Hull,1,1);var guest=TunaState.Read(host.Write());
                Check(host.Bled<1==share<1 && guest.Bled<1==share<1 && MathF.Abs(host.Bled-guest.Bled)<.001f,$"bled {share}: host {host.Bled}, guest {guest.Bled}");
            }
            c.Rig.Hooked.Bled=bled;
            c.Go=V.Zero;c.W.Fishing.Hold.Clock+=TunaRig.Grade;int air=c.Rig.Hooked.Air;c.Rig.Hooked.Pulls=c.Rig.Hooked.Need-1;
            c.Stand(0,TunaRig.Gate);Check(c.Rig.Request(1,TunaAct.Haul,-1),"rope");c.Run(1);c.Keys[0].Keys=0;c.Run(1);c.Keys[0].Keys=Buttons.Reel;c.Run(1);
            Check(c.Rig.Hooked.Stage==TunaStage.Deck && c.Rig.Hooked.Air==Math.Max(0,air-TunaRig.Grade),"aboard with blood in it");
        }

        // A whole day by scripts that read a guest's packets: every fish is in one place, the books take them, and nobody passes the limit.
        static void TunaDay()
        {
            foreach(int crew in new[]{1,2,4})
            {
                int total=0,fish=0,lost=0,first=0;            // Dollars, tuna and lost fish over the days, and ticks to the first one.
                const int days=5;
                for(int seed=1;seed<=days;seed++)
                {
                    var b=new TunaBoat(crew,seed*31);var hold=new CommercialHold(1,6);
                    b.Script=TunaCrew();
                    while(b.W.Fishing.Hold.Clock<14*60*50)    // 21 minutes less the run out and home.
                    {
                        b.Run(50);if(b.Rig.Landed==1 && b.Rig.Boxes==0)first+=b.Tick;
                        b.Rig.Stow(box=>hold.Transfer(1,hold.Revision,b.W.Fishing.Hold.Clock,0,box),false);
                    }
                    b.Rig.Stow(box=>hold.Transfer(1,hold.Revision,b.W.Fishing.Hold.Clock,0,box),true);
                    int now=hold.Batches(b.W.Fishing.Hold.Clock).Sum(x=>x.Cents)/100;
                    Check(b.Rig.Waiting==0 && hold.Aboard==b.Rig.Boxes && b.Rig.Boxes<=TunaRig.Limit && b.W.Fishing.Hold.ReservedSlots==b.Rig.Boxes &&
                        b.W.Grounds.Captured==b.Rig.Boxes,"all booked, within the limit");
                    total+=now;fish+=b.Rig.Boxes;lost+=b.Rig.Lost;
                }
                Console.WriteLine($"      crew of {crew}: {fish/(float)days:F1} tuna and ${total/days} a day, {lost/(float)days:F1} lost, a first one after {first/(float)days/3000:F1} min");
                Check(fish>0,"a crew of "+crew+" lands tuna");
                if(crew==4)Check(total/days>=600,"a practised crew of four makes the day the contracts count on");
            }
        }

        // What players read, and the packet.
        static void TunaWords()
        {
            var said=new HashSet<string>();
            foreach(int crew in new[]{1,4})
            {
                var b=new TunaBoat(crew);b.Script=TunaCrew();
                for(int i=0;i<30000;i++)
                {
                    b.Run(1);
                    if(i%7!=0)continue;
                    var s=b.Seen;
                    for(int k=0;k<crew;k++)
                    {
                        string words=TunaGuide.Find(b.W.Crew[k],s,k,0,b.W.IceOpen,crew==1,out var use,out _,out _,out int place);
                        if(words!=null)
                        {
                            said.Add(words);var parts=PromptLine.Read(words);
                            Check(parts.Count<=2 && parts.All(p=>p.Words.Split(' ').Length<=(p.Keys.Length>0?5:8)),"too long: "+words);
                            Check(!words.StartsWith("E  ") || use!=TunaAct.None,"E does something: "+words);
                            if(words.Contains("bait") && !words.Contains("Throw"))Check(TunaRig.IsRod(place),"at a rod");
                        }
                        foreach(bool pilot in new[]{false,true})
                        {
                            string step=TunaGuide.Step(s,k,pilot,Harbor.Speed(b.Hull),i%2==0);
                            said.Add(step);Check(step.Split(' ').Length<=8 && !PromptLine.HasKeys(PromptLine.Read(step)),"not a tip: "+step);
                        }
                    }
                }
                byte[] data=TunaState.From(b.Rig,b.W,b.Hull,5,6).Write();var back=TunaState.Read(data);
                Check(data.Length==TunaState.Bytes && back.Write().SequenceEqual(data) && back.Tick==5 && back.Sea==6,"a packet survives the trip");
            }
            // The other line wears the hooked one until the harpoon holds, so the tip asks to clear it that long.
            foreach(var stage in new[]{TunaStage.Fight,TunaStage.Circle,TunaStage.Side,TunaStage.Dart})
            {
                var s=new TunaState{Stage=stage,Corner=0};s.Use[1]=RodUse.Soak;
                string tip=TunaGuide.Step(s,0,false,0,false);
                Check(tip=="Clear the other line"==stage<TunaStage.Dart,stage+": "+tip);
            }
            // The orders at the fish come only where it is in view.
            foreach(float x in new[]{1.5f,1.88f})               // Metres from the middle of the boat: too far in, and at the rail.
            {
                var near=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(x,0,TunaRig.Held(TunaRig.Second).Z)};
                string words=TunaGuide.Find(near,new TunaState{Stage=TunaStage.Dart,Corner=1},0,0,false,true,out var use,out _,out _,out _);
                Check(x<1.8f?words=="Step up to the rail" && use==TunaAct.None:use==TunaAct.Gaff,$"{x} m out: {words}");
            }
            // A pole held at the rail passes over it, whoever holds it.
            foreach(float side in new[]{-1f,1f})foreach(int preset in new[]{0,1,2})foreach(float x in new[]{1.8f,1.88f})
            {
                V hand=new V(side*x,Deck.Eye(preset)-.2f,-3),to=new V(side*4.6f,-1,-2.25f); // The right hand below the eye, and the head of the fish.
                hand.Y+=TunaRig.Lift(hand,V.Normalize(to-hand),5);V aim=V.Normalize(to-hand);
                float over=hand.Y+aim.Y*(2.25f-x)/MathF.Abs(aim.X); // Its height above the rail, hull metres.
                Check(over>1.04f,$"eyes {Deck.Eye(preset)}, {x} m out: the pole is at {over:F2} m over the rail");
                Check(TunaRig.Lift(hand,new V(-side,0,0),1.2f)==0,"a pole that points inboard stays");
            }
            foreach(TunaStage stage in Enum.GetValues(typeof(TunaStage)))
            {
                bool lost=stage!=TunaStage.None && stage!=TunaStage.Deck; // A sale or the end of the day would lose this fish.
                string sale=TunaGuide.Warn(stage,true,60000),end=TunaGuide.Warn(stage,false,TunaGuide.Soon);
                string price=TunaGuide.Sale(stage);  // Words behind the price.
                Check(price!=null==(stage!=TunaStage.None) && ("Sell $480"+price).Split(' ').Length<=5 && price?.Contains("lose")==(stage==TunaStage.None?null:lost),"the sale says what happens to it: "+stage);
                Check(sale!=null==lost && end!=null==lost && (!lost || sale!=end),"warned before it is lost: "+stage);
                Check(TunaGuide.Warn(stage,false,TunaGuide.Soon+1)==null && TunaGuide.Warn(stage,false,0)==null,"no warning early or in practice: "+stage);
                if(lost)Check(sale.Split(' ').Length<=8 && end.Split(' ').Length<=8,"short warnings");
            }
            Check(said.Count>35,said.Count+" different lines");
            Check(TunaState.Read(null)==null && TunaState.Read(new byte[50])==null,"a cut packet is refused");
        }

        // Contracts, gear and the report for a tuna job.
        static void TunaContract()
        {
            Func<Installation,bool> none=x=>false,heron=x=>x==Installation.Heron;
            Contract[] All(Func<Installation,bool> owns)=>Enumerable.Range(0,400).SelectMany(n=>Contracts.Offers(new Guid(n,1,2,new byte[8]),3,4,600,owns)).ToArray();
            var offers=All(none).Where(o=>o.Fish==MarketFish.Tuna).ToArray();
            Check(offers.Length>0 && offers.All(o=>!o.Night && o.Region==RegionId.GullInlet && o.Threat==ThreatKind.None && o.Target<=2100*o.Days),"offered to Tin Minnow in Gull Inlet by day, "+offers.Length);
            Check(All(heron).All(o=>o.Fish!=MarketFish.Tuna),"not to the Blue Heron");
            Check(JobChart.Pick(offers[0]) is JobSpot spot && TunaGround.All.Any(g=>g.Name==spot.Name),"a ground on the chart");
            var trade=new Commercial();
            Check(trade.KitFor(MarketFish.Tuna,RailKit.Net)==RailKit.Tuna && trade.Fit(RailKit.Tuna)==RailKit.Tuna && Commercial.Permits(MarketFish.Tuna,none),"gear that comes with her");
        }
    }
}

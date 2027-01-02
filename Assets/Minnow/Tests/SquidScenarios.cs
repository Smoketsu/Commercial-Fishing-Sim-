using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Jigging for squid at night: the lamps, the lines, ink, sharks, and what the buyer pays. Only the hull is a stand-in for Unity's.
    public static partial class Scenarios
    {
        // A crew over a school with the jigging gear aboard. Crew 1 has the lamps, the others fish. Every script reads only what a guest is sent.
        sealed class SquidBoat
        {
            public readonly Watch W=new Watch();
            public readonly SquidRig Rig;
            public Frame Hull;
            public readonly Command[] Keys=new Command[6];
            public int Tick;
            public Action<SquidBoat> Script;                  // Runs before every tick when set.
            public SquidState Seen=>SquidState.Read(SquidState.From(Rig,W,Tick,0).Write());
            public SquidBoat(int crew,int seed=83,int ground=1)
            {
                for(ulong id=1;id<=(ulong)crew;id++)W.Join(id);
                Check(W.FitSquid(true) && W.Fitted==RailKit.Squid,"gear fits");
                W.EnableGrounds(seed);W.IceOpen=true;
                var school=W.Grounds.Groups.Where(g=>g.Species==SquidGround.Kind).ElementAt(ground);
                Hull=new Frame(school.Center+new V(8,.8f,0),System.Numerics.Quaternion.Identity,V.Zero,V.Zero,school.Center);
                Rig=new SquidRig(W);Run(1);
            }
            public void Run(int ticks)
            {
                while(ticks-->0)
                {
                    Tick++;
                    Script?.Invoke(this);
                    for(int i=0;i<6;i++)Keys[i].Seq=Tick;
                    W.Tick(Keys,Hull,Hull,sea);Rig.Step(Hull,Keys);
                }
            }
            public void Until(Func<bool> done,int limit,string what){for(int i=0;i<limit && !done();i++)Run(1);Check(done(),what);}
            public void Stand(int slot,V at,float yaw=0){W.Crew[slot].Board(at);Keys[slot]=new Command{Yaw=yaw,Pitch=20};W.Crew[slot].Yaw=yaw;}
            public bool Do(int slot,SquidAct act,int n=-1)=>Rig.Request((ulong)slot+1,act,n);
            public void TakeLine(int slot,int n){Stand(slot,Deck.Casting(n),n<3?-90:90);Check(Do(slot,SquidAct.Line,n),"take line "+n);}
            public void Lamps(int lit)                        // One lamp at a time, as a careful lamp hand does.
            {
                while(Rig.Lit!=lit){Check(Do(0,lit>Rig.Lit?SquidAct.LampUp:SquidAct.LampDown),"switch a lamp");Run(SquidRig.Startle+5);}
            }
        }
        // Works one line and its basket. slot: crew slot. n: socket. beat: ticks between pulls. careful: ducks when the squid come up.
        static Action<SquidBoat> Jigger(int slot,int n,int beat=20,bool careful=true)
        {
            int wait=0;bool left=false;                       // Ticks until the next pull or stroke, and whether the left button pulls next.
            return b=>
            {
                ref var k=ref b.Keys[slot];var s=b.Seen;var l=s.Lines[n]; // k: this player's input.
                float yaw=n<3?-90:90;
                k.Yaw=yaw;k.Keys=0;k.X=k.Z=0;
                if(s.Held[slot]>0)
                {
                    b.W.Crew[slot].Pos=ChestFeet;             // The walk is counted by the caller of the script.
                    b.Do(slot,s.Room>0?SquidAct.Ice:SquidAct.Drop);wait=150;return; // Three seconds each way.
                }
                if(wait>0 && l.Owner!=slot+1){wait--;return;}
                if(l.Owner!=slot+1)
                {
                    b.W.Crew[slot].Pos=Deck.Casting(n);
                    if(l.Tens>=2){b.Do(slot,SquidAct.Take,n);wait=150;return;}
                    if(s.Room>0)b.Do(slot,SquidAct.Line,n);
                    return;
                }
                if(careful && l.Phase==JigPhase.Rail)k.Keys|=Buttons.Duck;
                bool wet=(l.Phase==JigPhase.Down || l.Phase==JigPhase.Haul) && l.Depth>.5f;
                if(!wet && l.Tens>=2 && b.Do(slot,SquidAct.Take,n)){wait=150;return;}
                bool haul=l.Phase==JigPhase.Haul || l.Phase==JigPhase.Tangle || l.Phase==JigPhase.Down && (l.Squid>=5 || l.Depth>s.Deep+1.5f);
                if(haul)
                {
                    if(--wait>0)return;
                    wait=beat;left=l.Phase==JigPhase.Down || !left;k.Keys|=left?Buttons.Reel:Buttons.Ease;return;
                }
                if(l.Phase!=JigPhase.Down)return;
                if(l.Depth<s.Deep-.5f){k.Keys|=Buttons.Ease;return;}
                // A stroke every 1.6 seconds: up 14 degrees in four ticks, then slowly down.
                int beatNow=b.Tick%80;k.Pitch=beatNow<4?20-3.5f*(beatNow+1):Math.Min(20,6+.25f*(beatNow-4));
            };
        }
        // Gathers with four lamps, brings the squid up on two, gathers again when they thin out, and keeps the shadow at side.
        static Action<SquidBoat> LampHand(float side)
        {
            int last=0;bool rising=false;                     // Tick of the last switch, and which half of the cycle it is.
            return b=>
            {
                var s=b.Seen;b.Keys[0]=default;
                if(s.LampHand==0){b.Do(0,SquidAct.Lamps);return;}
                if(s.Gather>.95f)rising=true;else if(s.Gather<.62f)rising=false;
                int want=rising?1:4;
                if(want!=s.Lit && b.Tick-last>SquidRig.Startle+5){last=b.Tick;b.Do(0,want>s.Lit?SquidAct.LampUp:SquidAct.LampDown);}
                if(b.Tick%100!=0)return;                      // Looks at the shadow every two seconds.
                if(s.Side<side-.2f)b.Do(0,SquidAct.LeanStarboard);else if(s.Side>side+.2f)b.Do(0,SquidAct.LeanPort);
            };
        }

        static void SquidGrounds()
        {
            foreach(var g in SquidGround.All)
                for(int a=0;a<360;a+=20)foreach(float r in new[]{0f,20f,40f})
                {
                    V p=g.Point+Soundings.Unit(a)*r;
                    Check(Soundings.Suitable(p,12) && Soundings.Depth(p)>=20,$"{g.Name}: water under the lines, {Soundings.Depth(p):F0} m");
                }
            var day=new Population(83).WithSquid();
            Check(day.Groups.Count(g=>g.Species==SquidGround.Kind)==SquidGround.All.Length && new Population(83).Groups[1].Center==day.Groups[1].Center,"stocked after the usual schools");
            for(int t=0;t<Harbor.DayTicks;t++)day.Advance(V.Zero,0,0);
            foreach(var g in day.Groups.Where(g=>g.Species==SquidGround.Kind))
                Check(SquidGround.All.Any(x=>Inlet.Range(x.Point,g.Center)<SquidGround.Light),"still on its ground at dawn");
            // The rods are ashore, and no other kit shares the rail.
            var w=new Watch();
            Check(w.FitSquid(true) && !w.FitNet(true) && !w.FitLine(true) && w.FitSquid(false) && w.FitNet(true) && !w.FitSquid(true),"one kit at a time");
            Check(Enumerable.Range(0,6).All(n=>Rigging.Masked(RailKit.Squid,n)),"no rods at night");
        }

        // The lamps gather squid and bring them up, and haste scares them.
        static void SquidLamps()
        {
            var b=new SquidBoat(2);b.Stand(0,SquidRig.BoxFeet);b.Stand(1,SquidRig.BoxFeet);
            Check(!b.Do(0,SquidAct.LampUp) && b.Do(0,SquidAct.Lamps) && !b.Do(1,SquidAct.Lamps) && !b.Do(1,SquidAct.LampUp),"one lamp hand");
            b.Run(1500);Check(b.Rig.Gather==0,"nothing comes in the dark");
            b.Lamps(4);b.Run(2500);
            Check(b.Rig.Gather>.99f && b.Rig.Deep>17 && b.Rig.Fright==0,$"four lamps gather them, deep: {b.Rig.Gather:F2} at {b.Rig.Deep:F0} m");
            b.Lamps(1);b.Run(1200);float near=b.Rig.Gather;
            Check(b.Rig.Deep<5.5f && near>.75f,$"one lamp brings them up: {near:F2} at {b.Rig.Deep:F0} m");
            b.Run(6000);Check(b.Rig.Gather<.6f,"but they leak away");
            b.Lamps(4);b.Run(3000);
            Check(b.Do(0,SquidAct.LampDown) && b.Do(0,SquidAct.LampDown) && b.Rig.Fright>0,"two at once scares them");
            b.Run(200);Check(b.Rig.Deep>20 && b.Rig.Reach(0)==0,"down, and off the jigs");
            // The shadow wanders by itself. A lamp hand who follows it keeps it on one side.
            float still=0,kept=0;                             // Sum of the distance from the starboard side.
            b.Run(1000);for(int i=0;i<8000;i++){b.Run(1);still+=1-b.Rig.Side;}
            b.Script=LampHand(1);b.Run(1000);for(int i=0;i<8000;i++){b.Run(1);kept+=1-b.Rig.Side;}
            Check(kept<still*.5f,$"following it pays: {kept/8000:F2} against {still/8000:F2} off");
            b.Script=null;
            b.Rig.SwitchedOff=true;b.Run(1);
            Check(b.Rig.Shining==0,"no power, no light");b.Rig.SwitchedOff=false;
            b.Stand(0,ChestFeet);b.Run(1);Check(b.Rig.LampHand==0 && b.Rig.Lit>0,"the lamps stay lit when the lamp hand walks off");
        }

        // One line: the stroke, the slow fall, an even haul, and what goes wrong.
        static void SquidJigging()
        {
            SquidBoat Ready()                                 // Squid gathered, crew 2 with six squid on the line at 5 m.
            {
                var b=new SquidBoat(3);b.Stand(0,SquidRig.BoxFeet);Check(b.Do(0,SquidAct.Lamps),"lamps");b.Lamps(4);b.Run(2500);b.Lamps(1);b.Run(1500);
                b.TakeLine(1,4);b.Rig.Lines[4].Depth=5;b.Rig.Lines[4].Squid=6;b.Run(1);return b;
            }
            int Haul(SquidBoat b,int beat)                    // Hauls with beat ticks between pulls. Returns the squid in the basket.
            {
                bool left=true;
                for(int i=0;i<2000 && b.Rig.Lines[4].Phase is JigPhase.Down or JigPhase.Haul;i++)
                {
                    b.Keys[1].Keys=i%beat==0?left?Buttons.Reel:Buttons.Ease:0;if(i%beat==0)left=!left;
                    b.Run(1);
                }
                b.Keys[1].Keys=0;b.Run(SquidRig.RailTicks+1);return b.Rig.Loose(4);
            }
            Check(Haul(Ready(),20)==6,"an even haul keeps all six");
            Check(Haul(Ready(),44)==6,"so does a slow beginner");
            int fast=Haul(Ready(),3),slow=Haul(Ready(),90);
            Check(fast<4 && slow<6,$"rushing leaves {fast}, dawdling {slow}");
            var t=Ready();
            for(int i=0;i<200;i++){t.Keys[1].Keys=i%20==0?Buttons.Reel:0;t.Run(1);}
            Check(t.Rig.Lines[4].Depth>3 && t.Rig.Lines[4].Squid<6,"one arm alone brings nothing in");

            // Squid grab only after a sharp stroke. A slow look up or a still line catches nothing.
            foreach(string how in new[]{"still","slow","stroke"})
            {
                var b=Ready();var l=b.Rig.Lines[4];l.Squid=0;byte before=l.Caught;
                for(int i=0;i<2000;i++)
                {
                    l.Squid=0;l.Depth=b.Rig.Deep;
                    b.Keys[1].Pitch=how=="still"?20:how=="slow"?20-.5f*MathF.Min(i%80,80-i%80):i%80<4?20-3.5f*(i%80+1):MathF.Min(20,6+.25f*(i%80-4));
                    b.Run(1);
                }
                int got=(byte)(l.Caught-before);
                Check(how=="stroke"?got>8:got==0,$"{how}: {got} squid in 40 s");
            }
            // Ink finds a face at the rail, not one that ducks or looks away.
            int hit=0,ducked=0,away=0;
            for(int seed=1;seed<=12;seed++)
            foreach(int how in new[]{0,1,2})
            {
                var b=new SquidBoat(1,seed);b.TakeLine(0,4);var l=b.Rig.Lines[4];
                l.Squid=6;l.Phase=JigPhase.Rail;l.Timer=20;
                if(how==1)b.Keys[0].Keys=Buttons.Duck;if(how==2)b.Keys[0].Yaw=-90;
                b.Run(21);bool inked=b.Rig.Ink[0]>0;
                if(how==0 && inked)hit++;if(how==1 && inked)ducked++;if(how==2 && inked)away++;
            }
            Check(hit>3 && hit<12 && ducked==0 && away==0,$"ink on {hit} of 12 faces");
            // Whoever stops pulling loses one squid, and the line fishes again two seconds after the last pull.
            t=Ready();var idle=t.Rig.Lines[4];t.Keys[1].Keys=Buttons.Reel;t.Run(1);t.Keys[1].Keys=0;
            Check(idle.Phase==JigPhase.Haul && idle.Squid==6,"one pull");
            t.Run(SquidRig.LetGo-1);Check(idle.Phase==JigPhase.Haul && idle.Squid==5,"one squid off");
            t.Run(1);Check(idle.Phase==JigPhase.Down && idle.Squid==5,$"{idle.Phase} with {idle.Squid} after 100 ticks");
            // Close under the surface too, one pull lands what is on the line.
            idle.Depth=.3f;t.Run(1);
            Check(SquidGuide.Find(t.W.Crew[1],t.Seen,1,0,true,false,out _,out _,out _,out _,out _)=="25 on the line     LMB  Haul in","and the prompt says so");
            t.Keys[1].Keys=Buttons.Reel;t.Run(1);t.Keys[1].Keys=0;t.Run(SquidRig.RailTicks+1);
            Check(t.Rig.Loose(4)==5 && idle.Squid==0,$"{t.Rig.Loose(4)} landed from .3 m");
            // Squid at the rail are not thrown away to empty the basket.
            t=Ready();var own=t.Rig.Lines[4];own.Squid=6;t.Rig.Lines[4].Phase=JigPhase.Haul;t.Rig.Lines[4].Depth=.3f;
            Check(Tens(t,4,1),"a ten in the basket");
            Check(!t.Do(1,SquidAct.Take,4) && own.Squid==6 && own.Owner==2,"not while squid hang on the line");
            SquidGuide.Find(t.W.Crew[1],t.Seen,1,0,true,false,out _,out var offered,out _,out _,out _);Check(offered==SquidAct.None,"and R is not offered");
            own.Squid=0;Check(t.Do(1,SquidAct.Take,4) && t.Rig.Held(1)==1,"then it works");
            // Letting go or going overboard frees the line, and nothing else.
            t=Ready();t.Stand(1,ChestFeet);t.Run(1);
            Check(t.Rig.Lines[4].Owner==0 && t.Rig.Lines[4].Phase==JigPhase.Free,"walking off lets go");
        }

        // Lands squid until the basket at socket n has this many tens. slot 1 keeps the line, and its phase is put back.
        static bool Tens(SquidBoat b,int n,int tens)
        {
            var l=b.Rig.Lines[n];var was=(l.Phase,l.Depth,l.Squid); // The line before.
            for(int i=0;i<20 && b.Rig.Basket(n)<tens;i++){l.Squid=6;l.Phase=JigPhase.Rail;l.Timer=1;b.Run(1);}
            (l.Phase,l.Depth,l.Squid)=was;return b.Rig.Basket(n)==tens;
        }
        // Several people ice between two ticks. The boxes must still hold it all, or the sale is refused.
        static void SquidIcing()
        {
            var b=new SquidBoat(4);
            void Carry(int slot,int tens)                     // Lands tens and puts them in slot's arms, at the ice chest.
            {
                b.TakeLine(slot,4);b.Run(1);Check(Tens(b,4,tens),"landed");b.Rig.Lines[4].Squid=0;
                b.Rig.Lines[4].Phase=JigPhase.Down;b.Rig.Lines[4].Depth=0;
                Check(b.Do(slot,SquidAct.Take,4),"carried");b.Stand(slot,ChestFeet);b.Run(1);
            }
            while(b.Rig.Iced<19){Carry(0,b.Rig.Iced==18?1:2);Check(b.Do(0,SquidAct.Ice),"iced");b.Rig.Stow(null,false);}
            Check(b.Rig.Boxes==4 && b.Rig.Count(Berth.Iced)==3 && b.Rig.Room==5,$"four boxes and three tens, room {b.Rig.Room}");
            for(int i=1;i<4;i++)Carry(i,2);
            for(int i=1;i<4;i++)b.Do(i,SquidAct.Ice);         // No tick in between.
            Check(b.Rig.Iced==24 && b.Rig.Room==0 && b.Rig.Held(3)==1,$"{b.Rig.Iced} iced, the last ten stays in hand");
            Check(b.W.Fishing.Hold.ReservedSlots==SquidRig.MaxBoxes,"both boxes have a pad");
            b.Rig.Stow(null,true);Check(b.Rig.Boxes==SquidRig.MaxBoxes && b.Rig.Count(Berth.Iced)==0,"and all of it is boxed");
        }

        // A whole night for each crew size. Reports what they land, and books it like the company does.
        static void SquidNight()
        {
            foreach(int crew in new[]{1,2,4})
            {
                var b=new SquidBoat(crew);var hold=new CommercialHold(1,6);        // The company's own strict hold.
                var scripts=new List<Action<SquidBoat>>();
                if(crew==1){b.Stand(0,SquidRig.BoxFeet);b.Do(0,SquidAct.Lamps);b.Lamps(4);b.Run(2000);b.Lamps(2);b.Do(0,SquidAct.Lamps);scripts.Add(Jigger(0,3));}
                else
                {
                    b.Stand(0,SquidRig.BoxFeet);scripts.Add(LampHand(1));
                    for(int i=1;i<crew;i++)scripts.Add(Jigger(i,2+i,16+3*i));
                }
                b.Script=x=>{foreach(var s in scripts)s(x);};
                int full=0;
                while(b.W.Fishing.Hold.Clock<14*60*50)                              // 21 minutes less the run out and home.
                {
                    b.Run(50);if(full==0 && b.Rig.Room==0)full=b.Tick;
                    b.Rig.Stow(box=>hold.Transfer(1,hold.Revision,b.W.Fishing.Hold.Clock,0,box),false);
                    Check(b.Rig.All.Select(x=>(x.Group,x.Sample)).Distinct().Count()==b.Rig.All.Count &&
                        (full>0 || b.Rig.All.Count+4*b.Rig.Boxes==b.W.Grounds.Captured),"every ten is in one place"); // Once full, the script throws the rest back.
                }
                b.Rig.Stow(box=>hold.Transfer(1,hold.Revision,b.W.Fishing.Hold.Clock,0,box),true);
                int dollars=hold.Batches(b.W.Fishing.Hold.Clock).Sum(x=>x.Cents)/100;
                Console.WriteLine($"      crew of {crew}: {b.Rig.Iced*10} squid iced, ${dollars} in {b.Rig.Boxes} boxes"+(full>0?$", full after {full/3000f:F1} min":""));
                Check(b.Rig.Boxes>0 && b.Rig.Boxes<=6 && hold.Aboard==b.Rig.Iced && b.W.Fishing.Hold.ReservedSlots==b.Rig.Boxes,"all booked");
                if(crew==4)Check(dollars>=600,"a practised crew of four makes the day the contracts count on");
            }
        }

        // Sharks foul lines under a light and leave in the dark.
        static void SquidSharks()
        {
            SquidBoat Hunted()
            {
                var b=new SquidBoat(2);b.Stand(0,SquidRig.BoxFeet);b.Do(0,SquidAct.Lamps);b.Lamps(4);b.Run(1500);
                b.W.Threat=Threat.Start(ThreatKind.Sharks,0);b.W.Threat.Interest=0;
                b.TakeLine(1,3);b.Rig.Lines[3].Depth=10;b.Run(1);return b;
            }
            var a=Hunted();Check(a.W.Threat.Stage==ThreatStage.Warning,"warned first");
            a.Until(()=>a.W.Threat.Losses>0,Threat.Warning+SquidRig.SharkTangle+5,"a line is fouled");
            var l=a.Rig.Lines[3];Check(l.Phase==JigPhase.Tangle && l.Timer==SquidRig.Knots && l.Squid==0,"tangled");
            bool left=true;
            for(int i=0;i<SquidRig.Knots;i++){a.Keys[1].Keys=left?Buttons.Reel:Buttons.Ease;left=!left;a.Run(1);a.Keys[1].Keys=0;a.Run(3);}
            Check(l.Phase==JigPhase.Down,"worked free");
            a.Until(()=>a.W.Threat.Losses>1,SquidRig.SharkTangle+5,"again");
            Check(a.Do(1,SquidAct.Cut) && l.Phase==JigPhase.Rerig,"or cut");a.Run(SquidRig.RerigTicks);Check(l.Phase==JigPhase.Down,"new line");
            l.Phase=JigPhase.Tangle;l.Timer=SquidRig.Knots;
            Check(a.Do(1,SquidAct.Line) && l.Phase==JigPhase.Rerig && l.Timer==SquidRig.RerigTicks,"letting go does not undo a tangle");
            a=Hunted();Check(a.Do(0,SquidAct.Dark),"lamps out");a.Run(2);
            Check(a.W.Threat.Stage==ThreatStage.Over && a.W.Threat.Losses==0 && a.Rig.Fright>0,"the dark sends them off, and scares the squid");
        }

        // The words on screen name only keys that work, and a packet carries everything.
        static void SquidWords()
        {
            var b=new SquidBoat(4);var scripts=new[]{LampHand(1),Jigger(1,3),Jigger(2,4),Jigger(3,5,careful:false)};
            b.Stand(0,SquidRig.BoxFeet);b.Script=x=>{foreach(var s in scripts)s(x);};
            var said=new HashSet<string>();
            for(int i=0;i<20000;i++)
            {
                b.Run(1);
                if(i==9000){b.W.Threat=Threat.Start(ThreatKind.Sharks,0);b.W.Threat.Interest=0;}
                if(i%7!=0)continue;
                var s=b.Seen;
                for(int k=0;k<4;k++)
                {
                    string words=SquidGuide.Find(b.W.Crew[k],s,k,0,b.W.IceOpen,b.W.Threat.Stage==ThreatStage.Attack,out var use,out var take,out _,out _,out int place);
                    if(words!=null)
                    {
                        said.Add(words);var parts=PromptLine.Read(words);
                        Check(parts.Count<=2 && parts.All(p=>p.Words.Split(' ').Length<=(p.Keys.Length>0?5:8)),"too long: "+words);
                        if(words.Contains("E  Take the line"))Check(use==SquidAct.Line && place>=0,"E takes it");
                        if(words.Contains("R  Take"))Check(take==SquidAct.Take && place>=0,"R takes them");
                    }
                    string step=SquidGuide.Step(s,k,false,0,true);
                    said.Add(step);Check(step.Split(' ').Length<=9 && !PromptLine.HasKeys(PromptLine.Read(step)),"not a tip: "+step);
                }
            }
            Check(said.Count>12,said.Count+" different lines");
            byte[] data=SquidState.From(b.Rig,b.W,5,6).Write();var back=SquidState.Read(data);
            Check(data.Length==SquidState.Bytes && back.Write().SequenceEqual(data) && back.Tick==5 && back.Sea==6,"a packet survives the trip");
            Check(SquidState.Read(null)==null && SquidState.Read(data.Take(50).ToArray())==null,"a cut packet is refused");
        }

        // Contracts, gear, saves and the guests' report for a night at squid.
        static void SquidContract()
        {
            Func<Installation,bool> none=x=>false,heron=x=>x==Installation.Heron;
            Contract[] All(Func<Installation,bool> owns)=>Enumerable.Range(0,400).SelectMany(n=>Contracts.Offers(new Guid(n,1,2,new byte[8]),3,4,600,owns)).ToArray();
            var offers=All(none).Where(o=>o.Fish==MarketFish.Squid).ToArray();
            Check(offers.Length>0 && offers.All(o=>o.Night && o.Region==RegionId.GullInlet && o.Target<=600*o.Days),"offered to Tin Minnow in Gull Inlet, "+offers.Length);
            Check(offers.Any(o=>o.Threat==ThreatKind.Sharks) && offers.Any(o=>o.Threat==ThreatKind.None),"with and without sharks");
            Check(All(heron).All(o=>o.Fish!=MarketFish.Squid) && All(none).All(o=>o.Night==(o.Fish==MarketFish.Squid)),"not to the Blue Heron");
            Check(JobChart.Pick(offers[0]) is JobSpot spot && SquidGround.All.Any(g=>g.Name==spot.Name),"a ground on the chart");
            var trade=new Commercial();
            Check(trade.KitFor(MarketFish.Squid,RailKit.Net)==RailKit.Squid && trade.Fit(RailKit.Squid)==RailKit.Squid && Commercial.Permits(MarketFish.Squid,none),"gear that comes with her");
        }
    }
}

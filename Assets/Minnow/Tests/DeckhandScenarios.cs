using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Minnow.Heron;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The hired deckhand, alone on deck through real rules. The player (crew 1) only holds the boat beside the fish, as a lone captain would.
    public static partial class Scenarios
    {
        // Watches the deckhand in a test. It fails when the deckhand does one thing for too long, which means that it is stuck.
        sealed class HandLog
        {
            public readonly List<string> Did=new List<string>(); // What it did, in order, with the minute it began.
            string last;int since;                               // What it does now, and the tick it began that.
            public void See(string doing,int tick){if(doing==last)return;last=doing;since=tick;Did.Add($"{tick/3000f:F1} {doing}");}
            public int For(int tick)=>tick-since;
            public string Tail=>string.Join(" | ",Did.Skip(Math.Max(0,Did.Count-12)));
            public bool Saw(string what)=>Did.Exists(d=>d.Contains(what));
        }
        // The deckhand on one of the boats that stays where the test puts her.
        sealed class HandBoat
        {
            public readonly Watch W=new Watch();
            public readonly Deckhand Hand;
            public readonly HandLog Log=new HandLog();
            public readonly Command[] Keys=new Command[6];
            public Frame Hull;
            public int Tick;
            public Action After;                                 // Steps the fitted gear after every tick when set.
            // seed: chooses where the schools are. fit: fits gear before the grounds open.
            // who: how skilled the deckhand is.
            public HandBoat(int seed=83,Action<Watch> fit=null,Hire who=Hire.Deckhand)
            {
                W.Join(1);W.Join(Deckhand.Id);fit?.Invoke(W);W.StartTrip(seed);W.EnableGrounds(seed);
                Hand=new Deckhand(W,W.Find(Deckhand.Id),who);Hull=Still(Harbor.Berth);
            }
            // A level boat at rest. at: world metres.
            public static Frame Still(V at)
            {
                at.Y=0;return new Frame(at+V.UnitY*Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float),System.Numerics.Quaternion.Identity,V.Zero,V.Zero,at);
            }
            public void Run(int ticks=1)
            {
                while(ticks-->0)
                {
                    Tick++;Keys[0].Seq=Tick;Keys[W.Find(Deckhand.Id)]=Hand.Step(Tick,Hull);
                    W.Tick(Keys,Hull,Hull,sea);After?.Invoke();Log.See(Hand.Doing,Tick);
                }
            }
            public void Until(Func<bool> done,int limit,string what){for(int i=0;i<limit && !done();i++)Run();Check(done(),what+": "+Log.Tail);}
        }

        // Rods: the captain moves her beside a feeding school whenever the last one is fished out. A better deckhand fills the boat sooner, and none loses a fish.
        static void SoloRods()
        {
            int before=int.MaxValue;                 // Ticks the one before needed.
            foreach(var one in Deckhand.ForHire)
            {
                var b=new HandBoat(83,null,one.Who);
                for(int t=0;t<54000 && !(b.W.Fishing.Hold.Full && b.W.Fishing.Hold.Carrier==0);t++)
                {
                    if(t%50==0 && b.W.Fishing.Owned(Deckhand.Id)<0)
                    {
                        var school=b.W.Grounds.Groups.Where(g=>g.Species==StockKind.Mackerel).OrderByDescending(g=>g.Feeding).First();
                        var to=school.Center-Fishery.Flat(Deck.Socket(3)+V.UnitX*11);
                        if(Inlet.Range(b.Hull.Origin,to)>6 && b.Log.For(b.Tick)>50)b.Hull=HandBoat.Still(to);
                    }
                    b.Run();
                }
                int cents=Harbor.Secured(b.W.Fishing.Hold)+Harbor.Price(b.W.Fishing.Hold.CurrentCents,false);
                Console.WriteLine($"      {one.Name}: ${cents} in {b.Tick/3000f:F1} min, {b.W.Fishing.Hold.Total} fish");
                Check(b.W.Fishing.Hold.Full && b.W.Fishing.Hold.Carrier==0 && cents>=525,$"{one.Name} fills every box, {b.W.Fishing.Hold.Total} fish, ${cents}: "+b.Log.Tail);
                Check(b.W.Fishing.Hold.Escaped==0,$"{one.Name} lets {b.W.Fishing.Hold.Escaped} fish slip off the deck");
                Check(b.Tick<before,$"{one.Name} is no faster than the one before");before=b.Tick;
            }
        }
        // The player's fish swings aboard at the first rod while another flaps out of reach. The deckhand goes for the loose one, which could slip out at the stern.
        static void SoloLooseFirst()
        {
            var b=new HandBoat();b.Run();int slot=b.W.Find(Deckhand.Id);
            b.W.Crew[slot].Board(new V(.9f,0,0));
            b.W.Fishing.A=new Rod{Phase=RodPhase.Swing,Fish=310,Revision=6,Point=Deck.Socket(0)-V.UnitX*.66f+V.UnitY*.49f};
            b.W.Fishing.F=new Rod{Phase=RodPhase.Loose,Fish=311,Revision=6,Point=new V(.9f,.1f,-2.2f)};
            float Off()=>Footpath.Range(b.W.Crew[slot].Pos,b.W.Fishing.F.Point); // Metres to the loose fish.
            float far=Off();b.Run(10);
            Check(b.W.Fishing.A.Phase==RodPhase.Swing && far>1.5f && Off()<far-.4f,$"goes for the loose fish, {far:F2} to {Off():F2} m");
            b.Until(()=>b.W.Fishing.F.Phase==RodPhase.Held,200,"picks it up");
        }
        // What a hired deckhand costs: a share of the sale, taken before wages, and nothing for a day that sold nothing or was sailed by a crew.
        static void SoloShare()
        {
            using var old=new OldPrices();
            var full=default(Fishery);               // Six boxes of fresh mackerel, $600.
            for(int box=0;box<6;box++)
            {
                for(int i=0;i<4;i++)full.Hold.Land();
                full.Hold.FrozenCents=full.Hold.CurrentCents;full.Hold.Latch();
            }
            void Sell(Payday p){ReturnToBuyer(p);Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),full),"sale");}
            foreach(var one in Deckhand.ForHire)
            {
                var p=Staff(1);
                Check(!p.Depart(1,p.Book.Revision,0,(Hire)9) && p.Depart(1,p.Book.Revision,0,one.Who) && p.Book.Last.Hand==one.Who,"hires "+one.Name);
                Sell(p);int share=600*one.Share/100;
                Check(p.Book.Last.HandPay==share && p.Book.Cash==800-share && p.Book.Banked==600,$"{one.Name} takes ${share}, the target counts the whole sale");
                Check(!p.Pay(1,p.Book.Revision,new[]{801-share}) && p.Pay(1,p.Book.Revision,new[]{800-share}) && p.Book.Cash==0,"wages come from what is left");
                var sent=PortCodec.ReadReport(PortCodec.Report(p.Book));
                Check(sent.Last.Hand==one.Who && sent.Cash==0,"a report says who was hired");
                // With no money at all the player can still sail with anybody, and a wreck costs no share.
                Check(p.Depart(1,p.Book.Revision,0,Hire.OldHand) && p.Tick(default,Loss.Flood) && p.Book.Last.HandPay==0 && p.Book.Cash==0,"nothing sold, nothing owed");
            }
            var crew=Staff(2);
            Check(crew.Depart(1,crew.Book.Revision,0,Hire.OldHand) && crew.Book.Last.Hand==Hire.None,"no deckhand for a crew");
            Sell(crew);Check(crew.Book.Cash==800,"a crew pays no share");
            // A day with friends does not make the player pick again, in the same contract or a later one.
            foreach(var past in new[]{new Company(),Company.Trial()})
            {
                Check(past.LastHire==Hire.None,"nobody hired yet");
                (past.Trade?.history??past.Days).Add(new Receipt{Hand=Hire.OldHand});past.Days.Add(new Receipt());
                Check(past.LastHire==Hire.OldHand,"remembers the old hand");
            }
            // Saves of one player from before deckhands were paid: after day one, and after contract one.
            string folder=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")),save=Path.Combine(folder,"company");
            Directory.CreateDirectory(folder);
            try
            {
                foreach(var (text,cash) in new[]{(oldDay,775),(oldContract,1925)})
                {
                    File.Delete(save);File.WriteAllBytes(save,Convert.FromBase64String(text));
                    var p=new Payday(PortCodec.Load(save),b=>PortCodec.Save(save,b),5);
                    Check(p.Book.Cash==cash && p.Book.Days.All(d=>d.Hand==Hire.None && d.HandPay==0),"old days stay free");
                    Check(p.Join(p.Book.Members[0].Profile,"Mate 1",1)==0 && p.Depart(1,p.Book.Revision,0,Hire.Greenhorn),"sails on "+p.Error);
                    Sell(p);var again=PortCodec.Load(save);
                    Check(again.Last.Hand==Hire.Greenhorn && again.Cash==cash+540,"the new day is paid for, and saved");
                }
            }
            finally{Directory.Delete(folder,true);}
        }
        // Written by the game at commit beed9c96.
        const string oldDay="Q0ZZNAEEAwAAAAYAAABIAwAAAAAAAP////8B3wYD2OCMikeiT3ihx0JVJgZNYXRlIDEZAAAAAAAAAAEAAAAAAQAAAAABAAAAAAEAAAEBAAAAewAAAMgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACRJAgAAAAAAAAABAAAAAAEZAAAABhAnAAAQJwAAECcAABAnAAAQJwAAECcAAAEAAAAA4Xskke1U68zTj+Nk4snUQnyg8L27+ec7q7r5K8pzVdc=",
            oldContract="Q0ZZNgEFCQAAABAAAABIAwAAAAAAAP////8B3wYD2OCMikeiT3ihx0JVJgZNYXRlIDFLAAAAAAAAAAEAAAAAAQAAAAABAAAAAAEAAOfN5CCgYYupwhtjemhurKb58IEbOPVpTbS+18hck9j0AQABA0gDAAAAAAADAQAAAHsAAADIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAkSQIAAAAAAAAAAQAAAAABGQAAAAYQJwAAECcAABAnAAAQJwAAECcAABAnAAABAAAAAAAAAgAAAGofAAAHAwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAkSQIAAAAAAAAAAQAAAAABGQAAAAYQJwAAECcAABAnAAAQJwAAECcAABAnAAABAAAAAAAAAwAAAFk+AABGBQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAkSQIAAAAAAAAAAQAAAAABGQAAAAYQJwAAECcAABAnAAAQJwAAECcAABAnAAABAAAAAAAAtAS0T7GhCgIrcMEs52tIUm/CGL0Z1Ox+SubajqNPVbU=";
        // Squid: alone on deck it makes most of a day. The captain, who has nothing to steer here, takes the lamps.
        static void SoloSquid()
        {
            var b=new HandBoat(83,w=>Check(w.FitSquid(true),"gear fits"));
            var rig=new SquidRig(b.W);b.Hand.Squid=rig;b.After=()=>rig.Step(b.Hull,b.Keys);
            b.Hull=HandBoat.Still(b.W.Grounds.Groups.Where(g=>g.Species==SquidGround.Kind).ElementAt(1).Center+new V(8,0,0));
            b.W.Crew[0].Board(SquidRig.BoxFeet);Check(rig.Request(1,SquidAct.Lamps,0),"the captain takes the lamps");
            for(int t=0;t<54000 && rig.Room>0;t++)
            {
                // Four lamps gather them and two keep them.
                if(t%(SquidRig.Startle+5)==0){int want=rig.Gather>.9f || rig.Lit<4 && t>9000?2:4;if(rig.Lit!=want)rig.Request(1,rig.Lit<want?SquidAct.LampUp:SquidAct.LampDown,0);}
                b.Run();
            }
            int dollars=Prices.Of(MarketFish.Squid,Prices.Now)*rig.Iced/100;
            Console.WriteLine($"      ${dollars} in {b.Tick/3000f:F1} min");
            Check(dollars>=504,$"squid ${dollars}: "+b.Log.Tail);
        }
        static void SoloTuna()
        {
            var b=new HandBoat(83,w=>Check(w.FitTuna(true),"gear fits"));
            var rig=new TunaRig(b.W);b.Hand.Tuna=rig;b.After=()=>rig.Step(b.Hull,b.Keys,sea);
            b.Hull=HandBoat.Still(b.W.Grounds.Groups.First(g=>g.Species==TunaGround.Kind).Center+new V(8,0,0));
            var hold=new CommercialHold(1,6);
            for(int t=0;t<45000 && rig.Boxes<1;t++){b.Run();if(t%50==0)rig.Stow(box=>hold.Transfer(1,hold.Revision,b.W.Fishing.Hold.Clock,0,box),false);}
            Console.WriteLine($"      {rig.Boxes} tuna iced in {b.Tick/3000f:F1} min");
            Check(rig.Boxes>=1,"no tuna iced: "+b.Log.Tail);
        }
        // An old hand comes at either rail from every distance and still reaches the spot beside the tuna. A running step from 1.81 m would end past the rail, which refuses it.
        static void SoloTunaRail()
        {
            var sides=new HashSet<int>();            // Rails a tuna came alongside at, -1 and 1.
            for(int seed=83;sides.Count<2 && seed<95;seed++)
            {
                var b=new HandBoat(seed,w=>Check(w.FitTuna(true),"gear fits"),Hire.OldHand);int slot=b.W.Find(Deckhand.Id);
                var rig=new TunaRig(b.W);b.Hand.Tuna=rig;b.After=()=>rig.Step(b.Hull,b.Keys,sea);
                b.Hull=HandBoat.Still(b.W.Grounds.Groups.First(g=>g.Species==TunaGround.Kind).Center+new V(8,0,0));
                for(int t=0;t<45000 && rig.Hooked?.Stage!=TunaStage.Dart;t++)b.Run();
                if(rig.Hooked==null)continue;
                V spot=TunaRig.Held(rig.Hooked.Rod);int side=MathF.Sign(spot.X); // spot: where the fish is held. side: its rail.
                if(!sides.Add(side))continue;
                for(int n=0;n<40;n++)                // Boarded again before it can do the job, so the fish stays as it is.
                {
                    float from=1.7f+n*.005f;b.W.Crew[slot].Board(new V(side*from,0,spot.Z));
                    float Off()=>MathF.Abs(b.W.Crew[slot].Pos.X-side*1.88f);
                    int ticks=0;while(Off()>.06f && ticks<20){b.Run();ticks++;}
                    Check(Off()<=.06f,$"stuck at {b.W.Crew[slot].Pos.X:F3} m, from {side*from:F3}: "+b.Log.Tail);
                }
            }
            Check(sides.Count==2,"a tuna at each rail");
        }
        // The same with a captain who follows the fish and tows it slowly to bleed: it is on ice before it loses a grade.
        static void SoloTunaChase()
        {
            var b=new HandBoat(83,w=>Check(w.FitTuna(true),"gear fits"));
            var rig=new TunaRig(b.W);b.Hand.Tuna=rig;b.After=()=>rig.Step(b.Hull,b.Keys,sea);
            b.Hull=HandBoat.Still(b.W.Grounds.Groups.First(g=>g.Species==TunaGround.Kind).Center+new V(8,0,0));
            b.Until(()=>rig.Hooked!=null,12000,"a bite");
            int bite=b.Tick;float heading=0;         // bite: tick it took the hook. heading: of the boat, degrees.
            while(rig.Hooked!=null && b.Tick-bite<18000)
            {
                var f=rig.Hooked;V go=V.Zero;        // go: way of the boat, metres a second.
                V to=Fishery.Flat(f.At-b.Hull.Origin);
                if(f.Stage==TunaStage.Fight)
                {
                    float want=MathF.Atan2(to.X,to.Z)*57.29578f+(f.Rod==TunaRig.First?40:-40); // Keeps the fish off the rod's side of the bow.
                    heading+=Math.Clamp(((want-heading)%360+540)%360-180,-.3f,.3f);
                }
                var turn=System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitY,heading*.017453293f);
                if(f.Stage==TunaStage.Fight && to.Length()>18)go=V.Transform(V.UnitZ*3.6f,turn);
                if(f.Stage==TunaStage.Roped && f.Cut && f.Bled<1)go=V.Transform(V.UnitZ*1.5f,turn);
                V at=b.Hull.Origin+go*Motor.Dt;b.Hull=new Frame(at,turn,go,V.Zero,at);b.Run();
            }
            Console.WriteLine($"      on ice {(b.Tick-bite)/50} s after the bite");
            Check(rig.Hooked==null && rig.Lost==0 && b.Tick-bite<TunaRig.Grade,"iced in time: "+b.Log.Tail);
        }
        // Net: the captain sails the ring, the deckhand works the winch and ices every fish. It then stands by.
        static void SoloNet(){SoloNet(0);SoloNet(2);}
        // rods: rod fish in the tub before the set. They have to be packed first.
        static void SoloNet(int rods)
        {
            var w=new Watch();w.Join(1);w.Join(Deckhand.Id);Check(w.FitNet(true,true),"net fits");w.EnableGrounds(83);for(int i=0;i<rods;i++)w.Fishing.Hold.Land();
            var school=w.Grounds.Groups.First(g=>g.Species==StockKind.Herring);
            var hull=HandBoat.Still(school.Center+new V(19,0,0));var kit=new NetHaul(w);var hand=new Deckhand(w,1){Net=kit};var log=new HandLog();
            w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,hull);
            var keys=new Command[6];float speed=0,heading=0;int tick=0; // speed: metres a second. heading: radians.
            while(hand.Working && tick<15000)
            {
                tick++;keys[0]=new Command{Seq=tick};var rig=w.NetRig;
                if(w.Pilot==1)NetDrill.Return(ref keys[0],hull,w.Throttle,rig.Length,rig.Count>0?rig.Top(0):hull.Origin+V.UnitZ*50,rig.Pinned || rig.Count==0 && tick>1500);
                keys[1]=hand.Step(tick,hull);log.See(hand.Doing,tick);
                speed+=(w.Throttle*13900/6400+Hydro.Drag(speed))*Motor.Dt;float rate=w.Rudder*speed/14.3f;heading+=rate*Motor.Dt;
                var turn=System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitY,heading);var v=V.Transform(V.UnitZ*speed,turn);
                var next=new Frame(hull.Origin+v*Motor.Dt,turn,v,V.UnitY*rate,hull.Origin);
                w.Tick(keys,hull,next,sea);hull=next;kit.Step(next);kit.Stow(null,false); // As the host does every tick.
            }
            Console.WriteLine($"      {kit.Herring} herring iced, {rods} rod fish in the tub first, in {tick/3000f:F1} min");
            Check(!hand.Working && kit.Herring>=12 && kit.Boxes>=3 && kit.Tub==0 && w.Fishing.Hold.Slots==(rods>0?1:0),$"one set, {kit.Herring} iced, {kit.Boxes} boxes on their pads: "+log.Tail);
            int quiet=w.NetRig.Count;for(int n=0;n<500;n++){keys[1]=hand.Step(++tick,hull);w.Tick(keys,hull,hull,sea);kit.Step(hull);}
            Check(w.NetRig.Count==quiet && w.NetRig.Owner==0 && hand.Doing=="Standing by","it does not shoot the net again unasked");
        }
        // One box left before the set, with one kind of fish and with two. The deckhand fills it, lets the rest go, and brings the net home.
        static void SoloNetFull()
        {
            foreach(bool mixed in new[]{false,true})
            {
                var b=new NetBoat();b.W.Fishing.Hold.Slots=5;b.Script=new NetCrew();
                b.Until(()=>b.Kit.Phase==HaulPhase.Pocket,15000,"pocket alongside");
                int caught=b.Kit.All.Count,iced=0;       // caught: fish in the net. iced: most of them on ice at once.
                Check(caught>4,"more than one box of fish, "+caught);
                if(mixed)for(int i=0;i<caught;i+=2)b.Kit.All[i].Kind=NetHaul.Large;
                b.Until(()=>{iced=Math.Max(iced,b.Kit.Count(Berth.Iced));return b.Script.Done;},15000,$"the set ends with a full hold, mixed {mixed}");
                Check(iced==4 && b.Kit.Boxes==1 && b.Kit.All.Count==0 && b.Rig.Count==0,$"{iced} of {caught} iced, {b.Kit.All.Count} left, mixed {mixed}");
                b.Script=null;Check(b.Order(NetOrder.Release),"leaves the winch");
                // Asked to work the net again, the deckhand leaves it alone while no box is free.
                Check(b.Kit.Full,"four fish fill the last box");
                b.Hire();b.Step(500);
                Check(b.Hand.Doing=="Every box is full" && b.Rig.Owner==0 && b.Rig.Count==0,"no set without a box: "+b.Hand.Doing);
            }
        }
        // Two boxes left, one herring in the tub and a mackerel spilled on deck. The eight fish fit only if the other herring come first.
        // mate: the player holds those herring for a while. Otherwise they are in the well.
        static void SoloNetMixed(){foreach(var who in new[]{Hire.Greenhorn,Hire.Deckhand,Hire.OldHand}){SoloNetMixed(false,who);SoloNetMixed(true,who);}}
        static void SoloNetMixed(bool mate,Hire who)
        {
            var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Haul();b.Order(NetOrder.Release);b.W.Fishing.Hold.Slots=4;
            var fish=(System.Collections.Generic.List<NetHaul.Fish>)b.Kit.All;fish.RemoveRange(8,fish.Count-8);
            for(int i=0;i<8;i++){fish[i].Kind=i<4?NetHaul.Large:MarketFish.Herring;fish[i].At=Berth.Well;fish[i].Air=b.W.Fishing.Hold.Clock;}
            fish[0].At=Berth.Deck;fish[0].Spot=NetHaul.Floor;
            b.Stand(1,ChestFeet);fish[7].At=Berth.Held;fish[7].Seat=1;Check(b.Kit.Request(2,HaulAct.Ice),"one herring in the tub");
            if(mate){b.Stand(0,ChestFeet);b.Step();for(int i=4;i<7;i++){fish[i].At=Berth.Held;fish[i].Seat=0;}}
            b.Hire(who);b.Step(1500);
            if(mate)
            {
                Check(b.W.Fishing.NetTub==1 && !b.Kit.Packing,"the tub waits for the player's fish: "+b.Hand.Doing);
                b.Stand(0,ChestFeet);Check(b.Kit.Request(1,HaulAct.Ice),"the player puts them in");
            }
            b.Until(()=>b.Kit.All.Count==0,6000,$"all of it leaves the deck, mate {mate}, {b.Hand.Doing}");
            Check(b.Kit.Boxes==2 && b.Kit.Herring==4 && b.Kit.Big==4,$"{b.Kit.Herring} herring and {b.Kit.Big} mackerel in {b.Kit.Boxes} boxes, mate {mate}, {who}");
        }
        // One herring in the tub and the last one in the player's arms. The net comes home and stays there until that one is in the box.
        // other: a mackerel lies in the well too, and needs a box of its own.
        static void SoloNetLastFish()
        {
            foreach(bool other in new[]{false,true})
            {
                var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Haul();b.Order(NetOrder.Release);
                var fish=(System.Collections.Generic.List<NetHaul.Fish>)b.Kit.All;fish.RemoveRange(3,fish.Count-3);if(!other)fish.RemoveAt(2);
                for(int i=0;i<fish.Count;i++){fish[i].Kind=i<2?MarketFish.Herring:NetHaul.Large;fish[i].At=Berth.Well;fish[i].Air=b.W.Fishing.Hold.Clock;}
                b.Stand(1,ChestFeet);fish[1].At=Berth.Held;fish[1].Seat=1;Check(b.Kit.Request(2,HaulAct.Ice),"one herring in the tub");
                b.Stand(0,ChestFeet);b.Step();fish[0].At=Berth.Held;fish[0].Seat=0;
                b.Hire();b.Step(1000);
                if(!other)
                {
                    Check(b.Rig.Count==0,"the net is home");
                    for(int again=0;again<2;again++) // again: the second time with a new deckhand, who has not closed a ring yet.
                    {
                        for(int i=0;i<1500;i++){b.Step();Check(b.Rig.Count==0,"the net is not set again: "+b.Hand.Doing);}
                        Check(b.Rig.Owner!=Deckhand.Id,"lets go of the winch");
                        Check(b.Hand.Working && b.Hand.Doing=="Waiting for your fish",b.Hand.Doing);
                        if(again==0){b.W.Leave(Deckhand.Id);b.Hire();}
                    }
                }
                Check(b.W.Fishing.NetTub==1 && b.Hand.Doing=="Waiting for your fish",$"the box stays open, other {other}: "+b.Hand.Doing);
                b.Stand(0,ChestFeet);Check(b.Kit.Request(1,HaulAct.Ice),"the player puts it in");
                b.Until(()=>b.Kit.All.Count==0,6000,$"all of it leaves the deck, other {other}, {b.Hand.Doing}");
                Check(b.Kit.Herring==2 && b.Kit.Boxes==(other?2:1),$"{b.Kit.Herring} herring in {b.Kit.Boxes} boxes, other {other}");
                if(other){b.Until(()=>!b.Hand.Working,6000,"the set ends");Check(b.Rig.Count==0,"with the net home");}
            }
        }
        // One herring in the tub, spilled mackerel on deck and three herring still in the net. Everything fits in the boxes left, if the herring come first.
        // far: the net is still coming in. Otherwise seven mackerel in the well leave no room to scoop the herring.
        static void SoloNetCrowded()
        {
            foreach(bool far in new[]{false,true})
            {
                var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Pull=true;b.Until(()=>b.Kit.Phase==(far?HaulPhase.Gathering:HaulPhase.Pocket),6000,"the ring is shut");b.Pull=false;b.Step();b.Order(NetOrder.Release);
                b.W.Fishing.Hold.Slots=(byte)(far?4:3);
                var fish=(System.Collections.Generic.List<NetHaul.Fish>)b.Kit.All;Check(fish.Count==12,"a full net");
                if(far)fish.RemoveRange(4,4);
                int big=fish.Count-4;                    // Mackerel. The four herring come after them.
                for(int i=0;i<fish.Count;i++){fish[i].Kind=i<big?NetHaul.Large:MarketFish.Herring;fish[i].Spot=NetHaul.Floor;if(i<big){fish[i].At=far || i==0?Berth.Deck:Berth.Well;fish[i].Air=b.W.Fishing.Hold.Clock;}}
                b.Stand(1,ChestFeet);fish[big].At=Berth.Held;fish[big].Seat=1;fish[big].Air=b.W.Fishing.Hold.Clock;Check(b.Kit.Request(2,HaulAct.Ice),"one herring in the tub");
                b.Hire();b.Until(()=>!b.Hand.Working,15000,$"the set ends, far {far}");
                Check(b.Kit.Herring==4 && b.Kit.Big==big && b.Kit.All.Count==0,$"{b.Kit.Herring} herring and {b.Kit.Big} of {big} mackerel in {b.Kit.Boxes} boxes, far {far}");
            }
        }
        // The player puts the last herring down where the deckhand can reach it without leaving the winch. It lets go of the winch first.
        static void SoloNetBesideWinch()
        {
            var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Haul();b.Order(NetOrder.Release);
            var fish=(System.Collections.Generic.List<NetHaul.Fish>)b.Kit.All;fish.RemoveRange(2,fish.Count-2);
            foreach(var f in fish){f.Kind=MarketFish.Herring;f.Air=b.W.Fishing.Hold.Clock;f.At=Berth.Held;f.Seat=1;}
            fish[0].Seat=0;b.Stand(1,ChestFeet);Check(b.Kit.Request(2,HaulAct.Ice),"one herring in the tub");
            b.Stand(0,ChestFeet);b.Step();fish[0].At=Berth.Held;b.Hire();
            b.Until(()=>b.Rig.Owner==Deckhand.Id && b.Rig.Drive==NetDrive.Recovering,1500,"the last of the net comes in");
            fish[0].At=Berth.Deck;fish[0].Spot=new V(-.9f,0,-3.8f);
            b.Until(()=>!b.Hand.Working,6000,"the deckhand finishes: "+b.Hand.Doing);
            Check(b.Kit.Herring==2 && b.Kit.Boxes==1 && b.Rig.Count==0,$"{b.Kit.Herring} herring in {b.Kit.Boxes} boxes");
        }
        // The deckhand decides to close a part-full box and is called away. The player stows that box and starts another, which stays open.
        static void SoloNetOtherBox()
        {
            var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Haul();b.Order(NetOrder.Release);
            var fish=(System.Collections.Generic.List<NetHaul.Fish>)b.Kit.All;fish.RemoveRange(9,fish.Count-9);var later=fish.GetRange(5,4);fish.RemoveRange(5,4); // later: herring for the second box.
            for(int i=0;i<5;i++){fish[i].Kind=i<4?NetHaul.Large:MarketFish.Herring;fish[i].At=i<4?Berth.Well:Berth.Held;fish[i].Seat=1;fish[i].Air=b.W.Fishing.Hold.Clock;}
            b.Stand(1,ChestFeet);Check(b.Kit.Request(2,HaulAct.Ice),"one herring in the tub");
            b.Hire();b.Until(()=>b.Kit.Count(Berth.Deck)==4,3000,"puts the mackerel down to close that box");
            b.Hand.Order();Check(!b.Hand.Working,"stands by");
            b.W.Fishing.Hold.Stage=Pack.Latched;b.Step();Check(b.Kit.Boxes==1 && b.W.Fishing.Hold.Count==0,"the player stows it");
            b.Stand(0,ChestFeet);b.Step();
            foreach(var f in later){f.Kind=MarketFish.Herring;f.Air=b.W.Fishing.Hold.Clock;f.At=Berth.Held;f.Seat=0;}
            fish.Add(later[0]);Check(b.Kit.Request(1,HaulAct.Ice),"and starts another");fish.AddRange(later.GetRange(1,3));
            b.Hand.Order();b.Step(1000);
            Check(b.W.Fishing.NetTub==1 && !b.Kit.Packing,"the new box stays open: "+b.Hand.Doing);
            Check(b.Kit.Request(1,HaulAct.Ice),"the player fills it");b.Until(()=>b.Kit.All.Count==0,6000,"all of it is boxed");
            Check(b.Kit.Boxes==3 && b.Kit.Herring==5 && b.Kit.Big==4,$"{b.Kit.Boxes} boxes");
        }
        // The player hauls the net with herring for the open box in it, and mackerel lie on deck. The deckhand says who has the winch and stays away from it.
        static void SoloNetYourWinch()
        {
            var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Pull=true;b.Until(()=>b.Kit.Phase==HaulPhase.Gathering,6000,"the ring is shut");b.Pull=false;b.Step();b.Order(NetOrder.Release);
            var fish=(System.Collections.Generic.List<NetHaul.Fish>)b.Kit.All;
            for(int i=0;i<fish.Count;i++){fish[i].Kind=i<4?NetHaul.Large:MarketFish.Herring;if(i<4)fish[i].At=Berth.Deck;fish[i].Spot=NetHaul.Floor;fish[i].Air=b.W.Fishing.Hold.Clock;}
            b.Stand(1,ChestFeet);fish[4].At=Berth.Held;fish[4].Seat=1;Check(b.Kit.Request(2,HaulAct.Ice),"one herring in the tub");
            b.Hire();b.Stand(1,ChestFeet);b.Stand(0,NetDrill.Feet);Check(b.W.NetRequest(1,NetOrder.Claim,b.Rig.Revision),"the player has the winch");
            V at=b.W.Crew[1].Pos;
            for(int i=0;i<500;i++){b.Step();Check(b.Rig.Owner==1 && b.Hand.Doing=="You have the winch",b.Hand.Doing);}
            Check(V.Distance(b.W.Crew[1].Pos,at)<.5f && b.W.Fishing.NetTub==1 && !b.Kit.Packing,"stays there, and the box stays open");
        }
        // Five boxes are used and a rod fish lies on deck, so it holds the last pad. The deckhand keeps the net's fish until the rod fish is gone.
        static void SoloNetWaits()
        {
            foreach(bool held in new[]{false,true})      // held: the rod fish lands while the deckhand has an armful. Otherwise all fish are still in the net.
            {
                var b=new NetBoat();b.W.Fishing.Hold.Slots=5;b.Hire();
                b.Until(()=>held?b.Kit.Held(1)>0:b.Kit.Phase==HaulPhase.Pocket,15000,$"fish to hand, held {held}");
                b.W.Fishing.A=new Rod{Phase=RodPhase.Loose,Fish=310,Revision=6,Point=new V(.9f,.1f,1.5f)};
                int all=b.Kit.All.Count,iced=0;          // all: fish the net brought. iced: most of them on ice at once.
                b.Step(500);
                Check(b.W.Fishing.Pending==1 && b.Kit.All.Count==all && b.Hand.Doing=="Waiting for the rod fish",$"{b.Kit.All.Count} of {all} kept, held {held}: "+b.Hand.Doing);
                b.Until(()=>b.W.Fishing.Pending==0,2000,"the rod fish slips out at the stern");
                Check(b.W.Fishing.Hold.Escaped==1 && b.Kit.All.Count==all,"nothing thrown away before that");
                b.Until(()=>{iced=Math.Max(iced,b.Kit.Count(Berth.Iced));return !b.Hand.Working;},15000,$"the set ends, held {held}");
                Check(iced==4 && b.Kit.Boxes==1 && b.Kit.All.Count==0 && b.Rig.Count==0,$"{iced} iced, {b.Kit.Boxes} boxes, held {held}");
            }
        }
        // The deckhand waits at the open chest with an armful, because a rod fish holds the last pad. Then it is called away, and no fish is lost.
        static void SoloNetCalledAway()
        {
            foreach(bool leak in new[]{false,true})      // leak: a seam opens. Otherwise the player tells the deckhand to stand by.
            {
                var b=new NetBoat();b.W.Fishing.Hold.Slots=5;b.Hire();
                b.Until(()=>b.Kit.Held(1)>0,15000,"an armful");
                b.W.Fishing.A=new Rod{Phase=RodPhase.Loose,Fish=310,Revision=6,Point=new V(.9f,.1f,1.5f)};
                b.Until(()=>b.W.IceOpen && Fishery.AtIce(b.W.Crew[1].Pos,b.W.Cargo),800,"at the open chest");b.Step(50);
                int all=b.Kit.All.Count,arms=b.Kit.Held(1),iced=0; // all: fish the net brought. arms: those it carries. iced: most of them on ice at once.
                Check(arms==4 && b.W.Fishing.Pending==1 && b.Hand.Doing=="Waiting for the rod fish","waits with four fish: "+b.Hand.Doing);
                if(leak){b.W.Risk.Enabled=1;b.W.Risk.Until=-4900;b.W.Risk.Water=new Bilge{Left=100,Holes=Bilge.Port};}
                else b.Hand.Order();
                b.Step(2);
                Check(b.Kit.Held(1)==0 && b.Kit.Count(Berth.Deck)==arms && b.Kit.All.Count==all,$"{b.Kit.All.Count} of {all} left, leak {leak}");
                if(leak)b.Until(()=>b.W.Risk.Water.Holes==0 && b.W.Risk.Water.Total==0,12000,"the leak is mended");
                b.Until(()=>b.W.Fishing.Pending==0,2000,"the rod fish slips out at the stern");
                Check(b.Kit.All.Count==all,$"nothing lost while called away, leak {leak}");
                if(!leak)b.Hand.Order();
                b.Until(()=>{iced=Math.Max(iced,b.Kit.Count(Berth.Iced));return !b.Hand.Working;},15000,$"the set ends, leak {leak}: "+b.Hand.Doing);
                Check(iced==4 && b.Kit.Boxes==1 && b.Kit.All.Count==0 && b.Rig.Count==0,$"{iced} iced, {b.Kit.Boxes} boxes, leak {leak}");
            }
        }
        // The player leaves a full well and a full scoop. The deckhand empties the well first, then tips.
        static void SoloNetTakesOver()
        {
            var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Haul();
            Check(b.Kit.Count(Berth.Pocket)>=NetHaul.MostFish && b.Order(NetOrder.Release),"a full pocket");
            b.ScoopOne();b.ScoopOne();
            Check(b.Kit.Request(2,HaulAct.Scoop) && b.Kit.Count(Berth.Well)==NetHaul.WellFish && b.Kit.Count(Berth.Scoop)==NetHaul.ScoopFish,"well and scoop full");
            b.Hire();
            b.Until(()=>!b.Hand.Working,15000,"the deckhand finishes the set");
            Check(b.Kit.Herring==NetHaul.MostFish && b.Rig.Count==0,b.Kit.Herring+" herring iced");
        }
        static void SoloHeron()=>OnHeron(()=>
        {
            var b=new HandBoat();b.Hand.Target=MarketFish.Mackerel;var ship=b.W.Ship;int shut=0; // shut: boxes behind shut gates.
            for(int t=0;t<48000 && shut<11;t++)
            {
                if(t%50==0 && ship.Plant.NetPhase is 0 or 2)
                {
                    var school=b.W.Grounds.Groups.Where(g=>g.Species==StockKind.Mackerel).OrderByDescending(g=>g.Feeding).First();
                    b.Hull=HandBoat.Still(school.Center-Fishery.Flat(HeronShip.RingCentre));
                }
                b.Run();shut=Enumerable.Range(0,12).Where(i=>ship.Plant.Shut[i]).Sum(i=>ship.Plant.Count[i]);
            }
            b.Run(60);ship.Stow(null); // The last gate closes.
            Console.WriteLine($"      {ship.Booked} boxes booked of {ship.Aboard} in {b.Tick/3000f:F1} min");
            Check(ship.Booked>=11,"boxes booked "+ship.Booked+": "+b.Log.Tail);
        });
        // A loose crate breaks the handwheel below and lies there. The deckhand mends the wheel, unlocks the feed and stows every crate.
        static void SoloHandwheel()=>OnHeron(()=>
        {
            foreach(bool carries in new[]{true,false})   // carries: it has a crate in its arms on deck when the wheel breaks.
            {
                var b=new HandBoat();b.Run();var w=b.W;var ship=w.Ship;var p=ship.Plant;int slot=w.Find(Deckhand.Id);
                int school=Array.FindIndex(w.Grounds.Groups,g=>g.Species==StockKind.Mackerel);
                float hatch=(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2; // Middle of the hatch, model metres from the stern.
                void Fish(int from){for(int n=0;n<4;n++)ship.Trawl.Swing(school,from+n,new System.Numerics.Vector2(0,hatch),default,0,0);} // One box of fish into the hatch.
                bool Holds(bool low)=>w.Crew[slot].Hands==HandPose.Crate && w.Crew[slot].Pos.Y<-1==low; // A crate in its arms, below or on deck.
                Fish(0);b.Until(()=>Holds(true),6000,"a crate below");
                ship.Drop(slot);b.Run(2);int crate=Array.FindIndex(p.Loose,c=>c.On);
                w.Crew[slot].Board(new V(-1.3f,0,8.17f-HeronHull.Mid));Fish(4);Fish(8);
                b.Until(()=>carries?Holds(false):p.Sorted>0,3000,"back at work on deck");
                p.Loose[crate]=new FreeBox{X=.5f,Z=8.67f,Y=.147f,VX=3,On=true};
                b.Until(()=>p.Damage,50,"the crate hits the wheel");
                b.Until(()=>!p.Damage && !p.Locked,4000,$"the wheel is mended and the feed is open, carries {carries}");
                b.Until(()=>p.Count.Sum()==3 && ship.Aboard==3 && !p.Shut.Contains(false),9000,$"three crates stowed, carries {carries}");
                Check(b.Log.Saw("Mending the handwheel"),"says what it does");
            }
        });
        // Shrimp: the captain tows across the mud and stops. Everything else is the deckhand's.
        static void SoloShrimp()=>OnHeron(()=>
        {
            var b=new HandBoat();b.Hand.Target=MarketFish.Shrimp;var trawl=b.W.Ship.Trawl;var plant=b.W.Ship.Plant;
            int first=Array.FindIndex(b.W.Grounds.Groups,g=>g.Species==ShrimpGround.Kind);
            for(int patch=first;patch<first+ShrimpGround.All.Length && b.W.Ship.Booked<7 && b.Tick<48000;patch++)
            {
                var mud=b.W.Grounds.Groups[patch].Center;V at=mud-V.UnitZ*70;float speed=0;
                if(patch==first)                 // Too fast for the winch: the deckhand says so and waits.
                {
                    b.Hull=Hull(at,2);b.Until(()=>b.Hand.Doing.StartsWith("Slow down"),3000,"asks to slow down");
                    b.Run(500);Check(trawl.Shrimping && plant.NetPhase==0 && b.Hand.Doing=="Slow down to shoot the net","shoots at speed: "+b.Hand.Doing);
                }
                b.Hull=HandBoat.Still(at);b.Until(()=>trawl.Shrimping && plant.NetPhase==2,6000,"net in the water");
                while(at.Z<mud.Z+55)
                {
                    speed=Math.Clamp(speed+(speed<1.2f || trawl.Above<1.5f && !trawl.Slack?.1f:trawl.Above>2.5f && !trawl.Slack?-.1f:0)*Motor.Dt*(speed<1.2f?10:1),0,2);
                    at.Z+=speed*Motor.Dt;b.Hull=Hull(at,speed);b.Run();
                }
                Check(trawl.Bag>=6,"scoops from the tow, "+trawl.Bag);
                b.Hull=Hull(at);
                b.Until(()=>plant.NetPhase==0 && !trawl.Landed && trawl.Loose.Count==0 && plant.Raw+plant.Sorted+plant.Cut+plant.Waiting==0 && !trawl.Table.Busy
                    && !Array.Exists(plant.Crew,h=>h.Box) && !Array.Exists(plant.Shut,x=>!x),20000,"catch stowed");
                b.Run(60);b.W.Ship.Stow(null);Console.WriteLine($"      {b.W.Ship.Booked} boxes after {b.Tick/3000f:F1} min");
            }
            Check(b.W.Ship.Booked>=7,"shrimp boxes "+b.W.Ship.Booked+": "+b.Log.Tail);
        });
        // Scallops: the captain tows slowly over two beds, stops the engine when a boulder holds the dredge, and stops for the haul. The deckhand does the rest.
        static void SoloScallop()=>OnBed(RegionId.BellBank,()=>
        {
            // Beside a bed, with only rock in the dredge: which stops are meant for the deckhand.
            {
                var one=new HandBoat();one.Hand.Target=MarketFish.Scallop;var ship=one.W.Ship;V at=ScallopGround.All[0].Point+new V(25,0,-52);
                one.Hull=HandBoat.Still(at);one.Until(()=>ship.Trawl.Dredging && ship.Plant.NetPhase==2,9000,"dredge in the water");
                // lever: the engine setting. v: her speed, metres a second.
                void Creep(int ticks,float lever,float v,string what){for(;ticks>0;ticks--){one.W.Throttle=lever;at.Z+=v*Motor.Dt;one.Hull=Hull(at,v);one.Run();Check(ship.Plant.NetPhase==2,"it hauls "+what);}}
                Creep(2600,.4f,1.2f,"under way");Check(ship.Trawl.Bag>0 && ship.Trawl.Keep==0,"rock and nothing else, "+ship.Trawl.Bag);
                Creep(600,.06f,.45f,"on a slow, steady tow");Creep(600,-.06f,.2f,"while she is slowed down in reverse");
                Creep(200,0,.2f,"after 4 seconds");one.Hand.Order();Check(!one.Hand.Working,"stands by");
                Creep(600,.3f,.8f,"while it stands by");Creep(10,0,.2f,"while it stands by");one.Hand.Order(); // She has stopped again before it is called back.
                Creep(50,0,.2f,"after 1 second, because of a stop before");Creep(185,0,.2f,"before 5 seconds");
                one.Until(()=>ship.Plant.NetPhase==3,300,"it hauls after 5 seconds");
            }
            var b=new HandBoat();b.Hand.Target=MarketFish.Scallop;var trawl=b.W.Ship.Trawl;var plant=b.W.Ship.Plant;
            int slowRock=0,slowFree=0; // Ticks below a knot with only rock in the dredge, and after a boulder let go.
            for(int tow=0;tow<9 && b.W.Ship.Booked<7 && b.Tick<60000;tow++)
            {
                var ground=ScallopGround.All[6+tow/3];var bed=ground.Point;V at=bed-V.UnitZ*52;at.X=ground.Boulder(tow%3).X; // Straight at a boulder, on North shell, whose beds lie side by side on this course.
                b.Hull=HandBoat.Still(at);b.Until(()=>trawl.Dredging && plant.NetPhase==2,9000,"dredge in the water");
                float v=0;int slack=0;bool met=false; // met: a boulder has held it on this tow. The others: her speed, metres a second, and ticks until the skipper gives power again after a boulder, two seconds after it let go.
                void Sail(float push)
                {
                    b.W.Throttle=push;
                    v+=(HeronHull.Thrust*push/HeronHull.DryKg+Hydro.Drag(v)*HeronHull.DragScale-v*MathF.Abs(v)*HeronHull.NetDrag+trawl.Hold.Z/HeronHull.DryKg)*Motor.Dt;
                    at.Z+=v*Motor.Dt;b.Hull=Hull(at,v);b.Run();
                }
                while(at.Z<bed.Z+55)
                {
                    slack=trawl.Fast?100:slack-1;met|=trawl.Fast;
                    float pace=trawl.Keep==0 || !met?.45f:1.2f; // Below a knot until the boulder, at first with only rock in the dredge.
                    Sail(slack>0?0:v<pace?.4f:0);
                    slowRock+=trawl.Keep==0 && trawl.Bag>0 && v<.5f?1:0;slowFree+=slack>0 && !trawl.Fast && v<.5f?1:0;
                    Check(plant.NetPhase==2,$"it hauls in the middle of a tow, with {trawl.Keep} scallops at {v:F1} m/s");
                }
                Check(trawl.Keep>0,"scallops from the tow, "+trawl.Keep);
                for(int n=0;n<1500 && plant.NetPhase==2;n++)Sail(0);
                Check(plant.NetPhase==3,"it hauls once the skipper stops");b.Hull=Hull(at);
                b.Until(()=>plant.NetPhase==0 && !trawl.Landed && trawl.Loose.Count==0 && plant.Raw+plant.Sorted+plant.Cut+plant.Waiting==0 && !trawl.Shuck.Busy
                    && !Array.Exists(plant.Crew,h=>h.Box) && !Array.Exists(plant.Shut,x=>!x),20000,"catch stowed");
                b.Run(60);b.W.Ship.Stow(null);
            }
            Console.WriteLine($"      {b.W.Ship.Booked} boxes after {b.Tick/3000f:F1} min");
            Check(slowRock>100 && slowFree>50,$"both pauses were played, {slowRock} and {slowFree} ticks");
            Check(b.W.Ship.Booked>=7,"scallop boxes "+b.W.Ship.Booked+": "+b.Log.Tail);
        });
        static void SoloCrab()=>OnNorthbound(()=>
        {
            var b=new HandBoat();var ship=b.W.Crab;var ground=CrabGround.All[1].Point;
            var slow=HandBoat.Still(ground);b.Hull=new Frame(slow.Origin,slow.Rotation,new V(0,0,2),V.Zero,slow.Origin); // Too fast for a pot.
            b.Run(500);Check(b.Hand.Doing=="Slow down to set a pot" && ship.Pots.All(p=>p.State==CrabPotState.Aboard),"asks to slow down: "+b.Hand.Doing);
            // One pot is down and the boat stays beside it: there is room for more, so it asks to move on.
            b.Hull=HandBoat.Still(ground-V.UnitZ*24);b.Until(()=>ship.Rail<0 && ship.Pots.Any(p=>p.State==CrabPotState.Down),6000,"a pot goes down");
            b.Run(100);Check(ship.Hooks(b.Hull) && b.Hand.Doing=="Move on for the next pot","asks to move on: "+b.Hand.Doing);
            for(int t=0;t<48000 && ship.Live.Count(x=>x.Latched)<6;t++) // The fifth and sixth come from pots that it sets again.
            {
                if(t%100==0 && ship.Rail<0 && ship.Table==0)
                {
                    int down=ship.Pots.Count(p=>p.State==CrabPotState.Down),used=ship.Live.Count(x=>x.Place!=BasketPlace.None);
                    if(down+used<4)b.Hull=HandBoat.Still(ground+V.UnitZ*16*(down-1.5f));
                    else if(down==4 || b.Hand.Doing=="Pots are down") // Otherwise she stays where the last one came up, and it goes over the side there again.
                    {
                        var next=ship.Pots.Where(p=>p.State==CrabPotState.Down).OrderBy(p=>p.Since).First();
                        b.Hull=HandBoat.Still(next.Point-Fishery.Flat(NorthboundHull.Launcher));
                    }
                }
                b.Run();
            }
            ship.Stow(null);int crab=ship.Live.Where(x=>x.Booked).Sum(x=>x.Count),dollars=Prices.Of(MarketFish.JonahCrab,Prices.Now)*crab/100;
            Console.WriteLine($"      ${dollars}, {crab} crab in {b.Tick/3000f:F1} min");
            Check(ship.Booked==6 && crab==480,$"{crab} crab in {ship.Booked} baskets: "+b.Log.Tail);
        });

        // A ground with a pot and a half of crab left. The deckhand takes them all, sets no pot where nothing is left, brings the rest home and
        // fishes on at the next ground. The captain only steers: to the pot that the readout names, or where the deckhand asks to go.
        static void SoloEmpty()=>OnNorthbound(()=>
        {
            var b=new HandBoat();var ship=b.W.Crab;
            int at=0;bool told=false;ship.Stock[0]=120; // at: ground the captain steers for. told: the deckhand has said that it is empty.
            for(int t=0;t<48000 && ship.Live.Count(x=>x.Latched)<3;t++)
            {
                if(t%100==0 && ship.Rail<0 && ship.Table==0)
                {
                    if(b.Hand.Doing.StartsWith("No crab left here")){told=true;at=1;}
                    int down=ship.Pots.Count(p=>p.State==CrabPotState.Down);
                    if(b.Hand.Doing is "Pots are down" or "No crab left there, fetch the pots")
                        b.Hull=HandBoat.Still(ship.Pots.Where(p=>p.State==CrabPotState.Down).OrderBy(p=>p.Since).First().Point-Fishery.Flat(NorthboundHull.Launcher));
                    else if(b.Hand.Doing!="Lifting a pot" && b.Hand.Doing!="Pot still filling")b.Hull=HandBoat.Still(CrabGround.All[at].Point+V.UnitZ*16*(down-1.5f));
                }
                b.Run();
                Check(b.Hand.Doing!="Move on for the next pot" || at==1 || ship.Spare(0)>0,"sent on to set a pot where no crab are left for it");
                Check(ship.Rail<0 || ship.Pose.Phase!=Minnow.Pots.SetPhase.Ready || at==1 || ship.Spare(0)>0,"a pot for a ground without crab");
            }
            var got=ship.Live.Where(x=>x.Latched).Select(x=>(int)x.Count).ToArray(); // Crab in each basket.
            Check(told && ship.Stock[0]==0 && got.SequenceEqual(new[]{80,40,80}),$"told {told}, baskets {string.Join(" ",got)}, {ship.Stock[0]} crab left: "+b.Hand.Doing+" "+b.Log.Tail);
        });
        // The breaker trips while a pot hangs at the rail. The deckhand goes below, resets it and brings the pot aboard.
        static void SoloBreaker()=>OnNorthbound(()=>
        {
            var b=new HandBoat();var ship=b.W.Crab;var ground=CrabGround.All[1].Point;
            b.Hull=HandBoat.Still(ground);b.Until(()=>ship.Pots.Any(p=>p.State==CrabPotState.Down),6000,"a pot goes down");
            b.Hull=HandBoat.Still(ship.Pots.First(p=>p.State==CrabPotState.Down).Point-Fishery.Flat(NorthboundHull.Launcher));
            b.Until(()=>ship.Rail>=0 && ship.Pose.Phase==Minnow.Pots.SetPhase.Hauling,15000,"the pot is coming up");
            ship.Step(b.W.Crew,b.Keys,b.Hull,false,true,b.W.Fishing.Hold.Clock,83); // One tick with the engine overheated.
            Check(!ship.Power && ship.Rail>=0,"the breaker trips with the pot at the rail");
            b.Until(()=>ship.Power,3000,"the deckhand resets the breaker");
            b.Until(()=>ship.Rail<0 && ship.Table>0,6000,"and lifts the pot");
        });

        // Both seams open and the intake fouled, with nobody but the deckhand to see to them. It does so on every boat, and even while it stands by.
        static void SoloRepairs()
        {
            foreach(Boat boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
            {
                try
                {
                    Deck.Use(boat);
                    var b=new HandBoat();b.Hand.Working=false;var w=b.W;
                    w.Risk.Enabled=1;w.Risk.Until=-4900;w.Risk.Water=new Bilge{Left=900,Right=900,Holes=3};
                    b.Until(()=>w.Risk.Water.Holes==0 && w.Risk.Water.Total==0,12000,boat+" stays afloat");
                    int took=b.Tick;b.Run(200);
                    Check(w.Risk.Water.Pump==0 && w.Crew[1].Patch==0 && b.Hand.Doing=="Standing by",boat+": pump off and patch back");
                    w.PracticeIntake();w.Throttle=1;b.Until(()=>w.Readings.Blocked!=0,2000,"fouled");w.Throttle=0;int fouled=b.Tick;
                    b.Until(()=>w.Readings.Blocked==0,3000,boat+" intake clear");
                    Console.WriteLine($"      {boat}: dry after {took/50} s, intake clear {(b.Tick-fouled)/50} s after it fouled");
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
        }

        // The first contract from the pier to the last sale, by one player with the deckhand: a real hull, the game's own autopilot, books and save file.
        // The captain draws the way on the chart and never fishes, so a player who does will earn more.
        static void SoloContract()
        {
            string folder=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")),save=Path.Combine(folder,"company");
            Directory.CreateDirectory(folder);
            try
            {
                var me=Guid.NewGuid();Payday p=null;int opened=0;
                void Open(){p=new Payday(PortCodec.Load(save),b=>PortCodec.Save(save,b),7+opened++);Check(p.Join(me,"Solo",1)==0,"seat after a reload");}
                Open();Check(p.Book.Alone && !p.Book.Hired,"alone at the desk");
                bool replayed=false;                                 // The day that was cut off by closing the game has been started again.
                for(int day=1;p.Book.Stage!=TripStage.Cleared;day++)
                {
                    Check(day<=5 && p.Book.Stage!=TripStage.Failed,"contract lost, sold "+string.Join(" ",p.Book.Days.Select(d=>d.Gross))+" of "+p.Book.Target);
                    Check(p.Depart(1,p.Book.Revision) && p.Book.Hired,"leaves the pier with a deckhand");
                    var b=new PathBoat(Harbor.Berth){Burst=true};var w=b.W;
                    w.StartTrip(p.Book.Last.Seed);w.EnableGrounds(p.Book.Last.Seed);
                    int slot=w.Join(Deckhand.Id);var hand=new Deckhand(w,slot);var log=new HandLog();b.Table();
                    b.Hands=keys=>{keys[slot]=hand.Step(b.Tick,b.Hull);log.See(hand.Doing,b.Tick);};
                    bool home=false,over=false;int moves=0;var stops=new List<V>(); // home: on the way back. over: the day has ended. stops: where she has lain.
                    while(!over)
                    {
                        // Back with six boxes, or with five minutes left.
                        if(!home && (w.Fishing.Hold.Full && w.Fishing.Hold.Carrier==0 || p.Left<15000)){home=true;w.DropPath(PathEnd.Stopped);}
                        if(home && w.Path==null && Harbor.Safe(b.Hull))break;
                        if(w.Path==null && b.Tick%50==0 && w.Fishing.Owned(Deckhand.Id)<0 && w.Fishing.Hold.Carrier==0)
                        {
                            V here=Fishery.Flat(b.Hull.Origin);
                            if(home && Harbor.Inside(b.Hull)){}          // She only has to lose her way.
                            else if(home)
                            {
                                // Straight home, or by way of a place where she has lain when land is between.
                                if(b.Draw(true,Harbor.Berth)!=null)stops.Exists(s=>b.Draw(true,s,Harbor.Berth)==null);
                            }
                            else if(log.For(b.Tick)>250 && hand.Doing=="Waiting for feeding fish")
                            {
                                // The nearest feeding school that she can sail straight to. She stops short of it, so that it is in reach of a rod.
                                foreach(var school in w.Grounds.Groups.Where(g=>g.Species==StockKind.Mackerel && g.Feeding>1).OrderBy(g=>Inlet.Range(g.Center,here)))
                                {
                                    V way=Fishery.Flat(school.Center)-here;
                                    if(way.Length()<Autopilot.Shortest+4)way=V.Normalize(way+V.UnitX*.01f)*(Autopilot.Shortest+14);
                                    if(b.Draw(false,here+way*(1-9/way.Length()))==null){moves++;stops.Add(here);break;}
                                }
                            }
                        }
                        b.Step();p.Observe(b.Hull);over=p.Tick(w.Fishing,w.Risk.End);
                        if(day==2 && !replayed && b.Tick==9000)break; // The game closes at sea.
                    }
                    if(day==2 && !replayed){replayed=true;day--;Open();Check(p.Book.Stage==TripStage.Replay && p.Book.Alone,"the day starts again after a reload");continue;}
                    Check(!over && w.Risk.End==Loss.None,$"back in time: at {b.Hull.Origin}, going home {home}, {b.Draw(true,Harbor.Berth)}, path {w.PathOver}, minutes left {p.Left/3000f:F1}, {w.Risk.End}, {w.Fishing.Hold.Total} fish, "+log.Tail);
                    p.Observe(b.Hull);Check(p.SetLines(1,p.Book.Generation,p.Book.Lines,b.Hull,true),$"ties up, {Inlet.Range(b.Hull.Origin,Harbor.Berth)} m off, lines {p.Book.Lines}");
                    Check(p.Bell(1,p.Book.Generation,p.Book.Lines,b.Hull,w.Fishing),"sale "+p.Error);
                    Console.WriteLine($"      day {day}: ${p.Book.Last.Gross}, {w.Fishing.Hold.Total} fish, {moves} moves, {b.Tick/3000f:F1} min, ${p.Book.Banked} of ${p.Book.Target}");
                    Check(p.Book.Last.Crew.Length==1,"the deckhand is not in the books");
                    int stage=(int)p.Book.Stage;Open();Check((int)p.Book.Stage==stage && p.Book.Last.Crew.Length==1,"a one player receipt loads again");
                    Check(p.Pay(1,p.Book.Revision,new[]{25}),"wages");
                }
                // A friend joins at the pier: from now on it is an ordinary crew.
                Check(p.Join(Guid.NewGuid(),"Friend",2)==1 && !p.Book.Alone && p.Depart(1,p.Book.Revision) && !p.Book.Hired,"no deckhand once two sail");
            }
            finally{Directory.Delete(folder,true);}
        }
    }
}

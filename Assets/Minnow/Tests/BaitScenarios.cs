using System;
using System.Linq;
using Minnow.Pots;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;

namespace Minnow
{
    // The bait station of the Northbound: chopping, carrying, hanging the bait in the pot, and going over the side with it.
    public static partial class Scenarios
    {
        // Input of crew slot i that looks at a place at the bait bench. at: model metres. press: the knife comes down.
        static Command AtBench(CrabTrip b,int i,F at,bool press)
        {
            var to=at-new F(b.W.Crew[i].Pos.X,b.W.Crew[i].Pos.Z+NorthboundHull.Mid);
            return new Command{Yaw=MathF.Atan2(to.X,to.Y)*57.29578f,Pitch=MathF.Atan2(SortTable.Eye-BaitBench.Top-SortTable.Over,to.Length())*57.29578f,Keys=press?Buttons.Reel:0};
        }
        // One blow of player id. at: model metres.
        static void Chop(CrabTrip b,ulong id,F at)
        {
            int i=b.W.Find(id);
            b.Inputs[i]=AtBench(b,i,at,false);b.Run(16);
            b.Inputs[i]=AtBench(b,i,at,true);b.Run();
            b.Inputs[i]=default;
        }
        // The mark of fish k on the bench. side: -1 toward its tail, 1 toward its head.
        static F Mark(BaitBench bench,int k,int side){bench.Place(k,out var at,out float yaw);return at+new F(MathF.Sin(yaw),MathF.Cos(yaw))*side*BaitBench.Mark;}
        // Player id chops a full jar without one bad blow.
        static void FillJar(CrabTrip b,ulong id)
        {
            b.Stand(id,BaitBench.Spot);
            for(int t=0;t<60 && !b.Ship.Bench.Busy;t++)b.Run();
            int had=b.Ship.Jars;
            for(int k=0;k<BaitBench.Most;k++)foreach(int side in new[]{-1,1})Chop(b,id,Mark(b.Ship.Bench,k,side));
            Check(b.Ship.Jars==had+1 && !b.Ship.Bench.Busy,"eight good blows fill a jar");
        }
        // Keeps the eyes of whoever is in the pot on the hook.
        static Command AtHook(CrabTrip b)
        {
            var to=InPot.Hook(b.W.Fishing.Hold.Clock+1)-InPot.Eye; // The clock moves on before the host looks.
            return new Command{Yaw=MathF.Atan2(to.X,to.Z)*57.29578f,Pitch=-MathF.Asin(to.Y/to.Length())*57.29578f,Keys=Buttons.Reel};
        }

        static void BaitBenchWork()=>OnNorthbound(()=>
        {
            Check(NorthboundFloor().Any(p=>V.Distance(p,BaitBench.Spot)<.15f),"no way to the bait bench");
            Check(Deck.Blocked(new V(-3.9f,0,BaitBench.Spot.Z),1.78f,0),"walks through the bait bench");
            var b=new CrabTrip(2);var bench=b.Ship.Bench;
            b.Stand(1,BaitBench.Spot+V.UnitZ*.4f);b.Stand(2,BaitBench.Spot-V.UnitZ*.4f);
            for(int n=0;n<200;n++)                                   // However they hop, all fish stay on the bench and apart.
            {
                for(int k=0;k<BaitBench.Most;k++)
                {
                    bench.Fish[k].Hits=(byte)(n*7+k&63);bench.Place(k,out var at,out _);
                    Check(at.X>BaitBench.Port+.3f && at.X<BaitBench.Starboard-.1f && at.Y>BaitBench.Aft+.25f && at.Y<BaitBench.Fore-.25f,"fish off the bench "+at);
                    for(int j=0;j<k;j++){bench.Place(j,out var other,out _);Check(MathF.Abs(at.X-other.X)>.2f || MathF.Abs(at.Y-other.Y)>.55f,"fish on top of each other");}
                }
            }
            Array.Clear(bench.Fish,0,BaitBench.Most);
            Chop(b,1,Mark(bench,1,1));Check(bench.Fish[1].Cuts==2 && bench.Fish[1].Hits==1,"a good blow cuts one mark");
            bench.Place(1,out var middle,out _);
            Chop(b,1,middle);Check(bench.Fish[1].Cuts==0 && bench.Fish[1].Hits==2,"a blow between the marks spoils the cut");
            b.Run(16);b.Inputs[0]=AtBench(b,0,Mark(bench,1,1),true);b.Run(60);
            Check(bench.Fish[1].Hits==3,"holding the button is one blow");
            b.Inputs[0]=default;b.Run();
            // A crewmate's hand under the knife.
            var mark=Mark(bench,0,1);
            b.Inputs[1]=AtBench(b,1,mark,false);Chop(b,1,mark);
            Check(bench.Hurt(1) && !bench.Hurt(0) && CrabGuide.Hint(b.Ship,1,b.W.Crew[1].Pos,false,false)=="Watch your fingers","the knife hurts a hand under it");
            b.Inputs[1]=default;
            FillJar(b,1);
            Check(!b.Ship.Jar(0),"a full jar waits on the bench");
            b.Must(1,CrabJob.Jar);b.Run();
            Check(b.Ship.Jar(0) && b.Ship.Jars==0 && b.W.Crew[0].Hands==HandPose.Crate && !b.Do(1,CrabJob.Jar),"takes one jar");
            b.W.Act(0,ActionKey.Drop,b.Hull);b.Run();
            Check(!b.Ship.Jar(0) && b.Ship.Jars==1 && b.W.Crew[0].Hands==HandPose.Idle,"G puts it back");
            b.Must(1,CrabJob.Jar);b.W.Crew[0].KnockDown();b.Run();
            Check(!b.Ship.Jar(0) && b.Ship.Jars==1,"a fall loses no bait");
            b.W.Crew[0].Board(BaitBench.Spot);
            b.Must(1,CrabJob.Jar);b.W.Leave(1);b.Run();
            Check(b.Ship.Jars==1,"nor does a player who leaves");
            b.W.Join(1);b.Run();
            for(int n=1;n<BaitBench.Shelf;n++)FillJar(b,1);
            b.Run(200);Check(!b.Ship.Bench.Busy && b.Ship.Jars==BaitBench.Shelf,"four jars are enough");
        });

        static void BaitInPot()=>OnNorthbound(()=>
        {
            var b=new CrabTrip(3);
            FillJar(b,3);b.Must(3,CrabJob.Jar);
            b.Stand(1,NorthboundHull.Brake);b.Stand(2,NorthboundHull.Guide);b.Stand(3,NorthboundHull.Sorting);
            Check(!b.Do(3,CrabJob.Climb),"no pot to climb into");
            b.Must(1,CrabJob.Launch);b.Run();
            b.Must(3,CrabJob.Climb);b.Run();
            ref var crew=ref b.W.Crew[2];
            Check(crew.Mode==Mode.InPot && b.Ship.Inside==2 && crew.Hands==HandPose.Idle && V.Distance(crew.Pos,InPot.Body(b.Ship.Pose))<.01f,"lies in the pot");
            b.W.Act(2,ActionKey.Use,b.Hull);Check(crew.Mode==Mode.InPot,"a double press does not bring them out");
            b.Inputs[2]=AtHook(b);b.Inputs[2].Yaw+=20;b.Run(60);Check(b.Ship.Hang==0,"the hook must be in the crosshair");
            for(int t=0;t<60;t++){b.Inputs[2]=AtHook(b);b.Run();}
            Check(b.Ship.Hang>.4f && b.Ship.Hang<.6f,"half of the bait hangs");
            // A guest sees all of that.
            int epoch=-1,seen=-1;var copy=NorthboundShip.Read(b.Ship.Write(1,1),ref epoch,ref seen);
            Check(copy!=null && copy.Inside==2 && copy.Jar(2) && MathF.Abs(copy.Hang-b.Ship.Hang)<.01f && copy.Bench.Batch==b.Ship.Bench.Batch && copy.Bench.Busy==b.Ship.Bench.Busy,"guest sees who is in the pot");
            b.W.Act(2,ActionKey.Use,b.Hull);b.Run();
            Check(crew.Mode==Mode.Deck && V.Distance(crew.Pos,NorthboundHull.Sorting)<.001f && b.Ship.Jar(2) && crew.Hands==HandPose.Crate,"climbs out with the jar");
            b.Must(3,CrabJob.Climb);
            for(int t=0;t<130;t++){b.Inputs[2]=AtHook(b);b.Run();}
            Check(b.Ship.Pots[b.Ship.Rail].Bait && !b.Ship.Jar(2) && b.Ship.Hang==0,"the bait hangs");
            copy=NorthboundShip.Read(b.Ship.Write(1,2),ref epoch,ref seen);Check(copy.Pots[copy.Rail].Bait,"guest sees the bait");
            b.W.Act(2,ActionKey.Use,b.Hull);b.Inputs[2]=default;b.Run();
            Check(crew.Mode==Mode.Deck && !b.Ship.Jar(2) && crew.Hands==HandPose.Idle,"climbs out with empty hands");
            // It fills in two minutes and forty seconds, against four minutes.
            b.Work(1,2,"baited pot");
            int set=Array.FindIndex(b.Ship.Pots,p=>p.State==CrabPotState.Down);
            Check(b.Ship.Pots[set].Bait && crew.Mode==Mode.Deck,"bait goes down with the pot");
            b.Run((int)(NorthboundShip.SoakTicks/NorthboundShip.BaitRate)-20);Check(b.Ship.BuoyCrab==NorthboundShip.PerBasket-1,"not full yet "+b.Ship.BuoyCrab);
            b.Run(40);Check(b.Ship.BuoyCrab==NorthboundShip.PerBasket,"full in two thirds of the time "+b.Ship.BuoyCrab);
            b.Must(1,CrabJob.Recover);b.Work(1,2,"baited pot up");
            Check(b.Ship.Table==NorthboundShip.PerBasket && !b.Ship.Pots.Any(p=>p.Bait),"the crab ate the bait");
        });

        // The skipper of a boat with a deckhand chops a jar and takes it. click: presses of E so far.
        static void CarryJar(HandBoat b,ref int click)
        {
            var ship=b.W.Crab;
            b.W.Crew[0].Board(BaitBench.Spot);
            for(int k=0;k<BaitBench.Most;k++)for(int n=0;n<2;n++)
            {
                var at=Mark(ship.Bench,k,n*2-1)-new F(b.W.Crew[0].Pos.X,b.W.Crew[0].Pos.Z+NorthboundHull.Mid);
                var look=new Command{Yaw=MathF.Atan2(at.X,at.Y)*57.29578f,Pitch=MathF.Atan2(SortTable.Eye-BaitBench.Top-SortTable.Over,at.Length())*57.29578f};
                b.Keys[0]=look;b.Run(16);look.Keys=Buttons.Reel;b.Keys[0]=look;b.Run();
            }
            b.Keys[0]=default;b.Run();
            Check(ship.Jars==1 && b.W.CrabRequest(1,++click,CrabJob.Jar,b.Hull),"a jar to carry");
        }
        // The hired deckhand waits for a jar on its way to the pot and for whoever is in it, and never tips them over the side.
        static void BaitDeckhand()=>OnNorthbound(()=>
        {
            var b=new HandBoat();var ship=b.W.Crab;int click=0;
            b.Hull=HandBoat.Still(Harbor.Berth);                 // No crab ground, so it keeps the pots aboard while the bait is chopped.
            CarryJar(b,ref click);
            b.Hull=HandBoat.Still(CrabGround.All[1].Point);
            b.Until(()=>ship.Rail>=0,6000,"a pot on the launcher");
            b.Run(1500);Check(ship.Open && b.Hand.Doing=="Waiting for the bait","waits for the jar: "+b.Hand.Doing);
            b.W.Crew[0].Board(NorthboundHull.Sorting);
            Check(b.W.CrabRequest(1,++click,CrabJob.Climb,b.Hull),"climbs in");
            b.Run(1500);Check(ship.Open && b.W.Crew[0].Mode==Mode.InPot,"waits for whoever is in the pot");
            b.W.Act(0,ActionKey.Use,b.Hull);b.Run();b.W.Act(0,ActionKey.Drop,b.Hull);b.Run();
            Check(ship.Jars==1 && ship.Inside<0,"out again, jar back");
            b.Until(()=>ship.Pots.Any(p=>p.State==CrabPotState.Down),3000,"then the pot goes down");
            // A basket on the deck where E does something else too: a jar stands on the bench, a pot is ready to launch.
            foreach(var at in new[]{BaitBench.Spot,NorthboundHull.Guide-V.UnitX*.8f,NorthboundHull.Brake,NorthboundHull.Sorting})
            {
                ship.Live[0]=new Basket{Place=BasketPlace.Deck,Point=at,Count=5,Id=9};
                b.Until(()=>ship.Live[0].Place==BasketPlace.Well && ship.Live[0].Latched,6000,"a basket at "+at);
                ship.Live[0]=default;
            }
            // The return pipe blocks while it waits. It clears the pipe before the crab lose their grade, and then waits on.
            foreach(bool inside in new[]{false,true})
            {
                b=new HandBoat();ship=b.W.Crab;click=0;b.Hull=HandBoat.Still(Harbor.Berth);
                CarryJar(b,ref click);
                ship.Live[0]=new Basket{Place=BasketPlace.Well,Count=5,Id=9,Latched=true,Clock=true,Booked=true};
                b.Hull=HandBoat.Still(CrabGround.All[1].Point);
                b.Until(()=>ship.Open,6000,"a pot to wait at");
                b.W.Crew[0].Board(NorthboundHull.Sorting);
                if(inside)Check(b.W.CrabRequest(1,++click,CrabJob.Climb,b.Hull),"climbs in before the pipe blocks");
                b.Until(()=>ship.Blocked,10000,"the pipe blocks");
                b.Until(()=>!ship.Blocked,2000,"clears the pipe while it waits");
                b.Run(1500);
                Check(ship.Live[0].LostAt==0 && ship.Open && b.Hand.Doing=="Waiting for the bait" && ship.Inside==(inside?0:-1),"waits on, and the crab keep their grade: "+b.Hand.Doing);
            }
            // The wait ends just after it set a basket in a well, and a boat that is too fast holds the pot at the rail. It latches the well first.
            b=new HandBoat();ship=b.W.Crab;click=0;b.Hull=HandBoat.Still(Harbor.Berth);
            CarryJar(b,ref click);
            b.Hull=HandBoat.Still(CrabGround.All[1].Point);
            b.Until(()=>ship.Open,6000,"a pot to wait at once more");
            ship.Live[0]=new Basket{Place=BasketPlace.Receiver,Count=5,Id=9};
            b.Until(()=>ship.Live[0].Place==BasketPlace.Well,3000,"sets the basket in a well");
            Check(!ship.Live[0].Latched && ship.Open,"not latched yet");
            b.W.Act(0,ActionKey.Drop,b.Hull);
            var still=b.Hull;b.Hull=new Frame(still.Origin,still.Rotation,V.UnitZ*3,V.Zero,still.Origin);
            b.Run(CrabWater.Limit+500);
            Check(!ship.AnyJar && ship.Rail>=0 && ship.Live[0].Latched && ship.Live[0].LostAt==0,"latched before it works the pot: "+b.Hand.Doing);
        });

        static void BaitOverboard()=>OnNorthbound(()=>
        {
            foreach(bool hung in new[]{false,true})              // Before the bait hangs, and after.
            {
                var b=new CrabTrip(3);
                FillJar(b,3);b.Must(3,CrabJob.Jar);
                b.Stand(1,NorthboundHull.Brake);b.Stand(2,NorthboundHull.Guide);b.Stand(3,NorthboundHull.Sorting);
                b.Must(1,CrabJob.Launch);b.Must(3,CrabJob.Climb);
                for(int t=0;hung && t<130;t++){b.Inputs[2]=AtHook(b);b.Run();}
                b.Inputs[2]=default;
                Check(CrabGuide.Rail(b.Ship).StartsWith("Somebody is in the pot!"),"the winch is warned");
                bool tried=false;                                 // They pressed E while it slid.
                for(int t=0;t<600 && b.Ship.Inside>=0;t++)
                {
                    b.Inputs[0].Keys=Buttons.Reel;b.Inputs[1].Keys=Buttons.Ease;b.Run();
                    if(b.Ship.Inside<0)break;
                    Check(V.Distance(b.W.Crew[2].Pos,InPot.Body(b.Ship.Pose))<.01f,"rides in the pot");
                    if(b.Ship.Open)continue;
                    b.W.Act(2,ActionKey.Use,b.Hull);tried=true;
                    Check(b.W.Crew[2].Mode==Mode.InPot,"gets out of a sliding pot");
                }
                var s=b.W.Crew[2];
                Check(tried && s.Mode==Mode.Swim && b.Hull.Local(s.Pos).X>NorthboundHull.Width/2 && !b.Ship.Jar(2) && b.Ship.Jars==0,"goes over the side with the pot, "+s.Mode+" "+b.Hull.Local(s.Pos));
                b.Work(1,2,"pot after the swimmer");
                Check(b.Ship.Pots.First(p=>p.State==CrabPotState.Down).Bait==hung,"only bait that hangs fishes");
                b.Run(50);Check(b.W.Crew[2].Mode==Mode.Swim && MathF.Abs(b.W.Crew[2].Pos.Y+1.22f)<.3f,"swims at the surface "+b.W.Crew[2].Pos);
            }
            // Whatever else takes somebody out of the pot leaves it free for the next one.
            foreach(string how in new[]{"leave","respawn","board","wave"})
            {
                var b=new CrabTrip(3);
                FillJar(b,3);b.Must(3,CrabJob.Jar);b.Stand(1,NorthboundHull.Brake);b.Stand(3,NorthboundHull.Sorting);
                b.Must(1,CrabJob.Launch);b.Must(3,CrabJob.Climb);b.Run();
                if(how=="leave")Check(b.W.ReleaseSeat(3).Mode==Mode.Deck,"leaves the seat standing");
                else if(how=="respawn")b.W.Act(2,ActionKey.Respawn,b.Hull);
                else if(how=="board")b.W.Crew[2].Board(NorthboundHull.Sorting);
                else b.W.Crew[2].KnockDown();
                b.Run();
                Check(b.Ship.Inside<0 && b.Ship.Jars+(b.Ship.Jar(2)?1:0)==1,how+" frees the pot");
            }
        });
    }
}

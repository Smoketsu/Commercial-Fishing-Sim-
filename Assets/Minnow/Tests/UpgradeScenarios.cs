using System;
using System.IO;
using System.Linq;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // Better gear: what the company buys for its boat, what players buy for themselves, and that each does what the shop says.
    public static partial class Scenarios
    {
        // Every step is bought in order with real money, and the save opens again.
        static void UpgradePurchase()
        {
            using var old=new OldPrices();
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            try
            {
                var host=Guid.NewGuid();
                Payday.CreateTestCompany(file,host,"A");            // $2,000, one contract cleared.
                var p=new Payday(PortCodec.Load(file),b=>PortCodec.Save(file,b),1);p.Join(host,"A",1);
                bool Buy(Installation item)=>p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,item,Commercial.Cost(item),x=>true);
                Check(p.Book.Trade.Refit.Equals(default(Refit)),"as she was built");
                foreach(var u in Upgrade.All)
                {
                    Check(Commercial.Cost(u.Item)==u.Price && Commercial.Opens(u.Item)==u.Opens && MenuWords.Name(u.Item)==u.Name && MenuWords.Catches(u.Item).Length==0,u.Name);
                    Check(!Commercial.Allowed(u.Item,u.Opens-1,x=>x!=u.Item) && Commercial.Allowed(u.Item,u.Opens,x=>x!=u.Item),"opens after its contract, "+u.Name);
                    Check(u.Step==1 || !Commercial.Allowed(u.Item,99,x=>false),"one step at a time, "+u.Name);
                }
                Check(!Buy(Installation.Winch3) && MenuWords.Closed(p.Book,Installation.Winch3)=="After contract 3","too early");
                int cash=p.Book.Cash,offers=p.Book.Offers().Length;
                Check(Buy(Installation.Pump2) && !Buy(Installation.Pump2) && p.Book.Cash==cash-400 && MenuWords.Closed(p.Book,Installation.Pump2)=="Yours","one pump");
                Check(Buy(Installation.Winch2) && Buy(Installation.Sonar2) && !Buy(Installation.Engine2),"$400 is not enough for an engine");
                Check(p.Book.Offers().Length==offers && p.Book.Equipped(p.Book.Offers()[0]),"there is still a job to sign");
                var again=PortCodec.Load(file);
                Check(again.Cash==400 && again.Trade.Refit.Equals(new Refit(1,0,1,1)),"the save keeps them");
                Check(PortCodec.ReadReport(PortCodec.Report(p.Book)).Trade.Refit.Equals(new Refit(1,0,1,1)),"guests hear of them");
            }
            finally{foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);}
            Check(Refit.Of(x=>true).Equals(new Refit(2,2,2,2)),"the best of everything");
        }

        // Personal gear comes from the wallet, the better one only after the first, and older saves have none of it.
        static void CrewGearPurchase()
        {
            var p=Tester();
            Check(p.TestMoney(0,1325),"money for all of it");
            int Wallet()=>p.Book.Members[0].Wallet;
            Training Mine()=>p.Book.Members[0].Training;
            bool Buy(Gear g)=>p.Outfit(1,p.Book.Revision,PortAction.Buy,(int)g);
            Check(CrewGear.All.Sum(g=>g.Price)==1325 && CrewGear.All.Select(g=>g.Item).Distinct().Count()==Enum.GetValues(typeof(Gear)).Length,"everything is on sale once");
            Check(!Buy(Gear.DeckBoots) && !Buy(Gear.Suit) && !Buy(Gear.BigReel) && !Buy(0) && !Buy(Gear.Boots|Gear.Coat) && !Buy((Gear)64),"nothing out of order");
            Check(Mine().Shove==1 && Mine().Warmth==0 && Mine().Crank==1 && Mine().LineRank==0,"nothing yet");
            Check(Buy(Gear.Boots) && Buy(Gear.Coat) && Buy(Gear.SteelReel) && !Buy(Gear.Boots) && Wallet()==1100,"the first of each");
            Check(MathF.Abs(Mine().Shove-.8f)<1e-5f && Mine().Warmth==250 && MathF.Abs(Mine().Crank-1.1f)<1e-5f && Mine().LineRank==2,"first step");
            Check(Buy(Gear.DeckBoots) && Buy(Gear.Suit) && Buy(Gear.BigReel) && Wallet()==0,"and the better ones");
            Check(MathF.Abs(Mine().Shove-.6f)<1e-5f && Mine().Warmth==500 && MathF.Abs(Mine().Crank-1.2f)<1e-5f && Mine().LineRank==4,"second step");
            // Better gear without its first step cannot be bought, so a save or report with it is damaged.
            foreach(var g in new[]{Gear.DeckBoots,Gear.Suit,Gear.BigReel})
            {
                var odd=PortCodec.Copy(p.Book);odd.Members[0].Training.Kit=g;bool refused=false;
                try{PortCodec.ReadReport(PortCodec.Report(odd));}catch(IOException){refused=true;}catch(InvalidDataException){refused=true;}
                Check(refused,g+" alone");
            }
            var seen=PortCodec.ReadReport(PortCodec.Report(p.Book)).Members[0].Training;
            Check(seen.Kit==Mine().Kit && seen.LineRank==4,"a guest's gauge knows the line");
            var w=new Watch();w.Join(1);w.Duties[0]=new Duty(Mine());
            Check(w.ExposureLimit(0)==Danger.Exposure-500 && w.ExposureLimit(1)==Danger.Exposure,"ten seconds sooner, for the wearer");
        }

        // A better reel lands fish sooner and loses fewer. Played as BeginnerFight does, by someone who eases a second late or never.
        static void ReelFight()
        {
            (int landed,float seconds) Try(int late,int rank,float crank)
            {
                var hull=new Trip().hull;V socket=hull.World(Deck.Socket(0));int landed=0,ticks=0;
                for(int id=1;id<=100;id++)
                {
                    V mouth=Fishery.Flat(socket)-V.UnitX*(8+id%9); // Hooked 8 to 16 m out.
                    var r=new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=id,Point=mouth,Tension=.26f,Payout=V.Distance(socket,mouth)};
                    FightState state=default;bool easing=false;int same=0,k=0; // same: ticks since the run began or ended.
                    for(;k<3000 && r.Phase==RodPhase.Fighting;k++)
                    {
                        same=r.Surge==easing?0:same+1;
                        if(same>late)easing=!easing;
                        FishFight.Step(ref r,ref state,0,hull,new Command{Yaw=-90,Keys=easing?Buttons.Ease:Buttons.Reel},sea,rank,crank:crank);
                    }
                    if(r.Phase==RodPhase.Alongside){landed++;ticks+=k;}
                }
                return (landed,ticks*Motor.Dt/Math.Max(1,landed));
            }
            foreach(int late in new[]{25,50,9999})
            {
                var none=Try(late,0,1);var steel=Try(late,2,1.1f);var big=Try(late,4,1.2f);
                Console.WriteLine($"      eases {late*Motor.Dt:F1} s late: {none.landed} fish in {none.seconds:F1} s each, steel reel {steel.landed} in {steel.seconds:F1} s, big-game reel {big.landed} in {big.seconds:F1} s");
                Check(steel.landed>=none.landed-2 && big.landed>=none.landed-2 && (late>100 || big.seconds<steel.seconds && steel.seconds<none.seconds),"a better reel is better");
            }
        }

        // Each winch brings its gear in sooner.
        static void UpgradeHaul()
        {
            // Seconds to wind the whole of Tin Minnow's net back onto the drum.
            float Net(int step)
            {
                var w=new Watch{Refit=new Refit(step,0,0,0)};w.Join(1);w.FitNet(true);w.Crew[0]=AtWinch(1);
                var rig=w.NetRig;var keys=new Command[6];int seq=0;
                void Run(Buttons held,Frame a,Frame b){keys[0]=new Command{Seq=++seq,Yaw=239,Pitch=44,Keys=held};w.Tick(keys,a,b,sea);w.Crew[0].Pos=AtWinch(1).Pos;}
                Check(w.NetRequest(1,NetOrder.Claim,rig.Revision) && w.NetRequest(1,NetOrder.Pay,rig.Revision),"net out");
                int n=0;for(;n<3000 && rig.Length<NetGear.Capacity;n++)Run(Buttons.Reel,Pose(n),Pose(n+1));
                var f=Pose(n);f=new Frame(f.Origin,f.Rotation,V.Zero,V.Zero,f.Centre);
                Run(0,f,f);Check(w.NetRequest(1,NetOrder.Recover,rig.Revision),"net in");
                int t=0;for(;t<9000 && rig.Count>0;t++){if(rig.Drive==NetDrive.Brake)w.NetRequest(1,NetOrder.Recover,rig.Revision);Run(Buttons.Reel|Buttons.Sprint,f,f);}
                Check(rig.Count==0,"all of it");return t*Motor.Dt;
            }
            // Seconds for one person to haul a gillnet that has fished for two minutes, with the fish they pick out of it.
            float Gill(int step)
            {
                var b=new GillBoat(1);b.W.Refit=new Refit(step,0,0,0);
                b.Set();b.Script=()=>b.Go(0,0);b.Run(6000);b.Script=null;
                b.Hull=new Frame(b.Rig.Node(0)+V.UnitX*3+V.UnitY*(.8f-b.Rig.Node(0).Y),b.Hull.Rotation,V.Zero,V.Zero,b.Hull.Origin);
                b.Stand(0,GillFeet);int from=b.Tick;b.HaulAlone(0);return (b.Tick-from)*Motor.Dt;
            }
            // Seconds of the Blue Heron's winch to close her ring net.
            float Heron(int step)
            {
                float took=0;
                OnHeron(()=>
                {
                    var t=new HeronTrip(1);t.W.Refit=new Refit(step,0,0,0);
                    t.Stand(1,.3f,1.45f);t.Park(1);t.Run(20);t.Must(1,Chore.Net);t.Run(210);t.Park(1);t.Must(1,Chore.Net);
                    int n=0;for(;n<600 && t.Ship.Plant.NetPhase==3;n++)t.Run(1);
                    took=n*Motor.Dt;
                });
                return took;
            }
            // Seconds from the start of a crab pot's lift until it is at the rail.
            float Pot(int step)
            {
                float took=0;
                OnNorthbound(()=>
                {
                    var t=new CrabTrip(2);t.W.Refit=new Refit(step,0,0,0);
                    t.Stand(1,NorthboundHull.Brake);t.Stand(2,NorthboundHull.Guide);
                    t.Must(1,CrabJob.Launch);t.Work(1,2,"set");t.Run(NorthboundShip.SoakTicks);
                    t.Stand(1,NorthboundHull.Brake);t.Must(1,CrabJob.Recover);
                    int from=t.W.Fishing.Hold.Clock;t.Work(1,2,"lift");took=(t.W.Fishing.Hold.Clock-from)*Motor.Dt;
                });
                return took;
            }
            foreach(var (name,haul) in new (string,Func<int,float>)[]{("ring net",Net),("gillnet",Gill),("Blue Heron net",Heron),("crab pot",Pot)})
            {
                float a=haul(0),b=haul(1),c=haul(2); // Seconds without an upgrade and with each step.
                Console.WriteLine($"      {name}: {a:F1} s, hydraulic winch {b:F1} s, twin-pump winch {c:F1} s");
                Check(b<a && c<b,"a better winch is quicker, "+name);
            }
        }

        // What the engine, the pump and the sonar do, and that a new game starts without them.
        static void UpgradeEffects()
        {
            // Her top speed is where drag equals push. Tin Minnow's is 7.2 m/s with the engine she comes with, see Hydro.RudderFlow.
            float Top(float push){float v=0;while(Hydro.Drag(v)>push*Hydro.Drag(7.2f))v+=.001f;return v/7.2f-1;}
            float one=Top(new Refit(0,1,0,0).Push),two=Top(new Refit(0,2,0,0).Push);
            Check(one is >.09f and <.11f && two is >.18f and <.21f,$"speed {one:P1} and {two:P1}");
            var w=new Watch{Refit=new Refit(2,2,2,2)};w.Join(1);
            Check(MathF.Abs(w.Boost-1.36f)<.001f,"push");w.Readings.Red=1;Check(MathF.Abs(w.Boost-1.36f)<.001f,"an overheated engine loses its tuning only");
            w.Reset();Check(w.Refit.Equals(default(Refit)),"practice after a trip has none of it");
            // Both seams open for a minute, with the pump on.
            int Water(int step)
            {
                var b=new Bilge{Holes=3,Pump=1,Left=500,Right=500};
                for(int i=0;i<3000;i++)b.Step(new Refit(0,0,step,0).Drain);
                return b.Total;
            }
            Check(Water(0)==4000 && Water(1)==1000 && Water(2)<10,$"water {Water(0)}, {Water(1)}, {Water(2)}");
            // The sonar on the bridge of a boat in port, with nobody's training.
            (int cone,int reach) Sees(int step)
            {
                var s=new Watch{Refit=new Refit(0,0,0,step)};s.Join(1);s.EnableGrounds(83);
                s.Crew[0].Board(Deck.Pilot);var f=new Frame(Harbor.Berth+V.UnitY*.8f,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,Harbor.Berth);
                s.Act(0,ActionKey.Use,f);s.Tick(new Command[6],f,f,sea);
                return (s.Mate.Display.Cone,s.Mate.Display.Reach);
            }
            // The marks of the sonar's history: a school at 15.1 to 16.8 m stays the deepest mark, and the marks before it stay as they were.
            var plot=new PlotState();
            foreach(byte tenths in new byte[]{80,150,151,160,168}) // Depth of the top and the bottom of the school.
            {plot.A=new Echo{Number=1,Progress=100,Seen=plot.Tick,Layer=tenths,Lower=tenths};plot.Record(20);}
            for(int i=0;i<5;i++)
                Check(plot.Bin(i,plot.Recent,plot.Previous)==(i<4?15:8) && plot.Bin(i,plot.Deep,plot.OldDeep)==(i<4?15:8),"mark "+i);
            Check(Sees(0)==(64,120) && Sees(1)==(74,132) && Sees(2)==(84,144),$"sonar {Sees(0)} {Sees(1)} {Sees(2)}");
        }
    }
}

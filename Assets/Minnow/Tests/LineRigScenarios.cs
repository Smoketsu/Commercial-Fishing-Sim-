using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // Where the small kit sits on Tin Minnow, and what it must leave clear.
        static void LineKitLayout()
        {
            var w=new Watch();int i=w.Join(1);
            Check(w.FitNet(true) && !w.FitLine(true) && w.Fitted==RailKit.Net,"net keeps the rail");
            Check(w.FitNet(false) && w.FitLine(true) && !w.FitNet(true) && w.Fitted==RailKit.Longline && w.NetRig==null,"line keeps the rail");
            for(int n=0;n<6;n++)
            {
                Check(Rigging.Masked(RailKit.Longline,n)==(n==1 || n==2),"only the two aft port sockets are covered");
                if(n!=1 && n!=2)continue;
                w.Crew[i].Board(Deck.Casting(n));
                Check(!w.FishRequest(1,FishAction.Take,n,w.Fishing.At(n).Revision,Pose(0)),"covered socket cannot be fished");
            }
            foreach(var b in new[]{LineRig.Hauler,LineRig.TubA,LineRig.TubB})
                foreach(var fixedPart in Deck.Blocks) // Compare box edges on all three axes.
                {
                    if(b.Name==LineRig.Hauler.Name && fixedPart.Name=="Side rail")continue; // It clamps onto this rail.
                    V gap=V.Abs(b.Centre-fixedPart.Centre)-(b.Size+fixedPart.Size)/2;
                    Check(gap.X>-.01f || gap.Y>-.01f || gap.Z>-.01f,b.Name+" overlaps "+fixedPart.Name);
                }
            for(int n=0;n<6;n++)Check(!LineRig.Blocked(Deck.Spawn(n),1.78f) && !LineRig.Blocked(Deck.Pad(n),1.78f),"pads and spawns");

            // Walk the open deck from the helm on a 5 cm grid, standing up, with the kit fitted.
            const float cell=.05f; // Grid spacing in metres.
            (int,int) Cell(V p)=>((int)MathF.Round(p.X/cell),(int)MathF.Round(p.Z/cell));
            var seen=new HashSet<(int,int)>{Cell(Deck.Pilot)}; // Every cell a standing player can reach.
            var open=new Queue<(int,int)>(seen);
            while(open.Count>0)
            {
                var (x,z)=open.Dequeue();
                foreach(var (dx,dz) in new[]{(1,0),(-1,0),(0,1),(0,-1)})
                {
                    var next=(x+dx,z+dz);var p=new V(next.Item1*cell,0,next.Item2*cell);
                    if(seen.Contains(next) || !Deck.Supported(p) || Deck.Blocked(p,1.78f,0) ||
                        Rigging.Blocked(RailKit.Longline,p,1.78f))continue;
                    seen.Add(next);open.Enqueue(next);
                }
            }
            foreach(var (name,at) in new[]{("boarding ladder",Deck.Landing),("hatch",Deck.Hatch),
                ("hauler",new V(-1.2f,0,-2.5f)),("forward tub",new V(-1.25f,0,-3.4f)),("aft tub",new V(-1.25f,0,-4.1f))})
                Check(seen.Contains(Cell(at)),"no way to the "+name);
            Check(seen.Any(c=>Fishery.AtIce(new V(c.Item1*cell,0,c.Item2*cell),0)),"no way to the ice chest");
            Check(seen.Any(c=>V.Distance(new V(c.Item1*cell,0,c.Item2*cell),new V(Deck.Rack.X,0,Deck.Rack.Z))<1.2f),"no way to the life ring");
            // Width of the clear lane beside the tubs, for a player whose centre must stay Deck.Radius from both sides.
            for(float z=-4.6f;z<-2.1f;z+=cell)
            {
                int free=0;
                for(int x=Cell(default).Item1-60;x<60;x++)if(seen.Contains((x,Cell(new V(0,0,z)).Item2)))free++;
                Check(free*cell+2*Deck.Radius>.96f,"lane to the ladder at "+z);
            }

            // Prediction and the host stop a player at the same solid kit.
            var a=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(-.9f,0,-2.5f)};var c=a;
            for(int t=0;t<40;t++)
            {
                Motor.Step(ref a,new Command{X=-1},Pose(t),Pose(t+1),sea,0,false,RailKit.Longline);
                Motor.Step(ref c,new Command{X=-1},Pose(t),Pose(t+1),sea,0);
            }
            Check(!LineRig.Blocked(a.Pos,a.Height) && c.Pos.X<a.Pos.X-.2f,"hauler is solid only when fitted");

            // Fitting the kit adds bottom fish. Without it the grounds stay exactly as they were.
            var plain=new Population(41);var fitted=new Population(41,true);
            Check(plain.Groups.All(g=>g.Species!=StockKind.Cod && g.Species!=StockKind.Halibut),"no kit, no bottom fish");
            for(int n=0;n<plain.Groups.Length;n++)
                Check(plain.Groups[n].Species==fitted.Groups[n].Species && plain.Groups[n].Stock==fitted.Groups[n].Stock,"rod and net fish unchanged");
            Check(fitted.Groups.Any(g=>g.Species==StockKind.Cod) && fitted.Groups.Any(g=>g.Species==StockKind.Halibut),"cod and halibut placed");
        }

        // The shortcut that test builds offer must pass the same load checks as a played company.
        static void LineKitTestCompany()
        {
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            try
            {
                var host=Guid.NewGuid();
                Payday.CreateTestCompany(file,host,"Skipper");
                bool refused=false;
                try{Payday.CreateTestCompany(file,host,"Skipper");}catch(IOException){refused=true;}
                Check(refused,"an existing company is never overwritten");
                var p=new Payday(PortCodec.Load(file),b=>PortCodec.Save(file,b),1);
                Check(p.Join(host,"Skipper",1)==0 && p.Join(Guid.NewGuid(),"Guest",2)==2,"host and a new guest join");
                Check(p.Choose(1,p.Book.Revision,true,0) || p.Book.Captain==0,"host is captain");
                Check(p.Book.Cash>=300 && p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,Installation.LineKit,300,x=>true) &&
                    p.Depart(1,p.Book.Revision),"kit bought, second contract starts");
            }
            finally {File.Delete(file);File.Delete(file+".lock");}
        }

        // Buying the small kit, landing cod with it, and reloading the save.
        static void LineKitPurchase()
        {
            string folder=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            try
            {
                string legacy=Path.Combine(folder,"original"),file=Path.Combine(folder,"trial");
                var host=Guid.NewGuid();
                var p=new Payday(new Company(),b=>PortCodec.Save(legacy,b),77);
                p.Join(host,"A",1);var mate=Guid.NewGuid();p.Join(mate,"B",2);
                Check(p.Choose(1,p.Book.Revision,true,0),"captain");
                void Day(Fishery load)
                {
                    Check(p.Depart(1,p.Book.Revision),"depart");Sell(load);
                }
                void Sell(Fishery load)
                {
                    ReturnToBuyer(p);
                    Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),load),"sale");
                    Check(p.Pay(1,p.Book.Revision,new[]{0,0}),"pay");
                }
                void Resume(){p=new Payday(PortCodec.Load(file),b=>PortCodec.Save(file,b),77);p.Join(host,"A",1);p.Join(mate,"B",2);}
                bool Buy(Installation item)=>p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,item,Commercial.Cost(item),x=>true);
                bool Land(MarketFish kind,ref Fishery f)=>p.TransferCargo(p.Book.Generation,p.HoldRevision,ref f,LoadBoxes(1,kind));
                bool Allowed(Installation item,int cleared,params Installation[] owned)=>Commercial.Allowed(item,cleared,owned.Contains);

                // The rule on its own: the small kit is for Tin Minnow, the rack still needs Blue Heron.
                Check(!Allowed(Installation.LineKit,0) && Allowed(Installation.LineKit,1) &&
                    Allowed(Installation.LineKit,1,Installation.Net) && !Allowed(Installation.LineKit,1,Installation.LineKit) &&
                    !Allowed(Installation.LineKit,2,Installation.Heron),"small kit rule");
                Check(!Allowed(Installation.Rack,2) && !Allowed(Installation.Rack,2,Installation.LineKit) &&
                    Allowed(Installation.Rack,2,Installation.Heron) && Allowed(Installation.Rack,2,Installation.LineKit,Installation.Heron),"rack rule unchanged");

                var rods=RodLoad(6);
                for(int i=0;i<3;i++)Day(rods);
                PortCodec.CreateTrialCopy(legacy,file);Resume();
                int cash=p.Book.Cash;
                Check(!Buy(Installation.Rack) && Buy(Installation.LineKit) && !Buy(Installation.LineKit) &&
                    p.Book.Cash==cash-300,"one debit, no Blue Heron needed");
                Resume();
                Check(p.Book.Trade.Owns(Installation.LineKit) && p.Book.Cash==cash-300,"kit survives a reload");
                Check(PortCodec.ReadReport(PortCodec.Report(p.Book)).Trade.Owns(Installation.LineKit),"guests see the kit");
                Check(p.Depart(1,p.Book.Revision),"second contract");
                var f=default(Fishery);
                Check(!Land(MarketFish.Herring,ref f) && Land(MarketFish.Cod,ref f) && p.HoldCount==4,"line lands cod, not net fish");
                Sell(f);
                Check(p.Book.Last.Gross==160,"four cod at 40 dollars, sold once");
                Resume();
                Check(p.Book.Last.Items.Length==4 && p.Book.Trade.Owns(Installation.LineKit),"cod receipt reloads");
            }
            finally {Directory.Delete(folder,true);}
        }
    }
}

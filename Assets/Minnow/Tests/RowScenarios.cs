using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Lantern Row: the bar, the casino and Madam Pearl's.
    public static partial class Scenarios
    {
        // A crew of three in port with 200 dollars each. The book's every save is read back, as a guest would.
        static (Watch watch,Payday bank) RowCrew()
        {
            var bank=Tester(3,b=>PortCodec.ReadReport(PortCodec.Report(b)));
            Check(bank.TestMoney(0,200),"wallets");
            var watch=new Watch();
            for(ulong id=1;id<=3;id++)watch.Join(id);
            for(int i=0;i<3;i++)Quayside.Place(ref watch.Crew[i],Quayside.Spot(i));
            return (watch,bank);
        }
        // Puts player id at one of the row's counters.
        static void Stand(Watch watch,ulong id,Stop stop)=>
            Quayside.Place(ref watch.Crew[watch.Find(id)],Harbor.Berth+LanternRow.Stops.First(s=>s.kind==stop).point);

        // Every crew place walks from the quay to each counter and back, whether the Blue Heron lies there or not.
        static void RowWalk()
        {
            var hull=Docked();
            foreach(bool show in new[]{false,true})
            for(int slot=0;slot<6;slot++)
            {
                Sailor s=default;Quayside.Place(ref s,Quayside.Spot(slot));
                March(ref s,hull,show,(-12.35f,-8.8f),(-12.6f,-15),(-14,-16.3f),(-14,-18.2f),(-19,-18.2f));
                Check(Quayside.Ashore(s.Pos),"On the row");
                foreach(var stop in LanternRow.Stops)
                {
                    var house=LanternRow.Houses.OrderBy(h=>MathF.Abs(h.Z-stop.point.Z)).First(); // The one it is in.
                    (float x,float z) street=(-18.6f,house.Z),inside=(house.Door>0?-22.3f:-20,house.Z);
                    March(ref s,hull,show,street,inside,(stop.point.X,stop.point.Z));
                    Check(Quayside.Near(s.Pos)==stop.kind && MathF.Abs(s.Pos.Y-stop.point.Y)<.01f,$"{stop.name} at {s.Pos-Harbor.Berth}");
                    March(ref s,hull,show,inside,street);
                }
                March(ref s,hull,show,(-19,-18.2f),(-14,-18.2f),(-14,-16.3f),(-12.6f,-15),(-12.35f,-8.8f));
            }
            // Nobody gets past a fence or through a shut door. Over the bar is fine: they can hop back. A walk in every direction from each open place, fixed seed.
            var dice=new Random(11);
            for(int round=0;round<40;round++)
            {
                Sailor s=default;
                Quayside.Place(ref s,Harbor.Berth+(round%4==3?new V(-19,Quayside.Top,-30):LanternRow.Stops[round%4==0?0:round%4].point));
                Command c=default;
                for(int t=0;t<1500;t++)
                {
                    if(t%40==0)c=new Command{X=dice.Next(-1,2),Z=1,Yaw=dice.Next(360),Keys=(Buttons)dice.Next(8)};
                    Quayside.Step(ref s,c,hull,sea,false);
                    if(s.Mode!=Mode.Ashore)break;          // Off the edge, which has no rail.
                    V q=s.Pos-Harbor.Berth;                 // Feet from the berth.
                    Check((q.X>LanternRow.Front || Math.Abs(q.Z-LanternRow.Bar.Z)<4 || Math.Abs(q.Z-LanternRow.Casino.Z)<4.8f),$"Got in at {q}");
                    foreach(var solid in LanternRow.Solids)Check(!solid.Contains(q,Deck.Radius,1),"Inside "+solid.Name);
                }
            }
            // The women outside Madam Pearl's stand on the boards, inside nothing else, and leave room at her door and along the street.
            foreach(var (x,y,z,_) in LanternRow.Ladies)
            {
                var at=new V(x,y,z);
                Check(LanternRow.Floor(at,y)==y,$"A lady in the air at {at}");
                Check(LanternRow.Solids.Count(b=>b.Contains(at,.2f,1.8f))==1,$"A lady inside something at {at}");
                Check(V.Distance(at+Harbor.Berth,LanternRow.Out)>1.2f && MathF.Abs(x+18.6f)>.25f+Deck.Radius,$"A lady in the way at {at}");
            }
            // Falling or jumping onto the porch over any of its open edges ends on its boards, also when the feet cross the edge lower than it is.
            // x, z: on the edge. yaw: towards the porch. back: centimetres from the edge at the start. cm: height at the start, 0 for a jump.
            foreach(var (x,z,yaw) in new[]{(LanternRow.PorchEdge,-42.2f,270f),(-20.3f,-38.56f,180f),(-20.3f,-45.84f,0f)})
                for(int back=10;back<=300;back+=5)
                for(int cm=0;cm<=60;cm+=3)
                {
                    V ahead=Motor.Wish(new Command{Z=1,Yaw=yaw});
                    var start=new V(x,Quayside.Top+cm*.01f,z)-ahead*(back*.01f);
                    if(!LanternRow.On(start))continue;
                    Sailor s=default;Quayside.Place(ref s,Harbor.Berth+start);
                    for(int t=0;t<100;t++)Quayside.Step(ref s,new Command{Z=(s.Pos-Harbor.Berth-start).Length()<(back+40)*.01f?1:0,Yaw=yaw,Keys=t==0 && cm==0?Buttons.Jump:0},hull,sea,false);
                    Check(s.Mode==Mode.Ashore && MathF.Abs(s.Pos.Y-LanternRow.PorchTop)<.01f,$"The porch from {start}: {s.Mode} at {s.Pos-Harbor.Berth}");
                }
            // A swimmer between the pier and the Blue Heron is not stuck there, and reaches the ladder.
            Sailor wet=default;wet.Id=1;wet.Mode=Mode.Swim;wet.Pos=InletShore.Water(Harbor.Berth+new V(-16.5f,-1.22f,-30),true);
            (float x,float z)[] way={(-16.3f,-42),(-5,-42),(-5,-13.2f),(-11,-13.2f)};int leg=0; // Round her bow. leg: the point being swum to.
            for(int t=0;t<4000 && wet.Mode==Mode.Swim;t++)
            {
                V to=Harbor.Berth+new V(way[leg].x,0,way[leg].z)-wet.Pos;to.Y=0;
                if(to.Length()<1.2f && leg<way.Length-1)leg++;
                Quayside.Step(ref wet,new Command{Z=1,Yaw=MathF.Atan2(to.X,to.Z)*57.29578f},hull,sea,true);
            }
            Check(wet.Mode==Mode.Ashore,$"Swimmer stuck at {wet.Pos-Harbor.Berth}");
        }

        static void RowDrinks()
        {
            var (w,p)=RowCrew();int company=p.Book.Cash;
            Check(!w.BuyPint(1,p) && p.WalletOf(1)==200,"not from the quay");
            Stand(w,1,Stop.Bar);
            Check(!w.BuyPint(1,null),"no money in practice");
            Check(w.BuyPint(1,p) && p.WalletOf(1)==200-LanternRow.Pint && w.Habits[0].Beers==1 && w.Habits[0].Can,"a pint");
            Check(!w.BuyPint(1,p) && p.WalletOf(1)==200-LanternRow.Pint,"one at a time, and nothing paid for none");
            // A round is for everyone in the bar who can still drink. Player 1 has a full hand, player 3 is out on the quay.
            Stand(w,2,Stop.Bar);
            Check(w.Round(2)==2 && !w.BuyRound(2,2*LanternRow.Pint,p) && w.BuyRound(2,LanternRow.Pint,p) && p.WalletOf(2)==200-LanternRow.Pint && w.Habits[1].Beers==1 && w.Habits[2].Beers==0,"a round for who is there");
            Stand(w,3,Stop.Bar);
            for(int i=0;i<500;i++)w.StepVices(Docked(),p);
            Check(w.Round(3)==7 && !w.BuyRound(3,LanternRow.Pint,p) && p.WalletOf(3)==200 && w.BuyRound(3,3*LanternRow.Pint,p) && p.WalletOf(3)==200-3*LanternRow.Pint && w.Habits.Take(3).Select(h=>(int)h.Beers).SequenceEqual(new[]{2,2,1}),"a round for three");
            for(int i=0;i<500;i++)w.StepVices(Docked(),p);
            Check(w.BuyBilge(3,p) && w.Habits[2].Beers==Vices.Limit && p.WalletOf(3)==200-3*LanternRow.Pint-LanternRow.Bilge,"the special");
            for(int i=0;i<500;i++)w.StepVices(Docked(),p);
            Check(!w.BuyBilge(3,p) && !w.BuyPint(3,p),"cut off");
            Check(p.Book.Cash==company,"company money stays out of it");
        }

        // The house always keeps a little, whatever is bet. Every outcome is counted, so this is exact.
        static void RowOdds()
        {
            double back=0;                                  // Stakes paid back over all 1000 ways the reels can stop.
            foreach(byte a in LanternRow.Strip)foreach(byte b in LanternRow.Strip)foreach(byte c in LanternRow.Strip)back+=LanternRow.Pays(a,b,c);
            Check(Math.Abs(back/1000-.909)<1e-9,$"The reels pay back {back/1000}");
            foreach(LanternRow.Colour bet in Enum.GetValues(typeof(LanternRow.Colour)))
                Check(Enumerable.Range(0,37).Sum(n=>LanternRow.Pays(bet,n))==36,"The wheel pays 36 of 37 on "+bet);
            Check(Enumerable.Range(0,37).Count(n=>LanternRow.Of(n)==LanternRow.Colour.Red)==18,"18 red pockets");
        }

        static void RowGames()
        {
            var (w,p)=RowCrew();var luck=new Random(5);int company=p.Book.Cash;
            Stand(w,1,Stop.Slots);Stand(w,2,Stop.Wheel);
            Check(!w.Gamble(1,ViceAct.Slots,7,p,luck) && !w.Gamble(1,ViceAct.Slots,-5,p,luck) && !w.Gamble(1,ViceAct.Red,5,p,luck) && !w.Gamble(2,ViceAct.Slots,5,p,luck) &&
                !w.Gamble(3,ViceAct.Slots,5,p,luck) && !w.Gamble(2,ViceAct.Pearl,5,p,luck) && !w.Gamble(1,ViceAct.Slots,5,null,luck),"refused");
            int games=0;                                    // Games played by player 1 until the money ran out.
            while(p.WalletOf(1)>=50 && games<400)
            {
                int had=p.WalletOf(1);
                Check(w.Gamble(1,ViceAct.Slots,50,p,luck) && !w.Gamble(1,ViceAct.Slots,5,p,luck),"one game at a time");
                var h=w.Habits[0];games++;
                Check(h.Stake==50 && h.Won==50*LanternRow.Pays(h.A,h.B,h.C) && p.WalletOf(1)==had-50+h.Won,"paid as shown");
                for(int i=0;i<LanternRow.Spin;i++)w.StepVices(Docked(),p);
            }
            if(p.WalletOf(1)<50)Check(!w.Gamble(1,ViceAct.Slots,50,p,luck),"nobody bets more than they have");
            int before=p.WalletOf(2);
            Check(w.Gamble(2,ViceAct.Red,20,p,luck) && p.WalletOf(2)==before+(LanternRow.Of(w.Habits[1].A)==LanternRow.Colour.Red?20:-20),"red");
            Check(p.Book.Cash==company && p.WalletOf(3)==200,"nobody else pays");
            // A guest whose report is still on its way keeps the desk, and an order the captain gave just before is not out of date.
            var old=PortCodec.ReadReport(PortCodec.Report(p.Book)); // What the guest still knows.
            Check(p.Purse(3,20,0) && p.Wager(3,2,5) && p.Book.Generation==old.Generation+2,"two saves");
            Check(PortSync.Resolve(true,-1,p.Book.Revision,(byte)p.Book.Generation,false,old)==PortView.Desk,"the desk stays");
            Check(p.Depart(1,old.Revision) && p.Book.Revision==old.Revision+1,"the captain departs all the same");
            // A save that fails books the game once, when it is tried again.
            bool broken=false;
            var shaky=Tester(1,b=>{if(broken)throw new System.IO.IOException("disk");});
            Check(shaky.TestMoney(0,100),"wallet");broken=true;
            Check(shaky.Purse(1,20,60) && shaky.Frozen && shaky.WalletOf(1)==100 && !shaky.Purse(1,20,60),"frozen");
            broken=false;
            Check(shaky.Retry() && shaky.WalletOf(1)==140,"booked once");
            Check(!shaky.Purse(1,0,50) && !shaky.Purse(1,-20,0) && !shaky.Purse(1,20,-1) && !shaky.Purse(1,141,1000) && shaky.WalletOf(1)==140,"bad sums");
            // Nobody sees what a game, a drink, a visit or a throw of the dice brought before its save went through. Then it shows once.
            foreach(string what in new[]{"game","pint","bilge","round","visit","dice"})
            {
                broken=false;
                var bank=Tester(2,b=>{if(broken)throw new System.IO.IOException("disk");});
                Check(bank.TestMoney(0,100),"wallets");
                var v=new Watch();for(ulong id=1;id<=2;id++){v.Join(id);Stand(v,id,what=="game"?Stop.Slots:what=="visit"?Stop.Pearl:Stop.Bar);}
                v.StepVices(Docked(),bank);if(what=="dice")Check(v.Bet(2,1,5,Docked(),bank),"offer");
                var calm=(Habit[])v.Habits.Clone();var place=v.Crew[0].Pos;int change=v.ViceChange; // All that the others can see.
                broken=true;
                Check(what switch{"game"=>v.Gamble(1,ViceAct.Slots,20,bank,luck),"pint"=>v.BuyPint(1,bank),"bilge"=>v.BuyBilge(1,bank),"round"=>v.BuyRound(1,2*LanternRow.Pint,bank),
                    "visit"=>v.CallOnPearl(1,bank),_=>v.Accept(1,v.Dice.Number,Docked(),bank,luck)} && bank.Frozen,what+" frozen");
                Check(v.Habits.SequenceEqual(calm) && v.Crew[0].Pos==place && v.ViceChange==change && !v.Dice.Rolled && bank.WalletOf(1)==100,what+" kept back");
                Check(!bank.Retry(),"still broken");v.StepVices(Docked(),bank);Check(v.ViceChange==change,what+" still kept back");
                broken=false;Check(bank.Retry(),"saved");
                // The same order again in the same instant, before the next tick, is refused and costs nothing.
                int paid=bank.WalletOf(1),other=bank.WalletOf(2);var dice=v.Dice;
                Check(!(what switch{"game"=>v.Gamble(1,ViceAct.Slots,20,bank,luck),"pint"=>v.BuyPint(1,bank),"bilge"=>v.BuyBilge(1,bank),"round"=>v.BuyRound(1,2*LanternRow.Pint,bank),
                    "visit"=>v.CallOnPearl(1,bank),_=>v.Accept(1,v.Dice.Number,Docked(),bank,luck)}) && bank.WalletOf(1)==paid && bank.WalletOf(2)==other && v.Dice.Equals(dice),what+" only once");
                v.StepVices(Docked(),bank);
                var mine=v.Habits[0];
                Check(what switch{"game"=>mine.Stake==20 && mine.Won==20*LanternRow.Pays(mine.A,mine.B,mine.C) && mine.Busy==LanternRow.Spin-1 && mine.Cash==80+mine.Won,
                    "pint"=>mine.Beers==1 && mine.Cash==100-LanternRow.Pint,"bilge"=>mine.Beers==Vices.Limit,"round"=>mine.Beers==1 && v.Habits[1].Beers==1 && mine.Cash==100-2*LanternRow.Pint,
                    "visit"=>mine.Away==LanternRow.Visit-1 && v.Crew[0].Pos==LanternRow.Parlour,_=>v.Dice.Rolled && bank.WalletOf(v.Dice.Winner)==105},what+" shown after the retry");
                change=v.ViceChange;v.StepVices(Docked(),bank);Check(v.ViceChange==change,what+" shown once");
            }
            // The change survives the file.
            string path=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"row-"+Guid.NewGuid());
            try
            {
                var filed=new Payday(Company.Test(),b=>PortCodec.Save(path,b),3);
                Check(filed.Join(Guid.NewGuid(),"Filed",1)==0 && filed.TestMoney(0,100) && filed.Purse(1,50,5000),"saved");
                Check(PortCodec.Load(path).Members[0].Wallet==5050,"read back");
            }
            finally{System.IO.File.Delete(path);System.IO.File.Delete(path+".lock");}
        }

        static void RowEvening()
        {
            var (w,p)=RowCrew();var hull=Docked();
            Stand(w,1,Stop.Bar);Check(w.BuyBilge(1,p),"drunk");
            for(int i=0;i<500;i++)w.StepVices(hull,p);
            Stand(w,1,Stop.Pearl);int had=p.WalletOf(1);
            Check(w.CallOnPearl(1,p) && p.WalletOf(1)==had-LanternRow.Evening && !w.CallOnPearl(1,p),"let in once");
            Check(w.Crew[0].Pos==LanternRow.Parlour && w.Habits[0].Sway==0,"inside and sober");
            // Walking about in there leads nowhere.
            for(int i=0;i<LanternRow.Visit-1;i++){Quayside.Step(ref w.Crew[0],new Command{Z=1,Yaw=i},hull,sea,false);w.UnstickAshore(0,hull,false);w.StepVices(hull,p);}
            Check(w.Habits[0].Away==1 && V.Distance(w.Crew[0].Pos,LanternRow.Parlour)<2,"still inside");
            w.StepVices(hull,p);
            Check(w.Habits[0].Away==0 && w.Crew[0].Pos==LanternRow.Out && Quayside.Near(w.Crew[0].Pos)==Stop.Pearl,"back on the porch");
            // The captain calls everyone aboard in the middle of it.
            Check(w.CallOnPearl(1,p),"again");
            w.Crew[0].Board(Deck.Spawn(0));w.StepVices(hull,p);
            Check(w.Habits[0].Away==0 && w.Crew[0].Mode==Mode.Deck,"aboard");
        }
    }
}

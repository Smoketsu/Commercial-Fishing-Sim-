using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Beer, cigarettes and dice. What matters most: money only moves between the two players who agreed, and none is made or lost.
    public static partial class Scenarios
    {
        static void DiceAndDrinks()
        {
            int writes=0;                               // Saves made.
            var p=Tester(3,b=>{writes++;PortCodec.ReadReport(PortCodec.Report(b));});
            Check(p.TestMoney(0,60),"wallets");
            var w=new Watch();var luck=new Random(4);
            var hull=new Frame(V.Zero,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,V.Zero); // A boat lying still.
            for(ulong id=1;id<=3;id++)w.Join(id);
            for(int i=0;i<3;i++)w.Crew[i].Board(new V(-.6f+.6f*i,0,-2.2f));
            int Wallets()=>p.Book.Members.Sum(m=>m.Wallet);
            int company=p.Book.Cash;

            // Refused: a stake off the list, playing yourself, a stake somebody cannot cover, and an answer from the wrong person.
            Check(!w.Bet(1,2,-5,hull,p) && !w.Bet(1,2,7,hull,p) && !w.Bet(1,1,5,hull,p) && !w.Bet(1,2,5,hull,null),"bad offers");
            Check(w.Bet(1,2,5,hull,p) && !w.Bet(3,2,5,hull,p) && !w.Accept(3,w.Dice.Number,hull,p,luck),"one game");
            int seen=w.Dice.Number;                     // The $5 offer that player 2 saw.
            Check(w.Bet(1,2,50,hull,p) && !w.Accept(2,seen,hull,p,luck),"a raised offer needs a new answer");

            // Port: saved at once, and exactly the stake changes hands.
            int before=writes;
            Check(w.Accept(2,w.Dice.Number,hull,p,luck) && w.Dice.Rolled && writes==before+1,"saved in port");
            Check(p.WalletOf(w.Dice.Winner)==110 && p.WalletOf(w.Dice.Loser)==10 && p.WalletOf(3)==60 && p.Book.Cash==company,"stake paid");
            ulong broke=w.Dice.Loser;
            Check(!w.Accept(2,w.Dice.Number,hull,p,luck),"paid once");
            for(int i=0;i<Vices.Show;i++)w.StepVices(hull,p);
            Check(w.Dice.Left==0 && !w.Bet(3,broke,20,hull,p) && w.Bet(3,broke,5,hull,p),"nobody bets more than they have");

            // Walking away calls it off.
            w.Crew[2].Pos.Z=4;w.StepVices(hull,p);
            Check(w.Dice.Left==0,"called off");w.Crew[2].Pos.Z=-2.2f;

            // Sea: no save, but the bet is in the book that the sale saves.
            Check(p.Depart(1,p.Book.Revision),"depart");before=writes;int revision=p.Book.Revision;
            Check(w.Bet(1,3,5,hull,p) && w.Accept(3,w.Dice.Number,hull,p,luck) && writes==before && p.Book.Revision==revision &&
                Wallets()==180,"at sea");
            for(int i=0;i<Vices.Show;i++)w.StepVices(hull,p);
            // A fair game: over many rolls each side wins its share.
            int won=0;                                  // Games won by the player who offered.
            for(int n=0;n<2000;n++)
            {
                Check(w.Bet(1,2,0,hull,null) && w.Accept(2,w.Dice.Number,hull,null,luck) && w.Dice.A+w.Dice.B!=w.Dice.C+w.Dice.D,"for fun");
                if(w.Dice.Winner==1)won++;
                w.Dice.Left=0;
            }
            Check(won>900 && won<1100 && Wallets()==180,"fair");

            // Three beers, then the fourth puts them down. They wear off one at a time.
            for(int n=1;n<=3;n++)
            {
                Check(w.Drink(1) && !w.Drink(1) && w.Habits[0].Beers==n && w.Habits[0].Can,"beer "+n);
                for(int i=0;i<499;i++)w.StepVices(hull,p);
                int told=w.ViceChange;                  // Before the tick that empties the hand.
                Check(w.Habits[0].Can,"still holding");w.StepVices(hull,p);
                Check(!w.Habits[0].Can && w.ViceChange>told,"guests hear that the can is gone");
            }
            float drunk=w.Habits[0].Sway;               // Sway before the cigarette.
            Check(w.Light(1) && w.Habits[0].Sway<drunk,"steadied");
            Check(w.Drink(1) && w.Crew[0].Mode==Mode.Down && w.Habits[0].Beers==3 && !w.Drink(1),"one too many");
            w.Crew[0].Mode=Mode.Swim;w.StepVices(hull,p);
            Check(w.Habits[0].Smoke==0 && !w.Light(1),"wet");
            for(int i=0;i<Vices.Mellow;i++)w.StepVices(hull,p);
            Check(w.Habits[0].Beers==2 && !w.Habits[0].Can,"wears off");
            for(int i=0;i<2*Vices.Mellow;i++)w.StepVices(hull,p);
            Check(w.Habits[0].Beers==0,"sober");
            w.Leave(1);w.StepVices(hull,p);
            Check(w.Habits[0].Id==0,"left");
        }
    }
}

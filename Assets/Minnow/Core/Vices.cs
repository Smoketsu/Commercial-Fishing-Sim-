using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // What a player asks for from the break menu, and from Pint on at a counter on Lantern Row. Accept answers a dice offer.
    // Green, Red and Black are bets at the roulette table, in the order of LanternRow.Colour.
    public enum ViceAct : byte { Beer, Smoke, Bet, Accept, Pint, Round, Bilge, Slots, Green, Red, Black, Pearl }

    // One crew member's beer and cigarette. Times are ticks, 50 a second. Sent to guests, never saved.
    public struct Habit
    {
        public ulong Id;     // Who this belongs to, or 0 for an empty place.
        public int Cash;     // Dollars in their own wallet. 0 in practice, where there is no money.
        public ushort Beer;  // Time until the newest beer wears off.
        public ushort Smoke; // Time until the lit cigarette burns out. 0 when none is lit.
        public byte Beers;   // Beers still felt, 0 to Vices.Limit.
        // Lantern Row, see LanternRow.cs.
        public ushort Busy;  // Ticks until the last game's result shows and the next one may start.
        public ushort Away;  // Ticks left behind Madam Pearl's door. 0 when they are not there.
        public byte Visits;  // How often they went in, which picks the words on the way out.
        public ViceAct Game; // The last game at the casino: Slots, Green, Red or Black. Beer before the first one.
        public byte A,B,C;   // Its three signs, or its pocket in A.
        public int Stake,Won;// Dollars it cost and paid back.
        public float Held=>Beers==0?-1:(Vices.Mellow-Beer)*Motor.Dt;   // Seconds since the last can was opened, or -1.
        public bool Can=>Held>=0 && Held<Vices.CanSeconds;             // The can is still in their hand.
        // How far they sway: 1 for each beer. A lit cigarette steadies them.
        public float Sway=>Beers*(Smoke>0?.3f:1);
    }

    // The one dice game aboard: an offer first, then its result. Everyone sees the same one.
    // shortcut: one game at a time for the whole crew. Keep a list if big crews start queueing for it.
    public struct Dice
    {
        public ulong From,To;       // Who offered, and who was asked.
        public int Stake;           // Dollars each of them puts up. 0 plays for fun.
        public int Number;          // Rises with every offer, so nobody can accept one they have not seen.
        public ushort Left;         // Ticks left of the offer, or of showing the result. 0 when there is no game.
        public byte A,B,C,D;        // The dice: A and B belong to From, C and D to To. All 0 until they are rolled.
        public bool Open=>Left>0 && A==0;       // Waiting for an answer.
        public bool Rolled=>Left>0 && A!=0;     // Showing a result.
        public ulong Winner=>A+B>C+D?From:To;   // Only meaningful once rolled. The host never leaves a tie.
        public ulong Loser=>A+B>C+D?To:From;
    }

    public static class Vices
    {
        public const byte Limit=3;                      // Beers a person can carry. One more puts them on their back at sea.
        public const ushort Mellow=4500;                // One beer wears off in 90 seconds.
        public const ushort Burn=3000;                  // One cigarette lasts 60 seconds.
        public const float CanSeconds=10;               // How long a can stays in the hand, and the shortest time between two.
        public const ushort Offer=750,Show=300;         // An offer stands for 15 seconds, a result for 6.
        public const float Reach=2.5f,Drift=4;          // Distance to offer a game, and the distance that calls one off, metres.
        public static readonly int[] Stakes={0,5,20,50};// Dollars a game can be played for.

        // On their feet with nothing in their arms. tote, ring: who holds each. busy: working a rod or a fish.
        public static bool Free(Sailor s,ulong tote,ulong ring,bool busy)=>
            s.Id!=0 && (s.Mode==Mode.Ashore || CrewRules.Available(s,tote,ring) && !busy);
        // The crew mate that self is looking at within reach, or an empty sailor. others: everybody aboard. hull: the boat now.
        public static Sailor Facing(Sailor self,ReadOnlySpan<Sailor> others,Frame hull)
        {
            var best=default(Sailor);float near=Reach; // The closest so far and how far away they are.
            V from=self.World(hull),look=Motor.Wish(new Command{Yaw=self.Yaw,Z=1});
            if(self.Local)look=hull.Direction(look);   // At sea a player's heading is measured from the bow.
            foreach(var s in others)
            {
                if(s.Id==0 || s.Id==self.Id || !s.Afoot)continue;
                V to=s.World(hull)-from;float d=to.Length();
                if(d>=near || d>.05f && V.Dot(to/d,look)<.6f)continue;
                best=s;near=d;
            }
            return best;
        }
    }

    // Host rules for beer, cigarettes and dice. bank: the company whose wallets are played for, or null in practice.
    public sealed partial class Watch
    {
        public readonly Habit[] Habits=new Habit[6];    // In the same order as Crew.
        public Dice Dice;
        public int ViceChange {get;private set;}        // Rises when guests need to hear something at once.

        bool Idle(int i)=>i>=0 && Vices.Free(Crew[i],Box.Owner,Line.User,Fishing.Busy(Crew[i].Id) || Harpooning(Crew[i].Id));
        static bool Covers(Payday bank,ulong id,int stake)=>stake==0 || bank!=null && bank.CanWager(id,stake);
        // Two idle people no further apart than range, metres. hull: the boat now.
        bool Together(ulong a,ulong b,float range,Frame hull)
        {
            int i=Find(a),j=Find(b);
            return i!=j && Idle(i) && Idle(j) && V.Distance(Crew[i].World(hull),Crew[j].World(hull))<=range;
        }

        // Opens a beer. Returns false when they cannot have one now.
        public bool Drink(ulong id)
        {
            int i=id==0?-1:Find(id);
            if(!Idle(i))return false;
            Know(i);
            ref var h=ref Habits[i];
            if(h.Can || h.Beers>=Vices.Limit && Crew[i].Mode!=Mode.Deck)return false; // There is no falling over in port.
            bool over=h.Beers>=Vices.Limit;             // One too many.
            if(!over)h.Beers++;
            h.Beer=Vices.Mellow;ViceChange++;
            if(over){Release(id);Crew[i].KnockDown();}
            return true;
        }
        // Lights a cigarette, or puts out the one that is lit.
        public bool Light(ulong id)
        {
            int i=id==0?-1:Find(id);
            if(!Idle(i))return false;
            Know(i);
            Habits[i].Smoke=Habits[i].Smoke>0?(ushort)0:Vices.Burn;
            ViceChange++;return true;
        }
        // from offers to a game of dice. The offer must be one of Vices.Stakes, and both must have the money.
        public bool Bet(ulong from,ulong to,int stake,Frame hull,Payday bank)
        {
            if(from==0 || to==0 || Dice.Left>0 && !(Dice.Open && Dice.From==from) || Array.IndexOf(Vices.Stakes,stake)<0 ||
                !Together(from,to,Vices.Reach+.5f,hull) || !Covers(bank,from,stake) || !Covers(bank,to,stake))return false;
            Dice=new Dice{From=from,To=to,Stake=stake,Number=Dice.Number+1,Left=Vices.Offer};
            ViceChange++;return true;
        }
        // id accepts offer number. The dice are rolled and the money moves in the same tick, so leaving saves nobody.
        public bool Accept(ulong id,int number,Frame hull,Payday bank,Random luck)
        {
            if(!Dice.Open || Dice.To!=id || Dice.Number!=number || !Together(Dice.From,id,Vices.Drift,hull) ||
                !Covers(bank,Dice.From,Dice.Stake) || !Covers(bank,id,Dice.Stake))return false;
            var d=Dice;
            byte Roll()=>(byte)luck.Next(1,7);
            do{d.A=Roll();d.B=Roll();d.C=Roll();d.D=Roll();}while(d.A+d.B==d.C+d.D); // A tie is rolled again.
            if(d.Stake>0 && !bank.Wager(d.Loser,d.Winner,d.Stake))return false;
            d.Left=Vices.Show;
            void Show(){Dice=d;ViceChange++;}
            if(d.Stake==0){Show();return true;}         // For fun, also in practice, where there is no bank.
            return bank.Once(Show);
        }
        // Someone new in this place starts sober.
        void Know(int i)
        {
            if(Habits[i].Id!=Crew[i].Id){Habits[i]=new Habit{Id=Crew[i].Id};ViceChange++;}
        }
        // Once a tick, at sea and in port.
        public void StepVices(Frame hull,Payday bank)
        {
            for(int i=0;i<6;i++)
            {
                Know(i);
                ref var h=ref Habits[i];
                if(h.Id==0)continue;
                StepRow(i);
                bool can=h.Can;                         // Still held before this tick.
                h.Cash=bank?.WalletOf(h.Id)??0;
                if(h.Beers>0 && --h.Beer==0){if(--h.Beers>0)h.Beer=(ushort)(Vices.Mellow-(int)(Vices.CanSeconds/Motor.Dt));ViceChange++;} // The next one, without a new can.
                if(can && !h.Can)ViceChange++;          // The hand is empty again.
                if(h.Smoke==0)continue;
                if(Danger.Wet(Crew[i].Mode))h.Smoke=1;  // The sea puts it out.
                if(--h.Smoke==0)ViceChange++;
            }
            if(Dice.Left==0)return;
            Dice.Left--;
            if(Dice.Open && !Together(Dice.From,Dice.To,Vices.Drift,hull))Dice.Left=0; // Somebody walked off, fell or got busy.
            if(Dice.Left==0)ViceChange++;
        }
        void ResetVices()
        {
            Array.Clear(Habits,0,6);Dice=new Dice{Number=Dice.Number};ViceChange++;
        }
    }

    // Bets move money between two people's own wallets. Company money cannot be bet.
    public sealed partial class Payday
    {
        // Dollars in the wallet of the player with this connection key, or 0.
        public int WalletOf(ulong peer){int i=Book.Seat(peer);return i<0?0:Book.Members[i].Wallet;}
        // Not during payroll, so a bet never disturbs the captain's wage sheet.
        public bool CanWager(ulong peer,int stake)=>!Frozen && (Book.Stage==TripStage.Sailing || Book.LockerOpen) &&
            stake>0 && Book.Seat(peer)>=0 && WalletOf(peer)>=stake;
        // Moves stake dollars from loser to winner. In port it is saved at once. At sea it is saved with the day's sale, so a
        // day that has to be replayed also undoes its bets.
        public bool Wager(ulong loser,ulong winner,int stake)
        {
            if(loser==winner || !CanWager(loser,stake) || Book.Seat(winner)<0 || WalletOf(winner)>int.MaxValue-stake)return false;
            var next=Book.Stage==TripStage.Sailing?Book:PortCodec.Copy(Book); // The book that takes the change.
            next.Members[next.Seat(loser)].Wallet-=stake;
            next.Members[next.Seat(winner)].Wallet+=stake;
            // A failed save freezes play until the retry, which still pays this bet, so it counts.
            return next==Book || Commit(next,true) || Frozen;
        }
    }
}

using System;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Lantern Row, the pier off the south end of the quay: a bar, a casino and Madam Pearl's. Crew spend their own wallets
    // here, never company money. All places are metres from Harbor.Berth, x east and z north. InletArt.Row draws them.
    public static class LanternRow
    {
        // ---- the pier and the three houses
        public const float Front=-21.2f,Back=-29.6f;       // Street side and water side of every house.
        public const float Edge=-17.2f,South=-47;          // Outer edge and far end of the boards.
        public const float Link=-12.4f,LinkSouth=-19.3f;   // East and south edges of the boards that join the pier to the quay.
        public const float Head=3.1f;                      // Ceiling above the boards.
        public const float Wall=.2f;                       // Thickness of a wall.
        public const float Gap=2.3f;                       // Height of an open doorway.
        public const float PorchTop=Quayside.Top+.2f,PorchEdge=-19.45f; // Madam Pearl's porch: its boards above the water, and its outer edge.
        public readonly struct House
        {
            public readonly string Name;                   // On its sign, and over its door on the screen.
            public readonly float Z,Wide,Door;             // Middle and width along the pier, and half the width of its doorway. 0 is a shut door.
            public House(string name,float z,float wide,float door){Name=name;Z=z;Wide=wide;Door=door;}
        }
        public static readonly House Bar=new House("The Soggy Gull",-23.2f,8,.9f),Casino=new House("The Lucky Lobster",-32.6f,9.6f,1),
            Pearl=new House("Madam Pearl's",-42.2f,8,0);
        public static readonly House[] Houses={Bar,Casino,Pearl};

        // Where E opens each house's menu: feet, metres from the berth.
        public static readonly (Stop kind,string name,V point)[] Stops={
            (Stop.Bar,"Order a drink",new V(-26.7f,Quayside.Top,-23.2f)),
            (Stop.Slots,"Slot machine",new V(-24.8f,Quayside.Top,-29.5f)),
            (Stop.Wheel,"Roulette",new V(-24.9f,Quayside.Top,-34.3f)),
            (Stop.Pearl,"Knock at Madam Pearl's",new V(-20.6f,PorchTop,-42.2f))};
        // The room behind Madam Pearl's door, and the way out of it. The screen is black while somebody is in there.
        public static readonly V Parlour=Harbor.Berth+new V(-25.4f,Quayside.Top,-42.2f),Out=Harbor.Berth+new V(-20.1f,PorchTop,-42.2f);
        // Who works here and where their feet are, x and z. They face the street (1) or the water (-1).
        public static readonly (string who,float x,float y,float z,int way)[] Staff={
            ("Barkeep",-28.55f,Quayside.Top,-23.2f,1),("Croupier",-27.5f,Quayside.Top,-34.3f,1),("Pearl",-20.5f,PorchTop,-40.7f,1)};
        // The three women outside Madam Pearl's, as Staff: one on her porch and two across the street from it, clear of the door and of the way past.
        public static readonly (float x,float y,float z,int way)[] Ladies={
            (-20.8f,PorchTop,-43.35f,1),(-17.85f,Quayside.Top,-40.6f,-1),(-17.85f,Quayside.Top,-43.9f,-1)};

        // Solid things. Name says what InletArt.Row draws for it far away.
        public static readonly Block[] Solids=Build();
        static Block[] Build()
        {
            var list=new List<Block>();
            // A block from its edges. low, high: metres above the boards.
            void Add(string name,float x0,float x1,float z0,float z1,float low,float high)=>
                list.Add(new Block(name,(x0+x1)/2,Quayside.Top+(low+high)/2,(z0+z1)/2,x1-x0,high-low,z1-z0));
            foreach(var h in new[]{Bar,Casino})            // Hollow, with the doorway open.
            {
                float a=h.Z-h.Wide/2,b=h.Z+h.Wide/2;       // South and north sides.
                string of=h.Name==Bar.Name?"Bar":"Casino";
                Add(of+" wall",Back,Back+Wall,a,b,0,Head);
                Add(of+" wall",Back,Front,a,a+Wall,0,Head);Add(of+" wall",Back,Front,b-Wall,b,0,Head);
                Add(of+" wall",Front-Wall,Front,a,h.Z-h.Door,0,Head);Add(of+" wall",Front-Wall,Front,h.Z+h.Door,b,0,Head);
                Add(of+" wall",Front-Wall,Front,h.Z-h.Door,h.Z+h.Door,Gap,Head);
                Add(of+" roof",Back,Front,a,b,Head,Head+1.6f);
            }
            // Madam Pearl's: shut, around the one room that nobody can walk into or out of.
            Add("Pearl wall",Back,-26.6f,-46.2f,-38.2f,0,7);Add("Pearl wall",-24.2f,Front,-46.2f,-38.2f,0,7);
            Add("Pearl wall",-26.6f,-24.2f,-46.2f,-43.4f,0,7);Add("Pearl wall",-26.6f,-24.2f,-41,-38.2f,0,7);
            foreach(float z in new[]{-3.46f,-1.73f,1.73f,3.46f})Add("Porch post",-19.65f,-19.5f,Pearl.Z+z-.07f,Pearl.Z+z+.07f,0,2.6f);

            // Nobody gets behind or between the houses.
            Add("Fence",Front-.1f,Front,-19.2f,-17,0,2);Add("Fence",Front,-18.45f,-17.1f,-17,0,2);
            Add("Fence",Front-.1f,Front,-27.8f,-27.2f,0,2);Add("Fence",Front-.1f,Front,-38.2f,-37.4f,0,2);Add("Fence",Front-.1f,Front,South,-46.2f,0,2);

            Add("Counter",-28,-27.3f,-27,-19.4f,0,1.1f);   // Wall to wall, so only the barkeep is behind it.
            foreach(float z in new[]{-25.9f,-24.6f,-21.8f,-20.5f})Add("Stool",-27,-26.64f,z-.18f,z+.18f,0,.76f);
            foreach(float z in new[]{-25.7f,-20.7f})Add("Table",-24.1f,-23,z-.55f,z+.55f,0,.78f);
            Add("Slots",-26.5f,-23.1f,-28.7f,-28,0,1.9f);  // Three machines side by side against the north wall.
            Add("Wheel",-26.9f,-25.5f,-35.7f,-32.9f,0,.95f);
            Add("Cage",-29.4f,-28.3f,-31.6f,-28,0,2.3f);   // The cashier's.
            foreach(var (who,x,y,z,_) in Staff)Add(who,x-.25f,x+.25f,z-.25f,z+.25f,y-Quayside.Top,y-Quayside.Top+1.8f);
            foreach(var (x,y,z,_) in Ladies)Add("Lady",x-.25f,x+.25f,z-.25f,z+.25f,y-Quayside.Top,y-Quayside.Top+1.8f);
            foreach(float z in Lanterns)Add("Lantern post",-17.55f,-17.35f,z-.1f,z+.1f,0,3.2f);
            return list.ToArray();
        }
        // North to south along the outer edge: the posts that carry the strings of lamps.
        public static float[] Lanterns=>new[]{-20.5f,-26.9f,-33.3f,-39.7f,-46.1f};

        // Height of the boards under q, or minus infinity past their edge. q: metres from the berth. limit: nothing higher counts. The pier goes on
        // under the porch, for feet that come in over its edge too low to land on it. The next tick they step up.
        public static float Floor(V q,float limit)=>
            PorchTop<=limit && q.X>=Front && q.X<=PorchEdge && MathF.Abs(q.Z-Pearl.Z)<=3.64f?PorchTop:On(q)?Quayside.Top:float.NegativeInfinity;
        // On the pier, or on the boards that join it to the quay.
        public static bool On(V q)=>q.X>=Back && q.X<=Edge && q.Z>=South && q.Z<=-17 || q.X>=Edge && q.X<=Link && q.Z>=LinkSouth && q.Z<=-17;
        // Inside the bar's four walls, for a round of drinks.
        public static bool InBar(V q)=>q.X>Back && q.X<Front && MathF.Abs(q.Z-Bar.Z)<Bar.Wide/2;

        // ---- prices and odds, in dollars of a player's own wallet
        public const int Pint=4,Bilge=12,Evening=40;       // A pint, the house special, and an evening at Madam Pearl's.
        public static readonly int[] Stakes={5,20,50};     // What one game at the casino can cost.
        public const ushort Spin=150;                      // Ticks a game takes before its result shows, and before the next one. 3 seconds.
        public const ushort Visit=300;                     // Ticks an evening at Madam Pearl's lasts. 6 seconds.

        // The reels. Every reel has the same ten places.
        public static readonly string[] Signs={"Boot","Herring","Cod","Crab","Lobster"};
        public static readonly byte[] Strip={0,0,0,1,1,1,2,2,3,4}; // Sign at each place of a reel.
        static readonly int[] triple={2,8,24,50,100};      // What three of a sign pay, in stakes.
        /// <summary>What three signs pay back, as a number of stakes. The machine keeps 9 cents of a dollar over time.</summary>
        public static int Pays(byte a,byte b,byte c)
        {
            if(a==b && b==c)return triple[a];
            int herring=0,lobster=0;                       // How many of each the three reels show.
            foreach(byte sign in new[]{a,b,c}){if(sign==1)herring++;if(sign==4)lobster++;}
            return lobster==2?4:herring==2?1:0;
        }

        // Roulette with one zero, so the house keeps 2.7 cents of a dollar.
        public enum Colour : byte { Green, Red, Black }
        static readonly int[] reds={1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36}; // The red pockets of a real wheel.
        public static Colour Of(int pocket)=>pocket==0?Colour.Green:Array.IndexOf(reds,pocket)>=0?Colour.Red:Colour.Black;
        public static int Pays(Colour bet,int pocket)=>Of(pocket)!=bet?0:bet==Colour.Green?36:2;
    }

    // Host rules for Lantern Row. bank: the company whose wallets pay. Everything here needs its player at the right counter.
    public sealed partial class Watch
    {
        // Place of player id when they stand at stop with free hands, or -1.
        int At(ulong id,Stop stop)
        {
            int i=id==0?-1:Find(id);
            return i>=0 && Crew[i].Mode==Mode.Ashore && Idle(i) && Habits[i].Away==0 && Quayside.Near(Crew[i].Pos)==stop?i:-1;
        }
        // Could drink a beer now: hands empty of a can, and not cut off.
        bool Thirsty(int i){Know(i);return !Habits[i].Can && Habits[i].Beers<Vices.Limit;}
        public bool BuyPint(ulong id,Payday bank)
        {
            int i=At(id,Stop.Bar);
            return i>=0 && Thirsty(i) && bank!=null && bank.Purse(id,LanternRow.Pint,0) && bank.Once(()=>Drink(id));
        }
        // The house special: as drunk as anyone gets ashore, at once.
        public bool BuyBilge(ulong id,Payday bank)
        {
            int i=At(id,Stop.Bar);
            return i>=0 && Thirsty(i) && bank!=null && bank.Purse(id,LanternRow.Bilge,0) &&
                bank.Once(()=>{if(Drink(id))Habits[Find(id)].Beers=Vices.Limit;});
        }
        // Who in the bar would get a pint if id bought a round, one bit for each place. 0 when id cannot buy one.
        public int Round(ulong id)
        {
            int who=0;
            if(At(id,Stop.Bar)>=0)
                for(int i=0;i<6;i++)
                    if(Crew[i].Id!=0 && Crew[i].Mode==Mode.Ashore && Idle(i) && Thirsty(i) && LanternRow.InBar(Crew[i].Pos-Harbor.Berth))who|=1<<i;
            return who;
        }
        // price: the dollars the buyer was shown. Refused when the crew in the bar has changed since and the round costs something else.
        public bool BuyRound(ulong id,int price,Payday bank)
        {
            int who=Round(id),heads=0;                     // heads: pints to pay for.
            for(int i=0;i<6;i++)heads+=who>>i&1;
            if(heads==0 || price!=heads*LanternRow.Pint || bank==null || !bank.Purse(id,price,0))return false;
            return bank.Once(()=>{for(int i=0;i<6;i++)if((who>>i&1)!=0)Drink(Crew[i].Id);});
        }
        // One game at the casino. act: the reels or a colour. stake: one of LanternRow.Stakes.
        public bool Gamble(ulong id,ViceAct act,int stake,Payday bank,Random luck)
        {
            int i=At(id,act==ViceAct.Slots?Stop.Slots:Stop.Wheel);
            if(i<0 || Habits[i].Busy>0 || bank==null || Array.IndexOf(LanternRow.Stakes,stake)<0)return false;
            byte a,b=0,c=0;int pays;                       // The three signs or the pocket, and the stakes paid back.
            if(act==ViceAct.Slots)
            {
                byte Reel()=>LanternRow.Strip[luck.Next(LanternRow.Strip.Length)];
                a=Reel();b=Reel();c=Reel();pays=LanternRow.Pays(a,b,c);
            }
            else if(act>=ViceAct.Green && act<=ViceAct.Black)
            {
                a=(byte)luck.Next(37);pays=LanternRow.Pays((LanternRow.Colour)(act-ViceAct.Green),a);
            }
            else return false;
            if(!bank.Purse(id,stake,pays*stake))return false;
            return bank.Once(()=>
            {
                i=Find(id);if(i<0)return;                  // They left before the save went through. It is booked all the same.
                Know(i);ref var h=ref Habits[i];
                h.Game=act;h.A=a;h.B=b;h.C=c;h.Stake=stake;h.Won=pays*stake;h.Busy=LanternRow.Spin;
                ViceChange++;
            });
        }
        // An evening at Madam Pearl's. They go in, the door shuts, and they come out sober.
        public bool CallOnPearl(ulong id,Payday bank)
        {
            int i=At(id,Stop.Pearl);
            if(i<0 || bank==null || !bank.Purse(id,LanternRow.Evening,0))return false;
            return bank.Once(()=>
            {
                i=Find(id);if(i<0)return;
                Know(i);ref var h=ref Habits[i];
                h.Away=LanternRow.Visit;h.Beers=0;h.Beer=h.Smoke=0;h.Visits++;
                Quayside.Place(ref Crew[i],LanternRow.Parlour);
                ViceChange++;
            });
        }
        // Once a tick for each place, from StepVices.
        void StepRow(int i)
        {
            ref var h=ref Habits[i];
            if(h.Busy>0)h.Busy--;
            if(h.Away==0)return;
            if(Crew[i].Mode!=Mode.Ashore || V.Distance(Crew[i].Pos,LanternRow.Parlour)>3)h.Away=1; // Called aboard, so the evening is over.
            else if(h.Away==1)Quayside.Place(ref Crew[i],LanternRow.Out);
            if(--h.Away==0)ViceChange++;
        }
    }

    public sealed partial class Payday
    {
        Action owed;                                       // What the payment now waiting for its retry brings, or null.
        // Does deed, what a payment just made brings. After a failed save Retry does it in the moment the save goes through. So nobody sees a
        // result that the host could still undo by leaving, and nobody can order again in between. Always true.
        public bool Once(Action deed)
        {
            if(Frozen)owed=deed;else deed();
            return true;
        }
        // Takes price dollars from the player's own wallet and puts won into it, saved at once. False when they cannot pay or nobody may
        // spend now. In port only: CanWager also holds at sea, but nobody at sea stands at a counter.
        public bool Purse(ulong peer,int price,int won)
        {
            if(won<0 || !CanWager(peer,price) || WalletOf(peer)-price>int.MaxValue-won)return false;
            var next=PortCodec.Copy(Book);                 // The book that takes the change.
            next.Members[next.Seat(peer)].Wallet+=won-price;
            return Commit(next,true) || Frozen;            // A failed save freezes play until the retry, which still books this, so it counts. Once keeps the result back.
        }
    }
}

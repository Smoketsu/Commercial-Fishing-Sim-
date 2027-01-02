using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The counters on Lantern Row: the bar, the two games and Madam Pearl's door. E opens one's menu, a number key picks a line.
    // Core/LanternRow.cs holds the places, prices and odds, and the host decides every result.
    public sealed partial class SeaTrial
    {
        Stop counter;                   // Whose menu is on this player's screen, or Stop.None.
        int roundPrice;                 // Dollars for a round as last drawn. A press of 2 offers to pay this and no more. 0 when nobody can drink.
        int stakeAt;                    // Which of LanternRow.Stakes the roulette bets use.
        float curtain=-1;               // Unscaled time in seconds when the black of an evening at Madam Pearl's is gone again.
        const float Fade=.5f;           // Seconds that takes.
        // Said while the screen is black. Habit.Visits picks the next one each time.
        static readonly string[] evenings={
            "Madam Pearl taught you to knit. You dropped every stitch.",
            "You lost at dominoes. Twice. She keeps score.",
            "A hot soup, a foot bath and a stern talk about your posture.",
            "The evening was $10. Listening to you talk about cod was $30.",
            "You fell asleep on the sofa. They put a blanket on you.",
            "Madam Pearl read your palm. It said: wash it.",
            "You swore not to talk about it. You lost at bingo.",
            "They let you sing. They will not let you sing again."};

        // What the women outside Madam Pearl's call out, in turns: the first line is the first woman's, the second the second's. At most 340 readout units wide.
        static readonly string[] calls={
            "Ahoy, sailor! Wipe your boots!","Nice rod! Shame about the catch.","Mind the hair, sugar. It took all week.",
            "Yoo-hoo! Bingo starts at eight!","You smell of cod, darling. Lovely.","Buy a lady some chowder?",
            "Hey, gorgeous! Yes, you with the gills!","Permission to come aboard? Denied!","I don't bite, honey. The crabs do.",
            "Big spender! I saw you tip a whole dime!","At ease, captain. Tuck your shirt in.","Is that a mackerel in your hat?"};
        const float CallEvery=6,CallShown=4.2f;                              // Seconds from one call to the next, and how long its words stay.

        bool RowOpen=>board!=null && board.LockerOpen;                       // Wallets can be used in port.
        float SpinLeft(in Habit h)=>h.Busy*Motor.Dt-ViceAge;                 // Seconds until the last game's result shows.
        bool Inside=>Vice.Get(Me).Away>0;                                    // This player is behind Madam Pearl's door.

        // Host. One order at a counter. id: who asks. value: dollars, the stake of a game or the price of a round on their screen.
        bool RowOrder(ulong id,ViceAct act,int value)=>act switch{
            ViceAct.Pint=>sim.BuyPint(id,company),
            ViceAct.Round=>sim.BuyRound(id,value,company),
            ViceAct.Bilge=>sim.BuyBilge(id,company),
            ViceAct.Pearl=>sim.CallOnPearl(id,company),
            _=>sim.Gamble(id,act,value,company,luck)};
        // What the others hear when a player's state changes. was, now: before and after.
        void RowSounds(in Habit was,in Habit now)
        {
            if(now.Busy>was.Busy)ViceSound(now.Game==ViceAct.Slots?"Latch":"Dice",now.Id,.6f);
            if(now.Visits!=was.Visits)ViceSound("Latch",now.Id,.7f);
        }

        // Every frame while this player walks the quay. Returns true when it used a key.
        bool RowInput(Sailor self,Keyboard k)
        {
            if(Inside){counter=Stop.None;return true;}
            var near=Quayside.Near(self.Pos);
            if(near!=counter || !ViceFree(self))counter=Stop.None;
            if(k.iKey.wasPressedThisFrame)counter=Stop.None; // The break menu takes its place.
            if(!Quayside.OnRow(near) || !ViceFree(self))return false;
            if(k.eKey.wasPressedThisFrame)
            {
                breakOpen=false;counter=counter==near?Stop.None:near;
                return true;
            }
            if(counter==Stop.None || !RowOpen)return false;
            int pick=0;                                 // Number key pressed this frame, from 1, or 0.
            for(int i=1;i<=4;i++)if(k[Key.Digit1+(i-1)].wasPressedThisFrame)pick=i;
            if(pick==0)return false;
            void Ask(ViceAct act,int value=0)=>local.ViceOrderRpc(act,0,value,latest.Epoch);
            bool spinning=SpinLeft(Vice.Get(Me))>0;     // The last game is still running. The host checks again.
            switch(counter)
            {
                case Stop.Bar:if(pick==2){if(roundPrice>0)Ask(ViceAct.Round,roundPrice);}else if(pick<=3)Ask(pick==1?ViceAct.Pint:ViceAct.Bilge);break;
                case Stop.Slots:if(pick<=LanternRow.Stakes.Length && !spinning)Ask(ViceAct.Slots,LanternRow.Stakes[pick-1]);break;
                case Stop.Wheel:
                    if(pick==4)stakeAt=(stakeAt+1)%LanternRow.Stakes.Length;
                    else if(!spinning)Ask(pick==1?ViceAct.Red:pick==2?ViceAct.Black:ViceAct.Green,LanternRow.Stakes[stakeAt]);
                    break;
                case Stop.Pearl:if(pick==1){Ask(ViceAct.Pearl);counter=Stop.None;}break;
            }
            return true;
        }

        // Prompts, signs over the doors, the open menu and the result of a game. w, h: screen size in readout units.
        void RowHud(Sailor self,float w,float h)
        {
            var near=self.Mode==Mode.Ashore?Quayside.Near(self.Pos):Stop.None;
            foreach(var stop in LanternRow.Stops)
            {
                var feet=Harbor.Berth+stop.point;       // Where to stand for it, world metres.
                if(stop.kind==near)ActionHint(counter==near?"E  Step away":"E  "+stop.name);
                else if(V.Distance(feet,self.Pos)<6)PinWorld(feet.U()+Vector3.up*1.9f,stop.name,seaGlass,false);
            }
            foreach(var house in LanternRow.Houses)     // Over the door, until they stand in front of it.
            {
                var door=Harbor.Berth+new V(LanternRow.Front+.4f,Quayside.Top+2.9f,house.Z);
                if(V.Distance(door,self.Pos)>7)PinWorld(door.U(),house.Name,honey,false);
            }
            if(counter==Stop.None && !Inside && view.closet && view.closet.ladies && Time.time%CallEvery<CallShown)
            {
                int call=(int)(Time.time/CallEvery)%calls.Length;            // Which line is being said.
                var she=LanternRow.Ladies[call%LanternRow.Ladies.Length];
                var words=Harbor.Berth+new V(she.x,she.y+(call%3==2?2.45f:2.05f),she.z); // Over her hair, which is the tallest on the third.
                if(V.Distance(words,self.Pos)<9)PinWorld(words.U(),calls[call],paper,false);
            }
            if(counter==Stop.None || counter!=near)return;
            var mine=Vice.Get(Me);
            float left=SpinLeft(mine),y=h-18-5*Row;      // y: top of the next line. Five fit, low on the right, clear of the dealer and the paytables.
            void Line(string text,Color tint){Tile(w-334,y,316,34,text,tint,DeckIcon.None,17);y+=Row;}
            // A win stays out of the wallet until the reels have stopped.
            Line($"Your wallet ${mine.Cash-(left>0?mine.Won:0)}",honey);
            if(!RowOpen){Line("Come back after payday",paper);return;}
            switch(counter)
            {
                case Stop.Bar:
                    int heads=0;                        // Crew in the bar who can still drink.
                    for(int i=0;i<6;i++)
                    {
                        var s=latest.At(i);var habit=Vice.Get(s.Id);
                        if(s.Id!=0 && s.Mode==Mode.Ashore && LanternRow.InBar(s.Pos-Harbor.Berth) && !habit.Can && habit.Beers<Vices.Limit)heads++;
                    }
                    roundPrice=heads*LanternRow.Pint;
                    bool full=mine.Beers>=Vices.Limit;  // Has had enough.
                    Line(mine.Can?"1  Finish this one first":full?"1  You have had enough":$"1  Pint   ·   ${LanternRow.Pint}",seaGlass);
                    Line(heads==0?"2  Nobody here can drink more":$"2  Round for {heads}   ·   ${roundPrice}",seaGlass);
                    if(!full && !mine.Can)Line($"3  Bilgewater, very strong   ·   ${LanternRow.Bilge}",seaGlass);
                    break;
                case Stop.Slots:
                    for(int i=0;i<LanternRow.Stakes.Length;i++)Line($"{i+1}  Pull for ${LanternRow.Stakes[i]}",seaGlass);
                    Line("Three lobsters pay 100 times",paper);
                    if(mine.Game==ViceAct.Slots)Reels(mine,left,w,h);
                    break;
                case Stop.Wheel:
                    int stake=LanternRow.Stakes[stakeAt];
                    Line($"1  ${stake} on red   ·   pays ${2*stake}",signalRed);
                    Line($"2  ${stake} on black   ·   pays ${2*stake}",paper);
                    Line($"3  ${stake} on zero   ·   pays ${36*stake}",seaGlass);
                    Line("4  Change the stake",honey);
                    if(mine.Game>ViceAct.Slots)Pocket(mine,left,w,h);
                    break;
                case Stop.Pearl:
                    Line($"1  An evening in   ·   ${LanternRow.Evening}",seaGlass);
                    Line("You come out sober",paper);
                    break;
            }
        }
        // The three signs. They stop one after another, the last when the result shows. left: seconds until then.
        void Reels(in Habit game,float left,float w,float h)
        {
            for(int i=0;i<3;i++)
            {
                bool runs=left>(2-i)*.7f;               // This reel still turns.
                int sign=runs?(int)(Time.unscaledTime*14+i*2)%LanternRow.Signs.Length:i==0?game.A:i==1?game.B:game.C;
                Tile(w/2-201+i*136,h*.2f,130,44,LanternRow.Signs[sign],runs?paper:honey,DeckIcon.None,21);
            }
            if(left<=0)Paid(game,w,h);
        }
        // The ball and where it lands. left: seconds until it lies still.
        void Pocket(in Habit game,float left,float w,float h)
        {
            int pocket=left>0?(int)(Time.unscaledTime*18)*7%37:game.A; // The pocket under the ball.
            var colour=LanternRow.Of(pocket);
            Tile(w/2-85,h*.2f,170,44,$"{pocket}  {colour}",colour==LanternRow.Colour.Red?signalRed:colour==LanternRow.Colour.Green?seaGlass:paper,DeckIcon.None,21);
            if(left<=0)Paid(game,w,h);
        }
        void Paid(in Habit game,float w,float h)=>Tile(w/2-201,h*.2f+50,402,38,game.Won>0?$"${game.Stake} pays ${game.Won}":$"The house keeps your ${game.Stake}",
            game.Won>game.Stake?honey:paper,DeckIcon.None,18);

        // Black while this player is behind Madam Pearl's door, with a word on how the evening went. Returns true while it hides everything else.
        bool EveningHud(float w,float h)
        {
            if(Inside)curtain=Time.unscaledTime+Fade+.1f; // The last .1 s waits for the picture of the street outside.
            float dark=Mathf.Clamp01((curtain-Time.unscaledTime)/Fade);
            if(dark<=0)return false;
            Solid(0,0,w,h,new Color(0,0,0,dark));
            if(!Inside)return false;
            string text=evenings[(Vice.Get(Me).Visits-1+evenings.Length)%evenings.Length]; // Visits starts at 1 and may run over to 0.
            Line(new Rect(w/2-TextWidth(text,24)/2,h*.45f,w,40),text,24,paper);
            return true;
        }
    }
}

using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Beer, cigarettes and dice as the host sends them. Complete every time, so a lost one needs no repair.
    public struct ViceImage : INetworkSerializeByMemcpy
    {
        public int Tick,Epoch;          // Host tick when it was sent, and the trial it belongs to.
        public Habit A,B,C,D,E,F;       // One for each crew place.
        public Dice Game;               // The dice game aboard, if any.
        public Habit At(int i)=>i switch{0=>A,1=>B,2=>C,3=>D,4=>E,5=>F,_=>default};
        public Habit Get(ulong id)
        {
            for(int i=0;i<6;i++)if(id!=0 && At(i).Id==id)return At(i);
            return default;
        }
    }

    // The break menu on I: beer, cigarettes and dice, at sea and on the quay. Core/Vices.cs holds the rules.
    public sealed partial class SeaTrial
    {
        const float Tumble=1.3f;        // Seconds the dice roll before the result is shown.
        const float Row=39;             // Height of one line of the break menu, with its gap.
        readonly System.Random luck=new System.Random(); // Host only. Rolls the dice.
        ViceImage viceSeen;             // Last state this screen received.
        float viceReceived;             // Unscaled time in seconds when it arrived.
        int viceShared;                 // Host only. Watch.ViceChange at the last send.
        bool breakOpen;                 // This player's break menu is on screen.
        const float Notice=.5f;         // Seconds an offer must have been on screen before I accepts it.
        int offerShown=-1;              // Number of the last offer to this player that was drawn, or -1.
        float offerSince;               // Unscaled time in seconds when it was first drawn.
        ulong menuMate;                 // Who the drawn menu offers to play, or 0.
        const float NightSmoke=.15f,LampSmoke=.5f; // Share of its light that the cigarettes' smoke keeps at night, and at night under the lit squid lamps.
        ViceView vices;                 // Cans, cigarettes and dice. Built at the first one.

        // What this player knows, or nothing when it belongs to an earlier trip.
        ViceImage Vice=>viceSeen.Tick!=0 && viceSeen.Epoch==latest.Epoch?viceSeen:default;
        float ViceAge=>Time.unscaledTime-viceReceived;                       // Seconds since it arrived.
        float DiceAge=>(Vices.Show-Vice.Game.Left)*Motor.Dt+ViceAge;         // Seconds since the dice were thrown.
        // Can this player use the break menu? Not at a repair, nor while a round of rock paper scissors needs the number keys.
        bool ViceFree(Sailor s)=>!clearing && !tuning && !HarpoonMine && SealSide(s)==0 && !(slapSeen.Has(s.Id) && slapSeen.Phase!=SlapPhase.Asked) && Vices.Free(s,latest.Box.Owner,latest.Line.User,latest.Fishing.Busy(s.Id));

        void RemoveVices()
        {
            vices?.Dispose();vices=null;viceSeen=default;breakOpen=false;counter=Stop.None;curtain=-1;offerShown=-1;menuMate=0;
        }

        // Host. id: who asks. target: the other player of a bet. value: dollars, the stake or the price of a round
        // on the asker's screen, or the number of the offer being accepted. seen: the trial on the asker's screen.
        public void HandleVice(ulong id,ViceAct act,ulong target,int value,int seen)
        {
            if(!net.IsServer || seen!=epoch || !(Sailing || AtQuay))return;
            var before=company?.Book.Stage??TripStage.Sailing;
            if(act>=ViceAct.Pint){if(company!=null && RowOrder(id,act,value))PortTransition(before);} // A counter on Lantern Row.
            else if(act==ViceAct.Beer)sim.Drink(id);
            else if(act==ViceAct.Smoke)sim.Light(id);
            // The practice mate has nobody at the keys, so it always accepts.
            else if(act==ViceAct.Bet && sim.Bet(id,target,value,vessel.Pose,company) && target==PracticeId)
                sim.Accept(target,sim.Dice.Number,vessel.Pose,company,luck);
            else if(act==ViceAct.Accept && sim.Accept(id,value,vessel.Pose,company,luck) && company!=null)
                PortTransition(before);                 // Shows the new wallets, and stops play if the save failed.
        }
        // Host, once per tick.
        void ShareVices(Frame hull)
        {
            if(Sailing || AtQuay)sim.StepVices(hull,company);
            if(viceShared==sim.ViceChange && viceSeen.Epoch==epoch && tick%50!=6)return; // Once a second is enough in between.
            viceShared=sim.ViceChange;
            var h=sim.Habits;
            var next=new ViceImage{Tick=tick,Epoch=epoch,A=h[0],B=h[1],C=h[2],D=h[3],E=h[4],F=h[5],Game=sim.Dice};
            ReadVices(next);
            if(net.ConnectedClientsIds.Count>1)local.ViceRpc(next);
        }
        public void ReadVices(ViceImage next)
        {
            if(next.Tick<=viceSeen.Tick || next.Epoch<latest.Epoch)return;
            var was=viceSeen;                           // What this screen knew before.
            viceSeen=next;viceReceived=Time.unscaledTime;
            if(was.Epoch!=next.Epoch || was.Tick==0)return; // Joined, or a new trip: what is going on is not news.
            for(int i=0;i<6;i++)
            {
                var now=next.At(i);var old=was.At(i);
                if(now.Id==0 || now.Id!=old.Id)continue;
                if(now.Can && now.Beer>old.Beer)ViceSound("Can",now.Id,.6f);
                if(now.Smoke>old.Smoke)ViceSound("Lighter",now.Id,.5f);
                RowSounds(old,now);
            }
            if(next.Game.Rolled && !(was.Game.Rolled && was.Game.Number==next.Game.Number))ViceSound("Dice",next.Game.To,.7f);
        }
        // clip: a name from Resources/DeckAudio. who: the player it comes from.
        void ViceSound(string clip,ulong who,float gain)
        {
            var s=latest.Get(who);
            if(s.Id!=0)Spot(clip,latest.Hull.Local(s.World(latest.Hull))+V.UnitY,gain);
        }

        // Whoever has the harpoon has no hand for the dice.
        Sailor DicePartner(Sailor self)=>Vices.Facing(self,System.Array.FindAll(new[]{latest.A,latest.B,latest.C,latest.D,latest.E,latest.F},s=>!Harpooning(s.Id)),latest.Hull);
        // Can this stake be offered to partner? The host checks again.
        bool Affordable(int stake,ulong partner)=>stake==0 || board!=null && (board.Stage==TripStage.Sailing || board.LockerOpen) &&
            Vice.Get(Me).Cash>=stake && Vice.Get(partner).Cash>=stake;
        // Every frame that this player can walk. Returns true when it used a key.
        bool ViceInput(Sailor self,Keyboard k)
        {
            if(!ViceFree(self)){breakOpen=false;return false;}
            void Ask(ViceAct act,ulong target=0,int value=0)=>local.ViceOrderRpc(act,target,value,latest.Epoch);
            var game=Vice.Game;
            if(k.iKey.wasPressedThisFrame)
            {
                // I also opens the menu, so a press meant for that must never accept an offer that has only just come up.
                if(game.Open && game.To==Me)
                {
                    if(offerShown==game.Number && Time.unscaledTime-offerSince>=Notice)Ask(ViceAct.Accept,game.From,offerShown);
                }
                else breakOpen=!breakOpen;
                return true;
            }
            if(!breakOpen)return false;
            int pick=0;                                 // Number key pressed this frame, from 1, or 0.
            for(int i=1;i<=2+Vices.Stakes.Length;i++)if(k[Key.Digit1+(i-1)].wasPressedThisFrame)pick=i;
            if(pick==0)return false;
            if(pick==1)Ask(ViceAct.Beer);
            else if(pick==2)Ask(ViceAct.Smoke);
            else
            {
                var mate=DicePartner(self);             // Who the bet is offered to.
                int stake=Vices.Stakes[pick-3];
                if(mate.Id==0 || mate.Id!=menuMate || game.Left>0 || !Affordable(stake,mate.Id))return true;
                Ask(ViceAct.Bet,mate.Id,stake);
            }
            breakOpen=false;
            return true;
        }
        static string Stake(int stake)=>stake==0?"for fun":"for $"+stake;
        // The menu, an offer or a result. w, h: screen size in readout units.
        void ViceHud(Sailor self,float w,float h)
        {
            var game=Vice.Game;
            if(game.Open)
            {
                int left=Mathf.Max(0,Mathf.CeilToInt(game.Left*Motor.Dt-ViceAge)); // Seconds left to answer.
                if(game.To==Me && offerShown!=game.Number){offerShown=game.Number;offerSince=Time.unscaledTime;}
                if(game.To==Me)Tile(w/2-230,h*.2f,460,44,$"I  Roll dice with {NameOf(game.From)} {Stake(game.Stake)}  ·  {left}s",honey,DeckIcon.Alert);
                else if(game.From==Me)Tile(w/2-230,h*.2f,460,44,$"Waiting for {NameOf(game.To)} to roll {Stake(game.Stake)}  ·  {left}s",seaGlass,DeckIcon.Time);
            }
            else if(game.Rolled && DiceAge>Tumble)
            {
                int a=game.A+game.B,b=game.C+game.D;    // Totals of the player who offered and the one who accepted.
                string prize=game.Stake==0?" wins":$" wins ${game.Stake}";
                Tile(w/2-230,h*.2f,460,44,$"{NameOf(game.From)} {a}  ·  {NameOf(game.To)} {b}  ·  {NameOf(game.Winner)}{prize}",
                    game.Winner==Me?honey:seaGlass,DeckIcon.None,18);
            }
            menuMate=0;
            if(!breakOpen || !ViceFree(self))return;
            var mine=Vice.Get(Me);
            float y=h*.3f;                              // Top of the next line.
            void Line(string text,Color tint){Tile(w-334,y,316,34,text,tint,DeckIcon.None,17);y+=Row;}
            Line(mine.Cash>0?$"Break   ·   Your wallet ${mine.Cash}":"Break   ·   I  Close",honey);
            bool full=mine.Beers>=Vices.Limit;          // Has had enough.
            Line(mine.Can?"1  Finish this one first":full && self.Mode==Mode.Ashore?"1  You have had enough":
                full?"1  One more? Bad idea":$"1  Soggy Gull lager   ·   {mine.Beers}/{Vices.Limit}",seaGlass);
            Line(mine.Smoke>0?"2  Put it out":"2  Damp Squib cigarette",seaGlass);
            var mate=DicePartner(self);
            if(mate.Id==0){Line("Dice   ·   Face a crew mate",paper);return;}
            if(game.Left>0){Line("Dice   ·   A game is on",paper);return;}
            menuMate=mate.Id;
            for(int i=0;i<Vices.Stakes.Length;i++)
                if(Affordable(Vices.Stakes[i],mate.Id))Line($"{i+3}  Dice with {NameOf(mate.Id)} {Stake(Vices.Stakes[i])}",seaGlass);
        }

        // Beer makes this player's own steps wander. Only while they walk, so nobody drifts while standing still.
        void Stumble(ref Command cmd)
        {
            float sway=Vice.Get(Me).Sway;
            if(sway==0 || !latest.Get(Me).Afoot || cmd.X==0 && cmd.Z==0)return;
            cmd.X=Mathf.Clamp(cmd.X+.2f*sway*Mathf.Sin(Time.unscaledTime*1.9f),-1,1);
        }
        // And makes their view roll. The movement slider in the F1 menu turns it down.
        void Tipsy(Sailor self)
        {
            float sway=Vice.Get(Me).Sway*motion,t=Time.unscaledTime;
            if(sway==0 || exterior || !self.Afoot)return;
            eyes.transform.rotation*=Quaternion.Euler(1.1f*sway*Mathf.Sin(t*1.3f),0,2.2f*sway*Mathf.Sin(t*.9f));
        }
        // Every frame while the crew is drawn.
        void ShowVices(Sailor self)
        {
            var now=Vice;
            bool any=now.Game.Rolled;                   // Something to draw.
            for(int i=0;i<6;i++)any|=now.At(i).Can || now.At(i).Smoke>0;
            if(!any){vices?.Hide();return;}
            vices??=new ViceView(view);
            var day=ocean.contact?ocean.contact.SmokeLight:Vector4.zero; // The light on the smoke, and in w the fog, which stays.
            float share=!ocean.Night?1:SquidNow?.Shining>0?LampSmoke:NightSmoke; // Against a dark deck it would look white.
            vices.Show(now,ViceAge,DiceAge,display,self,exterior,eyes.transform,new Vector4(day.x*share,day.y*share,day.z*share,day.w));
        }
        // This player's own hand round a can. eye, rotation: the frame that the empty hands use. False when they hold none.
        bool CanHand(Sailor s,Vector3 eye,Quaternion rotation)
        {
            float held=Vice.Get(Me).Held+ViceAge;       // Seconds since it was opened.
            if(vices==null || !Vice.Get(Me).Can || !s.Afoot)return false;
            float sip=ViceView.Sip(held);
            var forward=new V(-.25f,.1f,1);             // Along the fingers.
            var wrist=V.Lerp(new V(.27f,-.34f,.36f),new V(.12f,-.15f,.19f),sip);
            var hand=new SeaMotion.Palm(wrist,forward,new V(1,.15f,0),.8f); // Back of the hand to the right, can on the left of it.
            armRenderer.transform.SetPositionAndRotation(eye,rotation);
            oilskins.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                var palm=side>0?hand:SeaMotion.Swing(side,bodies[ownSlot].phase,bodies[ownSlot].weight,0,0);
                var elbow=SeaMotion.Bend(side,palm.Wrist,0,out var shoulder);
                oilskins.Arm(side,shoulder,elbow,palm);
            }
            oilskins.FinishPair();
            ShowOwnArms();
            var middle=hand.Wrist+hand.Forward*.087f-hand.Up*.045f; // Where the can sits in the palm.
            vices.OwnCan(eye+rotation*middle.U(),rotation*Quaternion.Euler(-65*sip,0,0));
            return true;
        }
    }
}

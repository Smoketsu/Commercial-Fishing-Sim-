using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    // Where a deckhand is working on Tin Minnow's kit.
    public enum KitSpot : byte { None, Hauler, Tub, Chest, Deck }

    // Whether to warn of a heavy pull. The boat's roll swings the load across the limit within a second, so the warning
    // goes only when the pull has stayed low for a while. Each screen keeps its own.
    public struct PullWarning
    {
        public const float Heavy=3500,Eased=3300; // Line pull in newtons that starts the warning, and below which it can go.
        public const int Hold=100;                // Ticks the pull must stay below Eased first, two seconds.
        public bool On {get;private set;}
        int until;                                // Tick at which the warning may go.
        // Call for every new state of the line, whether or not the warning is on screen. A snag has a warning of its own.
        public bool See(Set s)
        {
            if(s.Load>=Eased)until=s.Tick+Hold;
            On=!s.Snagged && s.Stage>=Stage.Picked && s.Stage<Stage.Done && (s.Load>Heavy || On && s.Tick<until);
            return On;
        }
    }

    // Turns the state a player last received into the one next useful action and its on-screen words.
    // It reads only the public copy of the line, so the host and guests get the same answers.
    public static class KitGuide
    {
        // self: the player. set: last received line. ice: chest open.
        // slot: hook under the player's view when the answer is Tub, otherwise 0.
        public static KitSpot Find(Sailor self,Set set,int seat,int cargo,out int slot)
        {
            slot=0;
            if(self.Id==0 || self.Mode!=Mode.Deck || seat<1)return KitSpot.None;
            V eye=self.Pos+V.UnitY*(self.Height-.15f);
            float pitch=self.Pitch*PI/180;
            V view=Motor.Wish(new Command{Yaw=self.Yaw,Z=1})*Cos(pitch)-V.UnitY*Sin(pitch); // Direction looked in.
            float Aim(V p){V d=p-eye;return V.Dot(view,d)/Max(.01f,d.Length());} // 1 is dead centre.
            if((set.Carry(seat)!=null || set.At(Cargo.Table)!=null) && Fishery.AtIce(self.Pos,cargo) &&
                (set.Carry(seat)!=null || Aim(IceStation.Opening)>.7f))return KitSpot.Chest;
            if(set.Handler==seat || set.Driver==seat)return KitSpot.Hauler;
            if(set.Carry(seat)==null)foreach(var h in set.Hooks)
                if(h.Cargo==Cargo.Dropped && Set.InReach(self.Pos,h.Drop) && Aim(h.Drop+V.UnitY*.1f)>.75f)return KitSpot.Deck;
            float best=.86f; // Aim needed to pick a hook.
            for(int i=0;i<set.Hooks.Length;i++)
            {
                bool mine=set.Crew[seat].Target==i+1; // Finish the hook in hand before starting another.
                if(!Set.InReach(self.Pos,set.Slot(i)) || set.RackNext(seat,i)==Act.None && !mine)continue;
                float aim=Aim(set.Slot(i))+(mine?1:0);
                if(aim>best){best=aim;slot=i;}
            }
            if(best>.86f)return KitSpot.Tub;
            // Looking over the port rail, or at a floating marker, also counts as working the hauler.
            return Set.InReach(self.Pos,LineRig.Control) && (Aim(LineRig.Control)>.8f || view.X<-.5f ||
                set.Stage==Stage.Soak && Max(Aim(set.Hull.Local(set.A)),Aim(set.Hull.Local(set.B)))>.7f) ?
                KitSpot.Hauler : KitSpot.None;
        }

        // The one action that moves the work on, or None while waiting.
        // full: no room for the fish on the chest.
        public static Act Next(Set s,int seat,KitSpot spot,int slot,bool iceOpen,bool full)
        {
            bool carrying=s.Carry(seat)!=null;
            if(spot==KitSpot.Chest)return !iceOpen?Act.None:s.At(Cargo.Table)!=null?(carrying?Act.None:full?Act.Drop:Act.Ice):carrying?Act.Lay:Act.None;
            if(spot==KitSpot.Deck)return Act.LiftTray;
            if(spot==KitSpot.Tub)return s.RackNext(seat,slot);
            if(spot!=KitSpot.Hauler || carrying)return Act.None;
            var hand=s.Crew[seat];
            if(hand.Portion || hand.Target!=0)return Act.None; // Bait still in hand.
            if(s.Estop)return Act.Reset;
            if(s.Handler==seat)return s.Phase==EndPhase.HeldA?Act.ReleaseA:Act.ReleaseB;
            if(s.Handler!=0 || s.Driver!=0 && s.Driver!=seat)return Act.None;
            if(s.At(Cargo.Tray)!=null && s.Drive==Drive.Brake)return Act.LiftTray;
            switch(s.Stage)
            {
                case Stage.Rack:return Act.ArmA;
                case Stage.Setting:
                    if(s.Phase==EndPhase.FloatA)return Act.Weight;
                    if(s.Phase==EndPhase.TailDown)return Act.ArmB;
                    if(s.Phase!=EndPhase.Paying)return Act.None;
                    if(s.Crossed!=0)return s.Lifted?Act.Clear:Act.LiftLead;
                    if(s.Released==s.Hooks.Length)return Act.Weight;
                    return s.Driver==0?Act.Run:Act.None;
                case Stage.Soak:
                    float a=Gap(s,s.A),b=Gap(s,s.B); // Metres from the roller to each float.
                    if(s.Cut)return s.FromB?Act.PickA:Act.PickB;
                    return Min(a,b)>4.7f?Act.None:a<b?Act.PickA:Act.PickB;
                case Stage.Picked:
                    var act=s.RecoveryAction();return act==Act.Brake?Act.None:act;
                case Stage.Haul:
                    if(s.Snagged)return s.Eased<1.2f?(s.Drive==Drive.Ease?Act.None:Act.Ease):
                        s.Drive!=Drive.Brake?Act.Brake:Act.Test;
                    return s.Driver==0?Act.Run:Act.None;
                case Stage.Rail:return s.Current!=null && s.Current.Reserved?Act.Support:Act.Unhook;
                case Stage.Supported:return Act.Unhook;
                case Stage.Tail:return Act.Stow;
                default:return OnDeck(s)?Act.None:Act.Restow;
            }
        }
        // A landed fish is still in the cradle, tray, hands or chest opening, or lies on deck.
        public static bool OnDeck(Set s)
        {
            foreach(var h in s.Hooks)
                if(h.Cargo!=Cargo.None && h.Cargo!=Cargo.Iced && h.Cargo!=Cargo.Bait && h.Cargo!=Cargo.Lost)return true;
            return false;
        }
        public static float Gap(Set s,V point)=>V.Distance(s.Hull.World(LineRig.Guide),point);

        // Short words for the prompt under the crosshair. Null when the player is not at the kit.
        public static string Hint(Set s,int seat,KitSpot spot,int slot,bool iceOpen,bool full,bool powered,bool overboard)
        {
            if(spot==KitSpot.None)return null;
            if(spot==KitSpot.Chest)
            {
                if(!iceOpen)return "E  Open ice chest     G  Put down";
                if(s.At(Cargo.Table)!=null)return s.Carry(seat)!=null?(full?"Clear the fish on the chest first":"Ice the fish on the chest first"):
                    full?(s.At(Cargo.Table).Kind==Species.Cod?"No room for cod     R  Cut for bait     G  Throw back":"No room for halibut     G  Throw back"):
                    s.At(Cargo.Table).Kind==Species.Cod?"E  Ice cod     R  Cut for bait":"E  Ice halibut";
                return "E  Lay fish on chest     G  Put down";
            }
            if(spot==KitSpot.Deck)return "E  Pick up fish";
            var act=Next(s,seat,spot,slot,iceOpen,full);
            if(spot==KitSpot.Tub)
            {
                string hook=$"hook {slot+1}";
                return act switch {
                    Act.Take=>$"Hold LMB  Bait {hook}",Act.Lift=>$"Hold LMB  Lift {hook}",Act.Pierce=>"Hold LMB  Push hook through bait",
                    Act.Seat=>"Hold LMB  Seat bait on the bend",Act.Park=>"Hold LMB  Hang hook on the rim",
                    Act.Reseat=>$"Hold LMB  Reseat bait on {hook}",Act.Untwist=>$"Hold LMB  Untwist {hook}",_=>null};
            }
            if(s.Carry(seat)!=null)return "Carry fish to the ice chest     G  Put down";
            if(s.Crew[seat].Portion)return "Finish the hook in your hand     G  Put down";
            if(s.Estop)return "E  Reset emergency stop";
            if(overboard)return "Crew in the water   /   Hauler braked";
            if(s.Driver==seat)return s.Drive==Drive.Ease?"Letting line out     RMB  Brake":"RMB  Brake     X  Emergency stop";
            if(s.Driver!=0)return "Crew at the hauler";
            if(s.Handler!=0 && s.Handler!=seat)return "Crew holding the marker";
            if(!powered && (act==Act.Run || act==Act.Slow || act==Act.Ease))return "No power to the hauler";
            bool last=s.Released==s.Hooks.Length; // Every hook is over the side.
            switch(act)
            {
                case Act.ArmA:return "E  Pick up first marker"+(s.Baited<s.Hooks.Length?$"     {s.Baited}/{s.Hooks.Length} hooks baited":"");
                case Act.ReleaseA:case Act.ReleaseB:return "E  Throw marker     G  Put down";
                case Act.Weight:return last?"E  Drop end weight     Stop the boat first":"E  Drop first weight";
                case Act.ArmB:return "E  Pick up second marker";
                case Act.Run:return s.Stage==Stage.Setting?s.TubBusy?"Finish the hook being baited":"LMB  Pay out":"LMB  Haul     Shift + LMB  Slow";
                case Act.Slow:return "LMB  Haul up weight     Shift + LMB  Slow";
                case Act.LiftLead:return s.Load>Set.LiftLimit?"Line too tight     Back up for slack":"E  Lift crossed line     Stop the boat first";
                case Act.Clear:return s.Load>Set.LiftLimit?"Line too tight     Back up for slack":"E  Clear crossed line";
                case Act.PickA:case Act.PickB:return "E  Hook the marker     Look straight at it";
                case Act.Draw:return "E  Pull marker in";
                case Act.Belay:return "E  Tie line to cleat";
                case Act.Thread:return "E  Thread hauler";
                case Act.StowWeight:return "E  Stow weight";
                case Act.Ease:return "Snagged     R  Let line out";
                case Act.Test:return "E  Test snag     Shift + X  Unlock cutting     Line up with the rope"; // The test needs the boat along the rope. Cutting always works.
                case Act.Brake:return "RMB  Brake";
                case Act.Support:return s.Freeing(s.Current)?$"E  Let {Name(s.Protected)} go":s.Current.Kind==Species.Halibut && s.Steadier==0?"E  Steady halibut":"E  Lift fish aboard";
                case Act.Unhook:return s.Stage==Stage.Supported?"E  Unhook fish":"E  Take hook aboard";
                case Act.LiftTray:return "E  Pick up fish";
                case Act.Stow:return "E  Coil and finish the set";
                case Act.Restow:return "E  Set up fresh line";
            }
            if(s.Stage>=Stage.Done)return full?"Clear the fish on the chest first":"Ice the last fish first";
            if(s.Stage==Stage.Soak)return s.Settled?"Line soaking     Bring a marker to the left rail":"Line sinking";
            return s.Phase==EndPhase.LeadDown?"Weight sinking":s.Stage==Stage.Setting?"Marker going out":"Wait for the line";
        }
        static string Name(Species fish)=>fish.ToString().ToLowerInvariant();
        const float Enough=60;            // Seconds of soaking after which the tip says to go and fetch the line.
        // A set was finished between two looks at the line. before, now: its stage then and now. A line given up ends in Closed and doesn't count.
        public static bool Finished(Stage before,Stage now)=>before<Stage.Done && now==Stage.Done;
        /// <summary>
        /// What this player should do next with the line, in 8 words at most, or null when there is nothing they need to know. The prompt in the
        /// middle names the keys. steers: this player has the wheel. full: no room for the fish on the chest. heavy: see PullWarning.
        /// known: they have finished enough sets to need no lesson, so only trouble and the soaking time are left. alarm: something is wrong.
        /// </summary>
        public static string Step(Set s,bool steers,bool powered,bool full,bool heavy,bool known,out bool alarm)
        {
            alarm=true;
            if(s.Estop)return "Reset the stop at the hauler";
            if(s.Snagged)return steers?"Snagged: steer along the rope":"Snagged: let line out, brake, test it";
            if(s.Crossed!=0)
            {
                if(s.Load>Set.LiftLimit)return steers?"Line crossed: back up for slack":"Line crossed: wait for slack";
                return steers?"Line crossed: stop the boat":"Line crossed: lift and clear it";
            }
            if(!powered && s.Stage>Stage.Rack && s.Stage<Stage.Done)return "No power to the hauler";
            if(heavy)return steers?"Heavy pull: steer along the rope":"Heavy pull: brake and let it ease";
            alarm=false;
            int all=s.Hooks.Length;
            if(s.Stage==Stage.Soak && !s.Cut && s.Settled && s.SoakTime<Enough)return $"Let it soak  {s.SoakTime:F0} of {Enough:F0} s";
            // The rule of this water, so a crew that knows the gear reads it too.
            if(s.Stage==Stage.Rail && s.Freeing(s.Current))return steers?"Hold still":$"{s.Protected} are protected here, let it go";
            if(known)return null;
            switch(s.Stage)
            {
                case Stage.Rack:
                    if(s.Phase==EndPhase.HeldA)return steers?null:"Throw the first marker"; // In hand. The line is still on its rack.
                    if(BottomGround.All.Length==0)return null;
                    return steers?(s.Protected==Species.Halibut?"Steer to a cod ground":"Steer to a cod or halibut ground"):s.Baited<all?$"Bait the hooks  {s.Baited}/{all}":"Pick up the first marker";
                case Stage.Setting:
                    if(s.Phase==EndPhase.FloatA)return steers?null:"Drop the first weight";
                    if(s.Phase==EndPhase.Paying)
                    {
                        if(s.Released==all)return steers?"Stop the boat":"Drop the end weight";
                        if(s.TubBusy)return steers?"Stop the boat":"Finish the hook being baited";
                        // Slow pays out 1 m/s at most. A faster boat crosses the line.
                        return !steers?$"Pay out the hooks  {s.Released}/{all}":s.Drive==Drive.Slow?"Hold 1.8 kn":"Hold 3 kn";
                    }
                    return steers?null:s.Phase==EndPhase.TailDown?"Pick up the second marker":s.Phase==EndPhase.HeldB?"Throw the second marker":null;
                case Stage.Soak:
                    if(s.Cut) // Only the marker at the other end still has line on it.
                        return steers?$"{(s.FromB?"First":"Second")} marker to left rail, under 3 kn":$"Hook the {(s.FromB?"first":"second")} marker at the left rail";
                    return !s.Settled?null:steers?"Marker to the left rail, under 3 kn":"Hook the marker at the left rail";
                case Stage.Picked:
                    if(steers)return "Hold still";
                    switch(s.RecoveryAction())
                    {
                        case Act.Draw:return "Pull the marker in";
                        case Act.Belay:return "Tie the line to the cleat";
                        case Act.Thread:return "Thread the hauler";
                        case Act.StowWeight:return "Stow the weight";
                        default:return "Haul up the weight";
                    }
                case Stage.Haul:return steers?"Hold still":s.At(Cargo.Tray)!=null?"Pick up the fish":$"Haul the line  {s.Returned}/{all}";
                case Stage.Rail:
                    if(steers)return "Hold still";
                    if(s.Current==null || !s.Current.Reserved)return "Take the hook aboard";
                    return s.Current.Kind==Species.Halibut && s.Steadier==0?"Steady the halibut":"Lift the fish aboard";
                case Stage.Supported:return steers?"Hold still":"Unhook the fish";
                case Stage.Tail:return steers?null:s.At(Cargo.Tray)!=null?"Pick up the fish":"Coil the line";
                default:return steers?null:!OnDeck(s)?"Set up a fresh line":full?"Clear the fish on the chest":"Ice the last fish";
            }
        }
    }
}

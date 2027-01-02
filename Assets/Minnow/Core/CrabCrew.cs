using System;
using Minnow.Pots;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A scripted worker for the Northbound. It walks with ordinary movement input, holds the pot controls and
    // presses E, so that one pot goes from the launcher to a latched live well. The portable checks and the
    // two-window drill both use it. It is never part of normal play.
    public sealed class CrabCrew
    {
        readonly int well;                // Place in the wells that takes the basket, see Basket.Where. 0 is the port side, aft.
        readonly int pots;                // Pots to put out before the first is lifted. The skipper moves her more than BuoyReach after each.
        readonly bool winch;              // True works the winch, then waits below. False works the rail, the table and the hatch.
        readonly DeckWalk walk=new DeckWalk();
        int beat;                         // Ticks spent on the crab it now reaches for, or holds.
        bool holding;                     // That crab was in its hand in the last tick.
        int wait;                         // Ticks until the next press, so that the answer can arrive first.
        bool set;                         // All of them have gone over the side.
        bool lifted;                      // It has been lifted again.
        public CrabCrew(bool winch,int well=0,int pots=1){this.winch=winch;this.well=well;this.pots=pots;}
        // The basket of this pot is in its well. Another worker with the next well goes on from here.
        public static bool Stowed(NorthboundShip s,int well)=>s.InWell(well)>=0 && s.Live[s.InWell(well)].Latched;

        // One tick of input. seq: input number. self: this player as the screen sees them. s: the working deck.
        // seat: crew slot, 0 to 5. hooks: a buoy is in reach. red: the engine is overheated.
        // job: the press to send now, or None.
        public Command Step(int seq,Sailor self,NorthboundShip s,int seat,bool hooks,bool red,out CrabJob job)
        {
            job=CrabJob.None;
            var still=new Command{Seq=seq,Yaw=self.Yaw};
            if(s==null || self.Mode!=Mode.Deck)return still;
            if(wait>0)wait--;
            set|=Array.FindAll(s.Pots,p=>p.State==CrabPotState.Down).Length>=pots;
            // Crab on the table or in a basket also proves it. A pot can go down and come up between two packets.
            lifted|=set && s.Rail>=0 && s.Pose.Phase>=SetPhase.Casting || s.Table>0 || Array.Exists(s.Live,b=>b.Place!=BasketPlace.None && !b.Latched);
            var want=Plan(s,self,seat,out V at);
            if(DeckWalk.Range(self.Pos,at)>.15f)return walk.Step(seq,self,at,winch?null:NorthboundHull.Brake);
            if(at==NorthboundHull.Sorting && s.Back.Count>0)return Clean(still,self,s.Back,seat);
            if(want!=CrabJob.None && wait==0 && s.Context(seat,self.Pos,hooks,red,out _)==want){job=want;wait=25;}
            if(s.Rail>=0)still.Keys|=Hold(s.Pose,winch);
            return still;
        }
        // Takes one throwback after the other from behind and carries it past the rim. still: input that does nothing. table: as this player sees it.
        Command Clean(Command still,Sailor self,CrabTable table,int seat)
        {
            int k=Array.FindIndex(table.Strays,c=>c.On && c.Seat==seat);
            if(k>=0!=holding){holding=!holding;beat=0;}
            beat++;
            if(k<0)k=Array.FindIndex(table.Strays,c=>c.On && c.Seat<0 && c.Air==0);
            if(k<0)return still;
            var crab=table.Strays[k];
            var to=holding?new System.Numerics.Vector2(CrabTable.Right+.15f,crab.At.Y):crab.At-SortTable.Way(crab.Yaw)*.08f; // Where the hand goes.
            to-=new System.Numerics.Vector2(self.Pos.X,self.Pos.Z+NorthboundHull.Mid);
            still.Yaw=MathF.Atan2(to.X,to.Y)*57.29578f;
            still.Pitch=MathF.Atan2(SortTable.Eye-CrabTable.Top-SortTable.Over,to.Length())*57.29578f;
            if(holding?beat<15:beat%40>=20)still.Keys|=Buttons.Reel; // Every grab is a new press.
            return still;
        }
        // The next press and where to stand for it. at: deck metres.
        CrabJob Plan(NorthboundShip s,Sailor self,int seat,out V at)
        {
            bool below=self.Pos.Y<-1,landed=lifted && s.Rail<0;
            if(winch)
            {
                if(below && s.Blocked && s.Held(seat)<0){at=NorthboundHull.Valve;return CrabJob.Clear;} // Or the crab lose their grade.
                if(!landed && below){at=NorthboundHull.Ladders[0];return CrabJob.Ladder;} // Back up for the next pot.
                if(!landed){at=NorthboundHull.Brake;return s.Rail>=0?CrabJob.None:set?s.BuoyCrab>=NorthboundShip.PerBasket?CrabJob.Recover:CrabJob.None:CrabJob.Launch;}
                if(!below){at=NorthboundHull.Ladders[1];return CrabJob.Ladder;}
                bool seated=s.InWell(well)>=0;
                at=seated || s.Held(seat)>=0?NorthboundHull.Well(well%NorthboundShip.Wells):NorthboundHull.Receiver;
                return seated?s.Live[s.InWell(well)].Latched?CrabJob.None:CrabJob.Latch:s.Held(seat)>=0?CrabJob.Seat:CrabJob.Take;
            }
            at=NorthboundHull.Guide;
            if(!landed)return s.Rail>=0?CrabJob.Lead:CrabJob.None;
            if(s.Held(seat)>=0){at=NorthboundHull.Intake;return CrabJob.Lower;}
            at=NorthboundHull.Sorting;
            return s.Table>0?CrabJob.Sort:CrabJob.None;
        }
        // Buttons to hold for the pot at the rail. p: the pot as this player sees it.
        // The ticks count from the moment it leaves the water. They are the moves of the practice replay.
        public static Buttons Hold(in CrabHaulHost.Pose p,bool winch)
        {
            int since=p.TransferAt>0?p.Tick-p.TransferAt:-1;
            bool tip=p.Phase<=SetPhase.Tilting;
            if(winch)return tip || p.Phase==SetPhase.Power || p.Phase==SetPhase.Hauling || since>=312 && since<579?Buttons.Reel:0;
            return tip || p.Phase==SetPhase.Set || p.Phase==SetPhase.Casting || p.Phase==SetPhase.Recovering || since>=451 && since<503?Buttons.Ease:0;
        }
    }
}

#if DEVELOPMENT_BUILD || CREW_TEST
using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // What a scripted player is trying to do right now.
    internal enum TestJob { Wait, Swim, Catch, Stow, Work } // Work: catch and ice one fish after the other.

    // One scripted player for the company game. It sees only what a real player's game receives, and answers
    // with the same movement keys and fish requests. It has no way to change the rules or another player.
    // SeaTrial.TestCrew.cs runs it in the game. Tools/CrewTrial runs it without Unity.
    internal sealed class TestCrew
    {
        internal const int Rail=3;                              // The rod used unless told otherwise: starboard, nearest the cabin.
        readonly int rail;                                      // The rod this one uses, 0 to 5. 0 to 2 are to port.
        const int Pause=25;                                     // Ticks between requests, half a second.
        const float Reach=11;                                   // Metres a level cast lands from the rod.
        static readonly V Chest=new V(-.81f,0,-.35f);           // Where to stand to use the ice chest.
        internal TestJob Job;                                   // The current job, set by the test.
        internal FishAction? Act;                               // Fish request to send this tick, or null.
        internal int ActRail,ActRevision;                       // Rod it is about, and the version of it that was seen.
        internal bool OpenIce;                                  // Ask to open the ice chest this tick.
        internal TestCrew(int rail=Rail){this.rail=rail;}
        int next;                                               // Earliest input number for another request.

        // Where to put the boat, pointing north, so that a level cast lands on the harbor's own school.
        internal static V Beside(Population sea)=>sea.Groups[1].Center-Fishery.Flat(Deck.Socket(Rail)+V.UnitX*Reach);
        // Where to put the boat, pointing north, so that level casts from rods 3 and 4 land on the hungriest school of a kind. Null without one.
        internal static V? Beside(Population sea,StockKind kind)
        {
            int best=-1; // Its number.
            for(int i=0;i<sea.Groups.Length;i++)
                if(sea.Groups[i].Species==kind && !sea.Groups[i].Bottom && sea.Groups[i].Feeding>(best<0?0:sea.Groups[best].Feeding))best=i;
            return best<0?(V?)null:sea.Groups[best].Center-Fishery.Flat((Deck.Socket(3)+Deck.Socket(4))/2+V.UnitX*Reach);
        }
        internal static bool Holding(ulong id,Fishery fish)=>fish.At(fish.Owned(id)).Phase==RodPhase.Held;

        // seq: input number. self, fish, hull, cargo, ice: this player, the catch, the boat, the ballast side
        // and whether the ice chest is open, as last received.
        internal Command Step(int seq,Sailor self,Fishery fish,Frame hull,int cargo,bool ice)
        {
            Act=null;OpenIce=false;
            var cmd=new Command{Seq=seq};
            if(self.Mode!=Mode.Deck || Job==TestJob.Wait)return cmd; // In the water it just floats.
            if(Job==TestJob.Swim)
            {
                // The gap in the stern rail is narrow, so line up with it first.
                Walk(ref cmd,self,new V(0,0,Abs(self.Pos.X)<.05f?-7:-4.4f));
                return cmd;
            }
            int mine=fish.Owned(self.Id);                       // Rod or fish this player has, or -1.
            var rod=fish.At(mine);
            if(rod.Phase==RodPhase.Held)
            {
                if(Job==TestJob.Catch)return cmd;               // Caught. Stand still with it.
                if(!RodFish.Sells(fish.Kind(rod))){if(seq>=next)Ask(seq,FishAction.Deposit,mine,rod);return cmd;} // Over the side.
                Walk(ref cmd,self,Chest);
                if(!Fishery.AtIce(self.Pos,cargo) || seq<next)return cmd;
                if(ice)Ask(seq,FishAction.Deposit,mine,rod);
                else {OpenIce=true;next=seq+Pause;}
                return cmd;
            }
            for(int n=0;n<6 && mine<0;n++)
            {
                var loose=fish.At(n);                           // A fish flapping on the deck goes first.
                if(loose.Phase!=RodPhase.Loose)continue;
                Walk(ref cmd,self,Fishery.Flat(loose.Point));
                if(Fishery.CanGrab(self.Pos,loose,cargo))Ask(seq,FishAction.GrabFish,n,loose);
                return cmd;
            }
            if(Job==TestJob.Stow)
            {
                if(mine>=0)Ask(seq,FishAction.Rack,mine,rod); // Hands free, or this player cannot take the wheel.
                return cmd;
            }
            var box=fish.Hold;                                  // The box of fish at the ice chest.
            if(Job==TestJob.Work && mine<0 && (box.Carrier==self.Id || rail==Rail && box.Carrier==0 && (box.Count>=4 || box.Stage!=Pack.Filling)))
            {
                // A full box: cover it with ice, shut it, and carry it to its place on deck. The one at rod 3 does it.
                bool carry=box.Carrier==self.Id;
                Walk(ref cmd,self,carry?Fishery.Flat(Deck.Pad(box.Slots)):Chest);
                if(seq<next)return cmd;
                if(carry){if(Fishery.AtPad(self.Pos,box.Slots))Ask(seq,FishAction.Stow,-1,box.Revision);}
                else if(Fishery.AtIce(self.Pos,cargo))
                {
                    if(ice)Ask(seq,box.Stage==Pack.Filling?FishAction.Ice:box.Stage==Pack.Iced?FishAction.Seal:FishAction.Carry,-1,box.Revision);
                    else {OpenIce=true;next=seq+Pause;}
                }
                return cmd;
            }

            cmd.Yaw=rail<3?-90:90; // Face out over the rail.
            if(mine<0)
            {
                Walk(ref cmd,self,Deck.Casting(rail));
                var free=fish.At(rail);                         // The rod, still in its holder.
                if(!free.Handling && V.Distance(self.Pos,Deck.Casting(rail))<.3f)Ask(seq,FishAction.Take,rail,free);
                return cmd;
            }
            if(rod.Phase==RodPhase.Dip)Ask(seq,FishAction.Strike,mine,rod);
            // A full box takes no more fish. Rack the rod, with the fish still on it, and go and pack the box first.
            else if(rod.Phase==RodPhase.Alongside && Job==TestJob.Work && rail==Rail && !box.Room)Ask(seq,FishAction.Rack,mine,rod);
            else if(rod.Phase==RodPhase.Alongside)Ask(seq,FishAction.Lift,mine,rod);
            else if(rod.Phase==RodPhase.Fighting)
            {
                // Give line while the fish runs. Otherwise wind, and pump the rod: lift it, then lower it.
                cmd.Keys=rod.Surge?(rod.Slack>.08f?0:Buttons.Ease):Buttons.Reel;
                cmd.Pitch=rod.Surge?self.Pitch:7+7*Cos(seq*.08f);
            }
            else if(!rod.Fishing && Fishery.Outward(self,mine) && Abs(self.Pitch)<1 &&
                fish.FeedingAt(Fishery.CastPoint(self,mine,hull))>=0)Ask(seq,FishAction.Cast,mine,rod);
            return cmd;
        }
        void Ask(int seq,FishAction act,int n,Rod seen)=>Ask(seq,act,n,seen.Revision);
        // n: rod, or -1 for the box. seen: the version of it that was seen.
        void Ask(int seq,FishAction act,int n,int seen)
        {
            if(seq<next)return;
            next=seq+Pause;Act=act;ActRail=n;ActRevision=seen;
        }
        // Walk straight to a point on the deck, slowing down on arrival. to: metres from the middle of the deck.
        static void Walk(ref Command cmd,Sailor self,V to)
        {
            var way=Fishery.Flat(to-self.Pos);
            float a=cmd.Yaw*PI/180;                             // The keys work relative to where the player looks.
            cmd.X=Math.Clamp(2*(way.X*Cos(a)-way.Z*Sin(a)),-.7f,.7f);
            cmd.Z=Math.Clamp(2*(way.X*Sin(a)+way.Z*Cos(a)),-.7f,.7f);
        }
    }
}
#endif

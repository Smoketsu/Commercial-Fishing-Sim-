using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A practice driver produces ordinary commands from observed state. Never
    // advance the drum, move the hull or assume a request reached its owner.
    public sealed class NetDrill
    {
        public static readonly V Feet=new V(-.78f,0,-4.12f);
        public bool Full {get;private set;}
        public bool Hauling {get;private set;}
        public bool Recovered {get;private set;}
        public float Maximum {get;private set;}
        int firstFull=-1,claimed=-1,retry;
        public void Observe(int tick,float length,NetDrive drive,int count)
        {
            Maximum=MathF.Max(Maximum,length);
            if(!Full && drive==NetDrive.Brake && count==NetGear.MaxNodes && length>=NetGear.Capacity)
            {Full=true;firstFull=tick;}
            if(Full && drive==NetDrive.Recovering)Hauling=true;
            if(Hauling && drive==NetDrive.Brake && count==0 && length==0)Recovered=true;
        }

        public static void Steer(ref Command c,Frame f,float throttle,float length,bool full)
        {
            // Steer to port while setting, ease off before the last panels.
            float forward=V.Dot(f.Velocity,f.Direction(V.UnitZ));
            float target=full ? 0:2.28f*Math.Clamp((108-length)/13,0,1);
            float desired=target==0 ? 0:Math.Clamp(.15f+.35f*(target-forward),0,.62f);
            c.Z=Math.Clamp((desired-throttle)/(.54f*Motor.Dt),-1,1);
            c.X=full ? 0:-.85f*Math.Clamp(target/1.5f,0,1); // Full wheel makes a ring too small for the whole net.
        }

        // A skipper setting a ring to catch fish: turn to port, then bring the port quarter back beside the marker.
        // marker: the marker's world position. length: metres of net out. pinned: the ring is closed, so stop.
        public static void Return(ref Command c,Frame f,float throttle,float length,V marker,bool pinned)
        {
            float forward=V.Dot(f.Velocity,f.Direction(V.UnitZ)); // Speed through the water, metres per second.
            float speed=2.28f,turn=-.78f;                         // Wanted speed, and wheel from -1 port to 1 starboard.
            if(length>62 || pinned)
            {
                V to=f.Local(marker)-NetGear.Roller;to.Y=0;        // Marker seen from the roller, deck metres.
                float ahead=MathF.Max(1,to.Z),side=to.X+1.8f;     // Pass with the marker 1.8 m outside the roller.
                turn=Math.Clamp(MathF.Atan2(side,ahead)*3.2f,-1,1);
                speed=to.Z<-1 ? -.5f : Math.Clamp(to.Z*.16f,.15f,2.28f);
            }
            if(pinned)speed=turn=0;
            float desired=speed==0 ? 0 : Math.Clamp(.018f*speed*speed*MathF.Sign(speed)+.08f*speed+.35f*(speed-forward),-.35f,.62f);
            c.Z=Math.Clamp((desired-throttle)/(.54f*Motor.Dt),-1,1);
            c.X=turn;
        }

        public NetOrder? Operate(ref Command c,int tick,bool owned,NetDrive drive,float load,bool slip)
        {
            if(Recovered)return null;
            if(!owned)
            {
                claimed=-1;
                if(tick<retry || drive!=NetDrive.Brake)return null;
                retry=tick+35;
                return NetOrder.Claim;
            }
            if(claimed<0)claimed=tick;
            if(!Full && tick-claimed<90 || Full && tick-firstFull<140)return null;
            c.Keys=Buttons.Reel;
            if(Full)c.Keys|=Buttons.Sprint;
            if(drive!=NetDrive.Brake || tick<retry || slip || Full && load>3200)return null;
            retry=tick+35;
            return Full ? NetOrder.Recover:NetOrder.Pay;
        }
    }

    // Scripted deckhand for a whole net set: works the winch, hooks the marker, scoops, carries and ices.
    // Used by the hired deckhand, the net tests and the two-window drill in development builds.
    // It sees only what a player's screen shows, so a stuck script means a missing prompt or lost state.
    public sealed class NetCrew
    {
        public static readonly V Well=new V(-.75f,0,-3.4f),Chest=new V(-.8f,0,-.35f); // Places to stand, deck metres.
        public bool Done {get;private set;} // The set is over: net home and every fish iced.
        bool set;   // The ring has been closed in this set.
        public bool Fresh=>!set;            // No ring has been closed yet.
        public bool Waits {get;private set;} // Only fish in a crewmate's arms are missing in the box in the chest. It leaves the net alone until they are in.
        public bool AtWinch {get;private set;} // Its next job is at the winch.
        public int Pause=25; // Ticks between two actions, about the pace of a careful player.
        int wait;   // Ticks before the next action.
        (int,MarketFish)? shut; // The box it closes part-full, see CatchHold.Box: the fish it carried did not go in, and nothing more was coming for it.

        // Next movement and winch keys for the deckhand, and at most one order.
        // self: the deckhand. slot: their crew slot, 0-5. drive, load, mine: winch state, pull in newtons, and whether they hold it.
        // ready: marker close enough to hook. s: last received catch. cargo: totes on deck. ice: chest open.
        // fish: rods and the ice chest. order: winch order to send, if any. act: catch order, or None. pack: next step for the box in the chest or in its arms, if any. openIce: press E on the closed chest instead.
        public Command Deckhand(int seq,Sailor self,int slot,NetDrive drive,float load,bool mine,bool ready,HaulState s,Fishery fish,int cargo,bool ice,
            out NetOrder? order,out HaulAct act,out FishAction? pack,out bool openIce)
        {
            order=null;act=HaulAct.None;pack=null;openIce=false;
            var cmd=new Command{Seq=seq,Yaw=self.Yaw,Pitch=self.Pitch};
            Waits=false;
            if(wait>0)wait--;
            if(self.Mode!=Mode.Deck || s==null || Done)return cmd;
            set|=s.Phase>=HaulPhase.Pursing;
            var box=fish.Hold;
            bool carry=s.Held[slot]>0,winch=false; // carry: fish in hand. winch: the next job is at the lever.
            bool brings=box.Carrier==self.Id,more=s.More(box.Net,slot,out int spot); // brings: the sealed box in its arms. more: fish for the box in the chest are still on their way.
            bool packs=!carry && box.Carrier==0 && box.Count>0 && (shut==box.Box && !more || s.Packing || s.Tub==4 || s.Tub>0 && !more && s.Pocket+s.Scoop+s.InWell+s.OnDeck.Count==0); // The box in the chest comes first.
            bool scoops=s.Phase==HaulPhase.Pocket && s.Pocket>0,blocked=s.Scoop>0?s.InWell+s.Scoop>NetHaul.WellFish:scoops && s.InWell>NetHaul.WellFish-NetHaul.ScoopFish; // scoops: fish lie alongside. blocked: the well has no room for the next scoop.
            V stand,look;
            if(brings){look=Deck.Pad(box.Pad);stand=new V(MathF.Sign(look.X)*.3f,0,look.Z);}
            else if(packs){stand=Chest;look=IceStation.Opening;}
            else if(carry){stand=Chest;look=IceStation.Opening;}
            else if(s.OnDeck.Count>0 && (!more || spot>=0)){look=s.OnDeck[Math.Max(0,spot)].Spot;stand=look+V.UnitX*.5f;}
            else if((more?s.Well(box.Net):s.InWell)>0 || s.Scoop>0 || scoops){stand=Well;look=NetHaul.Well;}
            else {winch=true;stand=NetDrill.Feet;look=NetGear.Lever;Done=set && s.Phase==HaulPhase.Ready && s.Tub==0;}
            AtWinch=winch;
            Waits=winch && more && s.Phase==HaulPhase.Ready; // With the ring still out it brings that home first.
            V step=stand-self.Pos;step.Y=0; // Way still to walk.
            if(step.Length()>.12f)
            {
                cmd.Yaw=Soundings.Bearing(step);cmd.Z=MathF.Min(1,step.Length()*2);cmd.Pitch=0;return cmd;
            }
            V d=look-self.Pos-V.UnitY*(self.Height-.15f); // From the eyes to the thing being worked on.
            cmd.Yaw=Soundings.Bearing(d);
            cmd.Pitch=Math.Clamp(-MathF.Atan2(d.Y,MathF.Sqrt(d.X*d.X+d.Z*d.Z))*180/MathF.PI,-83,83);
            // Holding the lever over. Shift hauls once the ring is closed.
            if(winch && mine && !ready && !Waits)cmd.Keys=s.Phase>=HaulPhase.Pursing?Buttons.Reel|Buttons.Sprint:Buttons.Reel;
            // Act on the view already sent, as the host checks the same direction.
            if(Done || wait>0 || MathF.Abs(Danger.Delta(cmd.Yaw,self.Yaw))>3 || MathF.Abs(cmd.Pitch-self.Pitch)>3)return cmd;
            if(!winch && mine){order=NetOrder.Release;wait=Pause;return cmd;} // The host refuses work with fish from whoever has the winch.
            if(winch)
            {
                if(Waits)order=mine?NetOrder.Release:null; // Not another set while the box is open.
                else if(!mine)order=drive==NetDrive.Stopped?NetOrder.ResetStop:NetOrder.Claim;
                else if(ready && s.Phase==HaulPhase.Setting)order=NetOrder.Hook;
                else if(drive==NetDrive.Brake && load<3200 && s.Powered && !s.Overboard)order=s.Phase>=HaulPhase.Pursing?NetOrder.Recover:NetOrder.Pay;
                if(order!=null)wait=Pause;
                return cmd;
            }
            if(brings || packs)
            {
                openIce=packs && !ice;
                if(!openIce)pack=brings?FishAction.Stow:box.Next;
                wait=Pause;return cmd;
            }
            HaulGuide.Find(self,s,slot,cargo,ice,out act,out var take,out var drop);
            openIce=carry && !ice;
            // No box left: the fish in hand go over the side at the open chest, and the ones still in the net swim off, so the set can end.
            if(drop==HaulAct.Open || drop==HaulAct.Toss)act=drop;
            // Another kind of fish is in the tub. Put these down, and pack that box unless more fish for it are on their way. Rod fish on their way there settle first.
            else if(carry && ice && box.Carrier==0 && box.Count>0 && s.Space(s.HeldKind[slot])==0 && fish.Pending==0){act=drop;if(!more)shut=box.Box;}
            // At the well: tip only a steady scoop, and carry fish away while waiting for it.
            if(act==HaulAct.Tip && MathF.Abs(s.Sway)>NetHaul.Steady || act==HaulAct.Scoop && blocked)act=HaulAct.None;
            if(act==HaulAct.None && !carry && (s.Scoop==0 || blocked) && (!more || blocked || s.Well(box.Net)>0))act=take; // Another kind stays in the well while more fish for the box are coming, unless it is in their way.
            if(openIce || act!=HaulAct.None)wait=Pause;
            return cmd;
        }
    }
}

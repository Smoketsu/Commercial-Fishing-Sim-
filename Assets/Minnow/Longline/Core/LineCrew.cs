using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    // Scripted crew of two for Tin Minnow's kit: one player walks and works the line, the other steers.
    // Used by the kit tests and by the two-player drill in development builds. Never used in normal play.
    // It sees only what a player's screen shows, so a stuck script means a missing prompt or lost state.
    public sealed class LineCrew
    {
        // Deck-local places to stand, in metres.
        public static readonly V Rail=new V(-1.2f,0,-2.5f),TubA=new V(-1.25f,0,-3.4f),
            TubB=new V(-1.25f,0,-3.8f),Chest=new V(-.8f,0,-.35f);
        public float Soak=45; // Seconds to leave the line down before going back for it.
        public int Pause=12; // Ticks between two actions, about the pace of a careful player.
        int wait;   // Ticks before the next action.
        bool away;  // Helm: opening the range because the marker is inside the turning circle.

        // Next movement keys for the deckhand, and the action to send. act is None while walking or waiting.
        // self: the deckhand. s: last received line. seat: their seat, 1-6. cargo: totes on deck.
        // ice: chest open. full: no room for the fish on it. slot: hook the action is for. openIce: press E on the closed chest instead.
        public Command Deckhand(int seq,Sailor self,Set s,int seat,int cargo,bool ice,bool full,out Act act,out int slot,out bool openIce)
        {
            act=Act.None;slot=0;openIce=false;
            var cmd=new Command{Seq=seq,Yaw=self.Yaw,Pitch=self.Pitch};
            if(wait>0)wait--;
            if(self.Mode!=Mode.Deck || s==null)return cmd;
            V stand=Rail,look=s.Stage==Stage.Soak?s.Hull.Local(s.Cut && s.FromB?s.A:s.B):LineRig.Control;
            Hook dropped=null; // A fish left on deck, for example by a player who dropped out.
            foreach(var h in s.Hooks)if(h.Cargo==Cargo.Dropped)dropped=h;
            if(s.Carry(seat)!=null || s.At(Cargo.Table)!=null){stand=Chest;look=IceStation.Opening;}
            else if(dropped!=null){stand=dropped.Drop+V.UnitX*.5f;look=dropped.Drop;}
            else if(s.Stage==Stage.Rack)
                for(int i=0;i<s.Hooks.Length;i++)
                    if(!s.Hooks[i].Bait || s.Crew[seat].Target==i+1)
                    {
                        stand=i<s.Hooks.Length/2?TubA:TubB;look=s.Slot(i);break;
                    }
            V step=stand-self.Pos;step.Y=0;
            if(step.Length()>.12f)
            {
                cmd.Yaw=Soundings.Bearing(step);cmd.Z=Min(1,step.Length()*2);cmd.Pitch=0;return cmd;
            }
            V d=look-self.Pos-V.UnitY*(self.Height-.15f); // From the eyes to the thing being worked on.
            cmd.Yaw=Soundings.Bearing(d);cmd.Pitch=Math.Clamp(-Atan2(d.Y,Sqrt(d.X*d.X+d.Z*d.Z))*180/PI,-83,83);
            // Act on the view already sent, as the host checks the same direction.
            if(wait>0 || Abs(Danger.Delta(cmd.Yaw,self.Yaw))>3 || Abs(cmd.Pitch-self.Pitch)>3)return cmd;
            var spot=KitGuide.Find(self,s,seat,cargo,out slot);
            openIce=spot==KitSpot.Chest && !ice;
            act=KitGuide.Next(s,seat,spot,slot,ice,full);
            if(s.Stage==Stage.Soak && s.SoakTime<Soak)act=Act.None;
            if(openIce || act!=Act.None)wait=Pause;
            return cmd;
        }

        // Throttle and rudder for the helm. hull: boat. heading: course in degrees while setting.
        public (float throttle,float rudder) Helm(Frame hull,Set s,float heading)
        {
            if(s==null)return (0,0);
            float speed=V.Dot(hull.Velocity,hull.Direction(V.UnitZ)); // Forward, in metres per second.
            (float,float) Drive(float want,float course)=>(Math.Clamp((want-speed)*.25f+want*.05f,-.3f,.35f),
                Math.Clamp(Danger.Delta(course,hull.Heading)*.04f,-1,1));
            if(s.Stage==Stage.Setting)
                return Drive(s.Phase==EndPhase.Paying && s.Crossed==0 && s.Released<s.Hooks.Length?1.5f:0,heading);
            if(s.Stage==Stage.Haul && s.Snagged)
            {
                // Point the boat along the line, so the snag can be tested safely.
                int other=s.Next+s.Direction;
                V along=other>=0 && other<s.Released?s.Hooks[other].P-s.Current.P:V.UnitZ;along.Y=0;
                float to=Soundings.Bearing(along);
                return Drive(.8f,Abs(Danger.Delta(to,hull.Heading))>90?to+180:to);
            }
            if(s.Stage!=Stage.Soak)return (0,0);
            // Clear the line while it fishes, so the crew has to find the marker again.
            if(!s.Settled || s.SoakTime<Soak)return Drive(KitGuide.Gap(s,s.B)<30?1.5f:0,heading);
            V d=(s.Cut && s.FromB?s.A:s.B)-hull.World(LineRig.Guide);d.Y=0; // Roller to the marker.
            float range=d.Length(),bearing=Soundings.Bearing(d);
            if(range<3.2f && hull.Velocity.Length()<1.1f){away=false;return (0,0);}
            if(range<14 && Abs(Danger.Delta(bearing,hull.Heading))>50)away=true;
            if(range>28)away=false;
            return away?Drive(3,hull.Heading):Drive(range>20?3:range>8?1.4f:.6f,bearing);
        }
    }
}

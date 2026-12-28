using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum HarpoonAct : byte { None, Take, Hang, Throw } // Sent by number.

    /// <summary>
    /// The harpoon against sharks on Tin Minnow, on net and squid trips. A hit drives one shark off for the day. It is not killed or landed, and
    /// nobody is paid for it. Its state is part of Threat. Places are deck metres. Guide: Docs/Sharks.md.
    /// </summary>
    public static class SharkHarpoon
    {
        public const float Reach=12;            // Farthest throw, metres from the eye. Trial.
        public const float Aim=.6f;             // A throw that passes a fin this near hits the shark, metres. Trial.
        public const int Retrieve=200;          // Time from a throw until it is back in hand, ticks. Trial.
        // Where it hangs, by the left corner of the wheelhouse, and where to stand for it. The right corner has the squid lamps.
        public static readonly V Rack=new V(-1.45f,1.25f,.78f),RackFeet=new V(-1.01f,0,.25f);
        static readonly V low=new V(-1.42f,0,.84f),high=new V(1.42f,2.58f,4.56f); // Opposite corners of the wheelhouse.

        /// <summary>At the rack and looking at it. The ice chest is as near, but behind.</summary>
        public static bool AtRack(Sailor s)
        {
            V gap=s.Pos-RackFeet;gap.Y=0;
            return gap.Length()<=1.1f && HaulGuide.Aim(s,Rack)>.8f;
        }
        /// <summary>Whether a throw hits. The thrower's own screen asks, because every screen has the sharks at a slightly different place.
        /// fin: where it meets the water. eye: where it is thrown from. look: the way it goes, length 1.</summary>
        public static bool Hits(V fin,V eye,V look)
        {
            float along=V.Dot(look,fin-eye);    // Metres to where the harpoon passes closest.
            return along>0 && along<=Reach && (fin-eye-look*along).Length()<=Aim && !Walled(eye,look*along);
        }
        // The wheelhouse is in the way, or the thrower is inside it. way: from the eye to the end of the throw.
        static bool Walled(V from,V way)
        {
            float first=0,last=1;               // Part of the way that lies inside the walls checked so far.
            void Cut(float at,float step,float least,float most) // One direction: start, change over the way, and the two walls.
            {
                if(MathF.Abs(step)<1e-6f){if(at<least || at>most)last=-1;return;}
                float a=(least-at)/step,b=(most-at)/step;
                first=MathF.Max(first,MathF.Min(a,b));last=MathF.Min(last,MathF.Max(a,b));
            }
            Cut(from.X,way.X,low.X,high.X);Cut(from.Y,way.Y,low.Y,high.Y);Cut(from.Z,way.Z,low.Z,high.Z);
            return first<=last;
        }
        /// <summary>Words for the middle of the screen, or null away from the harpoon. near: the crewmate in front of them, who comes first when in trouble. slot: this player's crew slot. free: nothing is in their hands. use: what E does.</summary>
        public static string Find(Sailor self,Sailor near,Threat t,int slot,bool free,out HarpoonAct use)
        {
            use=HarpoonAct.None;
            if(self.Id==0 || self.Mode!=Mode.Deck || CrewRules.Rescue(near))return null;
            if(t.Harpooner==slot+1)
            {
                use=HarpoonAct.Hang;
                return t.Flight>0?"Pulling the harpoon back":Danger.InCabin(self.Pos)?"Throw it from the deck     E  Hang it up":"LMB  Throw at a fin     E  Hang it up";
            }
            if(!t.About || t.Harpooner!=0 || t.Flight>0 || !free || !AtRack(self))return null;
            use=HarpoonAct.Take;return "E  Take the harpoon";
        }
    }

    public sealed partial class Watch
    {
        // Whether this player has the harpoon. It is only ever used on deck.
        bool Harpooning(ulong id)=>Threat.Harpooner!=0 && Crew[Threat.Harpooner-1].Id==id && Crew[Threat.Harpooner-1].Mode==Mode.Deck;
        /// <summary>On deck with nothing in either hand, the harpoon included. For any work that needs a hand. Rescues, leaks and the winch's emergency
        /// stop come first, so they don't ask this.</summary>
        internal bool EmptyHands(Sailor s)=>CrewRules.Available(s,Box.Owner,Line.User) && !Harpooning(s.Id);
        /// <summary>An order for the harpoon. Ask through the gear, which knows whose hands are full. shark: the one a throw hit on the thrower's screen, 0 to
        /// Threat.Pack-1, or -1 for a miss. False, and nothing changes, when it does not apply any more.</summary>
        public bool Harpoon(ulong id,HarpoonAct act,int shark)
        {
            int slot=Find(id);
            if(id==0 || slot<0 || !FreeForLine(slot) || Threat.Kind!=ThreatKind.Sharks)return false;
            bool mine=Threat.Harpooner==slot+1;
            switch(act)
            {
                case HarpoonAct.Take:
                    if(!Threat.About || Threat.Harpooner!=0 || Threat.Flight>0 || !SharkHarpoon.AtRack(Crew[slot]))return false;
                    Threat.Harpooner=(byte)(slot+1);return true;
                case HarpoonAct.Hang: // From anywhere, so nobody walks back with it.
                    if(!mine)return false;
                    Threat.Harpooner=0;return true;
                case HarpoonAct.Throw:
                    if(!mine || !Threat.About || Threat.Flight>0 || Danger.InCabin(Crew[slot].Pos))return false;
                    bool hit=shark>=0 && shark<Threat.Pack && !Threat.Driven(shark);
                    Threat.Throws++;Threat.Flight=SharkHarpoon.Retrieve;Threat.Struck=(byte)(hit?shark+1:0);
                    if(hit){int before=Threat.Sharks;Threat.Gone|=(byte)(1<<shark);StretchBite(before);}
                    if(Threat.Sharks==0){Threat.Stage=ThreatStage.Over;Threat.Left=0;}
                    return true;
                default:return false;
            }
        }
        // Once a tick. It goes back on its rack when its owner falls, leaves or takes other gear, and once the sharks have gone.
        void StepHarpoon()
        {
            if(Threat.Flight>0)Threat.Flight--;
            int slot=Threat.Harpooner-1;
            if(slot>=0 && (Crew[slot].Id==0 || !FreeForLine(slot) || !Threat.About && Threat.Flight==0))Threat.Harpooner=0;
        }
    }
}

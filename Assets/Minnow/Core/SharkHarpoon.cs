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
        public const int Blocked=-2;            // What a player's order says instead of a shark when the boat stops the throw. A miss is -1.
        public const byte OnBoat=255;           // The same in Threat.Struck, for every screen.
        public const float Low=.15f;            // Height of the usual flight in the middle of its way, metres. Also the step when it has to go higher.
        const float Side=.6f;                   // Top of the solid part of the sides, metres. The top rail at 1.02 m stands on open posts, so a throw goes between them.
        const float Lintel=2.2f,Sill=1.07f;     // Top of the open wheelhouse door, and of the solid walls under the windows, metres.
        // Opposite corners of the wheelhouse, of the room in it between the solid walls, and of the same between the windows, whose forward ones slope.
        static readonly (V Low,V High) house=(new V(-1.42f,0,.84f),new V(1.42f,2.58f,4.56f)),
            room=(new V(-1.3f,0,.84f),new V(1.3f,2.4f,4.26f)),panes=(new V(-1.385f,0,.84f),new V(1.385f,2.4f,5));
        // What else stops a throw: opposite corners of each solid box.
        // shortcut: boxes, without the gear on deck and in the wheelhouse, the rise of the sides toward the bow and the openings low in them, until somebody throws through one of those.
        static readonly (V Low,V High)[] solid=
        {
            (new V(-2.35f,-2,-5.5f),new V(2.35f,0,5.5f)),             // Hull below the deck.
            (new V(-2.35f,0,-5.5f),new V(-2.2f,Side,5.5f)),           // Port side.
            (new V(2.2f,0,-5.5f),new V(2.35f,Side,5.5f)),             // Starboard side.
            (new V(-2.3f,0,-5.5f),new V(-.6f,Side,-5.4f)),            // Stern, left and right of the ladder.
            (new V(.6f,0,-5.5f),new V(2.3f,Side,-5.4f)),
            (new V(-2.1f,-2,5.35f),new V(2.1f,.85f,5.9f)),            // Foredeck, narrower toward the stem.
            (new V(-1.75f,-2,5.9f),new V(1.75f,.88f,6.4f)),
            (new V(-1.3f,-2,6.4f),new V(1.3f,.91f,6.8f)),
            (new V(-.75f,-2,6.8f),new V(.75f,.93f,7.2f)),
        };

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
            return along>0 && along<=Reach && (fin-eye-look*along).Length()<=Aim && !Indoors(eye) && Clear(eye,look*along)>=1;
        }
        // Inside the wheelhouse, where nobody throws.
        static bool Indoors(V eye)=>V.Clamp(eye,house.Low,house.High)==eye;
        /// <summary>How much of a straight way the boat leaves open, 0 to 1. Below 1 it ends on the boat. A box that it starts in does not count, so
        /// somebody in the wheelhouse sees out. from: its start, deck metres. way: from there to its end.</summary>
        public static float Clear(V from,V way)
        {
            float open=House(from,way);
            foreach(var box in solid)open=MathF.Min(open,Enter(from,way,box.Low,box.High));
            return open;
        }
        // The same for the wheelhouse alone. A way in through its open door ends at the wall, the window or the sill behind that.
        static float House(V from,V way)
        {
            float enter=Enter(from,way,house.Low,house.High);
            V at=from+way*enter;                // Where it meets the outside.
            if(enter>=1 || MathF.Abs(at.Z-house.Low.Z)>.01f || MathF.Abs(at.X)>Deck.DoorHalf || at.Y>Lintel)return enter;
            Cross(from,way,room.Low,room.High,out _,out float leave);
            if(from.Y+way.Y*leave<=Sill)return leave;
            Cross(from,way,panes.Low,panes.High,out _,out leave);
            float gap=4.505f+.278f*(from.Y-1.645f)-from.Z,gain=way.Z-.278f*way.Y; // Metres aft of the windscreen at the start, and how many of them the way covers. It leans forward .278 m a metre.
            if(gain>0)leave=MathF.Min(leave,gap/gain);
            if(way.Y<0)leave=MathF.Min(leave,(Sill-from.Y)/way.Y);
            return leave;
        }
        /// <summary>Where a throw that the boat stopped meets it, deck metres. Every screen draws the pole a little differently, so where this one would
        /// clear the boat, it is tipped down until it doesn't. from: see Beside. look: the way it goes, length 1. Gets the tipped way.</summary>
        public static V Contact(V from,ref V look)
        {
            V level=V.Cross(V.UnitY,look);      // The level direction to its right, which it tips about.
            level=level.LengthSquared()<1e-6f?V.UnitX:V.Normalize(level);
            float open=Clear(from,look*Reach);
            for(int i=0;i<36 && open>=1;i++)    // 5 degrees at a time.
            {
                look=V.Transform(look,System.Numerics.Quaternion.CreateFromAxisAngle(level,MathF.PI/36));
                open=Clear(from,look*Reach);
            }
            if(open<1)return from+look*(Reach*open);
            look=-V.UnitY;                      // Not over the deck, such as at the ladder. The nearest planks then.
            return new V(Math.Clamp(from.X,-2,2),0,Math.Clamp(from.Z,-5.2f,5.2f));
        }
        /// <summary>Where to measure a stopped throw from, so that the pole doesn't lie through its thrower. body: their middle at the height of their hands,
        /// which is never in a wall. side: beside them, in line with the pole as drawn. That can be in a wall or over the side, and then their other
        /// side is tried. look: the way the pole points, length 1. Deck metres.</summary>
        public static V Beside(V body,V side,V look)
        {
            V right=V.Cross(V.UnitY,look);      // Level, to the thrower's right.
            right=right.LengthSquared()<1e-6f?V.UnitX:V.Normalize(right);
            V other=side-right*(2*V.Dot(side-body,right)); // The same place on their other side.
            bool Free(V at)=>MathF.Abs(at.X)<2.2f && at.Z>-5.5f && at.Z<5.35f && Clear(body,at-body)>=1 && (!Indoors(at) || Indoors(body)); // Over the deck, with no wall between.
            return Free(side)?side:Free(other)?other:body;
        }
        /// <summary>How high a harpoon is drawn over the straight way, metres in the middle of it, so that it passes over the boat and not through her.
        /// Every screen starts it at the pole as drawn there, which can be lower than the eye that aimed. start, end: deck metres.</summary>
        public static float Arc(V start,V end)
        {
            const int parts=16;                 // Straight pieces that the flight is checked in.
            for(float rise=Low;rise<1.6f;rise+=Low)
            {
                bool open=true;V last=start;    // Nothing in the way so far, and where the last piece ended.
                for(int i=1;i<=parts && open;i++)
                {
                    V next=Along(start,end,i/(float)parts,rise);
                    open=Clear(last,next-last)>=1 && (!Indoors(next) || Indoors(start));last=next; // Not in at the wheelhouse door either.
                }
                if(open)return rise;
            }
            return Low;                         // Through it, then. Rare, and only a picture.
        }
        /// <summary>Where it is in the air. part: how much of the way it has flown, 0 to 1. rise: see Arc.</summary>
        public static V Along(V start,V end,float part,float rise)=>V.Lerp(start,end,part)+V.UnitY*(rise*MathF.Sin(part*MathF.PI));
        // Where the way enters a box, 0 to 1, or 1 when it does not or starts inside. low, high: opposite corners.
        static float Enter(V from,V way,V low,V high)=>Cross(from,way,low,high,out float first,out _) && first>0?first:1;
        // Whether the way crosses a box. first, last: the part of it inside, 0 to 1.
        static bool Cross(V from,V way,V low,V high,out float first,out float last)
        {
            float inside=0,outside=1;           // Where it is past the near walls checked so far, and where it leaves the first of the far ones.
            void Cut(float at,float step,float least,float most) // One direction: start, change over the way, and the two walls.
            {
                if(MathF.Abs(step)<1e-6f){if(at<least || at>most)outside=-1;return;}
                float a=(least-at)/step,b=(most-at)/step;
                inside=MathF.Max(inside,MathF.Min(a,b));outside=MathF.Min(outside,MathF.Max(a,b));
            }
            Cut(from.X,way.X,low.X,high.X);Cut(from.Y,way.Y,low.Y,high.Y);Cut(from.Z,way.Z,low.Z,high.Z);
            first=inside;last=outside;return first<=last;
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
        /// Threat.Pack-1, -1 for a miss, or SharkHarpoon.Blocked. False, and nothing changes, when it does not apply any more.</summary>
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
                    Threat.Throws++;Threat.Flight=SharkHarpoon.Retrieve;Threat.Struck=hit?(byte)(shark+1):shark==SharkHarpoon.Blocked?SharkHarpoon.OnBoat:(byte)0;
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

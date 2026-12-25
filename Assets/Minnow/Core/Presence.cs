using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    [Flags]
    public enum Contact { None=0, Reset=1, Step=2, Land=4, Enter=8, Stroke=16, Rung=32, Board=64 }
    public enum Sole { Plate, Grate, Cabin }

    // The walk's phase as the crew's bodies show it, eased after the one in Presence.
    public struct Stride
    {
        public float Phase {get;private set;}
        int rests;                                           // Presence.Rests at the last walking frame.
        // track: this crew member's latest update. share: how much of the way to its phase to go in this frame, 0 to 1. idle: hardly anything of the walk shows any more.
        public void Follow(in Presence track,float share,bool idle)
        {
            if(track.Pace>0)
            {
                // A new walk begins with a new phase. Easing over from the old one would run the boots through it.
                Phase=track.Rests==rests ? SeaMotion.FollowPhase(Phase,track.Phase,share,.1f):track.Phase;
                rests=track.Rests;
            }
            else if(idle)Phase=0;
        }
    }

    // Local presentation only. Feed accepted host samples in order, never prediction or replay.
    public struct Presence
    {
        Sailor last;
        int stamp,epoch;
        float distance,stroke,surface;
        public ulong Id=>last.Id;
        public float Progress=>SeaMotion.PullPhase(last.Progress);
        public float Phase {get;private set;}
        public float SwimPhase {get;private set;}
        public float Impact {get;private set;}
        public float Pace {get;private set;}
        public int Side {get;private set;}
        /// <summary>How many updates found them not walking, or came after a long gap. If it has changed, the walk's phase began anew.</summary>
        public int Rests {get;private set;}
        /// <summary>Whether to draw them walking. s: them as they are on screen, which on a guest is a little behind the latest update. There the pace is already 0 when they stop.</summary>
        public bool Walking(in Sailor s)=>s.Afoot && s.Thrown==0 && s.Braced==0 && s.Velocity.LengthSquared()>.04f && Pace>.2f;

        public static Sole Surface(V p)
        {
            if(Deck.Big) return Deck.Indoors(p) ? Sole.Cabin:Sole.Plate;
            if(MathF.Abs(p.X)<.52f && MathF.Abs(p.Z-Deck.Hatch.Z)<.5f) return Sole.Grate;
            return MathF.Abs(p.X)<1.30f && p.Z>.9f && p.Z<4.5f ? Sole.Cabin:Sole.Plate;
        }

        public static float Comfort(float setting,bool cabin,bool low)
            =>Math.Clamp(setting,0,1)*(cabin && low ? .22f:1);
        public static V Offset(float phase,float weight,float compression,float swim,float effort)
        {
            float a=phase*MathF.PI;
            return new V(.016f*MathF.Cos(a)*weight,
                -.014f*MathF.Cos(2*a)*weight-compression+.012f*MathF.Sin(swim*MathF.PI)*effort,0);
        }

        public Contact Observe(int tick,int generation,int slot,Sailor s,Frame hull,float waterHeight=0)
        {
            if(epoch==generation && tick<=stamp) return Contact.None;
            var prev=last;
            int span=tick-stamp;
            bool restart=stamp==0 || generation!=epoch || prev.Id!=s.Id || span>25 ||
                s.Id==0 || s.Mode==Mode.Ghost || prev.Mode==Mode.Ghost;
            // F7 boards at spawn. A genuine wet return always ends at the stern.
            bool spawn=s.Mode==Mode.Deck && prev.Revision!=s.Revision &&
                V.DistanceSquared(s.Pos,Deck.Spawn(slot))<.0225f && (prev.Mode!=Mode.Air ||
                V.DistanceSquared(hull.Local(prev.Pos),s.Pos)>1);
            if(restart || spawn)
            {
                this=new Presence{last=s,stamp=tick,epoch=generation,Side=-1,surface=waterHeight};
                return Contact.Reset;
            }
            last=s;stamp=tick;epoch=generation;
            var cue=Contact.None;
            float dt=span*Motor.Dt;
            if(span>6)Rests++;                               // More than .12 s was lost, three updates of a guest. Nobody saw the steps in it.
            bool wet=Danger.Wet(s.Mode),wasWet=Danger.Wet(prev.Mode);
            float rise=Math.Clamp((waterHeight-surface)/dt,-3,3);
            surface=waterHeight;
            if(wet && !wasWet && prev.Mode!=Mode.Climbing)
            {
                // The swim motor damps velocity at entry. A lost Air sample can still
                // reveal the incident via Deck -> Swim or Air -> Towed.
                float down=prev.Mode==Mode.Air ? rise-prev.Velocity.Y+9.81f*dt:3.5f;
                float lateral=prev.Mode==Mode.Air ? Fishery.Flat(prev.Velocity).Length():0;
                Impact=Math.Clamp((MathF.Max(0,down)+.24f*lateral)/9f,.28f,1);
                if(prev.Thrown!=0) Impact=MathF.Max(.88f,Impact);
                cue|=Contact.Enter;
            }
            if(prev.Mode==Mode.Air && (s.Mode==Mode.Deck || s.Mode==Mode.Down))
            {
                float speed=V.Dot(hull.At(s.World(hull))-prev.Velocity,hull.Direction(V.UnitY));
                Impact=Math.Clamp((speed+9.81f*dt)/8,.12f,1);
                cue|=Contact.Land;
            }
            if(s.Mode==Mode.Ashore && prev.Mode==Mode.Ashore && prev.Velocity.Y<-2 && s.Velocity.Y==0)
            {
                Impact=Math.Clamp(-prev.Velocity.Y/8,.12f,1);
                cue|=Contact.Land;
            }
            if(s.Mode==Mode.Climbing && (wasWet || prev.Mode==Mode.Climbing))
            {
                float from=wasWet ? 0:prev.Progress;
                if(SeaMotion.ContactCount(Progress)>SeaMotion.ContactCount(SeaMotion.PullPhase(from))) cue|=Contact.Rung;
            }
            if((wasWet || prev.Mode==Mode.Climbing) && s.Mode==Mode.Deck &&
                V.DistanceSquared(s.Pos,Deck.Landing)<1)
            {
                cue|=Contact.Board;
            }
            Pace=0;
            // In port a jump stays in Mode.Ashore, and nobody walks in the air.
            if(s.Afoot && (s.Mode!=Mode.Ashore || s.Velocity.Y==0) && prev.Mode==s.Mode && s.Braced==0 &&
                s.Velocity.LengthSquared()>.04f && prev.Revision==s.Revision)
            {
                V d=s.Pos-prev.Pos;
                float level=Fishery.Flat(d).Length();        // Without the climb, metres.
                // Reject teleports and non-locomotion deltas. Velocity here is already
                // collision-resolved, including wall slides and reduced carry speeds.
                bool walks=level<=5.61f*dt && MathF.Abs(d.Y)<=1.4f*level+.4f && V.Dot(d,s.Velocity)>0;
                d.Y=Math.Clamp(d.Y,-1.4f*level,1.4f*level);  // The steepest stair climbs 1.28 for each metre. Anything more is a ledge.
                float travel=d.Length();
                if(walks)
                {
                    Pace=travel/dt;
                    float length=Math.Clamp(.55f+.126f*Pace,.72f,1.26f);
                    float advance=travel/length;
                    Phase=(Phase+advance)%2;
                    distance+=advance;
                    if(distance>=1)
                    {
                        distance%=1;
                        Side=-Side;
                        cue|=Contact.Step;
                    }
                }
            }
            else {distance=Phase=0;Side=-1;Rests++;}
            if(s.Mode==Mode.Swim && prev.Mode==Mode.Swim)
            {
                float travel=Fishery.Flat(s.Pos-prev.Pos).Length();
                if(travel>.18f*dt && travel<6*dt)
                {
                    SwimPhase=(SwimPhase+travel/1.43f)%2;
                    stroke+=travel;
                    if(stroke>=1.43f) {stroke%=1.43f;cue|=Contact.Stroke;}
                }
            }
            else stroke=SwimPhase=0;
            return cue;
        }
    }
}

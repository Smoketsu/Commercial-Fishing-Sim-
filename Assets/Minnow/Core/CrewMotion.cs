using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>
    /// How a modelled crew member's body moves on top of its box pose: the walk, balance on a rolling deck, looking around, and hands on the wheel.
    /// Pure numbers, so it is tested without Unity. CrewFigure puts them on the skeleton. Cosmetic only.
    /// </summary>
    public static class CrewMotion
    {
        // What the game knows about one crew member this frame.
        public struct State
        {
            public float Phase;                              // Of the steps, as BootContact takes it: 0 to 2, the left boot lands at 0 and the right one at 1.
            public float Weight;                             // How much of the walk shows: 0 standing, 1 at a fast walk.
            public float Ahead;                              // Which way they walk: 1 forward, 0 sideways, -1 backward.
            public float Hold;                               // How long each boot stays down, in steps. See BootContact.Hold.
            public float Turn;                               // How far the boots lag behind the body, degrees. Above 0 the body has turned to the right of them.
            public float Dip;                                // How far the knees give after a landing, metres.
            public float Drop;                               // How far the hips go down so that the lower boot reaches a stair, metres. CrewFigure does this part.
            public float Glance;                             // How far they look around, 0 to 1.
            public float Sway;                               // How much their weight wanders from foot to foot, 0 to 1.
            public bool Swing;                               // Nothing in the hands, so the arms swing with the steps.
            public bool Balance;                             // Stays upright while the deck tilts.
        }
        // A bend of the body. Hip: metres in the model file's size. The rest: degrees, X tips forward, Y turns right, Z tips left.
        public struct Bend {public V Hip,Hips,Back,Chest,Head;}

        public const float MostLean=13;                      // Farthest the body leans against the deck, degrees. The clothes fold into themselves beyond it.
        public const float GripAngle=62;                     // Where the hands hold the wheel, degrees from its top.
        const float Regrip=50;                               // The wheel turns this far before a hand lets go and takes a new hold, degrees.

        // m: what they are doing. leanX, leanZ: how far they must lean forward and to the left to stand upright, degrees.
        // look: how far the face is turned to the right, degrees. clock: seconds, different for each of them. crouch: 0 to 1.
        // legs: this body's leg length against the Fisherman's.
        public static Bend Body(in State m,float leanX,float leanZ,float look,float clock,float crouch,float legs)
        {
            float w=m.Weight,low=m.Hold*.5f,a=PI*m.Phase;    // low: the phase when the body is lowest, halfway through a boot's time on deck.
            float up=1-crouch;                               // A crouch already bends the clothes as far as they go.
            float twist=Cos(a)*w*m.Ahead,pump=Cos(2*(a-PI*low))*w; // -1 to 1 with each stride, and with each step.
            float side=Cos(a-PI*low)*w;                      // Above 0 while the left boot carries.
            float ahead=w*m.Ahead;
            float still=Max(0,1-w*2.5f)*m.Sway*up;           // Fades as they start to walk.
            float drift=Sin(clock*.83f)+.5f*Sin(clock*.37f+1.9f); // Slow shift of weight, about -1.5 to 1.5.
            var b=new Bend();
            b.Hip=new V(-.020f*side+.010f*still*drift-.0050f*leanZ,-(.046f*w+.026f*pump)*(1-.5f*crouch)-m.Dip-.0022f*(Abs(leanX)+Abs(leanZ))*up,.0035f*leanX)*legs;
            b.Hips=new V(4*ahead*up+.45f*leanX,9*twist-.5f*m.Turn,3.6f*side+.45f*leanZ+.9f*still*drift);
            b.Back=new V(4*ahead*up+.32f*leanX,-8*twist+.25f*m.Turn,-3.2f*side+.32f*leanZ-.6f*still*drift);
            b.Chest=new V((3*ahead+1.6f*pump)*up+.12f*leanX,-13*twist+.25f*m.Turn+.35f*look,-2.4f*side+.12f*leanZ);
            b.Head=new V(-8*ahead*up-1.4f*pump,11*twist+.65f*look,1.6f*side);
            return b;
        }
        // Where a swinging hand is from its shoulder, in lengths of the arm: X out from the body, Y up, Z ahead. side: -1 left, 1 right.
        public static V Arm(int side,float phase)
        {
            float swing=.54f*Cos(PI*phase-.25f)*side-.10f;   // The upper arm from straight down, radians. The right arm is ahead while the left boot is.
            float fold=swing+1.12f+.30f*Sin(swing);          // The forearm, bent at the elbow.
            return new V(.235f,-.46f*Cos(swing)-.49f*Cos(fold),.51f*Sin(swing)+.49f*Sin(fold));
        }
        // How far the ankle moves, up as Y and ahead as Z, when a flat sole tilts about its toe or its heel, so that this end stays where it is.
        // sine, cosine: of the tilt, toe down above 0. toe, heel: from the ankle to either end of the sole. ankle: its height over the sole. All in one unit.
        public static V Roll(float sine,float cosine,float toe,float heel,float ankle)
        {
            float end=sine>0 ? toe:-heel;                    // Where the sole still touches the deck, ahead of the ankle.
            return new V(0,end*sine+ankle*(cosine-1),end*(1-cosine)+ankle*sine);
        }
        // How far the ankle of the drawn boot is from its resting place, in the model file's metres. The sole is the same on every body.
        // place: how far the boot itself has moved. Above the deck it lifts the whole sole. down: toe down, degrees. turn: to the right, degrees. fins: a flipper, not a boot.
        public static V Ankle(V place,float down,float turn,bool fins)
        {
            float a=down*PI/180,b=turn*PI/180;
            var roll=Roll(Sin(a),Cos(a),fins ? .42f:.275f,fins ? .07f:.13f,.118f);
            return place+new V(roll.Z*Sin(b),roll.Y,roll.Z*Cos(b));
        }
        // How far someone standing about looks to the right, degrees. clock: seconds, different for each of them.
        public static float Look(float clock)
        {
            float round=Floor(clock/11),t=clock-11*round;    // They look both ways once in eleven seconds,
            float Hold(float from,float to)=>SeaMotion.Ease((t-from)/.7f)-SeaMotion.Ease((t-to)/.8f);
            float first=round%2==0 ? 1:-1;                   // starting from the other side each time.
            return first*(32*Hold(1.2f,3.4f)-26*Hold(5.8f,8.1f));
        }
        // Where a hand holds the wheel, degrees clockwise from its top as the helmsman sees it. side: -1 left, 1 right.
        // turned: how far the wheel is turned clockwise, degrees. lift: 0 on the rim, 1 farthest off it while the hand takes a new hold.
        // The hands let go at different moments, so one always steers.
        public static float WheelHand(int side,float turned,out float lift)
        {
            float u=turned/Regrip+side*.25f,part=u-Floor(u+.5f); // part: -.5 to .5 between two new holds.
            lift=0;
            if(Abs(part)>.4f)
            {
                float move=(part>0 ? part-.4f:part+.6f)*5;   // 0 to 1 through the new hold.
                lift=Sin(PI*move);part=.4f-.8f*SeaMotion.Ease(move);
            }
            return side*GripAngle+(part-side*.25f)*Regrip;
        }
    }
}

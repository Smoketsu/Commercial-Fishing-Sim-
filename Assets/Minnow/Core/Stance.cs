using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>
    /// How one crew member's boots stand and turn, so that they follow the body a moment late and never jump. Cosmetic only, and tested without Unity.
    /// Call Follow once a frame, then Boot for each side. Clear it while they are off their feet.
    /// </summary>
    public struct Stance
    {
        public const float TurnFeet=30;                      // The body turns this far before the boots step round after it, degrees.
        const float StepRound=.36f;                          // Seconds that takes, the left boot first.
        const float Settle=13;                               // How fast a boot eases from the last stride into standing and back, per second.
        // One boot as it was drawn last frame. Place: metres from its resting place in the body's frame. Tilt: toe down, degrees. Turn: to the right of the body, degrees.
        struct Foot
        {
            public V Place,PlaceGap;                         // The gaps are what is left of a jump: when a walk starts or stops, a boot lifts or lands somewhere else than a straight walk would have it, or the walk goes off another way.
            public V Anchor;                                 // Where it stood on the deck in the walk, metres.
            public float Hop;                                // How long the last jump was, metres. A boot on the deck lifts to make up for it, so that it never slides.
            public float Tilt,TiltGap,Turn,TurnGap;
            public float Late;                               // How far the body has turned to the right since this boot last stood under it, degrees. Past 180 it keeps counting.
            public float Kept;                               // How far a walking boot points to the right of the body, degrees. It keeps its heading until it lifts.
            public bool Down;                                // Whether the walk had it on the deck.
            public bool Walked,Seen;                         // Whether that frame was part of a walk, and whether there was one.
        }
        Foot left,right;
        ulong id;                                            // Whose boots these are.
        float yaw;                                           // Where the body faced last frame, degrees.
        float turned;                                        // How far it turned since the frame before, degrees.
        float step;                                          // 0 to 1 through stepping round on the spot. 0 with both boots down.
        /// <summary>Seconds they have stood without walking or turning.</summary>
        public float Still {get;private set;}
        /// <summary>How far the boots lag behind the body, degrees. Above 0 the body has turned to the right of them.</summary>
        public float Twist {get;private set;}

        // who: the crew member. facing: where the body faces, degrees. walk: they are walking. dt: seconds since the last frame.
        public void Follow(ulong who,float facing,bool walk,float dt)
        {
            if(id!=who)this=new Stance{id=who,yaw=facing};
            turned=IEEERemainder(facing-yaw,360);yaw=facing;
            Still=walk || Abs(turned)>12*dt ? 0:Still+dt;    // A slow drift of the view, 12 degrees a second, still counts as standing about.
            if(walk){left.Late=right.Late=step=0;Twist*=Exp(-Settle*dt);return;}
            left.Late+=turned;right.Late+=turned;
            float before=step;                               // How far the boots had stepped round last frame.
            if(step>0)step+=dt/StepRound;
            else if(Max(Abs(left.Late),Abs(right.Late))>TurnFeet)step=.001f;
            if(before<.5f && step>=.5f)left.Late=0;          // It has landed under the body, and stays there while the right one steps.
            if(step>=1)right.Late=step=0;
            Twist=.5f*(Lag(left,0)+Lag(right,1));
        }
        // 0 to 1 through this boot's own step, 0 left and 1 right. 0 on the deck.
        float Round(int side){float round=2*step-side;return round>0 && round<1 ? round:0;}
        // How far this boot is drawn behind the body, degrees.
        float Lag(in Foot f,int side)=>Math.Clamp(f.Late,-55,55)*(1-SeaMotion.Ease(Round(side)));
        // side: 0 left, 1 right. walk: as in Follow. contact: this boot in the walk. stride: metres the walk moves it, in the body's frame. rest: its resting place there, metres.
        // place: metres from its resting place, in the body's frame. tilt: toe down, degrees. turn: to the right of the body, degrees.
        public void Boot(int side,bool walk,in BootContact contact,V stride,V rest,float dt,out V place,out float tilt,out float turn)
        {
            ref var f=ref (side==0 ? ref left:ref right);
            place=stride;tilt=contact.Tilt;
            if(walk)turn=f.Kept=contact.Planted ? Math.Clamp(f.Kept-turned,-55,55):f.Kept*Exp(-Settle*dt);
            else
            {
                float round=Round(side);
                f.Kept=tilt=0;turn=-Lag(f,side);
                float sine=Sin(turn*PI/180),cosine=Cos(turn*PI/180);
                float far=Math.Clamp((Abs(f.Late)-55)/20,0,1); // A spin drags a waiting boot along once its leg can't twist any further. Then it hops.
                place=new V(rest.X*(cosine-1)+rest.Z*sine,.05f*Max(Sin(PI*round),far*(1-SeaMotion.Ease(round))),rest.Z*(cosine-1)-rest.X*sine);
            }
            var off=f.Place-place;                           // From here to where it was drawn last frame, metres in the body's frame.
            if(walk && f.Walked && contact.Planted && !f.Down)
            {
                // It has just landed. What the body walked on since is no jump. sine, cosine: of where the body faces.
                float sine=Sin(yaw*PI/180),cosine=Cos(yaw*PI/180);
                off-=new V(contact.Gone.X*cosine-contact.Gone.Z*sine,0,contact.Gone.X*sine+contact.Gone.Z*cosine);
            }
            float apart=Sqrt(off.X*off.X+off.Z*off.Z);       // That along the deck, metres.
            bool lifts=walk && f.Down && !contact.Planted,lands=walk && contact.Planted && f.Anchor!=contact.Anchor && apart>.015f; // A straight walk lands within a centimetre. It lands anew as well when the walk leaves it too far behind.
            if(f.Seen && (f.Walked!=walk || lifts || lands || contact.Swerved))
            {
                f.PlaceGap=off;f.TiltGap=f.Tilt-tilt;f.TurnGap=f.Turn-turn;
                f.Hop=lifts || contact.Swerved ? 0:apart;
            }
            float share=Exp(-Settle*dt);                     // Share of the gaps that is left after this frame.
            f.PlaceGap*=share;f.TiltGap*=share;f.TurnGap*=share;
            place+=f.PlaceGap;
            if(f.Hop>.005f)
            {
                float togo=Sqrt(f.PlaceGap.X*f.PlaceGap.X+f.PlaceGap.Z*f.PlaceGap.Z)/f.Hop; // Share of the hop still to go.
                place.Y+=4*togo*(1-togo)*Min(.05f,.4f*f.Hop);
            }
            place.Y=Max(0,place.Y);
            f.Place=place;f.Tilt=tilt+=f.TiltGap;f.Turn=turn+=f.TurnGap;
            f.Walked=walk;f.Seen=true;f.Down=walk && contact.Planted;f.Anchor=contact.Anchor;
        }
    }
}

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
            public V Place,PlaceGap;                         // The gaps are what is left of the jump when a walk starts or stops.
            public float Tilt,TiltGap,Turn,TurnGap;
            public float Kept;                               // How far a walking boot points to the right of the body, degrees. It keeps its heading until it lifts.
            public bool Walked,Seen;                         // Whether that frame was part of a walk, and whether there was one.
        }
        Foot left,right;
        ulong id;                                            // Whose boots these are.
        float yaw;                                           // Where the body faced last frame, degrees.
        float turned;                                        // How far it turned since the frame before, degrees.
        float late;                                          // How far it has turned to the right since the boots last stood under it, degrees. Past 180 it keeps counting.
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
            if(walk){late=step=0;Twist*=Exp(-Settle*dt);return;}
            late+=turned;
            if(step>0)step+=dt/StepRound;
            else if(Abs(late)>TurnFeet)step=.001f;
            if(step>=1)late=step=0;
            Twist=Math.Clamp(late,-55,55)*(1-SeaMotion.Ease(step));
        }
        // side: 0 left, 1 right. walk: as in Follow. contact: this boot in the walk. stride: metres the walk moves it, in the body's frame. rest: its resting place there, metres.
        // place: metres from its resting place, in the body's frame. tilt: toe down, degrees. turn: to the right of the body, degrees.
        public void Boot(int side,bool walk,in BootContact contact,V stride,V rest,float dt,out V place,out float tilt,out float turn)
        {
            ref var f=ref (side==0 ? ref left:ref right);
            place=stride;tilt=contact.Tilt;
            if(walk)turn=f.Kept=contact.Planted ? Math.Clamp(f.Kept-turned,-55,55):f.Kept*Exp(-Settle*dt);
            else
            {
                float round=Math.Clamp(2*step-side,0,1);     // 0 to 1 through this boot's own step.
                f.Kept=tilt=0;turn=-Math.Clamp(late,-55,55)*(1-SeaMotion.Ease(round));
                float sine=Sin(turn*PI/180),cosine=Cos(turn*PI/180);
                place=new V(rest.X*(cosine-1)+rest.Z*sine,.05f*Sin(PI*round),rest.Z*(cosine-1)-rest.X*sine);
            }
            if(f.Seen && f.Walked!=walk){f.PlaceGap=f.Place-place;f.TiltGap=f.Tilt-tilt;f.TurnGap=f.Turn-turn;}
            float share=Exp(-Settle*dt);                     // Share of the gaps that is left after this frame.
            f.PlaceGap*=share;f.TiltGap*=share;f.TurnGap*=share;
            f.Place=place+=f.PlaceGap;f.Tilt=tilt+=f.TiltGap;f.Turn=turn+=f.TurnGap;
            f.Walked=walk;f.Seen=true;
        }
    }
}

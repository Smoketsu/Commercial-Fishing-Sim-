using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>
    /// How one crew member's boots stand and turn, so that they follow the body a moment late and never jump. Cosmetic only, and tested without Unity.
    /// Call Follow once a frame, then Renew, then Boot for each side. Clear it while they are off their feet.
    /// </summary>
    public struct Stance
    {
        public const float TurnFeet=30;                      // The body turns this far before the boots step round after it, degrees.
        const float StepRound=.36f;                          // Seconds that takes, the left boot first.
        const float Settle=13;                               // How fast a boot eases from the last stride into standing and back, per second.
        const float Most=55,MostOnStair=100;                 // Farthest a leg twists, degrees. On a stair the hips and the back share it.
        const float Give=45;                                 // How much farther than that a boot stays behind on a stair for a moment when the body spins, degrees. Otherwise it would jump up or down the stair.
        const float Catch=20;                                // How fast it catches up then, per second.
        const float Sweep=.0035f;                            // How far the ends of a sole go when it turns by one degree, metres.
        // One boot as it was drawn last frame. Place: metres from its resting place in the body's frame. Tilt: toe down, degrees. Turn: to the right of the body, degrees.
        struct Foot
        {
            public V Place,PlaceGap;                         // The gaps are what is left of a jump: when a walk starts or stops. The tilt has one as well when the walk goes off another way. PlaceGap.Y is height over the deck below the boot.
            public float Hop,Togo;                           // How long the last jump was, metres, and the share of it still to go. A boot on the deck lifts to make up for it, so that it never slides or twists.
            public float Ground;                             // How high the deck is where it comes to stand, against the body's feet, metres. 0 in a walk.
            public bool Level;                               // They stood on a deck then and not on a stair.
            public float High,Ease;                          // How high the deck was below it then, against the body's feet, and what is left of the jump when it came to a ledge or left one, metres.
            public float Tilt,TiltGap,Turn,TurnGap;
            public float Late;                               // How far the body has turned to the right since this boot last stood under it, degrees. Past 180 it keeps counting.
            public float Past;                               // How much farther than the limit the body has just turned away from it, degrees. It goes back to 0 as the boot catches up, off the deck.
            public float Kept;                               // How far a walking boot points to the right of the body, degrees. It keeps its heading until it lifts.
            public bool Down;                                // Whether the walk had it on the deck.
            public bool Anew;                                // Whether the walk began anew since then, see Renew.
            public bool Walked,Seen;                         // Whether that frame was part of a walk, and whether there was one.
        }
        Foot left,right;
        ulong id;                                            // Whose boots these are.
        float yaw;                                           // Where the body faced last frame, degrees.
        float turned;                                        // How far it turned since the frame before, degrees.
        int rests,revision;                                  // As in Renew, in the last frame.
        float step;                                          // 0 to 1 through stepping round on the spot. 0 with both boots down.
        V? body;                                             // Where they are on a boat with stairs, metres in the deck's frame. None elsewhere: the deck is as high as their feet.
        bool walked;                                         // They walked in the last frame.
        float twistGap;                                      // What is left of the jump in Twist when a walk stops on a stair, degrees.
        bool stair;                                          // They are on a stair or within a boot's reach of its end.
        float limit;                                         // Farthest a standing boot points away from the body now, degrees: Most or MostOnStair.
        float aside;                                         // How far the body is turned to the right of where standing boots point, degrees. On a stair those point up or down it, so that both find one tread. 0 elsewhere.
        /// <summary>Seconds they have stood without walking or turning.</summary>
        public float Still {get;private set;}
        /// <summary>How far the boots lag behind the body, degrees. Above 0 the body has turned to the right of them.</summary>
        public float Twist {get;private set;}
        /// <summary>How far the hips go down so that the lower boot reaches the deck when they stand on a stair, metres. Below 0 they go up.</summary>
        public float Drop {get;private set;}

        /// <summary>Whether the walk began anew since the last frame, even if no frame showed them standing. The boots then ease over from where they were drawn, and the caller clears their contacts. Call it after Follow, which forgets everything about somebody else.</summary>
        // rests: Presence.Rests. revision: Sailor.Revision as it is on screen. It changes when they are put somewhere else, as on a ladder.
        public bool Renew(int rests,int revision)
        {
            if(this.rests==rests && this.revision==revision)return false;
            this.rests=rests;this.revision=revision;left.Anew=right.Anew=true;
            return true;
        }
        // who: the crew member. facing: where the body faces, degrees. walk: they are walking. dt: seconds since the last frame. body: where they are on a boat with stairs, metres in the deck's frame.
        public void Follow(ulong who,float facing,bool walk,float dt,V? body=null)
        {
            bool fresh=id!=who;                              // Nothing is known about their boots yet.
            if(fresh)this=new Stance{id=who,yaw=facing,limit=Most};
            turned=IEEERemainder(facing-yaw,360);yaw=facing;
            this.body=body;if(stair)aside+=turned;
            if(walk || step==0)Climb();                      // While the boots step round, the place they go to stays the same.
            if(fresh)left.Late=right.Late=aside;
            Drop+=((walk || body==null ? 0:-Min(left.Ground,right.Ground))-Drop)*(1-Exp(-Settle*dt));
            Still=walk || Abs(turned)>12*dt ? 0:Still+dt;    // A slow drift of the view, 12 degrees a second, still counts as standing about.
            twistGap*=Exp(-Settle*dt);
            if(walk){left.Late=right.Late=aside;left.Past=right.Past=step=0;Twist*=Exp(-Settle*dt);walked=true;return;}
            Turn(ref left,dt);Turn(ref right,dt);
            float before=step;                               // How far the boots had stepped round last frame.
            if(step>0)step+=dt/(StepRound*(stair ? 1.6f:1)); // Slower on a stair, where the boots can turn by half a circle.
            else if(Max(Abs(left.Late-aside),Abs(right.Late-aside))>TurnFeet || Max(Abs(left.Late),Abs(right.Late))>limit)step=.001f;
            float to=Math.Clamp(aside,-limit,limit);         // Where a boot comes down, degrees. They can have turned on since the step began.
            if(before<.5f && step>=.5f)left.Late=to;      // It has landed under the body, and stays there while the right one steps.
            if(step>=1){right.Late=to;step=0;}
            float twist=.5f*(Lag(left,0)+Lag(right,1));      // As Twist, once they have settled.
            if(walked){twistGap=Twist-twist;walked=false;}
            Twist=twist+twistGap;
        }
        // The body turns away from a standing boot. Once the leg can't twist any further, the boot goes along a moment later.
        void Turn(ref Foot f,float dt)
        {
            float beyond=Max(0,Abs(f.Late)-limit);           // How far past the limit the body had turned from it, degrees.
            f.Late+=turned;
            f.Past=Min(Give,f.Past*Exp(-Catch*dt)+Max(0,Max(0,Abs(f.Late)-limit)-beyond));
        }
        // Finds out whether they are on a stair, and which way their boots point there. Every stair runs fore and aft.
        void Climb()
        {
            bool was=stair;
            stair=Slopes(1) || Slopes(-1);
            if(!stair)aside=0;
            else if(!was || Abs(aside)>MostOnStair)aside=IEEERemainder(yaw,180); // The boots stay as they are until the body has turned well past sideways.
            if(stair)limit=MostOnStair;
            else if(Max(Abs(left.Late),Abs(right.Late))<=Most)limit=Most; // Only once the boots have come round, or they would jump.
        }
        // Does the deck slope that way, 1 fore and -1 aft? A ledge or a sill is not a slope: it rises all at once.
        bool Slopes(int way)
        {
            const float far=.3f;                             // How far along the deck it looks, metres. As far as a boot of the widest body gets.
            if(!(body is V at))return false;
            float High(float share)=>Deck.Under(at,at+V.UnitZ*(way*far*share))-at.Y; // How much higher the deck is at a share of that way, metres.
            // The end is that much higher than the start of a piece that long, and the middle lies between them.
            static bool Even(float start,float middle,float end,float length)=>Abs(end-start)>.4f*length && Abs(middle-.5f*(start+end))<.2f*Abs(end-start);
            float half=High(.5f),whole=High(1);
            return Even(0,half,whole,far) || Even(half,High(.75f),whole,.5f*far); // The second for someone who stands just beyond the end of a stair.
        }
        // How high the deck is below a boot, against the body's feet, metres. at: the boot from the middle of the body, in the body's frame.
        float Under(V at)
        {
            if(!(body is V feet))return 0;
            float sine=Sin(yaw*PI/180),cosine=Cos(yaw*PI/180);
            return Deck.Under(feet,feet+new V(at.X*cosine+at.Z*sine,0,at.Z*cosine-at.X*sine))-feet.Y;
        }
        // The same for a boot as it is drawn. shortcut: next to a stair a boot jumps up or down a sill of 10 cm as it steps over it, as in a walk. Ease it there too if anyone notices. A standing boot goes onto a low sill, but at a higher ledge it stays at the height of the body.
        float Ground(bool walk,V at){float high=Under(at);return walk || stair || Abs(high)<.15f ? high:0;}
        // 0 to 1 through this boot's own step, 0 left and 1 right. 0 on the deck.
        float Round(int side){float round=2*step-side;return round>0 && round<1 ? round:0;}
        // How far this boot is behind the body, degrees. past: how much farther than the limit it may be.
        float Lag(in Foot f,int side,float past=0){float late=Math.Clamp(f.Late,-limit-past,limit+past);return late+(Math.Clamp(aside,-limit,limit)-late)*SeaMotion.Ease(Round(side));}
        // side: 0 left, 1 right. walk: as in Follow. contact: this boot in the walk. stride: metres the walk moves it, in the body's frame. rest: its resting place there, metres. Its height doesn't count.
        // place: metres from its resting place, in the body's frame. tilt: toe down, degrees. turn: to the right of the body, degrees.
        public void Boot(int side,bool walk,in BootContact contact,V stride,V rest,float dt,out V place,out float tilt,out float turn)
        {
            ref var f=ref (side==0 ? ref left:ref right);
            place=stride;tilt=contact.Tilt;
            if(walk)
            {
                f.Kept=(f.Kept-turned)*(contact.Planted ? 1:Exp(-Settle*dt));
                if(Abs(f.Kept)>Most){f.TurnGap=IEEERemainder(f.TurnGap+f.Kept,360);f.Kept=0;f.Hop=Sweep*Most;f.Togo=1;} // The leg twists no further, so the boot hops round to where the body faces.
                turn=f.Kept;
                place.Y-=Under(rest+stride);                 // From here on place.Y is the height over the deck below the boot.
            }
            else
            {
                float round=Round(side);
                f.Kept=tilt=0;turn=-Lag(f,side,stair ? f.Past:0);         // On a flat deck a dragged boot comes along at once, because its height doesn't change.
                float sine=Sin(turn*PI/180),cosine=Cos(turn*PI/180);
                float far=Min(1,f.Past/20);                  // 0 to 1: how much a spin drags a waiting boot along. It is up only while it is dragged.
                place=new V(rest.X*(cosine-1)+rest.Z*sine,.05f*Max(Sin(PI*round),far*(1-SeaMotion.Ease(round))),rest.Z*(cosine-1)-rest.X*sine);
            }
            float over=Min(0,place.Y);                       // The lowest it may get over the deck, metres. Below 0 only where the deck is not known.
            f.Ground=walk ? 0:Ground(false,rest+place);
            bool level=!walk && !stair;
            bool changes=f.Walked!=walk || walk && f.Anew;   // A walk starts or stops.
            if(f.Seen && changes)
            {
                f.PlaceGap=f.Place-place;f.TurnGap=f.Turn-turn;
                float height=f.Place.Y-f.High;               // How far it was above the deck below it, metres. Below 0 it was still coming up to a ledge.
                f.Ease=Min(0,height);
                f.PlaceGap.Y=height-f.Ease-place.Y;
                f.Hop=Max(Sqrt(f.PlaceGap.X*f.PlaceGap.X+f.PlaceGap.Z*f.PlaceGap.Z),Sweep*Abs(f.TurnGap));f.Togo=1;
            }
            else if(walk && contact.Planted && !f.Down && f.PlaceGap.LengthSquared()<.01f) // It lands, and stays there. With more than 10 cm to go it finishes its hop first.
            {
                f.PlaceGap=default;f.Hop=0;
                turn=f.Kept+=f.TurnGap;f.TurnGap=0;
            }
            if(f.Seen && (changes || walk && contact.Swerved))f.TiltGap=f.Tilt-tilt;
            float share=Exp(-Settle*dt);                     // Share of the gaps that is left after this frame.
            f.PlaceGap*=share;f.TiltGap*=share;f.TurnGap*=share;f.Togo*=share;f.Ease*=share;
            place+=f.PlaceGap;
            if(f.Hop>.005f)place.Y+=4*f.Togo*(1-f.Togo)*Min(.05f,.4f*f.Hop);
            float ground=Ground(walk,rest+place);            // How high the deck is below it, against the body's feet, metres.
            if(f.Seen && (level || f.Level))f.Ease+=f.High-ground; // It eases over a sill or a ledge. On a stair the slope itself goes up and down below it.
            f.High=ground;f.Level=level;
            place.Y=Max(over,place.Y)+ground+f.Ease;         // Never under the deck. On stairs the deck itself is lower behind them or ahead.
            f.Place=place;f.Tilt=tilt+=f.TiltGap;f.Turn=turn+=f.TurnGap;
            f.Anew=false;f.Walked=walk;f.Seen=true;f.Down=walk && contact.Planted;
        }
    }
}

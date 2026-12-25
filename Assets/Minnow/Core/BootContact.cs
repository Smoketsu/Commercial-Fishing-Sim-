using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Alternate stance and recovery in the visual deck frame. On contact the
    // support boot is fixed to a metre offset, independent of roll and heave.
    public struct BootContact
    {
        const float Front=.23f,Back=.36f;                    // How far ahead of the hip a flat boot lands and how far behind it leaves the deck, metres for the Fisherman.
        public V Anchor {get;private set;}
        public bool Planted {get;private set;}
        /// <summary>How far the toe points down, degrees. Below 0 the heel lands first. Whoever draws the boot adds CrewMotion.Roll to its ankle, so that the end on the deck stays there and a swinging sole clears it.</summary>
        public float Tilt {get;private set;}
        /// <summary>This boot had to change its mind in this frame: it left the deck early, or the walk went off another way with it in the air. Its place goes on from where it was, but its tilt may jump.</summary>
        public bool Swerved {get;private set;}
        V direction;                                         // The way they moved when it landed.
        V from,aim;                                          // Where this swing began and where it goes, metres from the resting boot.
        V last;                                              // Where the boot was in the last frame, metres from the resting boot. Without the height of its swing.
        float high;                                          // How high the deck was under it when it set out, metres in the deck's frame. Only with a floor.
        float up,start;                                      // How far through its two steps it was when it left the deck, and when it set out for its aim.
        float before;                                        // How far through its two steps it was in the last frame, 0 to 2.
        bool walked;                                         // Whether the last frame was part of a walk.

        static float Length(float pace)=>Math.Clamp(.55f+.126f*pace,.72f,1.26f); // Of one step, metres. As in Presence.
        /// <summary>How long a boot stays down, in steps. pace: metres a second. legs: leg length against the Fisherman's. ahead: 1 walking the way they face, 0 sideways, -1 backward.</summary>
        public static float Hold(float pace,float legs=1,float ahead=1)=>(Front+Back)*Reach(pace,legs,ahead)/Length(pace);
        // How far the boots go against Front and Back. Slow steps are short ones, as the hips hardly drop for them, and so are steps backward, which lift no heel.
        static float Reach(float pace,float legs,float ahead)=>legs*Math.Min(1,.55f+.14f*pace)*(1+.2f*Math.Min(0,ahead));

        // foot: the resting boot. forward: the way they move. phase: 0 to 2, see Presence. side: -1 left, 1 right. pace: metres a second.
        // weight: how much of the walk shows, 0 to 1. legs, ahead: as in Hold. floor: how high the deck is at a point near the feet, for a deck with stairs. Without it the deck goes on as steep as they walk.
        public V Sample(V foot,V forward,float phase,int side,float pace,float weight,float legs=1,float ahead=1,Func<V,float> floor=null)
        {
            if(pace<=.2f || forward.LengthSquared()<.01f)
            {
                this=default;
                return V.Zero;
            }
            float cycle=(phase+(side>0 ? 1:0))%2;
            float reach=Reach(pace,legs,ahead),front=Front*reach,back=Back*reach,hold=Hold(pace,legs,ahead);
            float roll=ahead>0 ? ahead:.4f*ahead;             // A boot rolls over its toe going forward, and only a little going back.
            float length=Length(pace);
            bool wrapped=cycle<before-.5f;                   // Two steps are over, and the next two begin. A boot comes down once for them, whatever the pace does.
            bool lands=cycle<hold && (!walked || wrapped || !Planted && cycle<before); // The last is a phase that runs back when a walk starts again.
            Swerved=false;
            if(lands)
            {
                // Where the swing would have ended, less what the body has walked on since. After a late change of direction that can be short of the aim.
                Anchor=foot+(walked && !Planted ? Swing(2):forward*front)-forward*(cycle*length);
                if(floor!=null)Anchor=new V(Anchor.X,Under(foot,Anchor,floor),Anchor.Z);
                direction=forward;Planted=true;
            }
            else if(!walked || !Planted && wrapped)          // Its time on the deck was over before anyone saw it.
            {
                from=-forward*back;up=start=hold;aim=forward*front;Planted=false;
                if(floor!=null)high=Under(foot,foot+from,floor);
            }
            else if(Planted)
            {
                var behind=Anchor-foot;                      // Where it stands from the resting boot, metres.
                bool late=cycle>=hold;
                if(late || V.Dot(forward,direction)<.6f || behind.LengthSquared()>(back+.05f)*(back+.05f))
                {
                    // It left the deck between two frames, or leaves it now because the leg reaches no further.
                    Planted=false;high=Anchor.Y;Swerved=!late || V.Dot(forward,direction)<.98f;up=start=late ? hold:cycle;aim=forward*front;
                    from=behind+(late ? forward*((cycle-hold)*length):V.Zero);
                    if(from.Length()>back+.05f)from*=(back+.05f)/from.Length();
                }
            }
            else if(V.DistanceSquared(forward*front,aim)>.0009f) // The aim moved by 3 cm: another direction or another pace.
            {
                from=last;high=foot.Y+last.Y;start=cycle;aim=forward*front;Swerved=true;
            }
            walked=true;before=cycle;
            if(Planted)
            {
                float down=cycle/hold,off=SeaMotion.Ease((down-.45f)/.55f); // 0 to 1 through its time on deck, and through lifting the heel.
                Tilt=roll*(42*off-14*(1-SeaMotion.Ease(down*4)));
                return last=Anchor-foot;
            }
            aim=forward*front;last=Swing(cycle);
            if(floor!=null)
            {
                // It goes from the deck where it stood to the deck where it will land, and over every step between them.
                float land=Under(foot,foot+Swing(2)+forward*((2-cycle)*length),floor);
                last.Y=Math.Max(high+(land-high)*Share(cycle),Under(foot,foot+last,floor))-foot.Y;
            }
            float t=Math.Clamp((cycle-up)/(2-up),0,1);       // 0 to 1 through the swing.
            float lift=MathF.Pow(MathF.Sin(MathF.PI*t),1.3f)*(1-.35f*t);
            Tilt=roll*(42-56*SeaMotion.Ease((t-.1f)/.85f));
            return last+V.UnitY*(legs*(.03f+.05f*weight)*lift);
        }
        // Where it is in its swing, metres from the resting boot. cycle: how far through its two steps, up to 2. A boot that sets out late takes half a step for it, and lands where it is by then.
        V Swing(float cycle)=>V.Lerp(from,aim,Share(cycle));
        float Share(float cycle)=>SeaMotion.Ease(Math.Clamp((cycle-start)/Math.Max(2-start,.5f),0,1)); // 0 to 1 on its way from where it set out to its aim.
        // How high the deck is at a point, found by walking there from the feet, because decks lie over each other. A drop or a wall of more than a step on the way doesn't count.
        static float Under(V foot,V point,Func<V,float> floor)
        {
            var way=new V(point.X-foot.X,0,point.Z-foot.Z);
            int parts=1+(int)(way.Length()/.2f);             // Pieces of up to 20 cm.
            float high=foot.Y;                               // So far, metres.
            for(int k=1;k<=parts;k++)
            {
                var at=foot+way*(k/(float)parts);at.Y=high;
                float next=floor(at);
                if(Math.Abs(next-high)<.36f)high=next;
            }
            return high;
        }
    }
}

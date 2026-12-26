using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Pure presentation. Vectors are metres in the level, yaw-only eye frame
    // except for ladder contacts, which use the same deck frame as the handrails.
    public static class SeaMotion
    {
        // The climb is drawn for Tin Minnow's ladder. Carry moves the whole pose to the ladder of this boat.
        // p: climb progress from 0 in the water to 1 on deck. A bigger boat starts lower and may have a higher rail
        // (the Blue Heron .5 m and .95 m), so the lift grows with the climb and fades out on the step down.
        public static V Carry(float p)=>Deck.Big ? new V(Deck.Ladder.X-Deck.SmallLadder.X,
            (Deck.Ladder.Y-Deck.SmallLadder.Y+(Deck.Sill.Y-.15f+Deck.SmallLadder.Y-Deck.Ladder.Y)*Ease((p-.139f)/.68f))*(1-Ease((p-.835f)/.165f)),
            Deck.Ladder.Z-Deck.SmallLadder.Z):V.Zero;
        // Smooth only the sampled phase. Neither displayed feet nor network error feed the accumulator.
        // from: the phase shown last frame, to: the latest one, both 0 to 2 and round again. gain: the share of the way between them to go, 0 to 1.
        // back: how far behind the one shown the latest can be, as a swimmer's can. Further than that, it has gone round. A walk only goes forward, so there it is just enough for rounding.
        public static float FollowPhase(float from,float to,float gain,float back=1)
        {
            static float Repeat(float x)=>x-2*MathF.Floor(x/2);
            return Repeat(from+(Repeat(to-from+back)-back)*gain);
        }
        public static float Ease(float t)
        {
            t=Math.Clamp(t,0,1);
            return t*t*(3-2*t);
        }
        public static float Dip(float age,float impact)
        {
            return Ease((age-.025f)/.205f)*(1-Ease((age-.23f)/.47f))*(.72f+.28f*impact);
        }
        public static float Compression(float age,float impact)
        {
            float u=Math.Clamp(age/.32f,0,1);
            return .054f*impact*Sin(PI*Pow(u,.69f))*(1-u);
        }
        // The swimmer capsule stops almost exactly on the first rung. Ease the
        // view back before contact, staying level with the water on a pitching hull.
        // Keep the motor, interaction origin and rescue reach unchanged.
        public static V SwimEye(Frame frame,V eye)
        {
            V p=frame.Local(eye);
            float across=1-Ease((Abs(p.X-Deck.Ladder.X)-.9f)/.88f);
            float distance=p.Z-(Deck.Ladder.Z-.69f);
            if(across==0 || distance<=-.21f || distance>1.8f) return eye;
            float shift=distance<.21f ? (distance+.21f)*(distance+.21f)/.84f : distance;
            V forward=Fishery.Flat(frame.Direction(V.UnitZ));
            return eye-forward*(across*shift/Max(.25f,forward.LengthSquared()));
        }

        public static V BoardEye(V start,float progress,float amount,float height)
        {
            V eye=ClimbFeet(progress,amount)+V.UnitY*height;
            V delta=start-eye;
            float range=V.Distance(start,ClimbFeet(0)+V.UnitY*height);
            float approach=.17f+.12f*Math.Clamp((range-.65f)/1.6f,0,1);
            return eye+delta*(Min(1,2.65f/Max(.001f,delta.Length()))*(1-Ease(progress/approach)));
        }

        // Slow through the moment each glove takes the load. The simulation
        // clock remains linear. Both views and the contact cues use this curve.
        public static float PullPhase(float clock)
        {
            float t=Math.Clamp(clock,0,1);
            float a=t<.188f ? 0:t<.407f ? .188f:t<.567f ? .407f:t<.817f ? .567f:.817f;
            float b=t<.188f ? .188f:t<.407f ? .407f:t<.567f ? .567f:t<.817f ? .817f:1;
            return t-.52f*(b-a)*Sin(2*PI*(t-a)/(b-a))/(2*PI);
        }

        // Each rise trails a locked grip. Unweight the far shoulder to reach,
        // then bring the chest over the sill while pressing down on the returns.
        public static V ClimbFeet(float p,float amount=1)
        {
            float pull=Ease((p-.137f)/.251f);
            float lift=Ease((p-.397f)/.26f);
            float push=Ease((p-.58f)/.222f);
            float load=Sin(PI*Ease((p-.157f)/.081f))+.8f*Sin(PI*Ease((p-.375f)/.079f));
            float loaded=.56f*pull+.60f*lift+.68f*push-.024f*load;
            float rise=1.84f*Ease((p-.139f)/.68f);
            float x=amount*(.043f*Sin(PI*pull)-.052f*Sin(PI*lift)+.033f*Sin(PI*push));
            float z=amount*(.055f*pull+.036f*lift+.068f*Sin(PI*push));
            var feet=new V(x,Deck.SmallLadder.Y-1+rise+amount*(loaded-rise),
                Deck.SmallLadder.Z-.56f+z);
            float over=Ease((p-.637f)/.363f);
            feet.Z+=(Deck.SmallLanding.Z-feet.Z)*over;
            feet.Y+=(Deck.SmallLanding.Y-feet.Y)*Ease((p-.835f)/.165f);
            return feet+Carry(p);
        }

        // Boot soles plant on the 306 mm rung spacing in Loft.Shell. Pull
        // the heel clear before lifting to the next step, then stride over the sill.
        public static V BoardingBoot(int side,float phase)
        {
            bool left=side<0;
            float step=Ease((phase-(left ? .195f:.353f))/.166f);
            float next=Ease((phase-(left ? .505f:.654f))/.171f);
            float aboard=Ease((phase-(left ? .743f:.84f))/(left ? .207f:.16f));
            float lift=Sin(PI*step)+Sin(PI*next);
            float rung=(left ? 5:4)-2*step-2*next;
            var foot=new V(side*.146f,.121f-.306f*rung+.082f*lift,
                Deck.SmallLadder.Z-.027f-.124f*lift);
            var landing=Deck.SmallLanding+new V(side*.125f,.135f,.035f);
            foot=V.Lerp(foot,landing,aboard);
            foot.Y+=Sin(PI*aboard)*(left ? .34f:.154f);
            return foot+Carry(phase);
        }

        public static int ContactCount(float p)
            =>p<.105f ? 0:p<.188f ? 1:p<.407f ? 2:p<.567f ? 3:4;

        public readonly struct Palm
        {
            public readonly V Wrist,Forward,Up;
            public readonly float Curl;
            public Palm(V wrist,V forward,V up,float curl)
            {
                Wrist=wrist;
                Forward=V.Normalize(forward);
                Up=V.Normalize(up-Forward*V.Dot(up,Forward));
                Curl=curl;
            }
            // A hand closed round a bar, so that the bar runs through the fist. side: -1 left, 1 right. held: middle of the grip.
            // fingers: the way they reach across the bar. thumb: along the bar, on the thumb's side. The wrist lies as in WinchMotion.Grip.
            public static Palm Round(int side,V held,V fingers,V thumb)
            {
                thumb=V.Normalize(thumb);
                fingers=V.Normalize(fingers-thumb*V.Dot(fingers,thumb));
                var back=V.Cross(fingers,thumb)*-side;           // Out of the back of the hand.
                return new Palm(held+back*.047f-fingers*.087f,fingers,back,.95f);
            }
            public static Palm Blend(Palm a,Palm b,float t)
                =>new Palm(V.Lerp(a.Wrist,b.Wrist,t),V.Lerp(a.Forward,b.Forward,t),
                    V.Lerp(a.Up,b.Up,t),a.Curl+(b.Curl-a.Curl)*t);
        }
        // Closed stroke path in shoulder space. Interpolate through the keys
        // with a continuous tangent, including at the catch on the next loop.
        static readonly V[] SwimPath={
            new V(.165f,.046f,.637f), new V(.202f,-.073f,.609f),
            new V(.313f,-.171f,.453f), new V(.39f,-.194f,.235f),
            new V(.42f,-.125f,.045f), new V(.48f,.02f,.083f),
            new V(.417f,.165f,.269f), new V(.278f,.16f,.506f)
        };
        static float Cycle(int side,float phase)=>(phase+(side>0 ? 1:0))%2;
        public static Palm Stroke(int side,float phase,float effort,float water)
        {
            float u=Cycle(side,phase)*4;
            int k=(int)u;
            float t=u-k;
            V a=SwimPath[(k+7)%8],b=SwimPath[k%8],c=SwimPath[(k+1)%8],d=SwimPath[(k+2)%8];
            var p=b+.5f*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*(b-c)+d-a)));
            p.X*=side;
            p.Y+=water;
            float press=Ease(u/1.6f)*(1-Ease((u-2.8f)/1.8f));
            float recovery=Ease((u-4)/1.7f)*(1-Ease((u-6)/2));
            float slice=Sin(PI*u*.25f);
            V forward=new V(side*(-.17f-.41f*recovery-.29f*press),
                -.35f-.74f*press-.25f*recovery+.17f*slice,1-.88f*press);
            var stroke=new Palm(p,forward,new V(side*(.15f+.82f*recovery-.48f*press),1,.08f),
                .055f+.14f*press+.32f*recovery);
            var rest=new Palm(new V(side*.335f,water+.022f,.348f),new V(-.42f*side,-.26f,1),
                new V(.55f*side,1,0),.29f);
            return Palm.Blend(rest,stroke,effort);
        }

        public static Palm Swing(int side,float phase,float weight,float air,float land)
        {
            float swing=side*Cos(PI*phase)*weight;
            float lead=side*air;
            var p=new V(side*(.296f+.061f*air),-.78f+.19f*weight+.115f*swing+.31f*air+.12f*land+.045f*lead,
                .14f+.165f*weight+.135f*swing+.21f*air+.03f*lead);
            return new Palm(p,new V(side*(-.35f+.28f*air),-.44f+.36f*air,1),new V(side*(.83f-.58f*air),.54f,0),.55f-.37f*air);
        }
        // Two-link solution with a sliding shoulder. Flex outwards, letting the
        // elbow lead the hand during recovery. Never move a planted hand to solve reach.
        public static V Bend(int side,V wrist,float high,out V shoulder)
        {
            shoulder=new V(side*.215f,-.22f+.058f*high,-.065f);
            V ray=wrist-shoulder;
            float span=Max(.001f,ray.Length());
            V unit=ray/span;
            shoulder+=unit*Min(.138f,Max(0,span-.636f)*.88f);
            float length=Max(.001f,V.Distance(wrist,shoulder));
            V pole=new V(side*(.74f+.75f*high),-1+1.65f*high,-.38f);
            V normal=pole-unit*V.Dot(unit,pole);
            if(normal.LengthSquared()<.00001f) normal=V.Cross(unit,V.UnitY);
            float fold=Sqrt(Max(.0016f,.338f*.338f-.25f*length*length));
            return (shoulder+wrist)*.5f+V.Normalize(normal)*fold;
        }

        public static Palm ClimbHand(int side,float p,V eye)
        {
            var target=Rail(side,p);
            var planted=new Palm(target.Wrist-eye,target.Forward,target.Up,target.Curl);
            float reach=Ease((p-(side>0 ? .052f:0))/(side>0 ? .136f:.105f));
            float access=1-Ease((V.Distance(planted.Wrist,new V(side*.215f,-.22f,-.065f))-.844f)/.32f);
            var low=Stroke(side,0,0,-.36f);
            var hand=Palm.Blend(low,planted,reach*access);
            float leave=Ease((p-(side>0 ? .851f:.822f))/.147f);
            float arc=Sin(PI*leave);
            hand=Palm.Blend(hand,Swing(side,0,0,0,0),leave);
            return new Palm(hand.Wrist+new V(-side*.067f,.125f,0)*arc,
                hand.Forward,hand.Up,hand.Curl-.21f*arc);
        }

        public static void Pair(Oilskins mesh,Mode mode,float phase,float weight,float air,
            float landing,float swim,float effort,float water,V deckEye,float progress,bool observer=false)
        {
            mesh.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                var hand=Swing(side,phase,weight,air,landing);
                float high=0;
                if(mode==Mode.Swim || mode==Mode.Towed)
                {
                    float close=Ease((1.16f-Abs(deckEye.Z-Deck.Ladder.Z))/.48f)*
                        (1-Ease((Abs(deckEye.X-Deck.Ladder.X)-.9f)/.88f));
                    float power=effort*(1-.82f*close);
                    var stroke=Stroke(side,swim,power,Math.Clamp(water,-.55f,-.12f));
                    hand=Palm.Blend(hand,stroke,1-air);
                    high=power*Max(0,-Sin(PI*(Cycle(side,swim)+.09f)));
                }
                if(mode==Mode.Climbing)
                {
                    hand=ClimbHand(side,progress,deckEye);
                    high=.44f*(1-hand.Curl);
                }
                var elbow=Bend(side,hand.Wrist,high,out var shoulder);
                if(observer)
                {
                    var seam=new V(side*.215f,-.305f,0);
                    elbow+=(seam-shoulder)*.5f;
                    shoulder=seam;
                }
                mesh.Arm(side,shoulder,elbow,hand);
            }
            mesh.FinishPair();
        }

        // Rail centres and radius match Loft.Shell. The palm pads face the
        // cylinder, then rotate over the top bar for the final downward press.
        public static Palm Rail(int side,float p)
        {
            float step=Ease((p-(side>0 ? .421f:.249f))/(side>0 ? .146f:.158f));
            float turn=Ease((p-(side>0 ? .704f:.578f))/.113f);
            float catchGrip=Ease((p-(side>0 ? .132f:.058f))/(side>0 ? .056f:.047f));
            float open=Sin(PI*step);
            float over=Sin(PI*turn);
            float y=side>0 ? .098f+.643f*step:-.154f+.696f*step;
            V pole=new V(.41f*side,y,Deck.SmallLadder.Z+.06f);
            V f=new V(.8f*side,0,.6f),n=new V(.6f*side,0,-.8f);
            var grip=new Palm(pole-f*.101f+n*.065f+new V(-.052f*side,.022f,-.12f)*open,
                f+V.UnitY*(.45f*open),n,.16f+.81f*catchGrip-.72f*open);
            V bar=new V(.41f*side,.81f,Deck.SmallLadder.Z+(side>0 ? .31f:.23f));
            V across=new V(.96f*side,0,.28f);
            var press=new Palm(bar-across*.101f+V.UnitY*.065f,across,V.UnitY,.89f);
            var a=Palm.Blend(grip,press,turn);
            return new Palm(a.Wrist+Carry(p)+new V(-side*.084f,.122f,-.077f)*over,
                a.Forward+V.UnitZ*(over*.49f),a.Up,a.Curl-.69f*over);
        }
    }
}

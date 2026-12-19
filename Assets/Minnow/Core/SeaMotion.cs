using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Pure presentation. Vectors are metres in the level, yaw-only eye frame
    // except for ladder contacts, which use the same deck frame as the handrails.
    public static class SeaMotion
    {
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
            float across=1-Ease((Abs(p.X)-.9f)/.88f);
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

        // Lift in short pulls. Preserve the motor's duration and both endpoints.
        public static V ClimbFeet(float p,float amount=1)
        {
            float t=Ease(p/.77f);
            float lift=t-.039f*amount*Sin(6*PI*t);
            V bottom=Deck.Ladder-V.UnitY;
            var top=new V(0,.09f,Deck.Ladder.Z-.52f);
            var feet=V.Lerp(bottom,top,lift);
            feet.Z=top.Z+.035f*amount*Sin(6*PI*t);
            return V.Lerp(feet,Deck.Landing,Ease((p-.59f)/.41f));
        }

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
            public static Palm Blend(Palm a,Palm b,float t)
                =>new Palm(V.Lerp(a.Wrist,b.Wrist,t),V.Lerp(a.Forward,b.Forward,t),
                    V.Lerp(a.Up,b.Up,t),a.Curl+(b.Curl-a.Curl)*t);
        }
        public static Palm Stroke(int side,float phase,float effort,float water)
        {
            // Recover above the surface, enter fingertips first, sweep out and press back.
            float a=PI*(phase+(side>0 ? 1:0));
            float reach=.5f+.5f*Cos(a);
            float pull=Sin(a);
            float spread=Max(0,pull);
            var p=new V(side*(.33f-.17f*reach+.19f*spread),
                water+.058f-.177f*pull,.177f+.405f*reach);
            var idle=new V(side*.35f,water-.042f,.32f);
            var direction=new V(side*(.22f+.68f*pull),-.17f-.58f*spread,.96f-.47f*spread);
            return new Palm(V.Lerp(idle,p,effort),direction,new V(-side*.26f,1,0),.09f+.22f*spread);
        }
        public static Palm Swing(int side,float phase,float weight,float air,float land)
        {
            float swing=side*Cos(PI*phase)*weight;
            float lead=side*air;
            var p=new V(side*(.296f+.061f*air),-.78f+.19f*weight+.115f*swing+.31f*air+.12f*land+.045f*lead,
                .14f+.165f*weight+.135f*swing+.21f*air+.03f*lead);
            return new Palm(p,new V(side*(-.35f+.28f*air),-.44f+.36f*air,1),new V(side*(.83f-.58f*air),.54f,0),.55f-.37f*air);
        }
        // Assemble in a level frame relative to the eye. The rail portion uses deck
        // coordinates so looking aside cannot drag the glove off the handhold.
        public static void Pair(Oilskins mesh,Mode mode,float phase,float weight,float air,
            float landing,float swim,float effort,float water,V deckEye,float progress)
        {
            mesh.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                var hand=Swing(side,phase,weight,air,landing);
                V elbow=new V(side*.38f,-.455f,-.155f);
                if(mode==Mode.Swim || mode==Mode.Towed)
                {
                    float close=Ease((1.16f-Abs(deckEye.Z-Deck.Ladder.Z))/.48f)*
                        (1-Ease((Abs(deckEye.X)-.9f)/.88f));
                    var stroke=Stroke(side,swim,effort*(1-.82f*close),Math.Clamp(water,-.55f,-.12f));
                    hand=Palm.Blend(hand,stroke,1-air);
                    elbow.Y=-.34f;
                }
                if(mode==Mode.Climbing)
                {
                    var target=Rail(side,progress);
                    var planted=new Palm(target.Wrist-deckEye,target.Forward,target.Up,target.Curl);
                    var reach=Ease((progress-(side>0 ? .052f:0))/.116f);
                    var low=Stroke(side,swim,0,-.36f);
                    float access=1-Ease((planted.Wrist.Length()-.96f)/.38f);
                    hand=Palm.Blend(low,planted,reach*access);
                    hand=Palm.Blend(hand,Swing(side,0,0,0,0),Ease((progress-.71f)/.16f));
                }
                if(mode==Mode.Climbing || mode==Mode.Swim)
                {
                    float reach=V.Distance(hand.Wrist,elbow);
                    // Bring the elbow forward during the high grip, without exposing
                    // the sleeve cap in front of the near plane.
                    if(reach>.69f)
                    {
                        elbow=V.Lerp(elbow,hand.Wrist,1-.69f/reach);
                        elbow.Z=Min(.012f,elbow.Z);
                    }
                }
                mesh.Arm(side,elbow,hand);
            }
            mesh.FinishPair();
        }
        public static Palm Rail(int side,float p)
        {
            // Stagger reach and re-grip while the other hand stays planted.
            float lag=side>0 ? .113f:0;
            float rise=Ease((p-.24f-lag)/.18f);
            float open=Sin(PI*rise);
            float top=Ease((p-.44f-lag*.6f)/.114f);
            float release=Ease((p-.676f-lag*.45f)/.17f);
            float y=.068f+.513f*rise+.225f*top+(side>0 ? .116f:0)*(1-top);
            V pole=new V(.41f*side,y,Deck.Ladder.Z+.06f);
            V wrist=pole+new V(-side*(.079f+.045f*open),.018f,-.114f-.09f*open);
            var grip=new Palm(wrist,new V(side*.72f,.25f,1),new V(side*.74f,.55f,-.64f),
                .94f-.83f*Max(open,Sin(PI*top)));
            var rest=new Palm(new V(side*.31f,.26f,Deck.Ladder.Z+.21f),
                new V(-side*.3f,-.52f,1),V.UnitY,.22f);
            return Palm.Blend(grip,rest,release);
        }
    }
}

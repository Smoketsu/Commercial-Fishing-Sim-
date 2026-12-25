using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly Transform[] boots=new Transform[12],legs=new Transform[12],sleeves=new Transform[12];
        readonly BootContact[] contacts=new BootContact[12];
        // How one crew member's boots stand, so that they follow the body a moment late and never jump. Cosmetic only.
        struct Footing
        {
            public ulong Id;                                 // Whose boots these are.
            public float Late;                               // How far the body has turned to the right since the boots last stood under it, degrees. Past 180 it keeps counting.
            public float Step;                               // 0 to 1 through stepping round on the spot. 1 with both boots down.
            public float Yaw;                                // Where the body faced last frame, degrees.
            public float Still;                              // Seconds they have stood without walking or turning.
            public float Pace;                               // Their last walking speed, metres a second.
            public Vector3 Left,Right;                       // How far each boot is from its resting place, metres in the body's frame.
            public float LeftHold,RightHold;                 // How far each hand has come from the thigh to the wheel, 0 to 1.
            public float LeftTilt,RightTilt;                 // How far its toe points down, degrees.
        }
        readonly Footing[] footing=new Footing[6];
        const float TurnFeet=30;                             // The body turns this far before the boots step round after it, degrees.
        const float StepRound=.36f;                          // Seconds that takes, the left boot first.
        void CacheLimbs()
        {
            for(int i=0;i<6;i++)
                foreach(Transform child in view.sailors[i])
                {
                    // The left ones come first. A boot's place can't tell, since both can be on one side in a diagonal stride.
                    if(child.name=="Boot") boots[2*i+(boots[2*i] ? 1:0)]=child;
                    if(child.name=="Bib") legs[2*i+(legs[2*i] ? 1:0)]=child;
                    if(child.name=="Left shoulder") sleeves[2*i]=child;
                    if(child.name=="Right shoulder") sleeves[2*i+1]=child;
                }
        }

        // Called after the stock poses and before rod hand targets. All offsets
        // are visual. ShipView restores the body and shoulder transforms every frame.
        void PoseLimbs(int i,Sailor s,Body b)
        {
            var model=view.sailors[i];
            bool visible=model.gameObject.activeInHierarchy;
            bool suit=visible && (s.Mode==Mode.Swim || s.Mode==Mode.Climbing ||
                (s.Mode==Mode.Air && s.Thrown==0));
            CrewSleeves(i,suit);
            if(!visible) return;
            var figure=view.Figure(i);                          // The modelled crew member, or null.
            if(figure) figure.Wet(s.Mode==Mode.Swim || s.Mode==Mode.Climbing ? 1:Mathf.Clamp01((b.wetUntil-Time.time)/5));
            bool walk=s.Afoot && s.Thrown==0 && s.Braced==0 && s.Velocity.LengthSquared()>.04f;
            bool climb=s.Mode==Mode.Climbing;
            bool swim=s.Mode==Mode.Swim;
            var facing=Quaternion.Euler(0,s.Yaw,0);
            var direction=s.Velocity.U().normalized;
            // Match the hull's interpolation window. Never mix a prior swim,
            // disconnected slot or previous voyage into this ladder animation.
            float progress=s.Progress;
            if(climb && shownFrom.Epoch==display.Epoch && display.Tick>shownFrom.Tick)
            {
                var prior=shownFrom.At(i);
                if(prior.Id==s.Id && prior.Mode==Mode.Climbing && prior.Progress<=progress)
                    progress=Mathf.Lerp(prior.Progress,progress,shownShare);
            }
            float phase=SeaMotion.PullPhase(progress);
            float angle=Mathf.PI*(swim ? b.swim:b.phase);
            bool stand=s.Afoot && s.Thrown==0 || s.Mode==Mode.Helm; // Up on both boots, with or without walking. Not while a slap sends them flying.
            float legLength=figure ? figure.Legs:1;             // Against the Fisherman's. Longer legs take longer strides.
            float ahead=Vector3.Dot(direction,facing*Vector3.forward); // 1 walking the way they face, 0 sideways, -1 backward.
            ref var f=ref footing[i];
            float late=Follow(ref f,s,walk || !stand);          // How far the boots lag behind the body, degrees.
            var basis=climb ? view.hull.rotation:facing;
            if(climb)
            {
                var local=SeaMotion.ClimbFeet(phase);
                var turn=Quaternion.Slerp(Quaternion.identity,facing,SeaMotion.Ease((phase-.88f)/.12f));
                model.SetPositionAndRotation(display.Hull.World(local).U(),basis*turn);
            }
            if(swim)
            {
                var eye=SeaMotion.SwimEye(display.Hull,s.Pos+System.Numerics.Vector3.UnitY*1.63f);
                model.position=eye.U()-Vector3.up*1.63f;
            }
            if(suit)
            {
                Vector3 eye=model.position+basis*Vector3.up*1.63f;
                if(swim || climb)
                {
                    var shoulder=model.TransformPoint(Vector3.up*1.28f);
                    float lean=swim ? 36*b.effort:17*Mathf.Sin(Mathf.PI*SeaMotion.Ease((phase-.53f)/.42f));
                    model.rotation*=Quaternion.Euler(lean,0,swim ? Mathf.Sin(angle)*9*b.effort:0);
                    model.position+=shoulder-model.TransformPoint(Vector3.up*1.28f);
                }
                suitRenderers[i].transform.SetPositionAndRotation(eye,basis);
                SeaMotion.Pair(suitRig,s.Mode,b.phase,b.weight,b.air,0,b.swim,b.effort,
                    b.surface-eye.y,display.Hull.Local(eye.N()),phase,true);
                if(figure) figure.Stroke(eye,basis,suitRig);    // Its own arms take the same hand places.
                else UploadSleeves(suitRig,suits[i],ref suitBuilt[i]);
            }
            bool free=!s.Holding && s.ShoveCooldown<=19 && display.Box.Owner!=s.Id && s.Hands<HandPose.Crate &&
                display.Line.User!=s.Id && !display.Fishing.Busy(s.Id); // Nothing in their hands.
            for(int side=0;side<2;side++)
            {
                int k=2*i+side;
                int sign=side==0 ? -1:1;
                float stride=-Mathf.Cos(angle)*sign;
                Vector3 rest=new Vector3(sign*.125f,.135f,.035f);
                var anchor=s.Pos.U()+facing*new Vector3(rest.x,0,rest.z);
                var delta=contacts[k].Sample(anchor.N(),direction.N(),b.phase,sign,walk ? tracks[i].Pace:0,b.weight,legLength,ahead);
                Vector3 step=climb ? model.InverseTransformPoint(
                    display.Hull.World(SeaMotion.BoardingBoot(sign,phase)).U())-rest:
                    swim ? new Vector3(0,.23f+.1f*stride,-.28f):Quaternion.Inverse(facing)*delta.U();
                float tilt=contacts[k].Tilt,point=0;            // Its toe down, and turned to the right, degrees.
                if(stand)
                {
                    if(!walk)
                    {
                        // Ease out of the last stride, then step round after a turn, one boot after the other.
                        float settle=Mathf.Exp(-Time.deltaTime*13);
                        step=(side==0 ? f.Left:f.Right)*settle;tilt=(side==0 ? f.LeftTilt:f.RightTilt)*settle;
                    }
                    if(side==0){f.Left=step;f.LeftTilt=tilt;}else{f.Right=step;f.RightTilt=tilt;}
                    float round=Mathf.Clamp01(2*f.Step-side);
                    point=-Mathf.Clamp(f.Late*(1-SeaMotion.Ease(round)),-55,55);
                    step+=Quaternion.Euler(0,point,0)*rest-rest+Vector3.up*(.05f*Mathf.Sin(Mathf.PI*round));
                }
                else{f.Left=f.Right=Vector3.zero;f.LeftTilt=f.RightTilt=0;}
                if(Ski.OnDuck(s) && !Ski.Down(s))step=new Vector3(sign*.38f,.1f,.25f); // Either side of the duck.
                boots[k].localPosition=rest+step;
                boots[k].localRotation=climb ? Quaternion.Inverse(model.rotation)*basis:stand ? Quaternion.Euler(tilt,point,0):Quaternion.identity;
                var hip=new Vector3(rest.x,.725f,0);
                var knee=new Vector3(rest.x,.215f,0)+step;
                legs[k].localPosition=(hip+knee)*.5f;
                legs[k].localRotation=Quaternion.FromToRotation(Vector3.down,knee-hip);
                legs[k].localScale=new Vector3(.215f,(hip-knee).magnitude,.24f);
                if(walk && free)
                    sleeves[k].localRotation=Quaternion.Euler(21*stride*b.weight,0,0);
            }
            if(s.Mode==Mode.Helm)HoldWheel(i,s,figure,ref f);
            else f.LeftHold=f.RightHold=0;
            if(!figure || !stand)return;
            if(walk)f.Pace=tracks[i].Pace;
            figure.Move(new CrewMotion.State{Phase=b.phase,Weight=s.Afoot && s.Braced==0 ? b.weight:0,Ahead=ahead,Hold=BootContact.Hold(f.Pace,legLength,ahead),
                Turn=late,Dip=1.4f*SeaMotion.Compression(Time.time-b.landing,b.impact),Swing=free,Balance=true,
                Sway=free ? 1:.4f,Glance=(free ? 1:0)*Mathf.Clamp01(f.Still-4)});
        }

        // Keeps track of where one crew member's boots point. moving: walking or off their feet, so the boots come along with the body.
        // Returns how far they lag behind the body, degrees. Above 0 the body has turned to the right of them.
        float Follow(ref Footing f,Sailor s,bool moving)
        {
            if(f.Id!=s.Id)f=new Footing{Id=s.Id,Yaw=s.Yaw,Step=1};
            float turned=Mathf.DeltaAngle(f.Yaw,s.Yaw);
            f.Yaw=s.Yaw;f.Late+=turned;
            f.Still=moving || Mathf.Abs(turned)>12*Time.deltaTime ? 0:f.Still+Time.deltaTime; // A slow drift of the view, 12 degrees a second, still counts as standing about.
            if(moving){f.Late=0;f.Step=1;return 0;}
            if(f.Step<1)
            {
                f.Step+=Time.deltaTime/StepRound;
                if(f.Step>=1){f.Step=1;f.Late=0;}
            }
            if(f.Step>=1 && Mathf.Abs(f.Late)>TurnFeet)f.Step=0;
            return Mathf.Clamp(f.Late*(1-(f.Step<1 ? SeaMotion.Ease(f.Step):0)),-55,55);
        }

        // The helmsman's hands on the wheel. They go round with it and take a new hold when it turns far.
        // A hand lets go when its owner turns to look at something the wheel is not in front of.
        void HoldWheel(int i,Sailor s,CrewFigure figure,ref Footing f)
        {
            var hull=view.hull;
            var model=view.sailors[i];
            // Only Tin Minnow's wheel turns. How far, degrees clockwise as the helmsman sees it.
            float turned=Deck.Boat==Boat.TinMinnow ? -Mathf.DeltaAngle(0,view.wheel.localEulerAngles.z):0;
            float aside=Deck.Wheel.X-s.Pos.X;                   // How far the wheel is to the helmsman's right, metres.
            for(int side=0;side<2;side++)
            {
                int sign=side==0 ? -1:1;
                float grip=CrewMotion.WheelHand(sign,turned,out float lift);
                if(figure && figure.Legs<.8f)grip+=40*sign;          // The short body holds it lower down, or its hands hide its face.
                if(Mathf.Abs(aside)>.4f)
                {
                    // The Northbound's helmsman stands beside the chair. One hand reaches the near side of her wheel.
                    if(aside>0==(side==0)){if(side==0)f.LeftHold=0;else f.RightHold=0;continue;}
                    grip=aside>0 ? -90:90;
                }
                float turn=grip*Mathf.Deg2Rad;
                var spoke=new Vector3(Mathf.Sin(turn),Mathf.Cos(turn),0);    // From the middle of the wheel to the hand.
                var along=new Vector3(-sign*spoke.y,sign*spoke.x,0);         // Along the rim, up on both sides.
                var point=hull.TransformPoint(Deck.Wheel.U()+spoke*(Deck.WheelRim+.03f*lift)+Vector3.back*(.05f*lift));
                var near=model.InverseTransformPoint(point);                 // As the body sees it.
                float hold=Mathf.MoveTowards(side==0 ? f.LeftHold:f.RightHold,near.z>.12f && sign*near.x>-.3f ? 1:0,Time.deltaTime*4);
                if(side==0)f.LeftHold=hold;else f.RightHold=hold;
                if(hold<=0)continue;
                point=Vector3.Lerp(model.TransformPoint(sign*.36f,.72f,.06f),point,SeaMotion.Ease(hold)); // From beside the thigh, metres.
                view.Reach(i,side,point);
                if(figure)figure.Steer(side,point,hull.TransformDirection(Vector3.forward-.25f*spoke),hull.TransformDirection(along));
            }
        }
    }
}

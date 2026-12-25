using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly Transform[] boots=new Transform[12],legs=new Transform[12],sleeves=new Transform[12];
        readonly BootContact[] contacts=new BootContact[12];
        struct Footing
        {
            public Stance Feet;                              // How the boots stand and turn.
            public float Pace;                               // Their last walking speed, metres a second.
            public float LeftHold,RightHold;                 // How far each hand has come from the thigh to the wheel, 0 to 1.
        }
        readonly Footing[] footing=new Footing[6];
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
            bool walk=tracks[i].Walking(s);
            bool climb=s.Mode==Mode.Climbing;
            bool swim=s.Mode==Mode.Swim;
            var facing=Quaternion.Euler(0,s.Yaw,0);
            var direction=s.Velocity.U();
            float steep=1.4f*new Vector2(direction.x,direction.z).magnitude; // The most they climb on a stair, metres a second. A ledge can be more for one frame.
            direction.y=Mathf.Clamp(direction.y,-steep,steep);direction.Normalize();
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
            float angle=Mathf.PI*(swim ? b.swim:b.stride.Phase);
            bool stand=s.Afoot && s.Thrown==0 || s.Mode==Mode.Helm; // Up on both boots, with or without walking. Not while a slap sends them flying.
            float legLength=figure ? figure.Legs:1;             // Against the Fisherman's. Longer legs take longer strides.
            float ahead=Vector3.Dot(direction,facing*Vector3.forward); // 1 walking the way they face, 0 sideways, -1 backward.
            ref var f=ref footing[i];
            System.Numerics.Vector3? body=Deck.Big && s.Mode==Mode.Deck ? s.Pos:(System.Numerics.Vector3?)null; // Where they are on a boat with stairs, metres in the deck's frame.
            if(stand)f.Feet.Follow(s.Id,s.Yaw,walk,Time.deltaTime,body);else f.Feet=default;
            if(stand && f.Feet.Renew(tracks[i].Rests,s.Revision))contacts[2*i]=contacts[2*i+1]=default;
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
                var drawn=new Vector3(sign*(figure ? figure.Apart:.125f),0,rest.z); // Where this boot is seen when it rests. A modelled body stands wider or narrower than the box.
                var anchor=s.Pos.U()+facing*drawn;
                var delta=contacts[k].Sample(anchor.N(),direction.N(),b.stride.Phase,sign,walk ? tracks[i].Pace:0,b.weight,legLength,ahead,body);
                Vector3 step=climb ? model.InverseTransformPoint(
                    display.Hull.World(SeaMotion.BoardingBoot(sign,phase)).U())-rest:
                    swim ? new Vector3(0,.23f+.1f*stride,-.28f):Quaternion.Inverse(facing)*delta.U();
                float tilt=0,point=0;                           // Its toe down, and turned to the right, degrees.
                if(stand)
                {
                    f.Feet.Boot(side,walk,contacts[k],step.N(),drawn.N(),Time.deltaTime,out var place,out tilt,out point);
                    step=place.U();
                }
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
            figure.Move(new CrewMotion.State{Phase=b.stride.Phase,Weight=s.Afoot && s.Braced==0 ? b.weight:0,Ahead=ahead,Hold=BootContact.Hold(f.Pace,legLength,ahead),
                Turn=f.Feet.Twist,Drop=f.Feet.Drop,Dip=1.4f*SeaMotion.Compression(Time.time-b.landing,b.impact),Swing=free,Balance=true,
                Sway=free ? 1:.4f,Glance=(free ? 1:0)*Mathf.Clamp01(f.Feet.Still-4)});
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
                bool low=figure && figure.Legs<.8f;
                float outward=low ? 0:.8f;                           // How far the fingers point away from the middle, against forward. More would tear the short body's cuffs.
                if(low)grip+=40*sign;                                // The short body holds it lower down, or its hands hide its face.
                if(Mathf.Abs(aside)>.4f)
                {
                    // The Northbound's helmsman stands beside the chair. One hand reaches the near side of her wheel.
                    if(aside>0==(side==0)){if(side==0)f.LeftHold=0;else f.RightHold=0;continue;}
                    grip=aside>0 ? -90:90;outward=-.25f;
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
                if(figure)figure.Steer(side,point,hull.TransformDirection(Vector3.forward+outward*spoke),hull.TransformDirection(along));
            }
        }
    }
}

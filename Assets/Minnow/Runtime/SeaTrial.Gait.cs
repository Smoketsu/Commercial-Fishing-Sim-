using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly Transform[] boots=new Transform[12],legs=new Transform[12],sleeves=new Transform[12];
        readonly BootContact[] contacts=new BootContact[12];
        void CacheLimbs()
        {
            for(int i=0;i<6;i++)
                foreach(Transform child in view.sailors[i])
                {
                    int k=2*i+(child.localPosition.x>0 ? 1:0);
                    if(child.name=="Boot") boots[k]=child;
                    if(child.name=="Bib") legs[k]=child;
                    if(child.name=="Left shoulder" || child.name=="Right shoulder") sleeves[k]=child;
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
            bool walk=s.Afoot && s.Braced==0 && s.Velocity.LengthSquared()>.04f;
            bool climb=s.Mode==Mode.Climbing;
            bool swim=s.Mode==Mode.Swim;
            var facing=Quaternion.Euler(0,s.Yaw,0);
            var direction=s.Velocity.U().normalized;
            // Match the hull's interpolation window. Never mix a prior swim,
            // disconnected slot or previous voyage into this ladder animation.
            float progress=s.Progress;
            if(climb && older.Epoch==display.Epoch && display.Tick>older.Tick)
            {
                var prior=older.At(i);
                if(prior.Id==s.Id && prior.Mode==Mode.Climbing && prior.Progress<=progress)
                {
                    float interval=(display.Tick-older.Tick)*Motor.Dt;
                    progress=Mathf.Lerp(prior.Progress,progress,(Time.unscaledTime-received)/interval);
                }
            }
            float phase=SeaMotion.PullPhase(progress);
            float angle=Mathf.PI*(swim ? b.swim:b.phase);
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
            for(int side=0;side<2;side++)
            {
                int k=2*i+side;
                int sign=side==0 ? -1:1;
                float stride=-Mathf.Cos(angle)*sign;
                Vector3 rest=new Vector3(sign*.125f,.135f,.035f);
                var anchor=s.Pos.U()+facing*new Vector3(rest.x,0,rest.z);
                var delta=contacts[k].Sample(anchor.N(),direction.N(),b.phase,sign,walk ? tracks[i].Pace:0,b.weight);
                Vector3 step=climb ? model.InverseTransformPoint(
                    display.Hull.World(SeaMotion.BoardingBoot(sign,phase)).U())-rest:
                    swim ? new Vector3(0,.23f+.1f*stride,-.28f):Quaternion.Inverse(facing)*delta.U();
                if(Ski.OnDuck(s) && !Ski.Down(s))step=new Vector3(sign*.38f,.1f,.25f); // Either side of the duck.
                boots[k].localPosition=rest+step;
                boots[k].localRotation=climb ? Quaternion.Inverse(model.rotation)*basis:Quaternion.identity;
                var hip=new Vector3(rest.x,.725f,0);
                var knee=new Vector3(rest.x,.215f,0)+step;
                legs[k].localPosition=(hip+knee)*.5f;
                legs[k].localRotation=Quaternion.FromToRotation(Vector3.down,knee-hip);
                legs[k].localScale=new Vector3(.215f,(hip-knee).magnitude,.24f);
                if(walk && !s.Holding && s.ShoveCooldown<=19 && display.Box.Owner!=s.Id && s.Hands<HandPose.Crate &&
                    display.Line.User!=s.Id && !display.Fishing.Busy(s.Id))
                    sleeves[k].localRotation=Quaternion.Euler(21*stride*b.weight,0,0);
            }
        }
    }
}

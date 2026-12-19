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
            if(!model.gameObject.activeSelf) return;
            bool walk=s.Mode==Mode.Deck && s.Braced==0 && s.Velocity.LengthSquared()>.04f;
            bool climb=s.Mode==Mode.Climbing;
            bool swim=s.Mode==Mode.Swim;
            var facing=Quaternion.Euler(0,s.Yaw,0);
            var direction=s.Velocity.U().normalized;
            float angle=Mathf.PI*(climb ? s.Progress*4:swim ? b.swim:b.phase);
            if(climb)
            {
                var local=SeaMotion.ClimbFeet(s.Progress);
                var rotation=Quaternion.Slerp(Quaternion.identity,facing,SeaMotion.Ease((s.Progress-.76f)/.24f));
                model.SetPositionAndRotation(display.Hull.World(local).U(),view.hull.rotation*rotation);
            }
            if(swim)
            {
                var shoulder=model.TransformPoint(Vector3.up*1.28f);
                model.rotation*=Quaternion.Euler(36*b.effort,0,Mathf.Sin(angle)*9*b.effort);
                model.position+=shoulder-model.TransformPoint(Vector3.up*1.28f);
            }
            for(int side=0;side<2;side++)
            {
                int k=2*i+side;
                int sign=side==0 ? -1:1;
                float stride=-Mathf.Cos(angle)*sign;
                Vector3 rest=new Vector3(sign*.125f,.135f,.035f);
                var anchor=s.Pos.U()+facing*new Vector3(rest.x,0,rest.z);
                var delta=contacts[k].Sample(anchor.N(),direction.N(),b.phase,sign,walk ? tracks[i].Pace:0,b.weight);
                Vector3 step=climb ? new Vector3(0,.16f+.13f*stride,.12f):
                    swim ? new Vector3(0,.23f+.1f*stride,-.28f):Quaternion.Inverse(facing)*delta.U();
                boots[k].localPosition=rest+step;
                var hip=new Vector3(rest.x,.725f,0);
                var knee=new Vector3(rest.x,.215f,0)+step;
                legs[k].localPosition=(hip+knee)*.5f;
                legs[k].localRotation=Quaternion.FromToRotation(Vector3.down,knee-hip);
                legs[k].localScale=new Vector3(.215f,(hip-knee).magnitude,.24f);
                if(climb || swim)
                {
                    Vector3 point;
                    if(climb)
                    {
                        var rail=SeaMotion.Rail(sign,s.Progress);
                        var grip=display.Hull.World(rail.Wrist+rail.Forward*.10f).U();
                        point=Vector3.Lerp(grip,model.TransformPoint(new Vector3(sign*.31f,.78f,.12f)),
                            SeaMotion.Ease((s.Progress-.7f)/.18f));
                    }
                    else
                    {
                        var stroke=SeaMotion.Stroke(sign,b.swim,b.effort,Mathf.Clamp(b.surface-s.Pos.Y-1.63f,-.6f,-.1f));
                        point=s.Pos.U()+Vector3.up*1.63f+facing*(stroke.Wrist+stroke.Forward*.09f).U();
                    }
                    var target=model.InverseTransformPoint(point)-sleeves[k].localPosition;
                    sleeves[k].localRotation=Quaternion.FromToRotation(Vector3.down,target);
                    sleeves[k].localScale=new Vector3(1,Mathf.Clamp(target.magnitude/.56f,.61f,1.46f),1);
                }
                else if(walk && !s.Holding && s.ShoveCooldown<=19 && display.Box.Owner!=s.Id &&
                    display.Line.User!=s.Id && !display.Fishing.Busy(s.Id))
                    sleeves[k].localRotation=Quaternion.Euler(21*stride*b.weight,0,0);
            }
        }
    }
}

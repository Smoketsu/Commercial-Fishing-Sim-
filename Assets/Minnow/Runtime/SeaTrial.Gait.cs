using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly Transform[] boots=new Transform[12],legs=new Transform[12],sleeves=new Transform[12];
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

        // Called after the stock poses, before the rod hand targets. Keep grip, carry and fall poses.
        void PoseLimbs(int i,Sailor s,Body b)
        {
            bool walk=s.Mode==Mode.Deck && s.Braced==0 && s.Velocity.LengthSquared()>.04f;
            bool climb=s.Mode==Mode.Climbing;
            bool swim=s.Mode==Mode.Swim;
            var direction=Quaternion.Euler(0,-s.Yaw,0)*s.Velocity.U().normalized;
            float angle=Mathf.PI*(climb ? s.Progress*4:swim ? b.swim:b.phase);
            for(int side=0;side<2;side++)
            {
                int k=2*i+side;
                int sign=side==0 ? -1:1;
                float stride=-Mathf.Cos(angle)*sign;
                float lift=Mathf.Max(0,Mathf.Sin(angle)*sign);
                Vector3 rest=new Vector3(sign*.125f,.135f,.035f);
                Vector3 step=walk ? b.weight*(direction*(stride*.26f)+Vector3.up*(lift*.105f)):
                    climb ? new Vector3(0,.16f+.13f*stride,.12f):
                    swim ? new Vector3(0,.23f+.1f*stride,-.28f):Vector3.zero;
                boots[k].localPosition=rest+step;
                var hip=new Vector3(rest.x,.725f,0);
                var knee=new Vector3(rest.x,.215f,0)+step;
                legs[k].localPosition=(hip+knee)*.5f;
                legs[k].localRotation=Quaternion.FromToRotation(Vector3.down,knee-hip);
                legs[k].localScale=new Vector3(.215f,(hip-knee).magnitude,.24f);
                if(climb || swim)
                    sleeves[k].localRotation=Quaternion.Euler(climb ? -133+32*stride:-77+54*stride*b.effort,0,sign*29);
                else if(walk && !s.Holding && s.ShoveCooldown<=19 && display.Box.Owner!=s.Id &&
                    display.Line.User!=s.Id && !display.Fishing.Busy(s.Id))
                    sleeves[k].localRotation=Quaternion.Euler(21*stride*b.weight,0,0);
            }
        }
    }
}

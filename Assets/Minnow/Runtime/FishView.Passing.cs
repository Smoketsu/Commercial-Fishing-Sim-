using UnityEngine;
namespace Minnow
{
    public sealed partial class FishView
    {
        public Transform[] cuffs=new Transform[2],openPalms=new Transform[2],clasps=new Transform[2];
        public Transform[] digits=new Transform[8];
        readonly float[] pull=new float[6],reaction=new float[6];
        readonly HandPose[] previousPose=new HandPose[6];
        float spread,seal;
        int seenSlots;
        float seatTime;
        void DrawHands(Snapshot world,Sailor self,ShipView view,Transform eye)
        {
            int owned=world.Fishing.Owned(self.Id);
            var pose=world.Get(self.Id).Hands;
            bool free=owned<0 && self.Mode==Mode.Deck && !self.Holding && world.Box.Owner!=self.Id &&
                world.Line.User!=self.Id && world.Fishing.Hold.Carrier!=self.Id;
            bool open=free && (pose==HandPose.Ready || pose==HandPose.Follow || pose==HandPose.Cuff);
            hands.gameObject.SetActive(owned>=0 || open);
            spread=Mathf.MoveTowards(spread,open ? 1:0,Time.deltaTime*9);
            for(int side=0;side<2;side++)
            {
                cuffs[side].gameObject.SetActive(self.Gloves!=0);
                openPalms[side].gameObject.SetActive(open);
                (side==0 ? left:right).gameObject.SetActive(!open);
            }
            for(int i=0;i<6;i++)
            {
                var s=world.At(i);
                if(s.Id==0) continue;
                if(s.Hands!=previousPose[i]) {reaction[i]=1;previousPose[i]=s.Hands;}
                float rate=s.Hands==HandPose.Cuff ? 2:4.5f;
                reaction[i]=Mathf.MoveTowards(reaction[i],0,Time.deltaTime*rate);
                pull[i]=Mathf.MoveTowards(pull[i],s.Hands==HandPose.Wind ? 1:0,Time.deltaTime*3.5f);
                if(s.Hands!=HandPose.Ready && s.Hands!=HandPose.Follow && s.Hands!=HandPose.Cuff) continue;
                float push=s.Hands==HandPose.Follow ? reaction[i]:0;
                float tug=s.Hands==HandPose.Cuff ? Mathf.Sin(reaction[i]*Mathf.PI):0;
                if(s.Id!=self.Id)
                {
                    if(world.Fishing.Busy(s.Id) || s.Mode!=Mode.Deck || s.Partner!=0) continue;
                    Vector3 centre=view.hull.TransformPoint(Watch.HandsAt(s).U());
                    var extent=view.sailors[i].right*(.19f-.125f*tug);
                    view.ReachRod(i,centre-extent,centre+extent+view.hull.up*tug*.13f);
                    continue;
                }
                if(!open) continue;
                for(int side=0;side<2;side++)
                {
                    int sign=2*side-1;
                    Transform palm=openPalms[side];
                    var offset=new Vector3(sign*(.185f-.115f*tug),-.35f+.22f*spread+sign*.055f*tug+.068f*push,.45f+.13f*push-.11f*tug);
                    palm.SetPositionAndRotation(eye.TransformPoint(offset),eye.rotation*Quaternion.Euler(-12-20*tug,-sign*16,sign*31));
                    for(int j=0;j<4;j++) digits[side*4+j].localRotation=Quaternion.Euler(-12-41*tug-28*(1-spread),sign*(j-1.5f)*6,0);
                    var sleeve=side==0 ? leftSleeve:rightSleeve;
                    Vector3 wrist=palm.TransformPoint(new Vector3(0,0,-.048f));
                    sleeve.SetPositionAndRotation(wrist,Quaternion.LookRotation(eye.TransformPoint(new Vector3(sign*.32f,-.405f,.015f))-wrist,eye.up));
                }
            }
        }
        Vector3 CarryOffset(Snapshot world,ulong owner)
        {
            for(int i=0;i<6;i++)
            {
                var s=world.At(i);
                if(s.Id!=owner) continue;
                float receive=s.Hands==HandPose.Receive ? reaction[i]:0;
                return new Vector3(.08f*pull[i],-.095f*pull[i]-.045f*Mathf.Sin(receive*Mathf.PI),.125f*receive-.14f*pull[i]);
            }
            return Vector3.zero;
        }
        void Fittings(Snapshot world,Transform hull)
        {
            float angle=Mathf.Clamp01(world.Fishing.Lid/3f)*53;
            for(int i=0;i<2;i++)
                clasps[i].SetPositionAndRotation(hull.TransformPoint(new Vector3(IceStation.X+.46f,.66f,IceStation.Z+(i==0 ? -.379f:.379f))),
                    hull.rotation*Quaternion.Euler(0,0,angle));
            var h=world.Fishing.Hold;
            if(h.Slots!=seenSlots) {seenSlots=h.Slots;seatTime=Time.time;}
            seal=Mathf.MoveTowards(seal,h.Stage==Pack.Closed ? 1:0,Time.deltaTime*5);
            contents.localPosition=Vector3.up*(.09f*(1-seal));
            contents.localRotation=Quaternion.Euler(0,0,(1-seal)*-11);
            marker.localScale=Vector3.one*(1+.055f*Mathf.Sin(Time.time*6));
        }
    }
}

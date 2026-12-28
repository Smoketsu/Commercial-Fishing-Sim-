using UnityEngine;
namespace Minnow
{
    public sealed partial class FishView
    {
        public Transform[] cuffs=new Transform[2],openPalms=new Transform[2], // Middle of each open palm, which faces along +Y.
            clasps=new Transform[2];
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
            bool open=free && (pose==HandPose.Ready || pose==HandPose.Follow || pose==HandPose.Fumble || pose==HandPose.Cuff);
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
                float rate=s.Hands==HandPose.Cuff ? 2:s.Hands==HandPose.Fumble ? 2.63f:4.5f;
                reaction[i]=Mathf.MoveTowards(reaction[i],0,Time.deltaTime*rate);
                pull[i]=Mathf.MoveTowards(pull[i],s.Hands==HandPose.Wind ? 1:0,Time.deltaTime*3.5f);
                if(s.Hands!=HandPose.Ready && s.Hands!=HandPose.Follow && s.Hands!=HandPose.Cuff && s.Hands!=HandPose.Fumble) continue;
                float flinch=s.Hands==HandPose.Fumble ? Mathf.Sin(reaction[i]*Mathf.PI):0;
                float push=s.Hands==HandPose.Follow ? reaction[i]:0;
                float tug=s.Hands==HandPose.Cuff ? Mathf.Sin(reaction[i]*Mathf.PI):0;
                if(s.Id!=self.Id)
                {
                    if(world.Fishing.Busy(s.Id) || s.Mode!=Mode.Deck || s.Partner!=0) continue;
                    Vector3 centre=view.hull.TransformPoint(Watch.HandsAt(s).U());
                    var extent=view.sailors[i].right*(.19f-.125f*tug+.115f*flinch);
                    centre+=view.hull.up*.12f*flinch;
                    view.ReachRod(i,centre-extent,centre+extent+view.hull.up*tug*.13f);
                    continue;
                }
                if(!open) continue;
                for(int side=0;side<2;side++)
                {
                    int sign=2*side-1;
                    Transform palm=openPalms[side];
                    var offset=new Vector3(sign*(.185f-.115f*tug),-.35f+.22f*spread+sign*.055f*tug+.068f*push,.45f+.13f*push-.11f*tug);
                    offset+=new Vector3(sign*.084f,.12f,-.09f)*flinch;
                    palm.SetPositionAndRotation(eye.TransformPoint(offset),eye.rotation*Quaternion.Euler(-12-20*tug,-sign*16,sign*31));
                    Hold(side,palm,Vector3.forward,Vector3.right*sign,.028f,.12f+.55f*tug+.38f*(1-spread),eye);
                }
            }
        }
        // Only the matching flight can lead into a receive. Store contact once in
        // the receiver's frame so turning or steaming cannot leave the hands behind.
        struct Receipt
        {
            public int Fish,Next,Epoch;
            public bool Incoming;
            public Vector3 Centre;
            public Quaternion Body;
            public float Time;
        }
        readonly Receipt[] receipts=new Receipt[6];
        void SettleGrip(int rail,Rod r,Transform basis,ref Vector3 centre,ref Quaternion body)
        {
            ref var contact=ref receipts[rail];
            if(contact.Epoch!=epoch || contact.Fish!=r.Fish || contact.Next!=r.Revision || r.Timer>=12) return;
            if(contact.Incoming)
            {
                contact.Incoming=false;
                Vector3 target=basis.InverseTransformPoint(contact.Centre);
                contact.Centre=centre+Vector3.ClampMagnitude(target-centre,.24f);
                contact.Body=Quaternion.Inverse(basis.rotation)*contact.Body;
                contact.Time=Time.time;
            }
            float t=Mathf.SmoothStep(0,1,(Time.time-contact.Time)/.21f);
            centre=Vector3.Lerp(contact.Centre,centre,t);
            body=Quaternion.Slerp(contact.Body,body,t);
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
            if(h.Slots!=seenSlots) {seatTime=h.Slots==seenSlots+1 ? Time.time:-1;seenSlots=h.Slots;} // only a single new box seats; a load or reset shows lids in place
            seal=Mathf.MoveTowards(seal,h.Stage==Pack.Closed ? 1:0,Time.deltaTime*5);
            contents.localPosition=Vector3.up*(.09f*(1-seal));
            contents.localRotation=Quaternion.Euler(0,0,(1-seal)*-11);
            marker.localScale=Vector3.one*(1+.055f*Mathf.Sin(Time.time*6));
        }
        // Both of your own hands on something carried. eye: camera. hand, elbow: for side 0 left and 1 right, see HeronView.
        // bar: they close over a crossbar. pole: they close round a pole that points away from them. Otherwise they press on the sides of a crate.
        public void HoldLoad(Transform eye,System.Func<int,Transform> hand,System.Func<int,Transform> elbow,bool bar,bool pole=false)
        {
            hands.gameObject.SetActive(true);
            for(int side=0;side<2;side++)
            {
                int sign=2*side-1;
                openPalms[side].gameObject.SetActive(false);
                cuffs[side].gameObject.SetActive(false); // Grip gloves belong to the Tin Minnow.
                if(pole)Hold(side,hand(side),ShipView.RodFingers(side,false),ShipView.RodThumb(side,false),.02f,.95f,eye,elbow(side).position);
                else if(bar)Hold(side,hand(side),new Vector3(0,-.3f,1),Vector3.left*sign,.03f,.95f,eye,elbow(side).position);
                else Hold(side,hand(side),new Vector3(0,-.3f,1),new Vector3(-.35f*sign,1,.3f),.045f,.1f,eye,elbow(side).position);
            }
        }
        // Both of your own hands on the longline hauler. eye: camera. hull: drawn boat. bar, lever: world grip points.
        // Separate from HoldWinch, which net feature 1.1.1 removes.
        public void HoldLever(Transform eye,Transform hull,Vector3 bar,Vector3 lever)
        {
            hands.gameObject.SetActive(true);
            left.gameObject.SetActive(true);right.gameObject.SetActive(true);
            openPalms[0].gameObject.SetActive(false);openPalms[1].gameObject.SetActive(false);
            left.SetPositionAndRotation(bar,hull.rotation*Quaternion.Euler(0,-90,0));
            right.SetPositionAndRotation(lever,hull.rotation*Quaternion.Euler(-90,-90,0));
            Hold(0,left,new Vector3(0,-.3f,1),Vector3.right,.034f,.85f,eye);   // Over the rail bar, which lies along X here.
            Hold(1,right,new Vector3(0,-1,-.2f),Vector3.forward,.034f,.9f,eye); // Round the upright lever, thumb up.
        }
    }
}

using UnityEngine;

namespace Minnow
{
    // Editor-created, local presentation only. The host owns every hook and box.
    public sealed class FishView : MonoBehaviour
    {
        [System.Serializable]
        public class Rig
        {
            public Transform grip,spool,crank,trace,bob,fish,rear,fork,foam,spray;
            [System.NonSerialized] public RailPlayback playback;
            public Transform[] blank=new Transform[RodMotion.Sections];
        }
        public Rig[] rods=new Rig[6];
        public Transform[] schools=new Transform[3],birds=new Transform[9],ripples=new Transform[12];
        public Transform[] lids=new Transform[6],batch=new Transform[4];
        public Transform coast,crate,marker,contents,ice;
        public Transform hands,right,left,rightSleeve,leftSleeve;
        int epoch;
        public void Hide()=>gameObject.SetActive(false);

        static void Segment(Transform t,Vector3 a,Vector3 b)
        {
            var v=b-a;
            if(v.sqrMagnitude<.000001f) {t.gameObject.SetActive(false);return;}
            t.gameObject.SetActive(true);
            t.SetPositionAndRotation((a+b)/2,Quaternion.LookRotation(v));
            var scale=t.localScale;
            scale.z=v.magnitude;t.localScale=scale;
        }

        public void Draw(Snapshot world,Sailor self,ShipView view,Ocean ocean,Camera eyes,bool winding)
        {
            if(!gameObject.activeSelf || epoch!=world.Epoch)
            {
                foreach(var rig in rods) rig.playback=default;
                gameObject.SetActive(true);
                epoch=world.Epoch;
            }
            Transform hull=view.hull;
            hands.gameObject.SetActive(world.Fishing.Owned(self.Id)>=0);
            var state=world.Fishing;
            var h=state.Hold;
            float time=h.Clock*Motor.Dt;
            // Distant silhouette follows the camera area. Only the schools are world targets.
            coast.position=new Vector3(hull.position.x,0,hull.position.z);
            for(int i=0;i<3;i++)
            {
                bool show=i<2 || h.FirstLanding>0;
                schools[i].gameObject.SetActive(show);
                if(!show) continue;
                var p=Fishery.School(i,h.Clock);
                schools[i].position=p.U()+Vector3.up*ocean.DisplayHeight(p);
                for(int b=0;b<3;b++)
                {
                    var bird=birds[i*3+b];
                    float a=time*(.85f+.13f*b)+2.09f*b;
                    bird.localPosition=new Vector3(2.8f*Mathf.Cos(a),2.4f+.35f*b+.44f*Mathf.Sin(a*2),2.8f*Mathf.Sin(a));
                    bird.localRotation=Quaternion.Euler(0,-a*Mathf.Rad2Deg,20*Mathf.Sin(a));
                }
                for(int j=0;j<4;j++)
                {
                    float cycle=Mathf.Repeat(time*1.15f+j*.25f,1);
                    var r=ripples[i*4+j];
                    r.localPosition=new Vector3(Mathf.Sin(31*j+i)*1.9f,.06f+.24f*Mathf.Sin(cycle*Mathf.PI),Mathf.Cos(j*12.8f)*2);
                    r.localScale=new Vector3(.38f*cycle,.09f,.12f);
                }
            }
            for(int i=0;i<6;i++)
            {
                DrawRod(i,world,self.Id,view,eyes,winding);
                bool stored=i<h.Slots;
                lids[i].gameObject.SetActive(stored);
                if(stored)
                    lids[i].SetPositionAndRotation(hull.TransformPoint(Deck.Pad(i).U()+Vector3.up*.013f),hull.rotation);
            }
            marker.gameObject.SetActive(h.Carrier!=0 && h.Slots<6);
            if(marker.gameObject.activeSelf)
                marker.SetPositionAndRotation(hull.TransformPoint(Deck.Pad(h.Slots).U()+Vector3.up*.045f),hull.rotation);
            crate.gameObject.SetActive(h.Count>0);
            if(h.Count==0) return;
            Vector3 pos=new Vector3(-1.64f,.695f,-.35f);
            Quaternion rot=Quaternion.identity;
            if(h.Carrier!=0)
            {
                var person=h.Carrier==self.Id ? self:world.Get(h.Carrier);
                rot=Quaternion.Euler(0,person.Yaw,0);
                pos=person.Pos+rot*new Vector3(0,person.Height-.73f,.56f);
            }
            crate.SetPositionAndRotation(hull.TransformPoint(pos),hull.rotation*rot);
            contents.gameObject.SetActive(h.Stage==Pack.Closed);
            ice.gameObject.SetActive(h.Stage==Pack.Iced);
            for(int k=0;k<4;k++) batch[k].gameObject.SetActive(k<h.Count && h.Stage!=Pack.Closed);
        }

        void DrawRod(int i,Snapshot world,ulong me,ShipView view,Camera eyes,bool winding)
        {
            var rig=rods[i];
            var r=world.Fishing.At(i);
            int clock=world.Fishing.Hold.Clock;
            float time=clock*Motor.Dt;
            bool local=r.Owner!=0 && r.Owner==me;
            var pose=rig.playback.Sample(r,i,clock,Time.deltaTime,local,winding);
            float age=rig.playback.Age;
            var hull=view.hull;
            var grip=rig.grip;
            var eye=eyes.transform;
            if(local)
            {
                // Keep the hand in frame at narrow FOV without moving the camera or its near plane.
                float frame=Mathf.Clamp(Mathf.Tan(eyes.fieldOfView*Mathf.Deg2Rad*.5f)/.65f,.8f,1);
                var p=pose.Grip.U();
                p.y*=frame;
                grip.SetPositionAndRotation(eye.TransformPoint(p),eye.rotation*pose.Aim.U());
                right.SetPositionAndRotation(grip.position,grip.rotation);
                left.SetPositionAndRotation(grip.TransformPoint(pose.Left.U()),grip.rotation);
                Sleeve(rightSleeve,right,eye,1);
                Sleeve(leftSleeve,left,eye,-1);
            }
            else
            {
                var socket=hull.TransformPoint(Deck.Socket(i).U());
                var outward=hull.right*(i<3 ? -1:1);
                var direction=Vector3.ProjectOnPlane(r.Point.U()-socket,hull.up).normalized;
                if(!r.Fishing || Vector3.Dot(direction,outward)<.2f) direction=outward;
                var aim=Quaternion.LookRotation(direction,hull.up);
                float elevation=r.Owner==0 && !r.Fishing ? 68:pose.Pitch;
                grip.SetPositionAndRotation(socket,aim*Quaternion.Euler(-elevation,0,pose.Roll));
                if(r.Owner!=0)
                {
                    for(int j=0;j<6;j++)
                    {
                        if(world.At(j).Id!=r.Owner) continue;
                        var body=view.sailors[j];
                        grip.position=body.TransformPoint(new Vector3(.11f,1.22f,.42f));
                        view.ReachRod(j,grip.TransformPoint(pose.Left.U()),grip.position);
                        break;
                    }
                }
            }
            rig.crank.localRotation=pose.Crank.U();
            rig.spool.localRotation=pose.Rotor.U();
            for(int k=0;k<rig.blank.Length;k++) rig.blank[k].localRotation=pose.Joint(k).U();
            rig.trace.gameObject.SetActive(r.Fishing);
            rig.bob.gameObject.SetActive(r.Fishing && r.Fish==0);
            rig.fish.gameObject.SetActive(r.Fish!=0);
            float splash=r.Phase switch
            {
                RodPhase.Waiting=>age-RodMotion.Impact,
                RodPhase.Dip=>age,
                RodPhase.Fighting=>age%.78f,
                _=>-1
            };
            var water=rig.playback.Point.U();
            var last=rig.blank.Length-1;
            var tip=rig.blank[last].TransformPoint(RodMotion.Eye(last).U());
            Vector3 point=water;
            if(r.Fish!=0)
            {
                float lift=r.Phase==RodPhase.Alongside ? RodMotion.Ramp(age/.48f):0;
                point+=grip.right*pose.Side+Vector3.up*(.04f+.21f*pose.Surface);
                var target=local ? eye.TransformPoint(new Vector3(-.205f+.04f*pose.Whip,.19f,1.04f)):
                    tip-Vector3.up*.72f;
                point=Vector3.Lerp(point,target,lift);
                var up=local ? eye.up:hull.up;
                var facing=tip-point;
                var twist=Quaternion.AngleAxis(-47-30*pose.Whip,Vector3.forward);
                var follow=facing.sqrMagnitude>.0001f ? Quaternion.LookRotation(facing,up)*twist:grip.rotation;
                var display=(local ? eye.rotation:grip.rotation)*Quaternion.Euler(-70-9*pose.Surface,0,-61-28*pose.Whip);
                rig.fish.SetPositionAndRotation(point,Quaternion.Slerp(follow,display,lift));
                rig.rear.localRotation=pose.Rear.U();
                rig.fork.localRotation=pose.Fin.U();
            }
            else if(r.Fishing)
            {
                point+=Vector3.up*(r.Phase==RodPhase.Dip ? -.145f+.05f*pose.Surface:.055f);
                float f=pose.Flight;
                point=Vector3.Lerp(tip-Vector3.up*.28f,point,f)+Vector3.up*(2.1f*Mathf.Sin(f*Mathf.PI));
                rig.bob.SetPositionAndRotation(point,Quaternion.Euler(0,0,8*Mathf.Sin(time*9)));
            }
            if(r.Fishing) Segment(rig.trace,tip,point);
            water.x=point.x;
            water.z=point.z;
            Disturb(rig,water,splash,time);
        }

        static void Sleeve(Transform sleeve,Transform hand,Transform eye,int side)
        {
            Vector3 wrist=hand.TransformPoint(side>0 ? new Vector3(.047f,-.017f,-.043f):
                new Vector3(-.049f,-.012f,-.025f));
            var elbow=eye.TransformPoint(new Vector3(side*.32f,-.405f,.015f));
            sleeve.SetPositionAndRotation(wrist,Quaternion.LookRotation(elbow-wrist,eye.up));
        }

        // Both meshes share the sampled hook height. No additional water queries or particles.
        static void Disturb(Rig rig,Vector3 water,float age,float time)
        {
            bool active=age>.001f && age<.62f;
            rig.foam.gameObject.SetActive(active);
            rig.spray.gameObject.SetActive(active);
            if(!active) return;
            float u=age/.63f;
            float fade=1-RodMotion.Ramp((u-.65f)/.35f);
            var centre=water+Vector3.up*.05f;
            var turn=Quaternion.Euler(0,-time*31,0);
            rig.foam.SetPositionAndRotation(centre,turn);
            rig.spray.SetPositionAndRotation(centre,turn);
            rig.foam.localScale=new Vector3(.12f+u,.48f,.12f+u)*fade;
            rig.spray.localScale=new Vector3(.12f+u,Mathf.Sin(u*Mathf.PI),.12f+u)*fade;
        }
    }
}

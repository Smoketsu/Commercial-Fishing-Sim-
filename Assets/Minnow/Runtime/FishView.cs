using UnityEngine;

namespace Minnow
{
    // Editor-created, local presentation only. The host owns every hook and box.
    public sealed class FishView : MonoBehaviour
    {
        [System.Serializable]
        public class Rig
        {
            public Transform grip,spool,trace,bob,fish;
            public Transform[] blank=new Transform[5];
        }
        public Rig[] rods=new Rig[6];
        public Transform[] schools=new Transform[3],birds=new Transform[9],ripples=new Transform[12];
        public Transform[] lids=new Transform[6],batch=new Transform[4];
        public Transform coast,crate,marker,contents,ice;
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

        public void Draw(Snapshot world,Sailor self,Transform hull,Ocean ocean)
        {
            if(!gameObject.activeSelf) gameObject.SetActive(true);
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
                DrawRod(i,state.At(i),hull,time);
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
                pos=person.Pos.U()+rot*new Vector3(0,person.Height-.73f,.56f);
            }
            crate.SetPositionAndRotation(hull.TransformPoint(pos),hull.rotation*rot);
            contents.gameObject.SetActive(h.Stage==Pack.Closed);
            ice.gameObject.SetActive(h.Stage==Pack.Iced);
            for(int k=0;k<4;k++) batch[k].gameObject.SetActive(k<h.Count && h.Stage!=Pack.Closed);
        }

        void DrawRod(int i,Rod r,Transform hull,float time)
        {
            var rig=rods[i];
            var socket=hull.TransformPoint(Deck.Socket(i).U());
            var outward=hull.right*(i<3 ? -1:1);
            Vector3 direction=outward;
            if(r.Fishing)
            {
                Vector3 flat=Vector3.ProjectOnPlane(r.Point.U()-socket,hull.up).normalized;
                if(Vector3.Dot(flat,outward)>.2f) direction=flat;
            }
            float cast=r.Phase==RodPhase.Waiting ?
                Mathf.Clamp01(((r.Bait==0 ? 150:95)+i*4-r.Timer)/30f):1;
            float lift=r.Owner==0 && !r.Fishing ? 2.3f : .58f+1.5f*(1-cast);
            Vector3 aim=(direction+hull.up*lift).normalized;
            rig.grip.SetPositionAndRotation(socket,Quaternion.LookRotation(aim,hull.up));
            if(r.Phase==RodPhase.Fighting) rig.spool.Rotate(0,0,(r.Surge ? -500:350)*Time.deltaTime);
            Vector3 tip=socket+aim*.25f;
            for(int k=0;k<rig.blank.Length;k++)
            {
                float t=(k+1f)/rig.blank.Length;
                Vector3 end=socket+aim*(.25f+t*1.85f)-hull.up*t*t*(.08f+1.02f*r.Tension);
                Segment(rig.blank[k],tip,end);
                tip=end;
            }
            rig.trace.gameObject.SetActive(r.Fishing);
            rig.bob.gameObject.SetActive(r.Fishing && r.Fish==0);
            rig.fish.gameObject.SetActive(r.Fish!=0);
            if(!r.Fishing) return;
            Vector3 point=r.Point.U()+Vector3.up*(r.Phase==RodPhase.Dip ? -.14f:.105f);
            if(r.Phase==RodPhase.Alongside) point=Vector3.Lerp(point,tip,.48f);
            if(cast<1) point=Vector3.Lerp(tip,point,cast)+Vector3.up*(2.4f*Mathf.Sin(cast*Mathf.PI));
            Segment(rig.trace,tip,point);
            rig.bob.position=point;
            rig.fish.SetPositionAndRotation(point,hull.rotation*Quaternion.Euler(-50,90,Mathf.Sin(time*18)*26));
        }
    }
}

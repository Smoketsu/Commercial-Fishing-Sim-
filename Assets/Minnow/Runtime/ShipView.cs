using UnityEngine;
namespace Minnow
{
    public sealed class ShipView : MonoBehaviour
    {
        public Transform hull,load,ring,wheel,line,tote;
        public Transform[] sailors;
        public Light workLight;
        public void Idle()
        {
            hull.SetPositionAndRotation(new Vector3(0,.8f,0),Quaternion.identity);
            if (tote) tote.SetPositionAndRotation(hull.TransformPoint(Tote.Home.U()),hull.rotation);
            foreach (var t in sailors) t.gameObject.SetActive(false);
            load.gameObject.SetActive(false);
            line.gameObject.SetActive(false);
            ring.SetPositionAndRotation(hull.TransformPoint(Deck.Rack.U()),Quaternion.Euler(90,0,0));
        }
        public void Show(Snapshot world,ulong me,bool showSelf,Sailor self)
        {
            var frame=world.Hull;
            hull.SetPositionAndRotation(frame.Origin.U(),frame.Rotation.U());
            load.gameObject.SetActive(world.Cargo!=0);
            load.localPosition=Deck.Cargo(world.Cargo).U();
            wheel.localRotation=Quaternion.Euler(90,world.Rudder*125,0);
            workLight.enabled=world.Lamp!=0;
            for(int i=0;i<sailors.Length;i++)
            {
                var s=world.At(i); var model=sailors[i];
                bool visible=s.Id!=0 && (s.Id!=me || showSelf);
                model.gameObject.SetActive(visible);
                if (!visible) continue;
                model.localScale=new Vector3(1,s.Height/1.78f,1);
                var rotation=s.Local ? hull.rotation : Quaternion.identity;
                model.SetPositionAndRotation(s.World(frame).U(),rotation*Quaternion.Euler(0,s.Yaw,0));
            }
            if (tote)
            {
                var box=world.Box;
                // Local hands follow the camera's predicted feet. Everybody else sees host poses.
                if (box.Owner==me && self.Mode==Mode.Deck)
                    box.Point=Tote.Hand(self,world.Cargo);
                tote.SetPositionAndRotation(box.World(frame).U(),box.OnHull ? hull.rotation : Quaternion.identity);
            }
            var r=world.Line;
            Vector3 root=hull.TransformPoint(Deck.Rack.U());
            bool stowed=r.State==RingMode.Rack;
            bool held=r.State==RingMode.Held;
            Vector3 point=stowed ? root : r.Point.U();
            if (held)
            {
                var holder=world.Get(r.User);
                point=holder.World(frame).U()+hull.rotation*Quaternion.Euler(0,holder.Yaw,0)*new Vector3(.29f,1.05f,.52f);
            }
            ring.SetPositionAndRotation(point,stowed ? hull.rotation*Quaternion.Euler(90,0,0) : Quaternion.identity);
            line.gameObject.SetActive(!stowed && !held);
            if (line.gameObject.activeSelf && (root-point).sqrMagnitude>.001f)
            {
                line.SetPositionAndRotation((point+root)/2,Quaternion.LookRotation(point-root));
                line.localScale=new Vector3(.025f,.025f,Vector3.Distance(root,point));
            }
        }
    }
}

using UnityEngine;
namespace Minnow
{
    public sealed class ShipView : MonoBehaviour
    {
        public FishView fish;
        public Transform hull,load,ring,wheel,line,tote;
        public Transform lever,hatch,iceLid,speedNeedle,rudderNeedle,engineNeedle;
        public Transform[] sailors,warps,seams,crest;
        public Transform bilgeLevel;
        public void Mooring(bool tied)
        {
            for(int i=0;i<2;i++)
            {
                Transform rope=warps[i];
                rope.gameObject.SetActive(tied);
                if(!tied) continue;
                int end=i==0 ? -1:1;
                var post=Harbor.Berth.U()+new Vector3(-11.77f,1,end*14);
                // Use the nearest corner for each post, including stern-first arrivals.
                var local=hull.InverseTransformPoint(post);
                var cleat=hull.TransformPoint(new Vector3(Mathf.Sign(local.x)*2,.72f,Mathf.Sign(local.z)*4.4f));
                rope.SetPositionAndRotation((cleat+post)*.5f,Quaternion.LookRotation(post-cleat));
                rope.localScale=new Vector3(.045f,.045f,Vector3.Distance(post,cleat));
            }
        }
        [System.NonSerialized] public int heightTrial=1;
        float opening,lid;
        void Fittings(Snapshot state,bool reset)
        {
            opening=reset ? 0 : Mathf.MoveTowards(opening,state.Hatch,Time.deltaTime*1.8f);
            lid=reset ? 0 : state.Fishing.Lid/(float)IceAccess.Travel;
            // Recess, then slide beneath the forward deck. The grate remains walkable.
            hatch.localPosition=Deck.Hatch.U()+Vector3.down*(.063f*Mathf.Clamp01(opening*6))
                +Vector3.forward*(1.06f*Mathf.Clamp01((opening-.17f)/.83f));
            iceLid.localRotation=Quaternion.Euler(0,0,lid*IceStation.OpenAngle);
            lever.localRotation=Quaternion.Euler(42*state.Throttle,0,0);
            wheel.localRotation=Quaternion.Euler(0,0,-state.Rudder*125);
            float speed=reset ? 0 : Mathf.Abs(Vector3.Dot(state.Hull.Velocity.U(),hull.forward))*1.94384f;
            speedNeedle.localRotation=Quaternion.Euler(0,0,126-252*Mathf.Clamp01(speed/20));
            rudderNeedle.localRotation=Quaternion.Euler(0,0,-state.Rudder*126);
            engineNeedle.localRotation=Quaternion.Euler(0,0,126-252*Mathf.Abs(state.Throttle));
        }
        public Light workLight;
        readonly Transform[] shoulders=new Transform[12];
        readonly Transform[] gripCuffs=new Transform[12];
        readonly float[] reach=new float[6];

        void Awake()
        {
            for (int i=0;i<sailors.Length;i++)
            {
                shoulders[2*i]=sailors[i].Find("Left shoulder");
                shoulders[2*i+1]=sailors[i].Find("Right shoulder");
                for(int j=2*i;j<2*i+2;j++) if(shoulders[j]) gripCuffs[j]=shoulders[j].Find("Handling cuff");
            }
        }

        // Rotate the visual body around its centre. These poses never drive the camera,
        // the motor footprint or the authoritative throw trajectory.
        void PoseCrew(int i,Sailor s,Snapshot world,Sailor self)
        {
            var model=sailors[i];
            var frame=world.Hull;
            var basis=s.Local ? hull.rotation : Quaternion.identity;
            Vector3 pos=s.World(frame).U();
            float yaw=s.Yaw, pitch=0, roll=0;
            float height=s.Duck==1 ? 1.16f : Deck.Eye(heightTrial)+.15f;
            float lift=s.Lift/(float)CrewRules.LiftTicks;
            float armAngle=0;
            if (s.Mode==Mode.Down)
            {
                // Roll onto the back and ease up during the final quarter second.
                float fall=Mathf.Clamp01(Mathf.Min(150-s.Recovery,s.Recovery)/12f);
                pitch=-85*fall;
                pos+=basis*Vector3.up*(.2f*fall);
            }
            else if (s.Mode==Mode.Held)
            {
                var carrier=world.Get(s.Partner);
                if (carrier.Id==self.Id && self.Holding && self.Partner==s.Id)
                {
                    carrier=self;
                    pos=frame.World(CrewRules.CarryPoint(self,world.Cargo)).U()+hull.up*s.Pos.Y;
                }
                yaw=carrier.Yaw;
                roll=82*lift;
                pos+=hull.up*(.46f*lift);
                armAngle=26;
            }
            else if (s.Mode==Mode.Air && s.Thrown!=0)
            {
                pitch=Mathf.Clamp(-s.Velocity.Y*8,-52,55);
                roll=32;armAngle=122;
            }
            else if (s.Mode==Mode.Stagger)
            {
                pitch=-17;armAngle=88;
            }
            else if (s.Holding) {armAngle=72;pitch=6;}
            else if (s.ShoveCooldown>19) armAngle=94;
            else if (s.Braced!=0) {pitch=9;armAngle=35;}
            else if (world.Box.Owner==s.Id || world.Fishing.Busy(s.Id)) armAngle=70;
            var upright=basis*Quaternion.Euler(0,yaw,0);
            var rotation=upright*Quaternion.Euler(pitch,0,roll);
            var middle=Vector3.up*(height*.5f);
            var offset=(upright*middle-rotation*middle);
            if (s.Mode==Mode.Down || s.Mode==Mode.Held)
                offset=Vector3.ProjectOnPlane(offset,basis*Vector3.up);
            model.localScale=new Vector3(1,height/1.78f,1);
            model.SetPositionAndRotation(pos+offset,rotation);
            reach[i]=Mathf.MoveTowards(reach[i],armAngle,Time.deltaTime*580);
            for(int side=0;side<2;side++)
            {
                var shoulder=shoulders[2*i+side];
                if(gripCuffs[2*i+side]) gripCuffs[2*i+side].gameObject.SetActive(s.Gloves!=0);
                if (shoulder)
                {
                    shoulder.localScale=Vector3.one;
                    shoulder.localRotation=Quaternion.Euler(-reach[i],0,0);
                }
            }
        }
        // The placeholder crew have single-piece sleeves. Aim each one at the actual
        // grip after its animated pose is known. PoseCrew restores ordinary reach next frame.
        public void ReachRod(int index,Vector3 left,Vector3 right)
        {
            for(int side=0;side<2;side++)
            {
                var arm=shoulders[2*index+side];
                if(!arm) continue;
                Vector3 target=arm.parent.InverseTransformPoint(side==0 ? left:right)-arm.localPosition;
                arm.localRotation=Quaternion.FromToRotation(Vector3.down,target);
                arm.localScale=new Vector3(1,Mathf.Clamp(target.magnitude/.56f,.55f,1.4f),1);
            }
        }
        public void Idle()
        {
            hull.SetPositionAndRotation(new Vector3(0,.8f,0),Quaternion.identity);
            Fittings(default,true);
            workLight.enabled=false;
            if (tote) tote.SetPositionAndRotation(hull.TransformPoint(Tote.Home.U()),hull.rotation);
            foreach (var t in sailors) t.gameObject.SetActive(false);
            load.gameObject.SetActive(false);
            Mooring(false);
            line.gameObject.SetActive(false);
            ring.SetPositionAndRotation(hull.TransformPoint(Deck.Rack.U()),Quaternion.identity);
        }
        public void Show(Snapshot world,ulong me,bool showSelf,Sailor self)
        {
            var frame=world.Hull;
            hull.SetPositionAndRotation(frame.Origin.U(),frame.Rotation.U());
            load.gameObject.SetActive(world.Cargo!=0);
            load.localPosition=Deck.Cargo(world.Cargo).U();
            Fittings(world,false);
            workLight.enabled=world.Lamp!=0;
            for(int i=0;i<sailors.Length;i++)
            {
                var s=world.At(i); var model=sailors[i];
                bool visible=s.Id!=0 && s.Mode!=Mode.Ghost && (s.Id!=me || showSelf);
                model.gameObject.SetActive(visible);
                if (!visible) continue;
                PoseCrew(i,s,world,self);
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
            ring.SetPositionAndRotation(point,stowed ? hull.rotation : Quaternion.Euler(90,0,0));
            line.gameObject.SetActive(!stowed && !held);
            if (line.gameObject.activeSelf && (root-point).sqrMagnitude>.001f)
            {
                line.SetPositionAndRotation((point+root)/2,Quaternion.LookRotation(point-root));
                line.localScale=new Vector3(.025f,.025f,Vector3.Distance(root,point));
            }
        }
    }
}

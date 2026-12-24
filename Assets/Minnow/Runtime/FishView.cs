using System.Collections.Generic;
using UnityEngine;

namespace Minnow
{
    // Editor-created, local presentation only. The host owns every hook and box.
    public sealed partial class FishView : MonoBehaviour
    {
        [System.Serializable]
        public class Rig
        {
            public Transform grip,spool,crank,bob,fish,rear,fork,foam,wash,spray,wake;
            public Transform strip,jig;
            public LineRenderer trace,leader;
            [System.NonSerialized] public RailPlayback playback;
            [System.NonSerialized] public float dragAngle;
            [System.NonSerialized] public int look; // Which species fish shows now. See Look.
            [System.NonSerialized] Renderer[] scales;
            [System.NonSerialized] MaterialPropertyBlock tint;
            [System.NonSerialized] bool brightened;
            static readonly int BaseColour=Shader.PropertyToID("_BaseColor");

            public void LightScales(float amount)
            {
                if(amount<=1 && !brightened) return;
                if(scales==null)
                {
                    scales=new[]{Trunk(fish,rear).GetComponent<Renderer>(),rear.GetComponent<Renderer>(),fork.GetComponent<Renderer>()};
                    tint=new MaterialPropertyBlock();
                }
                brightened=amount>1;
                // Only these three tackle meshes use this block. Never change
                // the shared material used by the rig, other fish or deck gear.
                tint.SetVector(BaseColour,new Vector4(amount,amount,amount,1));
                foreach(var part in scales)
                    if(part) part.SetPropertyBlock(brightened ? tint:null);
            }
            public Transform[] blank=new Transform[RodMotion.Sections];
        }
        // The three meshes and the material that make a live fish one species.
        [System.Serializable]
        public class Skin
        {
            public Mesh body,stalk,fin;
            public Material paint;
        }
        public Skin[] near,light;               // Mackerel, Atlantic pollock, Alaska pollock and salmon: close by, and the simple ones of a school. Null in an older scene.
        public const float PollockSize=1.15f;   // A pollock's length against a mackerel's. Makes it 48 cm.
        const float SalmonSize=1.43f;           // The same for a salmon. Makes it 60 cm.
        const int Salmon=3;                     // Its place in near and light.
        readonly int[] tubLook=new int[4];      // Which species each fish in the tub shows now.
        // Place in near and light. The Alaskan regions have their own pollock.
        static int Look(bool pollock)=>!pollock?0:Region.Now.Rod==MarketFish.Pollock?2:1;
        // The mesh of the front half of a fish. The model has it on the fish itself or beside its tail stalk, rear.
        public static MeshFilter Trunk(Transform fish,Transform rear)
        {
            var own=fish.GetComponent<MeshFilter>();
            for(int i=0;i<fish.childCount && !own;i++)
                if(fish.GetChild(i)!=rear)own=fish.GetChild(i).GetComponent<MeshFilter>();
            return own;
        }
        // Turns a fish into another species. skins: near or light. now: the species it shows, kept by the caller.
        static void Wear(Skin[] skins,Transform fish,Transform rear,Transform fork,ref int now,int look)
        {
            if(now==look || skins==null || skins.Length<=look)return;
            now=look;
            var skin=skins[look];
            void Put(MeshFilter part,Mesh mesh){part.sharedMesh=mesh;part.GetComponent<Renderer>().sharedMaterial=skin.paint;}
            Put(Trunk(fish,rear),skin.body);Put(rear.GetComponent<MeshFilter>(),skin.stalk);Put(fork.GetComponent<MeshFilter>(),skin.fin);
            fish.localScale=Vector3.one*(look==0?1:look==Salmon?SalmonSize:PollockSize);
        }
        public Rig[] rods=new Rig[6];
        public Transform[] schools=new Transform[3];
        public Transform[] lids=new Transform[6],batch=new Transform[4];
        public Transform crate,marker,contents,ice;
        public Transform hands,rightSleeve,leftSleeve;
        public Transform right,left;            // Middle of what each hand holds. The gloves are placed round them.
        public Transform[] gloves=new Transform[2]; // Detailed gloves, left then right.
        readonly GloveHand[] grasp=new GloveHand[2]; // Bends each of them. Made when first needed.
        int epoch;
        // The hands have their own place in the scene, because they also hold things on boats without rods.
        readonly List<GameObject> stowed=new List<GameObject>(); // What Shoals switched off, for Draw to switch on again.
        // On a boat without rods: only the feeding schools and their gulls.
        public void Shoals(Snapshot world,Ocean ocean,Camera eyes)
        {
            gameObject.SetActive(true);if(hands)hands.gameObject.SetActive(false);
            foreach(Transform part in transform) // Every frame, because a net that is put away switches rods on again.
                if(part.gameObject.activeSelf && System.Array.IndexOf(schools,part)<0){part.gameObject.SetActive(false);stowed.Add(part.gameObject);}
            DrawSchools(world.Fishing,ocean,eyes.transform.position);
        }
        public void Hide(){gameObject.SetActive(false);if(hands)hands.gameObject.SetActive(false);}

        public void Draw(Snapshot world,Sailor self,ShipView view,Ocean ocean,Camera eyes,bool winding)
        {
            if(!gameObject.activeSelf || epoch!=world.Epoch || stowed.Count>0)
            {
                foreach(var part in stowed)part.SetActive(true);
                stowed.Clear();
                foreach(var rig in rods) rig.playback=default;
                gameObject.SetActive(true);
                epoch=world.Epoch;
            }
            Transform hull=view.hull;
            DrawHands(world,self,view,eyes.transform);
            Fittings(world,hull);
            var state=world.Fishing;
            var h=state.Hold;
            DrawSchools(state,ocean,eyes.transform.position);
            for(int i=0;i<6;i++)
            {
                DrawRod(i,world,self,view,eyes,winding,ocean);
                bool stored=i<h.Slots;
                lids[i].gameObject.SetActive(stored);
                if(stored)
                    lids[i].SetPositionAndRotation(hull.TransformPoint(Deck.Pad(i).U()+Vector3.up*(i==seenSlots-1 ? .13f*Mathf.Clamp01(1-5*(Time.time-seatTime)):0)),hull.rotation);
            }
            marker.gameObject.SetActive(h.Carrier!=0 && h.Slots<6);
            if(marker.gameObject.activeSelf)
                marker.SetPositionAndRotation(hull.TransformPoint(Deck.Pad(h.Slots).U()+Vector3.up*.045f),hull.rotation);
            crate.gameObject.SetActive(h.Count>0);
            if(h.Count==0) return;
            Vector3 pos=IceStation.Tray.U();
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
            for(int k=0;k<4;k++)
            {
                bool lies=k<h.Count && h.Stage!=Pack.Closed;
                batch[k].gameObject.SetActive(lies);
                if(!lies)continue;
                var rear=batch[k].Find("Peduncle");
                Wear(near,batch[k],rear,rear.Find("Fork"),ref tubLook[k],Look(h.Pollock(k)));
            }
        }

        void DrawRod(int i,Snapshot world,Sailor self,ShipView view,Camera eyes,bool winding,Ocean ocean)
        {
            var rig=rods[i];
            var r=world.Fishing.At(i);
            var catchState=r;
            if(r.Handling) r=new Rod{Bait=r.Bait}; // empty rod parked at the socket
            int clock=world.Fishing.Hold.Clock;
            float time=clock*Motor.Dt;
            ulong me=self.Id;
            bool local=r.Owner!=0 && r.Owner==me;
            float pitch=local ? self.Pitch:world.Get(r.Owner).Pitch;
            var pose=rig.playback.Sample(r,i,clock,Time.deltaTime,local,winding,pitch);
            rig.LightScales(local ? rig.playback.ScaleLight:1);
            float age=rig.playback.Age;
            var hull=view.hull;
            var grip=rig.grip;
            var eye=eyes.transform;
            if(local)
            {
                FightFraming.Rig(pose,eyes.fieldOfView,eyes.aspect,r.Phase==RodPhase.Fighting,
                    out var gripPoint,out var gripRotation);
                grip.SetPositionAndRotation(eye.TransformPoint(gripPoint.U()),eye.rotation*gripRotation.U());
                right.SetPositionAndRotation(grip.position,grip.rotation);
                left.SetPositionAndRotation(grip.TransformPoint(pose.Left.U()),grip.rotation);
                // Fingers round the rod from above, thumb toward its tip. The other hand is on the crank's knob, which lies along X.
                Hold(1,right,ShipView.RodFingers(1,false),Vector3.forward,.03f,1,eye);
                Hold(0,left,ShipView.RodFingers(0,true),Vector3.right,.03f,.9f,eye);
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
                        var figure=view.Figure(j);
                        float high=figure?Mathf.Clamp(figure.Shoulder-.05f,1.02f,1.22f):1.22f; // Height of the right hand: below the face, and above the rail for the smallest body.
                        float low=(1.22f-high)/.2f;     // 0 for a tall body to 1 for the smallest, which holds the rod out to its side and nearer, clear of its face and the rail.
                        grip.position=body.TransformPoint(new Vector3(.11f+.13f*low,high,.42f-.04f*low));
                        view.HoldRod(j,grip.rotation,grip.TransformPoint(pose.Left.U()),grip.position);
                        break;
                    }
                }
            }
            rig.crank.localRotation=pose.Crank.U();
            rig.dragAngle=r.Phase==RodPhase.Fighting ?
                Mathf.Repeat(rig.dragAngle+rig.playback.Drag*Time.deltaTime*720,360):0;
            // The crank follows the hand. The spool slips independently on payout.
            rig.spool.localRotation=pose.Rotor.U()*Quaternion.AngleAxis(rig.dragAngle,Vector3.forward);
            for(int k=0;k<rig.blank.Length;k++) rig.blank[k].localRotation=pose.Joint(k).U();
            rig.trace.gameObject.SetActive(r.Fishing);
            bool baited=r.Phase==RodPhase.Waiting || r.Phase==RodPhase.Dip;
            rig.bob.gameObject.SetActive(baited);
            rig.leader.gameObject.SetActive(baited);
            rig.strip.gameObject.SetActive(baited && r.Bait==0);
            rig.jig.gameObject.SetActive(baited && r.Bait!=0);
            if(!baited) rig.fish.gameObject.SetActive(catchState.Fish!=0);
            var water=rig.playback.Point.U();
            var last=rig.blank.Length-1;
            var tip=rig.blank[last].TransformPoint(RodMotion.Eye(last).U());
            Vector3 point=water;
            // A fish on the hook knows what it is. One that only looks at the bait is of the school it came from.
            Wear(near,rig.fish,rig.rear,rig.fork,ref rig.look,Look(catchState.Fish!=0 ? catchState.Pollock:
                catchState.Source>=0 && Banks.Kind(world.Fishing.Centre(catchState.Source))==StockKind.Pollock));
            if(catchState.Handling)
            {
                DrawCatch(rig,catchState,i,view,world,eye,me,time);
            }
            else if(r.Fish!=0)
            {
                float lift=r.Phase==RodPhase.Alongside ? RodMotion.Ramp(age/.48f):0;
                // Point is the mouth position, including depth, in the host observation.
                var target=local ? eye.TransformPoint(new Vector3(-.205f+.04f*pose.Whip,.19f,1.04f)):
                    tip-Vector3.up*.72f;
                point=Vector3.Lerp(point,target,lift);
                var follow=rig.playback.Swim.U();
                var display=(local ? eye.rotation:grip.rotation)*Quaternion.Euler(-70-9*pose.Surface,0,-61-28*pose.Whip);
                rig.fish.SetPositionAndRotation(point,Quaternion.Slerp(follow,display,lift));
                rig.rear.localRotation=pose.Rear.U();
                rig.fork.localRotation=pose.Fin.U();
            }
            else if(baited)
            {
                var toward=r.Source<0 ? default:world.Fishing.Centre(r.Source)-r.Point;
                var bait=new BaitMotion(r,i,age,time,toward);
                float f=pose.Flight;
                point=Vector3.Lerp(tip-Vector3.up*.28f,water+bait.Float.U(),f)+Vector3.up*(2.1f*Mathf.Sin(f*Mathf.PI));
                rig.bob.SetPositionAndRotation(point,Quaternion.Euler(0,0,bait.Lean*Mathf.Rad2Deg));
                Vector3 end=point+(bait.Hook-bait.Float).U();
                rig.leader.SetPosition(0,point);
                rig.leader.SetPosition(1,end);
                (r.Bait==0 ? rig.strip:rig.jig).SetPositionAndRotation(end,Quaternion.Euler(
                    12*Mathf.Sin(time*5),r.Bait==0 ? 0:time*215,-10*bait.Tap));
                rig.fish.gameObject.SetActive(bait.Visitor);
                if(bait.Visitor)
                {
                    rig.fish.SetPositionAndRotation(water+bait.Fish.Mouth.U(),bait.Fish.Body.U());
                    rig.rear.localRotation=bait.Fish.Rear.U();
                    rig.fork.localRotation=bait.Fish.Fin.U();
                }
            }
            if(r.Fishing)
            {
                var arc=new LineArc(tip.N(),point.N(),rig.playback.Slack);
                for(int k=0;k<=LineArc.Steps;k++) rig.trace.SetPosition(k,arc.At(k).U());
            }
            Disturb(rig,water,time,ocean);
        }

        void DrawCatch(Rig rig,Rod r,int rail,ShipView view,Snapshot world,Transform eye,ulong me,float time)
        {
            var pose=new CatchPose(r,rail,time,r.Timer*Motor.Dt);
            var basis=view.hull;
            Vector3 centre=Vector3.zero;
            Quaternion body=pose.Body.U();
            if(r.Phase==RodPhase.Held)
            {
                if(r.Owner==me)
                {
                    basis=eye;
                    centre=new Vector3(0,-.155f,.516f)+CarryOffset(world,r.Owner)+FishGrip.Shift(r).U();
                    SettleGrip(rail,r,basis,ref centre,ref body);
                    right.SetPositionAndRotation(eye.TransformPoint(centre+new Vector3(.098f,-.019f,0)),eye.rotation*Quaternion.Euler(0,84,0));
                    left.SetPositionAndRotation(eye.TransformPoint(centre+new Vector3(-.083f,-.015f,0)),eye.rotation);
                    // Both palms under the fish, fingers up its far side.
                    Hold(1,right,Quaternion.Euler(0,-84,0)*new Vector3(0,.3f,1),Quaternion.Euler(0,-84,0)*Vector3.right,.05f,.4f,eye);
                    Hold(0,left,new Vector3(0,.3f,1),Vector3.left,.05f,.4f,eye);
                }
                else for(int j=0;j<6;j++)
                {
                    if(world.At(j).Id!=r.Owner) continue;
                    basis=view.sailors[j];
                    centre=new Vector3(0,1.23f,.49f)+CarryOffset(world,r.Owner)+FishGrip.Shift(r).U();
                    SettleGrip(rail,r,basis,ref centre,ref body);
                    view.ReachRod(j,basis.TransformPoint(centre-Vector3.right*.084f),basis.TransformPoint(centre+Vector3.right*.098f));
                    break;
                }
            }
            if(r.Phase==RodPhase.Thrown)
            {
                receipts[rail]=new Receipt{Fish=r.Fish,Next=r.Revision+1,Epoch=epoch,
                    Incoming=true,Centre=r.Point.U(),Body=body};
                rig.fish.SetPositionAndRotation(pose.Mouth.U(),body);
            }
            else
            {
                Vector3 mouth=r.Phase==RodPhase.Held ? centre+body*(.19f*Vector3.forward):pose.Mouth.U();
                rig.fish.SetPositionAndRotation(basis.TransformPoint(mouth),basis.rotation*body);
            }
            rig.rear.localRotation=pose.Rear.U();
            rig.fork.localRotation=pose.Fin.U();
        }

        // Closes one of your own hands round at. side: 0 left, 1 right. forward, thumb: see GloveHand.Grasp, but in at's own frame.
        // depth, curl: how thick the held thing is and how far the fingers close round it. eye: camera.
        void Hold(int side,Transform at,Vector3 forward,Vector3 thumb,float depth,float curl,Transform eye)=>
            Hold(side,at,forward,thumb,depth,curl,eye,eye.TransformPoint(new Vector3(side*.64f-.32f,-.405f,.015f)));
        // The same with the elbow at a given place in the world.
        void Hold(int side,Transform at,Vector3 forward,Vector3 thumb,float depth,float curl,Transform eye,Vector3 elbow)
        {
            grasp[side]??=new GloveHand(gloves[side],side==1);
            var wrist=grasp[side].Grasp(at.position,at.TransformDirection(forward),at.TransformDirection(thumb),depth,curl,elbow);
            (side==0 ? leftSleeve:rightSleeve).SetPositionAndRotation(wrist,Quaternion.LookRotation(elbow-wrist,eye.up));
        }

        static void Disturb(Rig rig,Vector3 mouth,float time,Ocean ocean)
        {
            var burst=rig.playback.Splash;
            Vector3 centre=burst.Centre.U();
            // One decorative water projection for a live burst, never per droplet.
            if(burst.Foam.X>0 || burst.Wash.X>0)
                centre.y=ocean.DisplayHeight(burst.Centre)+.035f;
            var turn=Quaternion.Euler(0,-time*31,0);
            Effect(rig.foam,centre,turn,burst.Foam.U());
            Effect(rig.wash,centre,turn*Quaternion.Euler(0,80,0),burst.Wash.U());
            Effect(rig.spray,centre,turn,burst.Spray.U());
            Vector3 surface=mouth+Vector3.up*(rig.playback.Depth+.035f);
            Effect(rig.wake,surface,Quaternion.Euler(0,rig.fish.eulerAngles.y,0),
                new Vector3(.23f,.48f,.41f)*rig.playback.Wake);
        }

        static void Effect(Transform t,Vector3 position,Quaternion rotation,Vector3 scale)
        {
            bool show=scale.sqrMagnitude>.0001f;
            t.gameObject.SetActive(show);
            if(!show) return;
            t.SetPositionAndRotation(position,rotation);
            t.localScale=scale;
        }
    }
}

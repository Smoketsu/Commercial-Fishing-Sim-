using UnityEngine;
using UnityEngine.Rendering.HighDefinition;
namespace Minnow
{
    public sealed class ShipView : MonoBehaviour
    {
        public FishView fish;
        public Transform hull,load,ring,wheel,line,tote;
        public Transform lever,hatch,iceLid;
        public MeshRenderer panel;
        public TextAsset lettering;
        public Transform[] sailors,warps,seams,crest;
        [Header("Modelled crew")]
        public CrewCloset closet;                                // Crew models, paints and wardrobe. Empty draws the box crew.
        CrewFigure[] figures;                                    // One per sailor, made at start.
        ulong[] looks;                                           // The look each one is wearing. 0 is that place's usual look.
        public Transform bilgeLevel;
        public Transform gear;                                   // Hidden holder of the detailed models that the net, line and catch views copy.
        [Header("Blue Heron")]
        public TextAsset heronMesh;                              // The B3 model bundle.
        public Material heronPaint,heronGlass,heronDials;        // Same materials as the Blue Heron practice scene.
        public GameObject dryHold,dryView;                       // Sheets that hide the sea: over the hold, and across the camera below deck.
        Minnow.Heron.HeronView heron;                            // Built the first time she sails. Kept until the scene ends.
        Renderer[] small;                                        // Tin Minnow's own parts, hidden while the Heron sails.
        Light[] smallLamps;                                      // Tin Minnow's cabin light.
        Vector3 lampPlace;                                       // Where Tin Minnow's deck light hangs.
        float lampRange;                                         // And how far it reaches, metres.
        // Copies a detailed model from the holder. name: model name. parent: what it moves with.
        // at: where its base goes. yaw: turn about the vertical, degrees.
        internal Transform AddGear(string name,Transform parent,Vector3 at,float yaw=0)
        {
            var source=gear?gear.Find(name):null;                // Missing when the scene was generated before these models.
            if(!source)
            {
                Debug.LogWarning("No "+name+" in this scene. Generate Sea Trial again.");
                return null;
            }
            var copy=Instantiate(source,parent,false);
            copy.name=name;
            copy.localPosition=at;
            copy.localRotation=Quaternion.Euler(0,yaw,0);
            return copy;
        }
        // Draws the boat that Deck says is sailing. sea: the drawn water, for the net ring.
        public void Fit(Ocean sea)
        {
            bool big=Deck.Big;
            if(big)
            {
                if(heron==null)
                {
                    heron=new Minnow.Heron.HeronView(null,heronMesh,heronPaint,heronGlass,heronDials,hull);
                    heron.SeaLevel=p=>sea.DisplayHeight(p.N());
                    lampPlace=workLight.transform.localPosition;lampRange=workLight.range;
                }
                bool Shared(Transform t)
                {
                    // Used aboard both boats, or already placed for the Heron.
                    foreach(var seam in seams)if(t.IsChildOf(seam))return true;
                    if(t.IsChildOf(bilgeLevel) || t.IsChildOf(ring) || t.IsChildOf(tote) || t.IsChildOf(heron.Deck.parent))return true;
                    for(;t && t!=hull;t=t.parent)if(t.name.StartsWith("Engineering") || t.name=="Wet treads" || dryHold && t==dryHold.transform)return true;
                    return false;
                }
                small=System.Array.FindAll(hull.GetComponentsInChildren<Renderer>(true),r=>!Shared(r.transform));
                smallLamps=System.Array.FindAll(hull.GetComponentsInChildren<Light>(true),l=>l!=workLight && !Shared(l.transform));
            }
            // Some of these are switched on and off by other scripts, so hide them without touching "enabled".
            if(small!=null)foreach(var part in small)if(part)part.forceRenderingOff=big;
            if(smallLamps!=null)foreach(var lamp in smallLamps)if(lamp)lamp.enabled=!big;
            heron?.Deck.parent.gameObject.SetActive(big);
            if(dryHold)dryHold.SetActive(big);
            if(dryView && !big)dryView.SetActive(false);
            for(int i=0;i<2;i++)seams[i].localPosition=Danger.Seam(i+1).U();
            bilgeLevel.localScale=big?new Vector3(4,.018f,12.2f):new Vector3(.99f,.018f,.94f);
            if(heron!=null)
            {
                workLight.transform.localPosition=big?new Vector3(0,3.5f,3.1f):lampPlace;
                workLight.range=big?17:lampRange;
            }
        }
        // w: the working deck, or null before the first packet. world, self: what this screen draws now.
        // me: this player. below: the camera is in the hold. outside: the camera is off the boat.
        public void ShowHeron(Minnow.Heron.HeronWatch w,Snapshot world,Sailor self,ulong me,bool below,bool outside,Ocean sea)
        {
            if(heron==null)return;
            if(dryView && dryView.activeSelf!=below)dryView.SetActive(below);
            if(w==null)return;
            int seat=-1; // This player's crew slot.
            for(int i=0;i<6;i++)
            {
                var s=world.At(i);
                if(s.Id==me && me!=0){seat=i;s=self;}
                // Draw crates in the arms that this frame shows. The host copies the true positions back every tick.
                var h=w.Crew[i];
                h.Active=s.Id!=0 && s.Mode==Mode.Deck;
                h.Pos=s.Pos+System.Numerics.Vector3.UnitZ*HeronHull.Mid;h.Yaw=s.Yaw;h.Duck=s.Duck!=0;
            }
            w.Heading=world.Hull.Heading;
            heron.Draw(w,seat,self.Yaw,self.Pitch,outside);
        }
        [Range(0,1.5f),Tooltip("Tin Minnow wheel and gauge lighting in low light. Set to zero to compare.")]
        public float helmDimmer=1;
        public float HelmLevel {get;private set;}
        Light helmSpot;

        // Only Sea Trial supplies weather here. Bell Bank owns its own night return.
        public void LightHelm(Ocean sea)
        {
            float lux=sea && sea.sun ? sea.sun.intensity : 72000;
            float ev=12.6f;
            if(lux<30000 && sea && sea.sky && sea.sky.profile &&
                sea.sky.profile.TryGet<Exposure>(out var lens) && lens.mode.value==ExposureMode.Fixed)
                ev=lens.fixedExposure.value;
            SetHelmLight(lux,ev);
        }

        public void SetHelmLight(float sunLux,float cameraEV)
        {
            // Fade in below the overcast preset. Compensate only for existing
            // exposure lift, without changing the volume or the exterior lights.
            float dim=Deck.Big ? 0:Mathf.SmoothStep(0,1,Mathf.InverseLerp(30000,1650,sunLux)); // The Heron has her own bridge lights.
            float level=dim*Mathf.Clamp(helmDimmer,0,1.5f)*Mathf.Pow(2,Mathf.Clamp(cameraEV-12.6f,-4,0));
            if(level==HelmLevel)return;
            HelmLevel=level;
            if(level<=0)
            {
                if(helmSpot)helmSpot.enabled=false;
                return;
            }
            if(!helmSpot)
            {
                var mount=new GameObject("Tin Minnow helm downlight").transform;
                mount.SetParent(hull,false);
                mount.localPosition=new Vector3(-.10f,2.10f,2.48f);
                mount.localRotation=Quaternion.LookRotation(wheel.localPosition-mount.localPosition);
                helmSpot=mount.gameObject.AddComponent<Light>();
                helmSpot.type=LightType.Spot;
                var hd=mount.GetComponent<HDAdditionalLightData>() ?? mount.gameObject.AddComponent<HDAdditionalLightData>();
                hd.volumetricDimmer=0;
                helmSpot.shadows=LightShadows.None;
                helmSpot.range=1.76f;
                helmSpot.spotAngle=72;
                helmSpot.innerSpotAngle=38;
                helmSpot.color=new Color(1,.76f,.49f);
            }
            helmSpot.intensity=4100*level;
            helmSpot.enabled=true;
        }

        void OnDisable()=>LightHelm(null);
        void OnDestroy()
        {
            if(helmSpot)Destroy(helmSpot.gameObject);
            heron?.Dispose();
            if(figures!=null)foreach(var figure in figures)if(figure)figure.Release(); // Places nobody took were never shown.
        }

        // port: she lies at the quay between trips. The stern line then keeps clear of the gangway.
        public void Mooring(bool tied,bool port=false)
        {
            for(int i=0;i<2;i++)
            {
                Transform rope=warps[i];
                rope.gameObject.SetActive(tied);
                if(!tied) continue;
                int end=i==0 ? -1:1;
                var post=Harbor.Berth.U()+new Vector3(-11.77f,1,port && end<0?-5.02f:end*14);
                // Use the nearest corner for each post, including stern-first arrivals.
                var local=hull.InverseTransformPoint(post);
                var corner=Deck.Big?new Vector3(3.35f,.97f,7):new Vector3(2,.72f,4.4f); // Tops of the side rails.
                var cleat=hull.TransformPoint(new Vector3(Mathf.Sign(local.x)*corner.x,corner.y,Mathf.Sign(local.z)*corner.z));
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
            if(!closet || !closet.wardrobe) return;
            figures=new CrewFigure[sailors.Length];looks=new ulong[sailors.Length];
            for(int i=0;i<sailors.Length;i++)
            {
                // The boxes still take every pose. The figure follows them.
                foreach(var box in sailors[i].GetComponentsInChildren<MeshRenderer>(true)) box.enabled=false;
                figures[i]=CrewFigure.Dress(sailors[i],closet,closet.Clothes.Worn(0,i));
            }
        }
        // Dresses the crew member in slot i as look, a number from CrewLook. Does nothing when they already wear it.
        public void Wear(int i,ulong look)
        {
            if(figures==null || looks[i]==look)return;
            figures[i].Remove();
            looks[i]=look;figures[i]=CrewFigure.Dress(sailors[i],closet,closet.Clothes.Worn(look,i));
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
            else if (world.Box.Owner==s.Id || world.Fishing.Busy(s.Id) || s.Hands==HandPose.Crate) armAngle=70;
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
            Figure(i)?.Feel(s,world.Box.Owner==s.Id || world.Fishing.Busy(s.Id));
        }
        // The modelled crew member in slot i, or null while the box crew is drawn.
        public CrewFigure Figure(int i)=>figures!=null && i<figures.Length ? figures[i]:null;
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
            LightHelm(null);
            hull.SetPositionAndRotation(new Vector3(0,Deck.Big?HeronHull.Float:.8f,0),Quaternion.identity);
            if(dryView)dryView.SetActive(false);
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

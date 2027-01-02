using System.Collections.Generic;
using System.Threading.Tasks;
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
        public Transform gear;                                   // Hidden holder of the detailed models that the net, line, catch and trawl views copy.
        [Header("Blue Heron")]
        public TextAsset heronMesh;                              // The B3 model bundle.
        public Texture2D heronSkin;                              // Her wear and decals. Null in older scenes, which unpack them from the bundle.
        public Material heronPaint,heronGlass,heronDials;        // Same materials as the Blue Heron practice scene.
        public GameObject dryHold,dryView;                       // Sheets that hide the sea: over the hold, and across the camera below deck.
        Task<Minnow.Heron.HeronBundle> heronShapes;              // Her model, being read on another thread since the menu. Null once she is built.
        Minnow.Heron.HeronView heron;                            // Built the first time she sails. Kept until the scene ends.
        [Header("Northbound")]
        public GameObject northbound;                            // Ship prefab from NorthboundWalkBuilder. Null when her model was never generated.
        NorthboundView crabber;                                  // Built the first time she sails. Kept until the scene ends.
        public Transform Crabber=>crabber?.Root;                 // The Northbound, in deck metres. Null before she is built.
        public void PressRave(bool on)=>crabber?.PressRave(on);  // on: the rave's button is down.
        public List<Renderer> BridgeCharts=>crabber?.Charts;     // Chart screens on the Northbound's bridge. Null before she is built.
        Renderer[] small;                                        // Tin Minnow's own parts, hidden while a bigger boat sails.
        Light[] smallLamps;                                      // Tin Minnow's cabin light.
        Vector3 lampPlace;                                       // Where Tin Minnow's deck light hangs.
        float lampRange;                                         // And how far it reaches, metres.
        // Every detailed model the holder must have. BoatBuilder fills it from this list.
        public static readonly string[] GearNames={"NetWinchFrame","NetDrum","NetRoller","NetControlStand","NetLever","NetBoom",
            "PackingCod","PackingMackerel","PackingHerring","FlagBuoy","FlagBuoyWhite","CrabPot",
            "HaulerBrake","CraneStand","IntakePanel","CircBox","SortButtons","ReturnPipe","BreakerSet","HelmWheel","HelmDash","HelmThrottle","HelmClutch","HelmOverhead","RaveButton","ShipCrane","ShipHauler","ShipLanding","ShipRack","ShipPotLine","ShipPorthole","ShipDinette","ShipGalley","ShipChair","ShipSettee","ShipChartTable","ShipEngineEnd","BridgeLining","BridgeFloor","BridgeConsole","BridgeOutfit","BridgeGlow","BridgeGauges","EngineBoard","BilgeLines","NorthboundCabins","LooseGear",
            "NorthboundHull","NorthboundHullSigns","NorthboundHouse","NorthboundForedeck","NorthboundDeck","NorthboundFloors","NorthboundRails","NorthboundMast","NorthboundEngine","NorthboundStairs","NorthboundWells","NorthboundColdHold","NorthboundSigns",
            "LandingWell","HaulerStand","HaulerSheave","LineTub","LineWeight","FishBox","DeckPusher","FishHatch","LooseMackerel","LooseHerring",
            "HatchCover","TowHandle","LiveMackerel","JunkGnome","JunkDuck","JunkCrate","JunkBarrel","JunkBathtub","JunkSuitcase","JunkFlamingo","JunkDisco","JunkTrophy","JunkGlove","GrapnelHook",
            "TrollingRod","TrollingLure","SeaBoot","Underpants","BeerCan","Cigarette","DieBone","DieRed","IceMallet","IcePusher","PowerBoard","RepairPlate","RepairWrench","BilgePump","CatchBucket","TunaRod","Gaff","TailRope","JonahCrab","JonahCrabFar","JonahCrabEggs","TunaHarpoon",
            "LandedHalibut","LineCod","Porbeagle","CodEnd","TableCrab","TableFish","LooseShrimp","ScallopDredge","Scallop","DeckRock","FreeingPort","FilletKnife",
            "HeronHull","HeronHullSigns","HeronHold","HeronEngine","HeronSigns","HeronLiftSigns","HeronGateSigns","HeronRails","HeronRescue","HeronMast","HeronGantry","HeronNetGear","HeronWinchPower","HeronWheelhouse","HeronHelm","HeronLine","HeronCanopy","HeronControls","HeronPackTable","HeronLiftCase","HeronMark","HeronFenderOrange","HeronFenderYellow","QuayRopeCoil","BrailScoop","WorkGlove","HarbourSeal",
            "NetFloat","NetFloatYellow","PotTable","PotTableBed","PotStop","PotRam","PotMarker","PotBuoy","HookBlock","SignalLamp","CrabBasket","BaitTable","KingCrab","KingCrabFar","KingCrabEggs","WellLatch","ReturnHandle",
            "Squid","SquidFar","SquidLamp","SquidBasket","SquidJig","JigReel",
            "Puffin","PuffinFar","HerringGull","HerringGullFar","Eider","EiderFar","Gannet","GannetFar","BaldEagle","BaldEagleFar","ArcticTern","ArcticTernFar",
            "TuftedPuffin","TuftedPuffinFar","HornedPuffin","HornedPuffinFar","GlaucousWingedGull","GlaucousWingedGullFar","Kittiwake","KittiwakeFar","BlackBackedGull","BlackBackedGullFar","DoubleCrestedCormorant","PelagicCormorant",
            "LongTailedDuck","BlackScoter","Murre","KittlitzsMurrelet","DoubleCrestedCormorantFar","PelagicCormorantFar","LongTailedDuckFar","BlackScoterFar","MurreFar","KittlitzsMurreletFar","EmperorGoose","EmperorGooseFar",
            "Fulmar","FulmarFar","ManxShearwater","ManxShearwaterFar","Harlequin","HarlequinFar","Razorbill","RazorbillFar","BlackGuillemot","BlackGuillemotFar","GreatSkua","GreatSkuaFar",
            "CrestedAuklet","CrestedAukletFar","StellersEider","StellersEiderFar","MarbledMurrelet","MarbledMurreletFar","PigeonGuillemot","PigeonGuillemotFar"};
        // Names of the models this scene lacks, or null when it has them all. A scene generated before a model was added lacks it.
        public string MissingGear()
        {
            var missing=System.Array.FindAll(GearNames,name=>!gear || !gear.Find(name));
            return missing.Length==0?null:string.Join(", ",missing);
        }
        public readonly FishSights Sights=new FishSights(); // Fish the views have drawn in this frame.
        // Whether this scene has a detailed model. Views with simple shapes of their own ask first.
        internal bool HasGear(string name)=>gear && gear.Find(name);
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
        // Remembers Tin Minnow's deck light before a bigger boat moves it.
        void KeepLamp()
        {
            if(lampRange==0){lampPlace=workLight.transform.localPosition;lampRange=workLight.range;}
        }
        // Builds the Blue Heron's model. sea: the drawn water, for the net ring.
        void BuildHeron(Ocean sea)
        {
            if(heron!=null)return;
            bool detailed=MissingGear()==null;                   // An older scene lacks some models, so her plain fittings stay.
            heron=new Minnow.Heron.HeronView(null,heronShapes.Result,heronSkin,heronPaint,heronGlass,heronDials,hull,detailed);
            heron.SeaLevel=p=>sea.DisplayHeight(p.N());heron.AddGear=AddGear;heron.Fish=Sights;heron.Rod=fish.rods[0];
            heronShapes=null;
            if(detailed)Minnow.Heron.HeronFit.Place(AddGear,heron.Deck);
            heron.Deck.parent.gameObject.SetActive(false);       // Fit or Display places her first, then shows her.
            KeepLamp();
            if(dryHold)dryHold.transform.SetParent(heron.Deck.parent,false); // Follows her when she is on display.
        }
        // Lays the Blue Heron at the quay for viewing while the crew has another boat.
        // on: show her. idle: an empty working deck. below: the camera is in her hold.
        public void Display(bool on,Minnow.Heron.HeronWatch idle,bool below,Ocean sea)
        {
            if(Deck.Boat==Boat.BlueHeron || heron==null && !on)return;
            BuildHeron(sea);
            var root=heron.Deck.parent;
            if(root.gameObject.activeSelf!=on)
            {
                root.SetParent(on?null:hull,false);
                var at=Quayside.Display;
                root.SetLocalPositionAndRotation(on?at.Origin.U():Vector3.zero,on?at.Rotation.U():Quaternion.identity);
                root.gameObject.SetActive(on);
                if(dryHold)dryHold.SetActive(on);
            }
            if(dryView && (on || !Deck.Big) && dryView.activeSelf!=(on && below))dryView.SetActive(on && below);
            if(on)heron.Draw(idle,-1,0,0,false);
        }
        // Paints the name of the boat that sails on the one life ring that all of them share. Its own texture says Tin Minnow.
        void NameRing()
        {
            MaterialPropertyBlock paint=null; // The other boat's colour texture. Null leaves the ring's own.
            if(Deck.Big)
            {
                paint=new MaterialPropertyBlock();
                paint.SetTexture("_BaseColorMap",Resources.Load<Texture2D>("LifeRing/"+Deck.Boat));
            }
            foreach(var part in ring.GetComponentsInChildren<Renderer>(true))part.SetPropertyBlock(paint);
        }
        // Draws the boat that Deck says is sailing. sea: the drawn water, for the net ring.
        public void Fit(Ocean sea)
        {
            bool big=Deck.Big;
            if(big)
            {
                if(Deck.Boat==Boat.Northbound)
                {
                    KeepLamp();
                    crabber??=new NorthboundView(northbound,load.GetComponentInChildren<Renderer>(true).sharedMaterial,hull,this);
                }
                else
                {
                    BuildHeron(sea);
                    heron.Deck.parent.SetParent(hull,false); // She may have been on display.
                    heron.Deck.parent.SetLocalPositionAndRotation(Vector3.zero,Quaternion.identity);
                }
                bool Shared(Transform t)
                {
                    // Used aboard every boat, or part of another boat.
                    foreach(var seam in seams)if(t.IsChildOf(seam))return true;
                    if(floods && t.IsChildOf(floods.transform))return true; // Belong to whichever boat sails.
                    if(t.IsChildOf(bilgeLevel) || t.IsChildOf(ring) || t.IsChildOf(tote))return true;
                    if(gear && t.IsChildOf(gear))return true;    // The hidden originals. A copy made while they are hidden here could stay invisible.
                    if(heron!=null && t.IsChildOf(heron.Deck.parent) || crabber!=null && t.IsChildOf(crabber.Root))return true;
                    for(;t && t!=hull;t=t.parent)if(t.name.StartsWith("Engineering") || t.name=="Wet treads" || t.name=="Water skiing" || t.name=="Trailed lures" || t.name=="Beer, cigarettes and dice" || dryHold && t==dryHold.transform)return true;
                    return false;
                }
                small=System.Array.FindAll(hull.GetComponentsInChildren<Renderer>(true),r=>!Shared(r.transform));
                smallLamps=System.Array.FindAll(hull.GetComponentsInChildren<Light>(true),l=>l!=workLight && l!=helmSpot && !Shared(l.transform));
            }
            // Some of these are switched on and off by other scripts, so hide them without touching "enabled".
            if(small!=null)foreach(var part in small)if(part)part.forceRenderingOff=big;
            if(smallLamps!=null)foreach(var lamp in smallLamps)if(lamp)lamp.enabled=!big;
            heron?.Deck.parent.gameObject.SetActive(Deck.Boat==Boat.BlueHeron);
            crabber?.Root.gameObject.SetActive(Deck.Boat==Boat.Northbound);
            if(dryHold)dryHold.SetActive(Deck.Boat==Boat.BlueHeron); // The Northbound's prefab brings its own sheet.
            if(dryView && !big)dryView.SetActive(false);
            NameRing();
            for(int i=0;i<2;i++)seams[i].localPosition=Danger.Seam(i+1).U();
            bilgeLevel.localScale=Deck.Pick(new Vector3(.99f,.018f,.94f),new Vector3(4,.018f,12.2f),new Vector3(4.4f,.018f,8.4f));
            if(lampRange!=0)
            {
                workLight.transform.localPosition=Deck.Pick(lampPlace,new Vector3(0,3.5f,3.1f),new Vector3(.5f,6.6f,-1));
                workLight.range=Deck.Pick(lampRange,17,22);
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
                h.Active=s.Id!=0 && s.Mode==Mode.Deck;h.Engaged=s.Patch!=0 || !CrewRules.Available(s,world.Box.Owner,world.Line.User);
                h.Pos=s.Pos+System.Numerics.Vector3.UnitZ*HeronHull.Mid;h.Yaw=s.Yaw;h.Pitch=s.Pitch;h.Duck=s.Duck!=0;
            }
            w.Heading=world.Hull.Heading;
            heron.Draw(w,seat,self.Yaw,self.Pitch,outside);
            for(int i=0;i<6;i++) // Everybody's gloves on the grip bar of the pusher they hold. Whoever turns faster than it has a shoulder close to the bar, so that arm may be short.
            {
                var tool=heron.Pusher(w,i);
                if(tool)ReachRod(i,tool.TransformPoint(Minnow.Heron.TrawlView.Grip(-1)),tool.TransformPoint(Minnow.Heron.TrawlView.Grip(1)),.1f);
                var pole=heron.Pole(w,i);
                if(pole)HoldRod(i,pole.rotation,pole.TransformPoint(Minnow.Heron.PoleView.Grip(-1)),pole.TransformPoint(Minnow.Heron.PoleView.Grip(1)),-1); // Neither hand is on a crank.
                var h=w.Crew[i];
                if(h.Active && h.Box)Press(i,heron.Deck.TransformPoint(Minnow.Heron.HeronView.Crate(h,h.Yaw)),heron.Deck.rotation*Quaternion.Euler(0,h.Yaw,0),new Vector3(.245f,.09f,-.06f));
                var needle=heron.Needle(w,i); // The left glove round the handle of the needle that somebody mends with. Their own hidden body never clears its hands.
                if(needle && sailors[i].gameObject.activeInHierarchy)Hold(i,needle.TransformPoint(0,0,-.12f),needle.rotation*new Vector3(.5f,-.85f,0),needle.forward);
            }
        }
        // This player's own gloves on the crate, pusher or crab basket that ShowHeron or ShowNorthbound just drew. eye: camera.
        public void HoldLoad(Transform eye)
        {
            if(Deck.Boat==Boat.Northbound)
            {
                if(crabber!=null && crabber.Carrying)fish.HoldLoad(eye,crabber.Palm,crabber.Elbow,false);
                return;
            }
            if(Deck.Boat!=Boat.BlueHeron || heron==null || heron.Carried==Minnow.Heron.HeronView.Load.None)return;
            fish.HoldLoad(eye,heron.Hand,heron.Elbow,heron.Carried==Minnow.Heron.HeronView.Load.Pusher,heron.Carried==Minnow.Heron.HeronView.Load.Pole);
        }
        // The Northbound's version of ShowHeron. deck: her working deck, or null before the first packet.
        // smooth: deck came in a packet, so ease the pot between two of them.
        public void ShowNorthbound(NorthboundShip deck,bool smooth,Snapshot world,Sailor self,ulong me,bool below,Ocean sea,int seat,System.Numerics.Vector2? hand,System.Numerics.Vector2? chop,bool aim)
        {
            if(crabber==null)return;
            if(dryView && dryView.activeSelf!=below)dryView.SetActive(below);
            crabber.Openings.SetActive(below); // That sheet hides the sea in the whole view. These bring it back in her doors and windows.
            crabber.Dim(sea.RoomLight);
            crabber.Show(deck,smooth,world,self,me,sea,seat,hand,chop,aim);
            for(int i=0;deck!=null && i<NorthboundShip.Baskets;i++)
                if(deck.Live[i].Place==BasketPlace.Hands){var t=crabber.Basket(i);Press(deck.Live[i].Where,t.position,t.rotation*Quaternion.Euler(0,-90,0),new Vector3(.318f,.24f,-.02f));} // It is carried a quarter turn round.
            for(int i=0;deck!=null && i<6;i++)
                if(deck.Jar(i) && deck.Inside!=i){var s=world.At(i);Press(i,hull.TransformPoint(s.Pos.U()+Quaternion.Euler(0,s.Yaw,0)*new Vector3(0,1.12f,.46f)),hull.rotation*Quaternion.Euler(0,s.Yaw,0),new Vector3(.068f,0,0));} // A jar of bait, as BaitView draws it.
        }
        public Minnow.Pots.CrabHaulHost.Pose Pot=>crabber==null?default:crabber.Pose; // The pot at the Northbound's rail as drawn.
        public float HookClock=>crabber?.HookClock??0;                    // Trip clock that its bait hook is drawn at, ticks.
        public void Chop(int seat)=>crabber?.Strike(seat);                // This player's knife comes down at the bait bench.
        readonly LooseView[] loose=new LooseView[3];             // Things that slide and fall, by Deck.Boat. Made on first use. The Blue Heron's place stays empty.
        // Lets the mugs, plates and the like of the boat that sails slide with her. frame: the boat as drawn, with her speeds. dt: seconds since the last frame.
        // tidy: put them all back instead. host: this game decides where they go. Otherwise ReadLoose does.
        // landed: told where one reaches the floor, deck metres, and whether it breaks.
        public void ShowLoose(Frame frame,float dt,bool tidy,bool host,System.Action<System.Numerics.Vector3,bool> landed)
        {
            int boat=(int)Deck.Boat;
            if(loose[boat]==null)
            {
                bool there=Deck.Boat==Boat.Northbound ? crabber!=null && HasGear("LooseGear"):Deck.Boat==Boat.TinMinnow && hull.Find("Coffee mug"); // An older scene lacks them.
                if(!there)return;
                loose[boat]=new LooseView(LooseProps.Aboard(Deck.Boat),Deck.Big?gear.Find("LooseGear"):null,Deck.Big?crabber.Root:hull);
            }
            if(tidy)loose[boat].Tidy();
            else loose[boat].Step(frame,dt,host,landed);
        }
        // Those of the boat that sails, or null.
        public LooseProps Loose=>loose[(int)Deck.Boat]?.Props;
        // Guest. data: from LooseProps.Write on the host.
        public void ReadLoose(byte[] data)=>loose[(int)Deck.Boat]?.Read(data);
        NorthboundDents heronDents;                          // Bends the Blue Heron's hull. Made at her first dent, null before that.
        // blows: every mark on the hull of the boat that sails, or null. The other boat's hull becomes whole again.
        public void ShowDents(HullBlows blows)
        {
            crabber?.Dents.Show(Deck.Boat==Boat.Northbound?blows:null);
            bool hers=Deck.Boat==Boat.BlueHeron && blows!=null && blows.Hits.Count>0;
            if(hers && heronDents==null && heron!=null && northbound)
                heronDents=new NorthboundDents(heron.Deck,NorthboundDents.ScarOf(northbound.transform),NorthboundDents.Heron,HeronHull.Mid);
            heronDents?.Show(hers?blows:null);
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
            float dim=Deck.Big ? 0:Mathf.SmoothStep(0,1,Mathf.InverseLerp(30000,1650,sunLux)); // The bigger boats have their own bridge lights.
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
            ClearFloods();
            foreach(var tube in tubes.Values)tube.Dispose();
            heronDents?.Dispose();heron?.Dispose();
            crabber?.Dispose();
            foreach(var set in loose)set?.Dispose();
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
                bool gangway=port && end<0;          // Then the stern line goes to a mooring post. The others go to the bollards.
                // at: middle of the loop, metres from the berth. eye: the loop's radius, the bollard's own there plus half the rope.
                var (at,eye)=gangway?(new Vector3(-11.76f,1.16f,-5.02f),.232f):Region.Now.Id switch
                {
                    RegionId.IceStrait=>(new Vector3(-12.44f,.99f,end*12.4f),.152f),   // IceBuilder's QuayBollard.
                    RegionId.WhiteShelf=>(new Vector3(-12.31f,1.01f,end*15.12f),.172f), // WhiteShelfArt.Bollard.
                    RegionId.NeedleSound=>(new Vector3(-12.45f,1.02f,end*15.4f),.2f), // NeedleArt.Bollard.
                    RegionId.TheSounding=>(new Vector3(-11.77f,.66f,end*14),0f),       // No bollard near the berth: the line goes down to the deck.
                    _=>(new Vector3(-11.76f,1.04f,end*14),.152f)                       // QuayBollard at Gull Inlet and Bell Bank, and the bollards of NoioLand.Berth.
                };
                var post=Harbor.Berth.U()+at;
                // Use the nearest corner for each post, including stern-first arrivals.
                var local=hull.InverseTransformPoint(post);
                // Where the line is made fast on her, hull metres: the Tin Minnow's horn cleats, the Blue Heron's bitts, the Northbound's side rails.
                var fast=local.z<0?Deck.Pick(new Vector3(2.25f,.65f,-5.02f),new Vector3(3.26f,.86f,-7.08f),new Vector3(4.55f,1.05f,-8.5f))
                    :Deck.Pick(new Vector3(2.34f,.82f,3.35f),new Vector3(3.03f,1.25f,5.42f),new Vector3(4.55f,1.05f,8.5f));
                // The Blue Heron's bitts stand in notches of her side. The line goes out through the notch before it turns to the post.
                Vector3? notch=null;
                Vector3 Side(float x,float y,float z)=>hull.TransformPoint(new Vector3(Mathf.Sign(local.x)*x,y,z)); // A point on the side that faces the post.
                if(Deck.Boat==Boat.BlueHeron)
                {
                    float z=local.z>=0?5.3f:gangway?-3.4f:-7.2f; // Middle of the notch. By the gangway the post is so near that the line leads forward.
                    // lead: how far out from the bitt the line turns, metres. Far enough past the side to keep 9 cm or more off the rail
                    // from anywhere in the berth, up to 10 degrees askew. By the gangway she always lies in one place, so the notch itself will do.
                    float lead=local.z>=0?.48f:gangway?.19f:.54f;
                    fast.z=z+(local.z<0 && gangway?-.07f:.07f);notch=Side(fast.x+lead,fast.y-.01f,z);
                }
                var cleat=Side(fast.x,fast.y,fast.z);
                Hang(rope,cleat,post,.035f*Vector3.Distance(post,cleat),eye,notch);
            }
        }
        readonly Dictionary<Transform,RopeTube> tubes=new Dictionary<Transform,RopeTube>(); // The round rope on each line's object.
        const int Span=14,Loop=14;                               // Points along a line, and round the loop at its end.
        readonly Vector3[] curve=new Vector3[Span+Loop];         // The line being drawn. Always this long, because its RopeTube is kept while the port changes.
        // Draws a rope from a to b. line: its object, which holds the material. sag: how far its middle hangs down, metres.
        // eye: radius of the loop laid round b, metres. 0 for none. over: a point the rope bends over right after a, or null.
        void Hang(Transform line,Vector3 a,Vector3 b,float sag,float eye=0,Vector3? over=null)
        {
            int first=over==null?0:1;                            // The point where the hanging part begins.
            curve[0]=a;a=over??a;
            int straight=eye>0?Span:curve.Length;                // Points before the loop. Without one the line takes them all.
            if(eye>0)
            {
                var to=Vector3.ProjectOnPlane(a-b,Vector3.up);   // From the post to where the line comes from, level, metres.
                if(to.sqrMagnitude<1e-4f)to=Vector3.ProjectOnPlane(curve[0]-b,Vector3.up); // The bend hangs within 1 cm of straight over the post: go by where the line is made fast.
                var back=to.normalized;                          // From the post toward the boat.
                for(int i=0;i<Loop;i++)                          // Round the far side and back to where the line meets it, 2.5 radii out.
                    curve[Span+i]=i==Loop-1?b+back*(eye*2.5f):b+Quaternion.AngleAxis(Mathf.Lerp(66,294,i/(Loop-2f)),Vector3.up)*back*eye;
                b+=back*(eye*2.5f);
            }
            if(!tubes.TryGetValue(line,out var tube))
            {
                var box=line.GetComponent<MeshRenderer>();box.enabled=false; // The plain box from BoatBuilder.
                line.SetPositionAndRotation(Vector3.zero,Quaternion.identity);line.localScale=Vector3.one; // The points are in the world.
                tubes[line]=tube=new RopeTube(line,box.sharedMaterial,curve.Length);
            }
            for(int i=first;i<straight;i++)
            {
                float t=(i-first)/(straight-1f-first);
                curve[i]=Vector3.Lerp(a,b,t)+Vector3.down*(4*sag*t*(1-t));
            }
            tube.Draw(curve);
        }
        Transform cable;               // Anchor rope, a copy of a mooring line made on first use.
        float paid;                    // Share of it that is out, 0 to 1.
        void Cable(AnchorState anchor)
        {
            paid=anchor==AnchorState.Up?0:Mathf.MoveTowards(paid,1,Time.deltaTime);
            if(paid>0 && !cable)
            {
                cable=Instantiate(warps[0],warps[0].parent);
                foreach(Transform old in cable)Destroy(old.gameObject); // The copied mooring line's own rope.
            }
            if(!cable)return;
            cable.gameObject.SetActive(paid>0);
            if(paid==0)return;
            var bow=hull.TransformPoint(Deck.Pick(new Vector3(0,.95f,7.2f),new Vector3(0,1.43f,9.3f),new Vector3(0,NorthboundHull.Fore,16.6f)));
            var end=bow+(Vector3.ProjectOnPlane(hull.forward,Vector3.up).normalized*5+Vector3.down*8)*paid; // Well under water.
            Hang(cable,bow,end,.2f*paid);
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
        public Light workLight;                                  // The small glow at the deck light. DeckLight switches it and the floods.
        public bool NoFloods;                                    // Set by a scene with its own deck lights, such as Bell Bank's practice.
        GameObject floods;                                       // Deck lamps of the boat in floodsOf. Null until first lit.
        Boat floodsOf;                                           // Boat they were built for.
        bool floodsDim;                                          // Whether they were built to burn low.
        readonly System.Collections.Generic.List<Object> floodPaint=new System.Collections.Generic.List<Object>(); // Their materials.
        public bool DimDeck;                                     // The floods burn low. Set on squid nights: enough to walk by, and the squid lamps still make the difference.
        // Switches the deck light of the boat that sails.
        public void DeckLight(bool on)
        {
            workLight.enabled=on;
            heron?.DeckLamps(on && Deck.Boat==Boat.BlueHeron);
            if(floods && (floodsOf!=Deck.Boat || floodsDim!=DimDeck)){ClearFloods();floods=null;}
            if(on && !floods && !NoFloods){floods=Floodlight.Boat(hull,floodPaint,DimDeck?Floodlight.DimLux:Floodlight.DeckLux);floodsOf=Deck.Boat;floodsDim=DimDeck;}
            if(floods && floods.activeSelf!=on)floods.SetActive(on);
        }
        void ClearFloods()
        {
            if(floods)Destroy(floods);
            foreach(var paint in floodPaint)Destroy(paint);
            floodPaint.Clear();
        }
        readonly Transform[] shoulders=new Transform[12];
        readonly Transform[] gripCuffs=new Transform[12];
        readonly float[] reach=new float[6];

        void Awake()
        {
            if(heronMesh)
            {
                var bytes=heronMesh.bytes;bool detailed=MissingGear()==null; // Asked here, because another thread may not. detailed: as in BuildHeron.
                heronShapes=Task.Run(()=>new Minnow.Heron.HeronBundle(bytes,true,detailed)); // Every company needs her, at sea or on display.
            }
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

        // A copy of the box crew member in slot i, for someone who is not aboard. look: a number from CrewLook, 0 for that slot's usual look.
        public Transform Spare(int i,ulong look)
        {
            var copy=Instantiate(sailors[i],sailors[i].parent);
            // Back to standing, as BoatBuilder made them: the crew member copied may be in the middle of a stride.
            int boots=0,bibs=0;                                      // How many of each have been put back. The left one comes first.
            foreach(Transform part in copy)
            {
                if(part.name=="Boot")part.SetLocalPositionAndRotation(new Vector3(boots++==0 ? -.125f:.125f,.135f,.035f),Quaternion.identity);
                if(part.name=="Bib"){part.SetLocalPositionAndRotation(new Vector3(bibs++==0 ? -.125f:.125f,.47f,0),Quaternion.identity);part.localScale=new Vector3(.215f,.51f,.24f);}
                if(part.name.EndsWith(" shoulder")){part.localRotation=Quaternion.identity;part.localScale=Vector3.one;}
            }
            // The copied figure has none of its joints or paints, so it is replaced before it can draw.
            foreach(var old in copy.GetComponentsInChildren<CrewFigure>(true))DestroyImmediate(old.gameObject);
            if(figures!=null)CrewFigure.Dress(copy,closet,closet.Clothes.Worn(look,i));
            return copy;
        }

        // Rotate the visual body around its centre. These poses never drive the camera,
        // the motor footprint or the authoritative throw trajectory.
        void PoseCrew(int i,Sailor s,Snapshot world,Sailor self)
        {
            var model=sailors[i];
            var frame=world.Hull;
            var basis=s.Local ? hull.rotation : s.FromBow ? Quaternion.Euler(0,frame.Heading,0) : Quaternion.identity;
            Vector3 pos=s.World(frame).U();
            float yaw=s.Yaw, pitch=0, roll=0;
            float height=s.Duck==1 && !(s.Mode==Mode.Ski && Ski.Down(s)) ? 1.16f : Deck.Eye(heightTrial)+.15f;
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
            else if ((s.Mode==Mode.Air || s.Mode==Mode.Ashore) && s.Thrown!=0) // Ashore: slapped in port.
            {
                pitch=Mathf.Clamp(-s.Velocity.Y*8,-52,55);
                roll=32;armAngle=122;
            }
            else if (s.Mode==Mode.Stagger)
            {
                pitch=-17;armAngle=88;
            }
            else if (s.Mode==Mode.InPot)
            {
                // On the belly with the head to starboard, as the pot lies. The boots stick out of it, .95 m from the belt, and kick while they wriggle.
                float tilt=(float)Pot.Angle*Mathf.Rad2Deg;
                basis*=Quaternion.Euler(0,0,tilt);
                pos-=basis*Vector3.right*.95f;
                yaw=90;pitch=88+3*Mathf.Sin(Time.time*5+i);armAngle=150;
            }
            else if (s.Mode==Mode.Ski) SkiView.Pose(s,frame,out yaw,out pitch,out roll,out armAngle);
            else if (s.Holding) {armAngle=72;pitch=6;}
            else if (s.ShoveCooldown>19) armAngle=94;
            else if (s.Braced!=0) {pitch=9;armAngle=35;}
            else if (world.Box.Owner==s.Id || world.Fishing.Busy(s.Id) || s.Hands>=HandPose.Crate) armAngle=70;
            var upright=basis*Quaternion.Euler(0,yaw,0);
            var rotation=upright*Quaternion.Euler(pitch,0,roll);
            var middle=Vector3.up*(height*.5f);
            var offset=(upright*middle-rotation*middle);
            if (s.Mode==Mode.Ski && !Ski.Down(s)) offset=Vector3.zero; // Turns about the feet, which stay on the board.
            if (Ski.OnDuck(s) && !Ski.Down(s)) offset=rotation*Vector3.up*SkiView.Seat; // Sits on its back.
            if (s.Mode==Mode.InPot) offset=Vector3.zero; // Turns about the boots.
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
        // Somebody at the wheel for the late return, whoever is aboard. Slot 0 in its usual clothes, so every screen shows the same.
        // Returns that helmsman, for the legs. frame: the boat as drawn. Show and DressCrew give the slot back to its player on the next trip.
        public Sailor ShowSkipper(Frame frame)
        {
            Wear(0,0);
            sailors[0].gameObject.SetActive(true);
            // The id is nobody's, because 0 would count as the owner of the empty tote and raise the arms.
            var skipper=new Sailor{Id=ulong.MaxValue,Mode=Mode.Helm,Pos=Deck.Pilot};
            PoseCrew(0,skipper,new Snapshot{Hull=frame},default);
            return skipper;
        }
        // The modelled crew member in slot i, or null while the box crew is drawn.
        public CrewFigure Figure(int i)=>figures!=null && i<figures.Length ? figures[i]:null;
        // The placeholder crew have single-piece sleeves. Aim each one at the actual
        // grip after its animated pose is known. PoseCrew restores ordinary reach next frame.
        public void ReachRod(int index,Vector3 left,Vector3 right,float least=.55f)
        {
            Reach(index,0,left,least);Reach(index,1,right,least);
        }
        // Which way the fingers reach across a rod's crank knob (left) and round its grip (right), in the rod's own frame.
        // side: 0 left, 1 right. crank: it is on the crank's knob, not round the rod.
        public static Vector3 RodFingers(int side,bool crank)=>crank?new Vector3(0,-.35f,1):new Vector3(side==0?.35f:-.35f,-.85f,.35f);
        // Which way its thumb points: toward the rod from the knob, and toward the tip from the grip.
        public static Vector3 RodThumb(int side,bool crank)=>!crank?Vector3.forward:side==0?Vector3.right:Vector3.left;
        // Both hands on a rod: one on its crank knob, the other round its grip with the thumb toward the tip.
        // index: crew slot. rod: the way it points. left, right: middle of each hand, world metres. crank: the hand on the knob, 0 left, 1 right.
        public void HoldRod(int index,Quaternion rod,Vector3 left,Vector3 right,int crank=0)=>
            Hold(index,left,right,rod*RodFingers(0,crank==0),rod*RodFingers(1,crank==1),rod*RodThumb(0,crank==0),rod*RodThumb(1,crank==1));
        // Which way the fingers of a hand on a rope reach across it: down and a little inward. side: 0 left, 1 right. up: the boat's. way: along the rope, away from the body.
        public static Vector3 RopeFingers(int side,Vector3 up,Vector3 way)=>Vector3.ProjectOnPlane(-.9f*up+Vector3.Cross(up,way).normalized*(side==0?.35f:-.35f),way).normalized;
        // Both hands round a rope, thumbs along it. index: crew slot. left, right: middle of each hand, world metres. way: along the rope, away from them.
        public void HoldRope(int index,Vector3 left,Vector3 right,Vector3 way)=>
            Hold(index,left,right,RopeFingers(0,hull.up,way),RopeFingers(1,hull.up,way),way,way);
        // Both hands round something. index: crew slot. left, right: middle of each hand, world metres.
        // leftFingers, rightFingers: the way the fingers reach. leftThumb, rightThumb: the way the thumbs point. All in the world.
        public void Hold(int index,Vector3 left,Vector3 right,Vector3 leftFingers,Vector3 rightFingers,Vector3 leftThumb,Vector3 rightThumb)
        {
            ReachRod(index,left,right);                          // Aims the box crew's sleeves.
            var figure=Figure(index);
            if(!figure)return;
            figure.Grasp(0,left,leftFingers,leftThumb);figure.Grasp(1,right,rightFingers,rightThumb);
        }
        // The left hand alone round something. The parameters are those of the one above.
        public void Hold(int index,Vector3 left,Vector3 fingers,Vector3 thumb)
        {
            Reach(index,0,left);
            var figure=Figure(index);
            if(figure)figure.Grasp(0,left,fingers,thumb);
        }
        readonly ToteLook toteLook=new ToteLook();               // How the tote is drawn, from frame to frame.
        // Both palms flat on the sides of a crate, thumbs up. index: crew slot. middle: of the crate, world metres. facing: the way it is carried, in the world.
        // palm: from there to where the right palm touches it, metres: to the right, up and forward. The left one is its mirror image.
        public void Press(int index,Vector3 middle,Quaternion facing,Vector3 palm)
        {
            if(!sailors[index].gameObject.activeInHierarchy)return; // This player's own hidden body never clears its hands, and would stay busy after the crate is put down.
            Vector3 right=middle+facing*palm,left=middle+facing*new Vector3(-palm.x,palm.y,palm.z);
            ReachRod(index,left,right);                          // Aims the box crew's sleeves.
            var figure=Figure(index);
            if(!figure)return;
            Vector3 fingers=facing*new Vector3(0,-.3f,1),thumb=facing*new Vector3(0,1,.3f);
            figure.Press(0,left,fingers,thumb);figure.Press(1,right,fingers,thumb);
        }
        // One arm. side: 0 left, 1 right. point: what the glove holds, world metres. least: shortest the arm is drawn, as a share of its .56 m.
        public void Reach(int index,int side,Vector3 point,float least=.55f)
        {
            var arm=shoulders[2*index+side];
            if(!arm) return;
            Vector3 target=arm.parent.InverseTransformPoint(point)-arm.localPosition;
            arm.localRotation=Quaternion.FromToRotation(Vector3.down,target);
            arm.localScale=new Vector3(1,Mathf.Clamp(target.magnitude/.56f,least,1.4f),1);
        }
        public void Idle()=>Idle(new Vector3(0,Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float),0),Quaternion.identity);
        // An empty boat with nobody aboard. at, turn: where her hull lies.
        public void Idle(Vector3 at,Quaternion turn)
        {
            LightHelm(null);
            crabber?.Clear();toteLook.Clear();
            foreach(var set in loose)set?.Tidy(); // Never makes them: the scene is also built with this, and they would be saved in it.
            Display(false,null,false,null);
            hull.SetPositionAndRotation(at,turn);
            if(dryView)dryView.SetActive(false);
            Fittings(default,true);
            DeckLight(false);
            if (tote) tote.SetPositionAndRotation(hull.TransformPoint(Tote.Home.U()),hull.rotation);
            foreach (var t in sailors) t.gameObject.SetActive(false);
            load.gameObject.SetActive(false);
            Mooring(false);Cable(AnchorState.Up);
            line.gameObject.SetActive(false);
            ring.SetPositionAndRotation(hull.TransformPoint(Deck.Rack.U()),Quaternion.identity);
        }
        // self: this player as drawn. left: from Snapshot.Blend. facing: the way their hands with the tote face, degrees, if not the way they do.
        public void Show(Snapshot world,ulong me,bool showSelf,Sailor self,float left=0,float? facing=null)
        {
            var frame=world.Hull;
            hull.SetPositionAndRotation(frame.Origin.U(),frame.Rotation.U());
            load.gameObject.SetActive(world.Cargo!=0);
            load.localPosition=Deck.Cargo(world.Cargo).U();
            Fittings(world,false);Cable(world.Anchored);
            DeckLight((world.Lamp&Snapshot.LampLit)!=0);
            for(int i=0;i<sailors.Length;i++)
            {
                var s=world.At(i); var model=sailors[i];
                if(s.Id==me && s.Id!=0 && self.Mode==Mode.Ski)s=self; // Their own ride is ahead of the host's word, and so are its board and rope.
                bool visible=s.Id!=0 && s.Mode!=Mode.Ghost && (s.Id!=me || showSelf);
                model.gameObject.SetActive(visible);
                if (!visible) continue;
                PoseCrew(i,s,world,self);
            }
            if (tote)
            {
                var box=world.Box;
                // Local hands follow the camera's predicted feet. Everybody else sees host poses.
                if(facing.HasValue)self.Yaw=facing.Value;
                if (box.Owner==me && self.Mode==Mode.Deck)
                    box.Point=Tote.Hand(self,world.Cargo);
                int bearer=-1;                           // Crew slot of whoever carries it, or -1.
                for(int i=0;i<6 && box.Mode==ToteMode.Held;i++)if(box.Owner!=0 && world.At(i).Id==box.Owner)bearer=i;
                var s=bearer<0 ? default:box.Owner==me ? self:world.At(bearer);
                var figure=bearer<0 ? null:Figure(bearer);
                toteLook.Step(box,frame,s,box.Owner!=me || showSelf,figure ? figure.Shoulder:1.127f,world.Cargo,world.Epoch,left,Time.deltaTime); // 1.127: the middle body's shoulders, metres.
                if(bearer>=0)Press(bearer,toteLook.Middle.U(),toteLook.Turn.U(),toteLook.Palm.U());
                tote.SetPositionAndRotation(toteLook.Middle.U(),toteLook.Turn.U());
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

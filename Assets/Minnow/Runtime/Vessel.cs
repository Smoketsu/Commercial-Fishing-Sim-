using UnityEngine;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
namespace Minnow
{
    public static class SpaceMath
    {
        public static V N(this Vector3 v)=>new V(v.x,v.y,v.z);
        public static Vector3 U(this V v)=>new Vector3(v.X,v.Y,v.Z);
        public static Q N(this Quaternion q)=>new Q(q.x,q.y,q.z,q.w);
        public static Quaternion U(this Q q)=>new Quaternion(q.X,q.Y,q.Z,q.W);
    }

    // The physical root has no renderers. Everyone renders a separate matched hull/crew pose.
    public sealed class Vessel : MonoBehaviour
    {
        public HullSettings tuning;
        public Rigidbody body;
        public OceanSettings seaSettings;
        public bool StockDrive {get;set;}
        public float PropWet {get;private set;}=1;
        public SeaEncounter Encounter {get;}=new SeaEncounter();
        public Frame Pose => new Frame(body.position.N(),body.rotation.N(),body.linearVelocity.N(),
            body.angularVelocity.N(),body.worldCenterOfMass.N());
        public float Support {get;private set;}
        // The bigger boats, by Deck.Boat. Made on first use. Tin Minnow's own places stay empty.
        readonly HullSettings[] hulls=new HullSettings[3];   // Weight, draft and engine, from HeronHull and NorthboundHull.
        readonly OceanSettings[] wakes=new OceanSettings[3]; // Tin Minnow's sea settings with that boat's waterline, for the wake.
        readonly GameObject[] sides=new GameObject[3];       // Collision boxes. Only those of the boat being sailed are on.
        HullSettings Tuning=>Deck.Big ? hulls[(int)Deck.Boat]:tuning;
        public float FloatHeight=>Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float); // Deck above flat water at rest, metres.
        // Swaps weight, drive, wake and collision to the boat that Deck says is sailing. sea: the scene's water.
        public void Fit(Ocean sea)
        {
            int boat=(int)Deck.Boat;
            if(!smallSea)smallSea=seaSettings;
            if(Deck.Big && !hulls[boat])
            {
                var hull=hulls[boat]=ScriptableObject.CreateInstance<HullSettings>();
                hull.dryKg=Deck.Pick(0,HeronHull.DryKg,NorthboundHull.DryKg);hull.testLoadKg=0;hull.toteKg=tuning.toteKg;
                hull.bilgeKgPerPoint=tuning.bilgeKgPerPoint*hull.dryKg/tuning.dryKg; // Same share of her weight.
                hull.draft=Deck.Pick(0,HeronHull.Draft,NorthboundHull.Draft);
                hull.damping=Deck.Pick(0,HeronHull.Damping,NorthboundHull.Damping);
                hull.thrustNewtons=Deck.Pick(0,HeronHull.Thrust,NorthboundHull.Thrust);
                hull.rudderForce=Deck.Pick(0,HeronHull.RudderForce,NorthboundHull.RudderForce);
                var solid=sides[boat]=new GameObject(Deck.Boat+" collision"){layer=gameObject.layer};
                solid.transform.SetParent(transform,false);
                void Side(Vector3 centre,Vector3 size){var box=solid.AddComponent<BoxCollider>();box.center=centre;box.size=size;}
                if(Deck.Boat==Boat.BlueHeron)
                {
                    Side(new Vector3(0,-.8f,-1.5f),new Vector3(6.9f,3.4f,15));
                    Side(new Vector3(0,-.4f,7.6f),new Vector3(3.8f,3.4f,3.4f));
                }
                else
                {
                    Side(new Vector3(0,-1,-3.5f),new Vector3(9,4,27));
                    Side(new Vector3(0,-.4f,13),new Vector3(5,4.4f,6));
                }
            }
            if(Deck.Big && !wakes[boat] && smallSea)
            {
                var wake=wakes[boat]=Instantiate(smallSea);
                wake.stem=Deck.Pick(0,9.2f,16.6f);wake.transom=Deck.Pick(0,9,16.9f);
                wake.halfBeam=Deck.Pick(0,3.35f,4.4f);wake.propDepth=Deck.Pick(0,2.2f,2.9f);
                wake.lipForward=Deck.Pick(0,9.5f,16.8f);wake.lipHeight=Deck.Pick(0,1.43f,NorthboundHull.Fore);
            }
            foreach(var box in GetComponents<BoxCollider>())box.enabled=!Deck.Big;
            for(int i=0;i<sides.Length;i++)if(sides[i])sides[i].SetActive(i==boat);
            if(!sea || !seaSettings)return;
            seaSettings=sea.settings=Deck.Big ? wakes[boat]:smallSea;
        }
        OceanSettings smallSea;        // The settings asset the scene was built with.
        void OnDestroy()
        {
            foreach(var made in hulls)if(made)Destroy(made);
            foreach(var made in wakes)if(made)Destroy(made);
        }
        public void ResetAtSea(bool host)
        {
            if (!body.isKinematic) {body.linearVelocity=Vector3.zero;body.angularVelocity=Vector3.zero;}
            Encounter.Clear();
            PropWet=1;strikes.Clear();
            carried=false;body.useGravity=body.detectCollisions=true;
            body.isKinematic=!host;
            body.position=new Vector3(0,FloatHeight,0);body.rotation=Quaternion.identity;
            body.maxAngularVelocity=1.65f;
            body.angularDamping=.6f;
            Configure(0);
        }
        public System.Func<HullHit,bool> Struck; // Told about every contact with something solid. True when it left a dent. Set by SeaTrial.
        Frame before;                         // Pose and speed at the start of this physics step, before a contact changes them.
        // Dents of the last second: game time in seconds, and place in deck metres.
        readonly System.Collections.Generic.List<(float Time,V Place)> strikes=new System.Collections.Generic.List<(float Time,V Place)>();
        void OnCollisionEnter(Collision c)
        {
            if(Struck==null || body.isKinematic)return;
            var touch=c.GetContact(0);
            var other=c.rigidbody;            // Null for the shore, the pier and icebergs.
            var turn=Q.Conjugate(before.Rotation);
            V motion=(other?other.GetPointVelocity(touch.point).N():V.Zero)-before.At(touch.point.N()); // How it came at the hull, world axes.
            V outward=touch.normal.N();
            if(V.Dot(outward,motion)>0)outward=-outward;
            V at=before.Local(touch.point.N());
            at.Y=Mathf.Clamp(at.Y,-FloatHeight,.2f); // The boxes are taller than the contact. Ice and piers strike near the water.
            // One contact reaches both collision boxes, and a bounce soon follows close by. Count that as one hit.
            // Two places far apart are two, even in the same step.
            strikes.RemoveAll(s=>Time.fixedTime-s.Time>=1);
            if(strikes.Exists(s=>V.Distance(at,s.Place)<3))return;
            // Trial rule: the whole boat's weight counts, wherever she is struck.
            float mass=other && !other.isKinematic?Mathf.Min(other.mass,body.mass):body.mass;
            if(Struck(HullHit.From(at,V.Transform(motion,turn),V.Transform(outward,turn),mass)))strikes.Add((Time.fixedTime,at));
        }
        int lastSlot;
        int leftWater,rightWater;
        void Configure(int cargo,Bilge water=default)
        {
            var tuning=Tuning;
            lastSlot=cargo;
            float load=cargo==0 ? 0 : tuning.testLoadKg;
            leftWater=water.Left;rightWater=water.Right;
            body.mass=tuning.dryKg+load+water.Points*tuning.bilgeKgPerPoint;
            var centre=Hydro.Centre(tuning.dryKg,load,cargo);
            body.centerOfMass=Hydro.LoadedCentre(centre,tuning.dryKg+load,water,tuning.bilgeKgPerPoint).U();
            body.inertiaTensorRotation=Quaternion.identity;
            body.inertiaTensor=Deck.Pick(new Vector3(10.7f,11.9f,2.5f),HeronHull.Inertia.U(),NorthboundHull.Inertia.U())*body.mass;
        }

        // Horizontal spring and damping only. Leave buoyancy, pitch and roll live.
        public void HoldLines(V anchor)
        {
            var correction=(anchor-Fishery.Flat(body.position.N()))*3f-Fishery.Flat(body.linearVelocity.N())*4f;
            body.AddForce(correction.U()*body.mass);
            body.AddTorque(-Vector3.up*body.angularVelocity.y*body.mass*28);
        }

        bool carried; // The kraken has her in the air. Neither weight nor water moves her then, and she can't hit anything.
        // Instead of Drive while the kraken carries her: she is at this place and lies this way after the next physics step.
        // place: the deck's middle, world metres. turn: how she lies there.
        public void Carry(V place,Q turn)
        {
            if(!carried){carried=true;body.useGravity=body.detectCollisions=false;Encounter.Clear();}
            Support=0;PropWet=0;
            var centre=place.U()+turn.U()*body.centerOfMass; // Her centre of mass there. Unity's speeds are measured at it.
            body.linearVelocity=(centre-body.worldCenterOfMass)/Motor.Dt;
            (turn.U()*Quaternion.Inverse(body.rotation)).ToAngleAxis(out float angle,out var axis); // Degrees still to turn, and round what.
            if(angle>180)angle-=360; // The short way round.
            body.angularVelocity=Mathf.Abs(angle)<.001f?Vector3.zero:axis*(angle*Mathf.Deg2Rad/Motor.Dt);
        }
        public void Drive(Watch watch,ISea sea)
        {
            if(carried)
            {
                // Down in the sea again. The splash takes most of her speed.
                carried=false;body.useGravity=body.detectCollisions=true;
                var ahead=Vector3.ProjectOnPlane(body.linearVelocity,Vector3.up);
                body.linearVelocity=Vector3.ClampMagnitude(ahead,Kraken.Glide)+Vector3.down*Kraken.Splash;
                body.angularVelocity=Vector3.zero;
            }
            var tuning=Tuning;
            var water=watch.Risk.Water;
            if(watch.Cargo!=lastSlot || leftWater!=water.Left || rightWater!=water.Right)
                Configure(watch.Cargo,water);
            if(watch.Risk.HitNow)
            {
                var push=watch.Risk.FromEast==1 ? Vector3.left:Vector3.right;
                body.AddForceAtPosition(push*body.mass*.8f,body.worldCenterOfMass+Vector3.up*1.15f,ForceMode.Impulse);
            }
            var f=before=Pose;
            // A supported tote transmits its weight at the contact point or carrier's feet.
            // It is independent of the heavy ballast and stops loading the vessel in flight.
            if (watch.Box.OnHull && tuning.toteKg>0)
            {
                int person=watch.Box.Owner==0 ? -1 : watch.Find(watch.Box.Owner);
                var contact=person<0 ? watch.Box.Point : watch.Crew[person].Pos;
                body.AddForceAtPosition(Physics.gravity*tuning.toteKg,f.World(contact).U());
            }
            const float mackerelKg=NetHaul.MackerelGrams*.001f; // One rod-caught mackerel, kilograms.
            // Small prototype loads, applied at the ice station, carrier or latched pads.
            for(int n=0;n<6;n++)
            {
                var catchState=watch.Fishing.At(n);
                if(catchState.Phase==RodPhase.Held || (catchState.Phase==RodPhase.Loose && catchState.Point.Y<=.053f))
                    body.AddForceAtPosition(Physics.gravity*mackerelKg,f.World(catchState.Point).U());
            }
            var hold=watch.Fishing.Hold;
            for(int slot=0;slot<hold.Slots;slot++)
                body.AddForceAtPosition(Physics.gravity*(3f+hold.InSlot(slot)*mackerelKg),f.World(Deck.Pad(slot)).U());
            if(hold.Count>0)
            {
                int hand=hold.Carrier==0 ? -1:watch.Find(hold.Carrier);
                V point=hand<0 ? new V(-1.64f,.642f,-.35f) : watch.Crew[hand].Pos;
                // The net weighs its own fish, see NetHaul.Loads.
                float kg=(hold.Netted ? 0:hold.Count*mackerelKg)+(hold.Stage==Pack.Filling ? 1:3);
                body.AddForceAtPosition(Physics.gravity*kg,f.World(point).U());
            }
            // The Tin Minnow trial has no Heron transform. Apply commercial cargo once, using a
            // conservative centerline point for loose loads or slots outside the six physical pads.
            var ledger=SeaTrial.Active?.Ledger;
            if(ledger!=null && ledger.LoadGrams>0)
            {
                int looseGrams=ledger.LoadGrams;
                foreach(var batch in ledger.Freight)
                {
                    if(batch.Loose || batch.Slot>=6 || ledger.Trade.Capacity!=6)continue;
                    looseGrams-=batch.Grams;
                    body.AddForceAtPosition(Physics.gravity*(batch.Grams*.001f),f.World(Deck.Pad(5-batch.Slot)).U());
                }
                if(looseGrams>0)body.AddForceAtPosition(Physics.gravity*(looseGrams*.001f),f.World(V.Zero).U());
            }
            // Ice freezes to the boat in Ice Strait. Each lump pulls where it hangs, so ice on one side leans her.
            watch.IceLoads((at,kg)=>body.AddForceAtPosition(Physics.gravity*kg,f.World(at).U()));
            Support=0;
            var native=sea as Ocean;
            // SeaEncounter is measured for Tin Minnow's length. The bigger boats ride the swell without its extra slams.
            bool active=!Deck.Big && native && native.EncounterEnabled && seaSettings && !StockDrive;
            System.Func<V,float> bottom=watch.Bottom; // Depth of the water she is in.
            int misses=native?native.Misses:0,spikes=native?native.Spikes:0;
            for(int i=0;i<Hydro.Points;i++)
            {
                V p=f.World(Hydro.Sample(i));
                float surface=sea is Ocean adapter?adapter.Probe(i,p):sea.Height(p);
                if(active)Encounter.Read(i,surface);
                float lift=Hydro.Lift(surface-p.Y,f.At(p).Y,tuning.dryKg,tuning.draft,tuning.damping);
                body.AddForceAtPosition(Vector3.up*lift,p.U());
                Support+=lift;
                // In shallow water the bottom takes some of her weight and holds her.
                body.AddForceAtPosition((Shoals.Push(p,f.At(p),bottom)*(body.mass/Hydro.Points)).U(),p.U());
            }
            var forward=Vector3.ProjectOnPlane(body.rotation*Vector3.forward,Vector3.up).normalized;
            var right=Vector3.Cross(Vector3.up,forward);
            float surge=Vector3.Dot(body.linearVelocity,forward);
            float sway=Vector3.Dot(body.linearVelocity,right);
            float wet=Mathf.Clamp01(Support/(body.mass*6));
            float drive=1;
            if(seaSettings && !StockDrive)
            {
                V prop=f.World(new V(0,-seaSettings.propDepth,-seaSettings.transom));
                float surface=sea.Height(prop);
                // A missed query is not evidence of ventilation.
                if(!(sea is Ocean o) || o.LastValid)
                    PropWet=Mathf.MoveTowards(PropWet,Mathf.Clamp01((surface-prop.Y)/.32f),Motor.Dt*5);
                drive=Hydro.DriveFactor(watch.Throttle,surge,watch.Readings.Red!=0?0:seaSettings.launchBoost)*(.35f+.65f*PropWet);
            }
            if(active)
            {
                Encounter.Step(f,forward.N(),surge,wet,PropWet,native.Revision,
                    native.Misses==misses && native.Spikes==spikes && !watch.Risk.HitNow);
                if(Encounter.Slam>0)
                    body.AddForceAtPosition(Vector3.up*(body.mass*Encounter.Slam),
                        f.World(new V(Encounter.Arm,-1.48f,Hydro.Sample(10).Z)).U());
                body.AddForce(forward*(body.mass*Encounter.Surge));
                body.AddForceAtPosition(right*(body.mass*Encounter.Stern),
                    body.worldCenterOfMass-forward*4.75f);
            }
            else Encounter.Clear();
            float dragScale=Deck.Pick(1,HeronHull.DragScale,NorthboundHull.DragScale),arm=Deck.Pick(4.75f,HeronHull.SternArm,NorthboundHull.SternArm);
            if(watch.Ship!=null && watch.Ship.Plant.NetPhase!=0)
                body.AddForce(forward*(-surge*Mathf.Abs(surge)*HeronHull.NetDrag*body.mass));
            if(watch.Ship!=null)body.AddForceAtPosition(watch.Ship.Trawl.Hold.U(),f.World(Heron.HeronTrawl.Stern).U()); // A boulder has the dredge.
            float thrust=watch.Boost*watch.Throttle*tuning.thrustNewtons*wet*drive*(water.Slow ? .55f:1f);
            // Twice the drag speed gives half the original equilibrium speed at redline.
            if(watch.Readings.Red!=0) body.AddForce(forward*((Hydro.Drag(2*surge)-Hydro.Drag(surge))*dragScale*body.mass));
            body.AddForce(forward*(thrust+Hydro.Drag(surge)*dragScale*body.mass)
                -right*(sway*(1.3f+.4f*Mathf.Abs(sway))*body.mass));
            float flow=Hydro.RudderFlow(surge,watch.Throttle);
            body.AddForceAtPosition(-right*(watch.Rudder*flow*tuning.rudderForce*wet*Encounter.Rudder),
                body.worldCenterOfMass-forward*arm);
            body.AddTorque(-Vector3.up*body.angularVelocity.y*body.mass*Deck.Pick(6,HeronHull.YawDamping,NorthboundHull.YawDamping));
            if(watch.HardStop)body.AddForce((Hydro.Brake(body.linearVelocity.N())*(body.mass*wet)).U());
            if(watch.Anchored==AnchorState.Holding)HoldLines(watch.AnchorAt);
            // Bounded restoring moment for extreme crest hits.
            Vector3 up=body.rotation*Vector3.up;
            float heel=Vector3.Angle(up,Vector3.up);
            if (heel>23) body.AddTorque(Vector3.Cross(up,Vector3.up)*body.mass*Mathf.Min(50,(heel-23)*3));
        }
    }
}

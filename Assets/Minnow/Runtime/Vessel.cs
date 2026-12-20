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
        public void ResetAtSea(bool host)
        {
            if (!body.isKinematic) {body.linearVelocity=Vector3.zero;body.angularVelocity=Vector3.zero;}
            Encounter.Clear();
            PropWet=1;
            body.isKinematic=!host;
            body.position=new Vector3(0,.8f,0);body.rotation=Quaternion.identity;
            body.maxAngularVelocity=1.65f;
            body.angularDamping=.6f;
            Configure(0);
        }
        int lastSlot;
        int leftWater,rightWater;
        void Configure(int cargo,Bilge water=default)
        {
            lastSlot=cargo;
            float load=cargo==0 ? 0 : tuning.testLoadKg;
            leftWater=water.Left;rightWater=water.Right;
            body.mass=tuning.dryKg+load+water.Points*tuning.bilgeKgPerPoint;
            var centre=Hydro.Centre(tuning.dryKg,load,cargo);
            body.centerOfMass=Hydro.LoadedCentre(centre,tuning.dryKg+load,water,tuning.bilgeKgPerPoint).U();
            body.inertiaTensorRotation=Quaternion.identity;
            body.inertiaTensor=new Vector3(10.7f,11.9f,2.5f)*body.mass;
        }

        // Horizontal spring and damping only. Leave buoyancy, pitch and roll live.
        public void HoldLines(V anchor)
        {
            var correction=(anchor-Fishery.Flat(body.position.N()))*3f-Fishery.Flat(body.linearVelocity.N())*4f;
            body.AddForce(correction.U()*body.mass);
            body.AddTorque(-Vector3.up*body.angularVelocity.y*body.mass*28);
        }

        public void Drive(Watch watch,ISea sea)
        {
            var water=watch.Risk.Water;
            if(watch.Cargo!=lastSlot || leftWater!=water.Left || rightWater!=water.Right)
                Configure(watch.Cargo,water);
            if(watch.Risk.HitNow)
            {
                var push=watch.Risk.FromEast==1 ? Vector3.left:Vector3.right;
                body.AddForceAtPosition(push*body.mass*.8f,body.worldCenterOfMass+Vector3.up*1.15f,ForceMode.Impulse);
            }
            var f=Pose;
            // A supported tote transmits its weight at the contact point or carrier's feet.
            // It is independent of the heavy ballast and stops loading the vessel in flight.
            if (watch.Box.OnHull && tuning.toteKg>0)
            {
                int person=watch.Box.Owner==0 ? -1 : watch.Find(watch.Box.Owner);
                var contact=person<0 ? watch.Box.Point : watch.Crew[person].Pos;
                body.AddForceAtPosition(Physics.gravity*tuning.toteKg,f.World(contact).U());
            }
            // Small prototype loads, applied at the ice station, carrier or latched pads.
            for(int n=0;n<6;n++)
            {
                var catchState=watch.Fishing.At(n);
                if(catchState.Phase==RodPhase.Held || (catchState.Phase==RodPhase.Loose && catchState.Point.Y<=.053f))
                    body.AddForceAtPosition(Physics.gravity*.6f,f.World(catchState.Point).U());
            }
            var hold=watch.Fishing.Hold;
            for(int slot=0;slot<hold.Slots;slot++)
                body.AddForceAtPosition(Physics.gravity*(3f+hold.InSlot(slot)*.6f),f.World(Deck.Pad(slot)).U());
            if(hold.Count>0)
            {
                int hand=hold.Carrier==0 ? -1:watch.Find(hold.Carrier);
                V point=hand<0 ? new V(-1.64f,.642f,-.35f) : watch.Crew[hand].Pos;
                float kg=hold.Count*.6f+(hold.Stage==Pack.Filling ? 1:3);
                body.AddForceAtPosition(Physics.gravity*kg,f.World(point).U());
            }
#if MINNOW_COMMERCIAL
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
#endif
            Support=0;
            var native=sea as Ocean;
            bool active=native && native.EncounterEnabled && seaSettings && !StockDrive;
            int misses=native?native.Misses:0,spikes=native?native.Spikes:0;
            for(int i=0;i<Hydro.Points;i++)
            {
                V p=f.World(Hydro.Sample(i));
                float surface=sea is Ocean adapter?adapter.Probe(i,p):sea.Height(p);
                if(active)Encounter.Read(i,surface);
                float lift=Hydro.Lift(surface-p.Y,f.At(p).Y,tuning.dryKg,tuning.draft,tuning.damping);
                body.AddForceAtPosition(Vector3.up*lift,p.U());
                Support+=lift;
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
            float thrust=watch.Throttle*tuning.thrustNewtons*wet*drive*(water.Slow ? .55f:1f);
            // Twice the drag speed gives half the original equilibrium speed at redline.
            if(watch.Readings.Red!=0) body.AddForce(forward*((Hydro.Drag(2*surge)-Hydro.Drag(surge))*body.mass));
            body.AddForce(forward*(thrust+Hydro.Drag(surge)*body.mass)
                -right*(sway*(1.3f+.4f*Mathf.Abs(sway))*body.mass));
            float flow=surge+watch.Throttle*1.35f;
            body.AddForceAtPosition(-right*(watch.Rudder*flow*tuning.rudderForce*wet*Encounter.Rudder),
                body.worldCenterOfMass-forward*4.75f);
            body.AddTorque(-Vector3.up*body.angularVelocity.y*body.mass*6);
            // Bounded restoring moment for extreme crest hits.
            Vector3 up=body.rotation*Vector3.up;
            float heel=Vector3.Angle(up,Vector3.up);
            if (heel>23) body.AddTorque(Vector3.Cross(up,Vector3.up)*body.mass*Mathf.Min(50,(heel-23)*3));
        }
    }
}

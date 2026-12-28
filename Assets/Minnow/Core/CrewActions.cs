using System;
using V = System.Numerics.Vector3;

namespace Minnow
{
    public enum CrewAction : byte { Grab, Shove, Release, BreakFree, Throw }

    public static class CrewRules
    {
        public const byte LiftTicks=20;
        public const ushort ProtectionTicks=250;
        public static bool Available(Sailor s,ulong tote,ulong ring) =>
            s.Id!=0 && s.Mode==Mode.Deck && s.Partner==0 && s.Id!=tote && s.Id!=ring && s.Hands<HandPose.Crate;

        // A descending player beyond a rail or a stumbling deckhand can be caught.
        // A swimmer uses the life ring. Jumps over solid deck are never a rescue.
        public static bool Falling(Sailor s,Frame hull)
        {
            if (s.Mode==Mode.Stagger) return true;
            if (s.Mode!=Mode.Air) return false;
            V p=hull.Local(s.Pos);
            return !Deck.Supported(p) && p.Y>=-1.25f && p.Y<=.65f &&
                V.Dot(s.Velocity-hull.At(s.Pos),hull.Direction(V.UnitY))<=.1f;
        }

        // Shared by HUD and authority. Lower scores win, with rescues before pranks.
        public static float Score(Sailor actor,Sailor target,Frame hull,int cargo,bool pranks,bool shove)
        {
            if (target.Id==0 || target.Id==actor.Id || target.Partner!=0) return float.MaxValue;
            bool falling=Falling(target,hull), down=target.Mode==Mode.Down;
            if (shove && (falling || down || actor.ShoveCooldown>0)) return float.MaxValue;
            if (!falling && !down && (!pranks || target.Mode!=Mode.Deck || target.Protected>0 || target.Braced!=0))
                return float.MaxValue;
            V point=target.Local ? target.Pos : hull.Local(target.World(hull));
            V flat=point-actor.Pos; flat.Y=0;
            float d=flat.Length();
            float range=falling ? 1.95f : shove ? 1.34f : 1.6f;
            if (d>range) return float.MaxValue;
            float facing=d<.05f ? 1 : V.Dot(flat/d,Motor.Wish(new Command{Yaw=actor.Yaw,Z=1}));
            if (facing<(falling ? -.1f : .62f)) return float.MaxValue;
            V from=actor.Pos+V.UnitY*1.23f;
            V to=point+V.UnitY*(down ? .43f : 1.15f);
            // Catch over a low gunwale, never through a wheelhouse or solid fitting.
            if (falling) to.Y=MathF.Max(to.Y,1.12f);
            for (int j=1;j<20;j++)
                if (Deck.Blocked(V.Lerp(from,to,j/20f),.035f,cargo,.035f)) return float.MaxValue;
            return (falling ? 0 : down ? 4 : 8)+d+(1-facing)*.8f;
        }

        public static bool Rescue(Sailor s) => s.Mode==Mode.Air || s.Mode==Mode.Stagger || s.Mode==Mode.Down;

        // Keep a standing footprint available even while carrying under a low ceiling.
        public static V CarryPoint(Sailor carrier,int cargo,RailKit rig=RailKit.None)
        {
            V aim=Motor.Wish(new Command{Yaw=carrier.Yaw,Z=1});
            V result=carrier.Pos;
            for(int n=1;n<=10;n++)
            {
                var p=carrier.Pos+aim*(n*.082f);
                if (!Deck.Supported(p) || Deck.Blocked(p,1.78f,cargo) ||
                    Rigging.Blocked(rig,p,1.78f)) break;
                result=p;
            }
            return result;
        }
    }

    public sealed partial class Watch
    {
        public bool Pranks {get;private set;}=true;
        public void SetPranks(bool enabled)
        {
            Pranks=enabled;
            if (enabled) return;
            for(int i=0;i<Crew.Length;i++)
                if (Crew[i].Holding && Crew[i].Rescue==0) Unlink(Crew[i].Id);
        }

        // A gesture identifies one continuous press. A release sent before the
        // pickup acknowledgement may still end that grip, never a later one.
        // hull: the boat of the last Tick, where the crew stand now and where the next Tick starts from.
        public bool Interact(ulong actorId,CrewAction action,ulong targetId,int actorRevision,
            int targetRevision,int gesture,Frame hull)
        {
            int i=Find(actorId);
            if (actorId==0 || i<0) return false;
            ref Sailor actor=ref Crew[i];
            if (action==CrewAction.Release)
            {
                if (!actor.Holding || actor.Gesture!=gesture) return false;
                Unlink(actorId);return true;
            }
            if (actor.Revision!=actorRevision) return false;
            if (action==CrewAction.BreakFree)
            {
                if (actor.Mode!=Mode.Held || actor.Partner!=targetId) return false;
                Unlink(actorId);return true;
            }
            // A winch operator uses the same reliable Grab as the rest of the crew.
            // Even if the casualty has moved, stop the drum on this press. A missed
            // rescue must never become a standing grab or release a different owner.
            bool fromWinch=action==CrewAction.Grab && gesture>0 && NetRig?.Owner==actorId;
            if(fromWinch)NetRig.Leave(actorId);
            int j=Find(targetId);
            if (targetId==0 || i==j || j<0) return false;
            ref Sailor target=ref Crew[j];
            if (target.Revision!=targetRevision || (fromWinch && !CrewRules.Rescue(target))) return false;
            if (action==CrewAction.Throw)
            {
                if (!Pranks || !actor.Holding || actor.Partner!=targetId || actor.Gesture!=gesture ||
                    actor.Rescue!=0 || actor.Lift<CrewRules.LiftTicks || target.Mode!=Mode.Held) return false;
                // Lifted under a low ceiling, their head is inside it and they would hang there. Then they go from their carrier's feet.
                if (Deck.Blocked(target.Pos,1.78f,Cargo)) target.Pos=CrewRules.CarryPoint(actor,Cargo,Fitted);
                V launch=hull.World(target.Pos);
                V aim=Motor.Wish(new Command{Yaw=actor.Yaw,Z=1});
                float angle=Math.Clamp(26-actor.Pitch,8,62)*MathF.PI/180;
                V impulse=aim*(5.8f*MathF.Cos(angle))+V.UnitY*(1.5f+4.8f*MathF.Sin(angle));
                V speed=hull.At(launch)+hull.Direction(actor.Velocity+impulse);
                Unlink(actorId);
                target.Mode=Mode.Air; target.Thrown=1; target.Pos=launch;target.Velocity=speed;
                return true;
            }
            if (Fishing.Busy(actorId) || !CrewRules.Available(actor,Box.Owner,Line.User)) return false;
            if (action!=CrewAction.Grab && action!=CrewAction.Shove) return false;
            bool shove=action==CrewAction.Shove;
            if (gesture<=0 || BestTarget(i,hull,shove)!=j) return false;
            bool rescue=CrewRules.Rescue(target);
            if (Harpooning(actorId) && (shove || !rescue)) return false; // Both hands are full. Only somebody in trouble is worth dropping it for.
            NetRig?.Leave(targetId);
            FreeGear(targetId);
            if (Box.Owner==targetId) Box.Release(hull,V.Zero);
            if (Line.User==targetId) Line=default;
            actor.Revision++;
            if (shove)
            {
                actor.ShoveCooldown=36;
                target.Revision++;
                target.Mode=Mode.Stagger;target.Braced=target.Duck=0;
                target.Velocity=Motor.Wish(new Command{Yaw=actor.Yaw,Z=1})*4.65f;
                return true;
            }
            actor.Partner=targetId;actor.Lift=actor.MissingGrip=0;
            actor.Gesture=gesture;actor.Rescue=(byte)(rescue ? 1:0);
            actor.Velocity=V.Zero;
            target.Board(CrewRules.CarryPoint(actor,Cargo,Fitted));
            target.Mode=Mode.Held;target.Partner=actorId;target.Rescue=actor.Rescue;
            return true;
        }

        int BestTarget(int i,Frame hull,bool shove)
        {
            int best=-1;float score=float.MaxValue;
            for(int k=0;k<Crew.Length;k++)
            {
                float value=CrewRules.Score(Crew[i],Crew[k],hull,Cargo,Pranks,shove);
                if (value<score) {best=k;score=value;}
            }
            return best;
        }

        void Unlink(ulong id)
        {
            int i=Find(id);
            if (i<0 || Crew[i].Partner==0) return;
            int other=Find(Crew[i].Partner);
            ClearGrip(ref Crew[i]);
            if (other>=0 && Crew[other].Partner==id) ClearGrip(ref Crew[other]);
        }

        static void ClearGrip(ref Sailor s)
        {
            s.Partner=0; s.Gesture=0; s.Lift=s.MissingGrip=s.Rescue=0;
            s.Velocity=V.Zero;
            if (s.Mode==Mode.Held)
            {
                s.Board(new V(s.Pos.X,Deck.Floor(s.Pos),s.Pos.Z));
                s.Protected=CrewRules.ProtectionTicks;
            }
            else s.Revision++;
        }

        void FollowGrips(Command[] inputs)
        {
            for(int i=0;i<Crew.Length;i++)
            {
                ref Sailor a=ref Crew[i];
                if (!a.Holding) continue;
                int j=Find(a.Partner);
                if (inputs[i].Has(Buttons.Grip)) a.MissingGrip=0;
                else a.MissingGrip++;
                if (j<0 || Crew[j].Mode!=Mode.Held || Crew[j].Partner!=a.Id ||
                    a.Mode!=Mode.Deck || a.MissingGrip>=15)
                { Unlink(a.Id); continue; }
                ref Sailor b=ref Crew[j];
                if (a.Lift<CrewRules.LiftTicks) a.Lift++;
                b.Lift=a.Lift;
                b.Pos=CrewRules.CarryPoint(a,Cargo,Fitted)+V.UnitY*(a.Lift*.024f);
            }
        }
    }
}

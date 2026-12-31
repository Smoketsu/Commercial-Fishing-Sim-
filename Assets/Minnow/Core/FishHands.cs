using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum HandAction : byte { Raise, Lower, Wind, Release, Cancel, Equip, Return }
    public enum HandPose : byte { Idle, Ready, Wind, Follow, Receive, Cuff, Fumble,
        Crate /* Both arms round an iced crate on the Blue Heron. */,
        Pusher /* Deck pusher in both hands. From Crate on, the hands are too full for anything else. */,
        Gnome /* The garden gnome. */ }
    public enum FishImpact : byte { None, Metal, Gloves, Lid, Ice, Sea, Deck, Rim }

    public partial struct Fishery
    {
        // Six per-rail event counters with three low bits of material. Byte 6 is hinge travel.
        public byte Lid
        {
            get=>(byte)(Impacts>>48);
            set=>Impacts=(Impacts&0xffffffffffffUL)|((ulong)value<<48);
        }
        public byte Event(int n)=>(byte)(Impacts>>(n*8));
        internal void Sound(int n,FishImpact kind)
        {
            int shift=n*8;
            byte value=(byte)(((Event(n)+8)&248)|(int)kind);
            Impacts=(Impacts&~(255UL<<shift))|((ulong)value<<shift);
        }
    }

    public sealed partial class Watch
    {
        struct Gesture
        {
            public int Seq,Start,Version,GraceMask,PoseEnd;
        }
        readonly Gesture[] hand=new Gesture[6];
        readonly V[] deckMotion=new V[6],priorFeet=new V[6];
        readonly ulong[] pitcher=new ulong[6];
        byte previousLid;
        public const int ChargeTicks=35,GraceTicks=8;
        int Now=>Fishing.Hold.Clock;

        bool Free(int i,Frame hull)
        {
            var s=Crew[i];
            if(!EmptyHands(s) || Fishing.Busy(s.Id) || s.Patch!=0 ||
                (Line.State!=RingMode.Rack && Deck.Nearby(s.Pos,s.Mode,Cargo)==Fixture.Ring)) return false;
            for(int j=0;j<6;j++)
            {
                if(Fishing.At(j).Challenger==s.Id) return false;
                if(CrewRules.Rescue(Crew[j]) && CrewRules.Score(s,Crew[j],hull,Cargo,false,false)<float.MaxValue)
                    return false;
            }
            return true;
        }

        void CancelHands(int i)
        {
            hand[i]=new Gesture{Seq=hand[i].Seq};
            Crew[i].Hands=HandPose.Idle;
        }
        void Pose(int i,HandPose pose,int ticks)
        {
            CancelHands(i);
            Crew[i].Hands=pose;
            hand[i].PoseEnd=ticks==0 ? 0:Now+ticks;
        }

        // Reliable press/release edges. Charge derives from elapsed host ticks, aim from validated movement.
        public bool HandRequest(ulong id,HandAction action,int seq,int actor,int rail,int revision,int fish,Frame hull)
        {
            int i=Find(id);
            if(id==0 || i<0 || seq<=hand[i].Seq) return false;
            ref var g=ref hand[i];
            ref var s=ref Crew[i];
            g.Seq=seq;
            if(action==HandAction.Cancel)
            {
                if(s.Hands==HandPose.Ready || s.Hands==HandPose.Wind) CancelHands(i);
                return true;
            }
            if(s.Revision!=actor || !CrewRules.Available(s,Box.Owner,Line.User)) return false;
            if(action==HandAction.Wind || action==HandAction.Release)
            {
                if(rail<0 || rail>=6 || fish<=0 || Fishing.Hold.Carrier==id) return false;
                ref var rod=ref Rail(rail);
                if(rod.Owner!=id || rod.Phase!=RodPhase.Held || rod.Revision!=revision || rod.Fish!=fish) return false;
                if(action==HandAction.Wind)
                {
                    if(s.Hands==HandPose.Wind) return false;
                    Pose(i,HandPose.Wind,0);
                    g.Start=Now;g.Version=revision;
                    return true;
                }
                if(s.Hands!=HandPose.Wind || g.Version!=revision) return false;
                float charge=Math.Clamp((Now-g.Start)/(float)ChargeTicks,0,1);
                CancelHands(i);
                if(!Launch(ref rod,i,rail,charge,hull)) return false;
                Pose(i,HandPose.Follow,11);
                return true;
            }
            if(!Free(i,hull)) return false;
            if(action==HandAction.Raise && NetRig?.Owner==id) return false; // At the net winch the same button hauls. A guest's click can arrive before they know they have it.
            if(action==HandAction.Equip || action==HandAction.Return)
            {
                byte desired=(byte)(action==HandAction.Equip ? 1:0);
                if(!IceAccess.AtRack(s,Cargo) || s.Gloves==desired) return false;
                s.Gloves=desired;
                Pose(i,HandPose.Cuff,25);
                return true;
            }
            if(action==HandAction.Raise && (s.Hands!=HandPose.Ready || g.GraceMask!=0))
            {
                Pose(i,HandPose.Ready,0);
                return true;
            }
            if(action!=HandAction.Lower || s.Hands!=HandPose.Ready || g.GraceMask!=0) return false;
            CancelHands(i);
            if(s.Gloves==0) return true;
            for(int n=0;n<6;n++)
            {
                var r=Fishing.At(n);
                if(r.Phase!=RodPhase.Thrown || pitcher[n]==id) continue;
                V toward=hull.World(HandsAt(s))-r.Point;
                if(V.Dot(toward,deckSpeed[n]-hull.At(r.Point))>0) g.GraceMask|=1<<n;
            }
            if(g.GraceMask!=0) {s.Hands=HandPose.Ready;g.PoseEnd=Now+GraceTicks;}
            return true;
        }

        void UpdateHands(Command[] inputs,Frame hull)
        {
            for(int i=0;i<6;i++)
            {
                var s=Crew[i];
                if(s.Id==0 || s.Hands==HandPose.Idle) continue;
                var g=hand[i];
                bool stop=s.Mode!=Mode.Deck || s.Partner!=0 || s.Id==Line.User || s.Id==Box.Owner ||
                    (g.PoseEnd!=0 && Now>=g.PoseEnd);
                if(s.Hands==HandPose.Ready)
                    stop|=!Free(i,hull) || inputs[i].Has(Buttons.Work) || inputs[i].Has(Buttons.Grip);
                if(s.Hands==HandPose.Wind)
                {
                    var r=Fishing.At(Fishing.Owned(s.Id));
                    stop|=r.Phase!=RodPhase.Held || r.Revision!=g.Version;
                }
                if(stop) CancelHands(i);
            }
        }
    }
}

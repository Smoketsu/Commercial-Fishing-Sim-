using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class Watch
    {
        public Fishery Fishing;
        int serial;
        ref Rod Rail(int n)
        {
            switch(n)
            {
                case 0:return ref Fishing.A; case 1:return ref Fishing.B; case 2:return ref Fishing.C;
                case 3:return ref Fishing.D; case 4:return ref Fishing.E; case 5:return ref Fishing.F;
                default:throw new ArgumentOutOfRangeException(nameof(n));
            }
        }
        void ResetFishing()
        {
            for(int i=0;i<6;i++) {ref Rod r=ref Rail(i); r=new Rod{Revision=r.Revision+1};}
            Fishing.Hold=new CatchHold{Revision=Fishing.Hold.Revision+1};
        }
        void FreeGear(ulong id)
        {
            if(id==0) return;
            for(int i=0;i<6;i++)
            {
                ref Rod r=ref Rail(i);
                if(r.Owner==id) r.Give(0);
                else if(r.Challenger==id) r.Give(r.Owner);
            }
            if(Fishing.Hold.Carrier==id) {Fishing.Hold.Carrier=0;Fishing.Hold.Revision++;}
        }
        bool CanTake(int i,int n)=>i>=0 && CrewRules.Available(Crew[i],Box.Owner,Line.User) &&
            !Fishing.Busy(Crew[i].Id) && Fishery.Reach(Crew[i].Pos,n);

        // Reliable intents carry only a rail and the version the sender saw.
        // Positions, contents, timers, payout and the receiving player are all host state.
        public bool FishRequest(ulong id,FishAction action,int n,int revision,Frame hull)
        {
            int i=Find(id);
            if(i<0 || !CrewRules.Available(Crew[i],Box.Owner,Line.User)) return false;
            var s=Crew[i];
            if(n==-1) return PackRequest(s,action,revision);
            if(n<0 || n>=6 || Fishing.Hold.Carrier==id || !Fishery.Reach(s.Pos,n)) return false;
            ref Rod r=ref Rail(n);
            if(r.Revision!=revision) return false;
            if(action==FishAction.Take)
            {
                if(!CanTake(i,n) || r.Challenger!=0) return false;
                for(int k=0;k<6;k++) if(Fishing.At(k).Challenger==id) return false;
                if(r.Owner==0) r.Give(id);
                else {r.Challenger=id;r.Tug=75;r.Revision++;}
                return true;
            }
            if(r.Owner!=id) return false;
            switch(action)
            {
                case FishAction.Accept:
                    if(r.Challenger==0 || s.Braced!=0 || !CanTake(Find(r.Challenger),n)) return false;
                    r.Give(r.Challenger);return true;
                case FishAction.Rack:r.Give(0);return true;
                case FishAction.Cut:if(!r.Fishing) return false;r.Clear();return true;
                case FishAction.Bait:
                    if(r.Fishing) return false;
                    r.Bait^=1; r.Revision++;return true;
                case FishAction.Cast:
                    if(r.Fishing || !Fishery.Outward(s,n) || Fishing.Hold.Slots==6) return false;
                    r.Clear(RodPhase.Waiting);
                    r.Point=Fishery.CastPoint(s,n,hull);
                    r.Payout=V.Distance(r.Point,Fishery.Flat(hull.World(Deck.Socket(n))));
                    r.Timer=(ushort)((r.Bait==0 ? 150:95)+n*4);
                    return true;
                case FishAction.Strike:
                    if(r.Phase==RodPhase.Waiting) {r.Clear(RodPhase.Missed);return true;}
                    if(r.Phase!=RodPhase.Dip) return false;
                    r.Fish=++serial; r.Phase=RodPhase.Fighting;
                    r.Timer=0; r.Tension=.26f; r.Revision++;return true;
                case FishAction.Lift:
                    if(r.Phase!=RodPhase.Alongside || !Fishing.Hold.Room) return false;
                    Fishing.Hold.Land();r.Clear();return true;
                default:return false;
            }
        }

        bool PackRequest(Sailor s,FishAction action,int revision)
        {
            ref CatchHold h=ref Fishing.Hold;
            if(h.Revision!=revision || h.Count==0 || Fishing.Owned(s.Id)>=0) return false;
            if(h.Carrier!=0)
            {
                if(h.Carrier!=s.Id) return false;
                if(action==FishAction.Return) {h.Carrier=0;h.Revision++;return true;}
                if(action!=FishAction.Stow || !Fishery.AtPad(s.Pos,h.Slots)) return false;
                h.Latch();return true;
            }
            if(!Fishery.AtIce(s.Pos)) return false;
            if(action==FishAction.Ice && IceOpen && h.Stage==Pack.Filling)
            {
                h.FrozenCents=h.CurrentCents;h.Stage=Pack.Iced;
            }
            else if(action==FishAction.Seal && h.Stage==Pack.Iced) h.Stage=Pack.Closed;
            else if(action==FishAction.Carry && h.Stage==Pack.Closed) h.Carrier=s.Id;
            else return false;
            h.Revision++;return true;
        }

        void StepFishing(Command[] inputs,Frame hull,ISea sea)
        {
            Fishing.Hold.Clock++;
            int carrier=Find(Fishing.Hold.Carrier);
            if(Fishing.Hold.Carrier!=0 && (carrier<0 || Crew[carrier].Mode!=Mode.Deck)) FreeGear(Fishing.Hold.Carrier);
            for(int n=0;n<6;n++)
            {
                ref Rod r=ref Rail(n);
                if(r.Owner==0 && !r.Fishing) continue;
                int i=r.Owner==0 ? -1 : Find(r.Owner);
                if(r.Owner!=0 && (i<0 || Crew[i].Mode!=Mode.Deck || !Fishery.Reach(Crew[i].Pos,n)))
                {
                    r.Give(0); i=-1;
                }
                if(r.Challenger!=0)
                {
                    if(!CanTake(Find(r.Challenger),n) || Crew[i].Braced!=0) r.Give(r.Owner);
                    else if(--r.Tug==0) r.Give(Pranks ? r.Challenger : r.Owner);
                    i=Find(r.Owner);
                }
                if(!r.Fishing) continue;
                V socket=hull.World(Deck.Socket(n));
                V delta=Fishery.Flat(r.Point-socket);
                float range=delta.Length();
                if(range>30) {r.Clear(RodPhase.Broken);continue;}
                if(r.Phase==RodPhase.Waiting || r.Phase==RodPhase.Dip)
                {
                    r.Payout=range;
                    if(--r.Timer==0)
                    {
                        if(r.Phase==RodPhase.Dip) r.Clear(RodPhase.Missed);
                        else if(!Fishing.OnSchool(r.Point)) r.Clear(RodPhase.EmptyWater);
                        else {r.Phase=RodPhase.Dip;r.Timer=(ushort)(r.Bait==0 ? 165:105);r.Revision++;}
                    }
                }
                else if(r.Phase==RodPhase.Fighting)
                {
                    var cmd=i<0 ? default:inputs[i];
                    bool ease=cmd.Has(Buttons.Ease),reel=cmd.Has(Buttons.Reel) && !ease;
                    float pull=Math.Clamp((range-r.Payout)/Motor.Dt,-3,6);
                    // Running away from the hook loads the line. Reel through a surge and it parts.
                    float stress=r.Surge ? (reel ? .72f : ease ? -.32f : .12f) :
                        (reel ? .12f : -.44f);
                    r.Tension=MathF.Max(.06f,r.Tension+Motor.Dt*(stress+.13f*pull));
                    if(r.Tension>=1) {r.Clear(RodPhase.Broken);continue;}
                    float change=(reel ? -2.2f : ease ? .92f : 0)+(r.Surge ? .75f : 0);
                    r.Payout=Math.Clamp(range+change*Motor.Dt,.8f,31f);
                    if(range>.001f) r.Point=Fishery.Flat(socket)+delta*(r.Payout/range);
                    r.Timer++;
                    if(r.Payout<=1.35f) {r.Phase=RodPhase.Alongside;r.Tension=0;r.Revision++;}
                }
                if(r.Phase==RodPhase.Alongside)
                    r.Point=hull.World(Deck.Socket(n)+new V(n<3 ? -.92f:.92f,0,0));
                r.Point.Y=sea.Height(r.Point);
            }
        }
    }
}

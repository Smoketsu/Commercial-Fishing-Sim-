using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class Watch
    {
        public Fishery Fishing;
        int serial;
        public Population Grounds {get;private set;}
        readonly long[] claimsByRail=new long[6];
        readonly int[] sourceId=new int[6];
        public void EnableGrounds(int seed)
        {
            Mate=new Navigator();
            Grounds=new Population(seed);
            StockBottom(seed);
            Grounds.Project(ref Fishing,Harbor.Berth);
        }
        // Written in Grounds.cs. Tools/Operations builds with an older Grounds.cs, where this call drops out.
        partial void StockBottom(int seed);
        partial void PollockFight(ref Rod r,int n,Frame hull,Command cmd,ISea sea,int lightTouch,float crank,ref bool done);
        void ReleaseFish(int n)
        {
            if(claimsByRail[n]!=0)Grounds.Close(claimsByRail[n],false);
            claimsByRail[n]=0;
        }
        void Miss(int n,int slot)
        {
            if(Grounds==null)Fishing.Disturb(slot,false);
            else if(claimsByRail[n]!=0)ReleaseFish(n);
            else if(sourceId[n]>0)Grounds.Groups[sourceId[n]].Alarm=.2f;
        }
        readonly FightState[] fights=new FightState[6];
        public FightState FightAt(int rail)=>fights[rail];
        public void StartTrip(int seed)
        {
            Reset();
            serial=0;
            Fishing.TripSeed=seed;
            Risk=Danger.Start(seed);
        }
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
            Array.Clear(fights,0,fights.Length);
            Fishing.TripSeed=0;
            Mate=null;Grounds=null;
            Array.Clear(claimsByRail,0,6);
            Array.Clear(sourceId,0,6);
            Fishing.Port=Fishing.Starboard=Fishing.Outer=default;
            Array.Clear(hand,0,6);
            Array.Clear(looseAge,0,6);
            Array.Clear(firstAir,0,6);
            Array.Clear(deckMotion,0,6);
            Fishing.Impacts=0;
            Fishing.Lid=0;
            Fishing.Hold=new CatchHold{Revision=Fishing.Hold.Revision+1};
        }
        void FreeGear(ulong id)
        {
            if(id==0) return;
            int slot=Find(id);
            if(slot>=0) CancelHands(slot);
            for(int i=0;i<6;i++)
            {
                ref Rod r=ref Rail(i);
                if(r.Owner==id && r.Phase==RodPhase.Held) DropCatch(ref r,i);
                else if(r.Owner==id) r.Give(0);
                else if(r.Challenger==id) r.Give(r.Owner);
            }
            if(Fishing.Hold.Carrier==id) {Fishing.Hold.Carrier=0;Fishing.Hold.Revision++;}
        }
        bool CanTake(int i,int n)=>i>=0 && EmptyHands(Crew[i]) &&
            !Fishing.Busy(Crew[i].Id) && Fishery.Reach(Crew[i].Pos,n);

        // Reliable intents carry only a rail and the version the sender saw.
        // Positions, contents, timers, payout and the receiving player are all host state.
        public bool FishRequest(ulong id,FishAction action,int n,int revision,Frame hull)
        {
            int i=Find(id);
            if(i<0 || !EmptyHands(Crew[i])) return false;
            var s=Crew[i];
            if(n==-1) return PackRequest(s,action,revision);
            if(n<0 || n>=6 || Rigging.Masked(Fitted,n) || Fishing.Hold.Carrier==id) return false;
            ref Rod r=ref Rail(n);
            if(r.Revision!=revision) return false;
            if(r.Handling) return HandleCatch(ref r,n,s,action,hull);
            if(!Fishery.Reach(s.Pos,n)) return false;
            if(action==FishAction.Take)
            {
                if(!CanTake(i,n) || r.Challenger!=0) return false;
                for(int k=0;k<6;k++) if(Fishing.At(k).Challenger==id) return false;
                if(r.Owner==0)
                {
                    fights[n].Holder=0;
                    if(r.Phase==RodPhase.Escaped) r.Phase=RodPhase.Ready;
                    r.Give(id);
                }
                else {r.Challenger=id;r.Tug=75;r.Revision++;}
                return true;
            }
            if(r.Owner!=id) return false;
            switch(action)
            {
                case FishAction.Accept:
                    if(r.Challenger==0 || s.Braced!=0 || !CanTake(Find(r.Challenger),n)) return false;
                    fights[n].Holder=0;r.Give(r.Challenger);return true;
                case FishAction.Rack:r.Give(0);return true;
                case FishAction.Cut:if(!r.Fishing) return false;ReleaseFish(n);r.Clear();return true;
                case FishAction.Bait:
                    if(r.Fishing) return false;
                    r.Bait^=1; r.Revision++;return true;
                case FishAction.Cast:
                    if(r.Fishing || !Fishery.Outward(s,n) || Fishing.Hold.Full) return false;
                    r.Clear(RodPhase.Waiting);
                    r.Point=Fishery.CastPoint(s,n,hull);
                    r.Payout=V.Distance(r.Point,Fishery.Flat(hull.World(Deck.Socket(n))));
                    Fishing.PlanCast(ref r,n);
                    if(Grounds!=null)
                    {
                        sourceId[n]=Grounds.Patch(r.Point);
                        r.Source=Grounds.Slot(sourceId[n]);
                    }
                    return true;
                case FishAction.Strike:
                    if(r.Phase==RodPhase.Waiting)
                    {
                        // Too early: the fish backs off and takes up to a second longer. The cast stays in the water.
                        int landed=r.WaitTicks(n)-(int)MathF.Ceiling(RodMotion.Impact/Motor.Dt); // Timer when the float hit the water.
                        if(r.Timer>landed) return false;
                        r.Timer=(ushort)Math.Min(landed,r.Timer+50);r.Revision++;return true;
                    }
                    if(r.Phase!=RodPhase.Dip) return false;
                    fights[n]=default;
                    r.Fish=++serial; r.Phase=RodPhase.Fighting;
                    if(Grounds!=null)r.Size=FishMark.Grown(FishMark.Roll(Fishing.TripSeed,r.Fish),Inlet.Range(r.Point,Harbor.Berth));
                    r.Pollock=Grounds!=null && sourceId[n]>0 && Grounds.Groups[sourceId[n]].Species==StockKind.Pollock;
                    r.Sort=RodFish.Sort(Region.Now.Id,Fishing.TripSeed,r.Fish,r.Pollock,Soundings.Depth(r.Point));
                    r.DepthMm=(short)MathF.Round((r.LeaderLength+.145f)*1000);
                    r.Point.Y-=r.Depth;
                    r.Payout=V.Distance(hull.World(Deck.Socket(n)),r.Point);
                    r.Timer=0; r.Tension=.26f; r.Revision++;return true;
                case FishAction.Lift:
                    if(r.Phase!=RodPhase.Alongside || !Fishing.CanLift) return false;
                    Swing(ref r,n);Duties[i]?.Credit(Contribution.Fish);return true;
                default:return false;
            }
        }

        // Where the box of fish is now, for its weight. Deck metres.
        public V Tray{get{int i=Find(Fishing.Hold.Carrier);return i<0?IceStation.Tray:Crew[i].Pos;}}
        bool PackRequest(Sailor s,FishAction action,int revision)
        {
            ref CatchHold h=ref Fishing.Hold;
            if(h.Revision!=revision || h.Count==0 || Fishing.Owned(s.Id)>=0) return false;
            if(h.Carrier!=0)
            {
                if(h.Carrier!=s.Id) return false;
                if(action==FishAction.Return) {h.Carrier=0;h.Revision++;return true;}
                if(action!=FishAction.Stow || !Fishery.AtPad(s.Pos,h.Pad)) return false;
                if(h.Netted){h.Stage=Pack.Latched;h.Carrier=0;h.Revision++;}else h.Latch();Duties[Find(s.Id)]?.Credit(Contribution.Box);return true;
            }
            if(!IceOpen || !Fishery.AtIce(s.Pos,Cargo)) return false;
            if(action==FishAction.Ice && (Fishing.Pending==0 || h.Netted) && h.Stage==Pack.Filling)
            {
                h.Freeze();
            }
            else if(action==FishAction.Seal && h.Stage==Pack.Iced) h.Stage=Pack.Closed;
            else if(action==FishAction.Carry && h.Stage==Pack.Closed) h.Carrier=s.Id;
            else return false;
            h.Revision++;return true;
        }

        void StepFishing(Command[] inputs,Frame old,Frame hull,ISea sea)
        {
            Fishing.Hold.Clock++;
            previousLid=Fishing.Lid;
            if(IceOpen && Fishing.Lid<IceAccess.Travel) Fishing.Lid++;
            if(!IceOpen && Fishing.Lid>0) Fishing.Lid--;
            if(Grounds==null)Fishing.MoveSchools(hull,Throttle);
            else
            {
                Grounds.Advance(hull.Origin,Throttle,Harbor.Speed(hull));
                if(Grounds.Tick%5==1)Grounds.Project(ref Fishing,hull.Origin);
            }
            int carrier=Find(Fishing.Hold.Carrier);
            if(Fishing.Hold.Carrier!=0 && (carrier<0 || Crew[carrier].Mode!=Mode.Deck)) FreeGear(Fishing.Hold.Carrier);
            for(int n=0;n<6;n++)
            {
                ref Rod r=ref Rail(n);
                if(r.Phase==RodPhase.Thrown) {Age(ref r,n);Fly(ref r,n,old,hull,sea);continue;}
                if(r.Handling) {StepCatch(ref r,n,hull);continue;}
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
                if(range>30) {ReleaseFish(n);r.Clear(RodPhase.Broken);continue;}
                if(r.Phase==RodPhase.Waiting || r.Phase==RodPhase.Dip)
                {
                    r.Payout=range;
                    if(r.Phase==RodPhase.Waiting)
                    {
                        if(Grounds==null)r.Source=Fishing.FeedingAt(r.Point);
                        else
                        {
                            sourceId[n]=Grounds.Patch(r.Point);
                            if(r.Timer==1 && Soundings.Leg(hull.Origin,r.Point,0))
                            {
                                long op=Grounds.NextRodOperation();
                                sourceId[n]=Grounds.Dip(r.Point,n,r.Revision,op);
                                if(sourceId[n]>=0)claimsByRail[n]=op;
                            }
                            r.Source=Grounds.Slot(sourceId[n]);
                        }
                    }
                    if(--r.Timer==0)
                    {
                        if(r.Phase==RodPhase.Dip)
                        {
                            Miss(n,r.Source);
                            r.Clear(RodPhase.Missed);
                        }
                        else if(Grounds==null?r.Source<0:claimsByRail[n]==0) r.Clear(RodPhase.EmptyWater);
                        else {r.Phase=RodPhase.Dip;r.Timer=(ushort)(r.BiteTicks+10*Rank(i,Talent.QuickStrike));r.Revision++;}
                    }
                }
                else if(r.Phase==RodPhase.Fighting)
                {
                    var cmd=i<0 ? default:inputs[i];
                    var skills=i<0?null:Duties[i]?.Skills;
                    int touch=skills?.LineRank??0;float crank=skills?.Crank??1; // How much more the line takes, in ranks, and the reel's winding speed.
                    bool done=false; // PollockFight took this tick.
                    PollockFight(ref r,n,hull,cmd,sea,touch,crank,ref done);
                    if(!done)FishFight.Step(ref r,ref fights[n],n,hull,cmd,sea,touch,size:Fishing.Mark(r).Scale,crank:crank);
                    if(!r.Fishing)ReleaseFish(n);
                    if(r.Phase!=RodPhase.Alongside) continue;
                }
                if(!r.Fishing) continue;
                if(r.Phase==RodPhase.Alongside)
                    r.Point=hull.World(Deck.Socket(n)+new V(n<3 ? -.92f:.92f,0,0));
                r.Point.Y=sea.Height(r.Point);
            }
        }
    }
}

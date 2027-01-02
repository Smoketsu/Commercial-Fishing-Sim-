using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        bool allowPranks=true;
        int nextGesture,activeGesture;
        ulong pendingPerson;
        float pressedAt;

        // The stand-in mate of practice, and the hired deckhand of a player who sails alone. Real guest registration removes it before assigning a slot.
        public const ulong PracticeId=Deckhand.Id;
        string NameOf(ulong key)
        {
            int i=board?.Seat(key)??-1;
            if(i>=0)return board.Members[i].Name;
            if(key==Me)return "You";
            if(key==PracticeId)return board?.Last==null?"Mate":Deckhand.Terms(board.Last.Hand).Name;
            for(int slot=0;slot<6;slot++)if(key!=0 && latest.At(slot).Id==key)return "Crew "+(slot+1);
            return "Crew";
        }
        public bool Practice(bool slipping)
        {
            if (returnClock.Active || company!=null || !net.IsHost || net.ConnectedClientsIds.Count!=1 || local==null || net.ShutdownInProgress) return false;
            int host=sim.Find(Me);
            if (host<0) return false;
            EndGrip();
            sim.Leave(PracticeId);
            int slot=sim.Join(PracticeId);
            if (slot<0) return false;
            streams[slot]=new InputWindow();
            sim.Act(host,ActionKey.Respawn,previous);
            // Near the stern. The Heron's winch controls stand on the centre line. The Northbound's port passage is the clear run aft.
            float side=Deck.Pick(0,1,-3.38f),aft=Deck.Pick(-3.72f,-7.7f,-9);
            sim.Crew[host].Board(new System.Numerics.Vector3(side,0,aft));
            sim.Crew[host].Yaw=yaw=180;
            pitch=10;wasLocal=true;atHelm=exterior=false;
            ref Sailor mate=ref sim.Crew[slot];
            mate.Board(new System.Numerics.Vector3(side,0,aft-(Deck.Big?.88f:.93f)));
            if (slipping)
            {
                mate.Mode=Mode.Stagger;
                mate.Velocity=-System.Numerics.Vector3.UnitZ*3.4f;
            }
            epoch++;
            return true;
        }

        public void CrewRequest(ulong sender,CrewAction action,ulong target,int actorVersion,int targetVersion,int gesture)
        {
            if (net.IsServer && Sailing) sim.Interact(sender,action,target,actorVersion,targetVersion,gesture,previous);
        }

        Sailor Focus(Sailor self,bool shove=false)
        {
            if (latest.Fishing.Busy(self.Id) || !CrewRules.Available(self,latest.Box.Owner,latest.Line.User)) return default;
            var best=default(Sailor);
            float score=float.MaxValue;
            for(int i=0;i<6;i++)
            {
                var person=latest.At(i);
                float value=CrewRules.Score(self,person,latest.Hull,latest.Cargo,latest.Pranks!=0,shove);
                if (value<score) {best=person;score=value;}
            }
            return best;
        }

        void EndGrip()
        {
            pendingPerson=0;
            if (activeGesture!=0 && local!=null && local.IsSpawned)
                local.CrewRpc(CrewAction.Release,0,0,0,activeGesture);
            activeGesture=0;
        }
        void OnApplicationFocus(bool focused)
        {
            if (!focused) {EndGrip();CancelPass();}
        }
        void StartGrip(Sailor self,Sailor target)
        {
            pendingPerson=0;
            activeGesture=++nextGesture;
            local.CrewRpc(CrewAction.Grab,target.Id,self.Revision,target.Revision,activeGesture);
        }
        int askedRevision;                                       // Tote.Revision when this guest last asked to drop or throw it.
        float askedYaw,askedAt=-9;                               // The way they faced then, degrees, and when, seconds of Time.unscaledTime. -9: nothing is asked.
        // The host's answer may still come. After a second the tote turns with them again, because the host may have refused.
        bool LettingGo=>Time.unscaledTime-askedAt<1;
        // The way this player faced in their newest move goes with the request, and the host lets the tote go that way.
        // Until its answer is on screen a guest's tote stays that way too. It would turn on with them otherwise and then jump back.
        void AskTote(ToteAction action)
        {
            var move=history[sequence%128];
            local.ToteRpc(action,latest.Box.Revision,move.Yaw,move.Pitch);
            if(net.IsServer || action==ToteAction.Take)return;
            askedRevision=latest.Box.Revision;askedYaw=move.Yaw;askedAt=Time.unscaledTime;
        }
        void TapUse(Sailor self)
        {
            if(CanReceive(self) && IceAccess.AtRack(self,latest.Cargo))
            {
                SendHands(self.Gloves!=0 ? HandAction.Return:HandAction.Equip);
                return;
            }
            var station=Deck.Nearby(self.Pos,self.Mode,latest.Cargo);
            if(station==Fixture.Ice && BoxWork(self,latest.Fishing.Hold) && CrewRules.Available(self,latest.Box.Owner,latest.Line.User))return; // R shuts the lid on a box that free hands can still work on.
            if (latest.Box.CanTake(self,latest.Cargo,latest.Line) && station==Fixture.None)
                AskTote(ToteAction.Take);
            else if (station==Fixture.Ballast && GillNow is GillState gear && GillGuide.Holds(self,gear,latest.Cargo)) return; // See GillHint.
            else if (latest.Box.Owner!=Me) local.UseRpc(Watch.UseKey(station,latest.Hatch!=0,latest.Ice!=0));
        }

        // A rail catch dispatches on press. For standing crew, a short tap still
        // operates a nearby station. A held press never falls through to that station.
        void CrewInput(Sailor self,Keyboard k,Mouse mouse)
        {
            if (self.Mode==Mode.Held)
            {
                EndGrip();
                if (k.spaceKey.wasPressedThisFrame || k.eKey.wasPressedThisFrame)
                    local.CrewRpc(CrewAction.BreakFree,self.Partner,self.Revision,0,0);
                return;
            }
            if (activeGesture!=0 || self.Holding)
            {
                if (!k.eKey.isPressed || k.gKey.wasPressedThisFrame) EndGrip();
                else if (self.Holding && mouse!=null && mouse.leftButton.wasPressedThisFrame &&
                         self.Lift>=CrewRules.LiftTicks && self.Rescue==0 && latest.Pranks!=0)
                {
                    Sailor passenger=latest.Get(self.Partner);
                    local.CrewRpc(CrewAction.Throw,passenger.Id,self.Revision,passenger.Revision,self.Gesture);
                }
                return;
            }
            var target=Focus(self);
            // A crew member watching the stern can keep E held before the fall.
            if (k.eKey.isPressed && target.Id!=0 && CrewRules.Falling(target,latest.Hull))
            {
                StartGrip(self,target);
                return;
            }
            if (k.eKey.wasPressedThisFrame)
            {
                if (target.Id==0) {TapUse(self);return;}
                pendingPerson=target.Id;
                pressedAt=Time.unscaledTime;
            }
            if (pendingPerson!=0)
            {
                if (target.Id!=0 && CrewRules.Rescue(target)) StartGrip(self,target);
                else if (!k.eKey.isPressed)
                {
                    pendingPerson=0;
                    if (Time.unscaledTime-pressedAt<.18f) TapUse(self);
                }
                else if (Time.unscaledTime-pressedAt>=.18f)
                {
                    ulong pendingTarget=pendingPerson;
                    pendingPerson=0;
                    if (target.Id==pendingTarget) StartGrip(self,target);
                }
                return;
            }
            if (mouse!=null && mouse.rightButton.wasPressedThisFrame && target.Id!=0 &&
                !CrewRules.Rescue(target) && Focus(self,true).Id==target.Id && PelicanBy(self)<0)
            {
                local.CrewRpc(CrewAction.Shove,target.Id,self.Revision,target.Revision,++nextGesture);
                return;
            }
            bool carrying=latest.Box.Owner==Me;
            if (mouse!=null && mouse.leftButton.wasPressedThisFrame)
            {
                if (carrying) AskTote(ToteAction.Throw);
                else if (latest.Line.State==RingMode.Held && latest.Line.User==Me) local.UseRpc(ActionKey.Throw);
            }
            if (k.fKey.wasPressedThisFrame && Time.unscaledTime>=settled && latest.Box.CanTake(self,latest.Cargo,latest.Line) &&
                !CrewRules.Rescue(target)) AskTote(ToteAction.Take);
            if (k.gKey.wasPressedThisFrame)
            {
                if (carrying) AskTote(ToteAction.Drop);
                else local.UseRpc(ActionKey.Drop);
            }
        }

        string GrabWords(Sailor target)=>$"Hold E  Grab {NameOf(target.Id)}"; // target: the crewmate in reach.
        string CrewPrompt(Sailor self,string fallback)
        {
            if (self.Mode==Mode.Held) return $"Held by {NameOf(self.Partner)}     Space  Break free";
            if (self.Mode==Mode.Down) return $"Down for {self.Recovery*Motor.Dt:F1} s";
            if (self.Mode==Mode.Stagger) return "Off balance";
            if (self.Holding)
            {
                if (self.Lift<CrewRules.LiftTicks) return $"Hold E  Lift {NameOf(self.Partner)}";
                return $"Release E  Put down {NameOf(self.Partner)}"+
                    (self.Rescue==0 && latest.Pranks!=0 ? "    LMB  Throw":"");
            }
            var target=Focus(self);
            if (target.Id==0) return fallback;
            if (CrewRules.Rescue(target))
                return target.Mode==Mode.Down ? $"Hold E  Help {NameOf(target.Id)} up" : $"E  Catch {NameOf(target.Id)} now";
            string hint=GrabWords(target);
            if (Focus(self,true).Id==target.Id) hint+="    RMB  Shove";
            return fallback.Length>0 ? fallback+"     "+hint:hint; // The work here comes first. Two actions fit.
        }
    }
}

using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        AudioSource reelAudio;
        AudioClip click;
        float nextClick;

        // Wider aft access overlaps rail one. Facing outboard still selects its rod.
        static bool WorkingRail(Sailor s)
        {
            int n=Fishery.Nearest(s.Pos);
            return n>=0 && Fishery.Outward(s,n);
        }
        bool AtTub(Sailor s,CatchHold h)=>h.Count>0 && h.Carrier==0 &&
            !WorkingRail(s) && Fishery.AtIce(s.Pos,latest.Cargo);
        bool FishInput(Sailor s,Keyboard k,Mouse mouse)
        {
            var fish=latest.Fishing;
            int rail=fish.Owned(Me);
            var h=fish.Hold;
            bool use=k.rKey.wasPressedThisFrame,drop=k.gKey.wasPressedThisFrame;
            if(rail>=0)
            {
                var r=fish.At(rail);
                void Send(FishAction a)=>local.FishRpc(a,rail,r.Revision);
                if(r.Phase==RodPhase.Held)
                {
                    if(drop) Send(FishAction.DropFish);
                    else if(k.eKey.wasPressedThisFrame && Fishery.AtIce(s.Pos,latest.Cargo))
                        local.UseRpc(latest.Ice==0 ? ActionKey.OpenIce:ActionKey.CloseIce);
                    else if(use) Send(FishAction.Deposit);
                    return true;
                }
                if(drop) Send(FishAction.Rack);
                else if(k.xKey.wasPressedThisFrame) Send(FishAction.Cut);
                else if(use && r.Challenger!=0) Send(FishAction.Accept);
                else if(k.bKey.wasPressedThisFrame) Send(FishAction.Bait);
                else if(mouse!=null && mouse.leftButton.wasPressedThisFrame)
                {
                    if(!r.Fishing) Send(FishAction.Cast);
                    else if(r.Phase==RodPhase.Dip || r.Phase==RodPhase.Waiting) Send(FishAction.Strike);
                    else if(r.Phase==RodPhase.Alongside) Send(FishAction.Lift);
                }
                return true;
            }
            if(h.Carrier==Me)
            {
                if(drop || use) local.FishRpc(drop ? FishAction.Return:FishAction.Stow,-1,h.Revision);
                return true;
            }
            if(!use || activeGesture!=0 || pendingPerson!=0 || !CrewRules.Available(s,latest.Box.Owner,latest.Line.User)
                || CrewRules.Rescue(Focus(s))) return false;
            int loose=fish.ClosestFish(s.Pos,latest.Cargo);
            if(loose>=0)
            {
                local.FishRpc(FishAction.GrabFish,loose,fish.At(loose).Revision);
                return true;
            }
            if(AtTub(s,h) && latest.Ice!=0)
            {
                var action=h.Stage==Pack.Filling ? FishAction.Ice : h.Stage==Pack.Iced ? FishAction.Seal : FishAction.Carry;
                local.FishRpc(action,-1,h.Revision);
                return true;
            }
            int n=Fishery.Nearest(s.Pos);
            if(n<0) return false;
            if(fish.At(n).Handling) return true;
            local.FishRpc(FishAction.Take,n,fish.At(n).Revision);
            return true;
        }

        // A short mechanical ratchet pulse. No external sound assets or per-frame clip allocations.
        float LoadRatio(Rod r)=>r.Tension/(1+.05f*(SkillsOf(r.Owner)?.Bonus(Talent.LightTouch)??0));
        void ReelSound()
        {
            var r=latest.Fishing.At(latest.Fishing.Owned(Me));
            if(r.Phase!=RodPhase.Fighting || Time.unscaledTime<nextClick) return;
            bool winding=Mouse.current!=null && Mouse.current.leftButton.isPressed && !Mouse.current.rightButton.isPressed;
            if(!winding && (r.Slack>.08f || (!r.Surge && LoadRatio(r)<.72f))) return;
            if(!reelAudio)
            {
                reelAudio=eyes.gameObject.AddComponent<AudioSource>();
                reelAudio.spatialBlend=0;
                float[] pulse=new float[1200];
                for(int i=0;i<pulse.Length;i++)
                    pulse[i]=.16f*Mathf.Exp(-i*.006f)*(Mathf.Sin(i*.43f)+.58f*Mathf.Sin(i*.73f));
                click=AudioClip.Create("Minnow ratchet",pulse.Length,1,48000,false);
                click.SetData(pulse,0);
            }
            reelAudio.pitch=.82f+r.Tension*.6f;
            reelAudio.PlayOneShot(click,r.Slack>.08f ? .42f:1);
            nextClick=Time.unscaledTime+Mathf.Lerp(.19f,.048f,r.Tension);
        }

        string FishingPrompt(Sailor self,float width,float height,string fallback)
        {
            PassCue(width,height);
            var fish=latest.Fishing;
            var h=fish.Hold;
            int n=fish.Owned(Me);
            if(!menu)
            {
                int pending=fish.Pending;
                string goal=pending>0 ? $"Collect catch    {pending} pending" : h.Slots==6 ? "Hold full" : h.Count==0 ? "Cast toward feeding birds" :
                    h.Carrier!=0 ? $"Carry to pad {h.Slots+1}" : $"Port ice chest    {h.Stage}    {h.Count}/4";
                if(board!=null && h.Count==4 && h.Stage==Pack.Filling) goal="Tub full   /   Ice now";
                string detail=h.FirstLanding==0 ? (pending>0 ? "Deliver to the port ice chest" : "First catch   /   R at a numbered rail") :
                    $"Est. ${(h.StoredCents+h.CurrentCents)/100f:F2}    ·    First fish {h.FirstLanding*Motor.Dt:F1}s";
                if(board!=null && h.Count>0)
                {
                    int drop=h.NextGradeTicks;
                    string hint=h.Stage!=Pack.Filling ? "Grade locked" : drop<0 ? "Lowest grade" :
                        $"Next price drop in {(drop+49)/50}s";
                    detail=$"Tub   ${h.CurrentCents/100f:F2}    ·    {hint}";
                }
                GUI.Box(new Rect(width-315,49,299,61),
                    $"<b>GULL INLET    /    MACKEREL    {h.Total}</b>\n{goal}    ·    Stowed {h.Slots}/6\n"+
                    detail);
                if(h.FirstLanding>0 && h.Slots<6)
                {
                    Vector3 to=fish.Centre(2).U()-latest.Hull.Origin.U();
                    GUI.Box(new Rect(width-315,111,299,25),
                        $"Larger school   {to.magnitude:F0} m    {Mathf.Repeat(Mathf.Atan2(to.x,to.z)*Mathf.Rad2Deg,360):000}°");
                }
            }
            if(stats && !menu && n>=0)
            {
                var trace=fish.At(n);
                GUI.Box(new Rect(16,latest.Risk.Enabled!=0 ? 392:board==null ? 210:288,395,46),
                    $"Rail {n+1}    Hook {trace.Fish}    {trace.Phase}    Rev {trace.Revision}    Box rev {h.Revision}\n"+
                    $"Depth {trace.Depth:F2} m     Slack {trace.Slack:F2} m     Pull {trace.Pull:+0.00;-0.00;0}");
            }
            if(h.Carrier==Me && h.Slots<6 && !menu)
                Pin(height,Deck.Pad(h.Slots)+System.Numerics.Vector3.UnitY*.16f,"PAD  "+(h.Slots+1));
            if(h.Carrier==Me) return Fishery.AtPad(self.Pos,h.Slots) ?
                $"R  Latch box on pad {h.Slots+1}" : $"Carry to marked pad {h.Slots+1}     G  Return to ice station";
            if(n<0)
            {
                if(!CrewRules.Available(self,latest.Box.Owner,latest.Line.User) || CrewRules.Rescue(Focus(self))) return fallback;
                if(self.Hands==HandPose.Cuff) return self.Gloves!=0 ? "Grip gloves on" : "Grip gloves returned";
                if(CanReceive(self) && IceAccess.AtRack(self,latest.Cargo))
                    return self.Gloves!=0 ? "E  Return handling gloves":"E  Put on handling gloves";
                if(raised && CanReceive(self)) return self.Gloves!=0 ? "Hands up    /    Grip gloves":"Hands up";
                int loose=fish.ClosestFish(self.Pos,latest.Cargo);
                if(loose>=0)
                {
                    if(!menu) Pin(height,fish.At(loose).Point+System.Numerics.Vector3.UnitY*.17f,"R   Mackerel   #"+fish.At(loose).Fish);
                    return "Pick up the marked fish";
                }
                if(CanReceive(self))
                    for(int j=0;j<6;j++) if(fish.At(j).Phase==RodPhase.Thrown) return "Hold LMB   Catch";
                if(Deck.Nearby(self.Pos,self.Mode,latest.Cargo)==Fixture.Ice && h.Count==0 && !WorkingRail(self))
                    return latest.Ice==0 ? "E  Open ice chest":"E  Close ice chest";
                if(AtTub(self,h))
                {
                    if(latest.Ice==0) return Deck.Nearby(self.Pos,self.Mode,latest.Cargo)==Fixture.Ice ?
                        "E  Open ice chest" : "Move beside the port ice chest";
                    if(h.Stage==Pack.Closed) return "R  Pick up sealed box";
                    if(h.Stage==Pack.Iced) return "R  Seal the iced box";
                    if(fish.Pending>0) return "Hold LMB  Catch     E  Close chest";
                    return "R  Add ice to this batch";
                }
                n=Fishery.Nearest(self.Pos);
                if(n<0) return string.IsNullOrEmpty(fallback) && CanReceive(self) ? "Hold LMB   Catch":fallback;
                var nearby=fish.At(n);
                if(nearby.Phase==RodPhase.Escaped) return "Fish escaped    R  Take rod again";
                if(nearby.Phase==RodPhase.Held) return "Crew carrying this catch to the chest";
                if(nearby.Handling) return "Look down on deck    R  Grab the fish before it escapes";
                if(nearby.Challenger==Me) return "Tugging the grip   /   Wait for the angler";
                if(nearby.Challenger!=0) return "Rod handoff in progress";
                if(nearby.Owner!=0) return $"R  Request rod {n+1} from {NameOf(nearby.Owner)}";
                if(h.Slots==6 && !nearby.Fishing) return "Six boxes stowed   /   Trial complete";
                return $"R  Take rod {n+1}"+(nearby.Fish!=0 ? "   /   Fish on!" : "");
            }

            var r=fish.At(n);
            if(!menu && r.Phase==RodPhase.Fighting)
            {
                var old=GUI.color;
                float x=width/2-160,y=height-132;
                string cue=r.Slack>.08f ? $"SLACK  {r.Slack:F1} m":
                    r.Pull<-.23f ? "◀ LEFT":r.Pull>.23f ? "RIGHT ▶":"STEADY";
                float load=LoadRatio(r);
                GUI.Box(new Rect(x-6,y-2,332,55),$"{(r.Surge ? "SURGE":"LOAD")}  {load:P0}     {r.Payout:F1} m     {cue}");
                GUI.color=load>.72f ? new Color(1,.35f,.18f) : new Color(.23f,.89f,.78f);
                for(int i=0;i<32*load;i++) GUI.DrawTexture(new Rect(x+10*i,y+26,8,15),Texture2D.whiteTexture);
                GUI.color=old;
            }
            if(r.Challenger!=0) return $"{NameOf(r.Challenger)} wants the rod    R  Pass    Q  Keep    {r.Tug*Motor.Dt:F1}s";
            switch(r.Phase)
            {
                case RodPhase.Held:
                    if(!Fishery.AtIce(self.Pos,latest.Cargo)) return "LMB  Toss    Hold for distance    G  Drop";
                    return latest.Ice==0 ? "E  Open ice chest" : "R  Deposit    E  Close chest";
                case RodPhase.Waiting:
                    if(r.Wary && r.Source>=0) return "School disturbed    Watch for a full dip";
                    return "Wait for a full dip     X  Recover line";
                case RodPhase.Dip:return "▼  BITE     LMB  Strike now";
                case RodPhase.Fighting:
                    if(r.Surge && r.Slack>.08f) return "Let the fish run    Release both buttons";
                    if(r.Surge || LoadRatio(r)>.72f) return "Release LMB    Hold RMB to ease";
                    if(r.Slack>.08f) return "LMB  Take up slack";
                    if(Mathf.Abs(r.Pull)>.23f) return r.Pull<0 ?
                        "Follow left    LMB  Reel" : "Follow right    LMB  Reel";
                    return "Hold LMB to reel     G  Park rod";
                case RodPhase.Alongside:return h.Slots==6 ? "Hold full     X  Release fish" : fish.CanLift ? "LMB  Swing fish aboard" :
                    fish.Pending>0 ? "G  Park rod and collect loose fish" : "G  Park and stow the box     X  Release";
            }
            if(h.Slots==6) return "Hold full     G  Rack rod";
            string note=r.Phase==RodPhase.Escaped ? "Fish escaped!" : r.Phase==RodPhase.Missed ? "Missed!" : r.Phase==RodPhase.Broken ? "Line broke!" :
                r.Phase==RodPhase.EmptyWater ? "No bites" : "Rod "+(n+1);
            if(Mathf.Abs(latest.Throttle)>.36f && Fishery.Outward(self,n) &&
                fish.FeedingAt(Fishery.CastPoint(self,n,latest.Hull))>=0)
                return "Engine noise scatters the school    LMB  Cast";
            if(!Fishery.Outward(self,n)) return note+"    Face outboard toward the birds     G  Rack";
            return note+"    LMB  Cast     B  Bait ("+(r.Bait==0 ? "Strip":"Flash jig")+")     G  Rack";
        }
    }
}

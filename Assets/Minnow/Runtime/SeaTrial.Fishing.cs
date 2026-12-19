using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        AudioSource reelAudio;
        AudioClip click,biteRatchet;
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
            int rail=latest.Fishing.Owned(Me);
            if(rail<0) return;
            var rod=latest.Fishing.At(rail);
            var playback=view.fish.rods[rail].playback;
            bool bite=rod.Phase==RodPhase.Dip && playback.BiteStarted;
            if(!bite && (rod.Phase!=RodPhase.Fighting || Time.unscaledTime<nextClick)) return;
            if(!reelAudio)
            {
                reelAudio=eyes.gameObject.AddComponent<AudioSource>();
                reelAudio.spatialBlend=0;
                float[] pulse=new float[1200];
                for(int i=0;i<pulse.Length;i++)
                    pulse[i]=.19f*Mathf.Exp(-i*.005f)*(Mathf.Sin(i*.43f)+.58f*Mathf.Sin(i*.73f));
                click=AudioClip.Create("Minnow ratchet",pulse.Length,1,48000,false);
                click.SetData(pulse,0);
                float[] zip=new float[16500];
                for(int tooth=0;tooth<10;tooth++)
                {
                    int start=tooth*900+tooth*tooth*85;
                    for(int i=0;i<pulse.Length;i++) zip[start+i]+=pulse[i]*(1.6f-.08f*tooth);
                }
                biteRatchet=AudioClip.Create("Bite drag",zip.Length,1,48000,false);
                biteRatchet.SetData(zip,0);
            }
            if(bite)
            {
                reelAudio.pitch=1;
                reelAudio.PlayOneShot(biteRatchet);
                nextClick=Time.unscaledTime+.35f;
                return;
            }
            bool winding=Mouse.current!=null && Mouse.current.leftButton.isPressed && !Mouse.current.rightButton.isPressed;
            float load=LoadRatio(rod);
            bool loose=rod.Slack>.25f,hot=load>.72f,drag=playback.Drag>.12f;
            if(!winding && !loose && !hot && !drag && !rod.Warning) return;
            reelAudio.pitch=hot ? 1.55f:loose ? .54f:drag || rod.Warning ? 1.18f:.8f+.36f*load;
            reelAudio.PlayOneShot(click,hot ? 1:loose ? .55f:.8f);
            nextClick=Time.unscaledTime+(hot ? .045f:loose ? .29f:drag || rod.Warning ? .075f:.15f);
        }

        FightFraming fightCamera;
        bool focusFish=true;
        int focusEpoch;
        void FishingFocusOption()
        {
            bool enabled=GUILayout.Toggle(focusFish,"Fishing focus and gentle zoom");
            if(enabled==focusFish) return;
            focusFish=enabled;
            PlayerPrefs.SetInt("minnow.fishFocus",enabled ? 1:0);
        }

        void FrameFishing(Sailor self)
        {
            if(focusEpoch!=display.Epoch || self.Mode!=Mode.Deck || !focusFish)
                fightCamera=default;
            focusEpoch=display.Epoch;
            if(self.Mode!=Mode.Deck || !focusFish) return;
            var rod=display.Fishing.At(display.Fishing.Owned(self.Id));
            bool active=!menu && !wheel && rod.Phase==RodPhase.Fighting;
            var eye=eyes.transform;
            var target=rod.Point.U()+Vector3.up*(.76f*rod.Depth);
            fightCamera.Step(eye.InverseTransformPoint(target).N(),active,Time.deltaTime);
            eye.rotation*=fightCamera.Rotation.U();
            eyes.fieldOfView=fightCamera.VerticalFov(fov);
        }

        FightGuide guide;
        GUIStyle fightText;
        static readonly Color Ink=new Color(.025f,.075f,.11f,.93f);
        static readonly Color Mint=new Color(.29f,1,.82f);
        static readonly Color Amber=new Color(1,.8f,.27f);
        static readonly Color Coral=new Color(1,.39f,.24f);
        static void TickMark(float x,float y,float w,float h,Color tint)
        {
            GUI.color=tint;
            GUI.DrawTexture(new Rect(x-w/2,y-h/2,w,h),Texture2D.whiteTexture);
        }

        Texture2D dialFace,dialNeedle,brightArrow,quietArrow;
        static Texture2D BakeDial(int width,int height,System.Func<float,float,uint> paint)
        {
            const int scale=3;
            int w=width*scale,h=height*scale;
            var pixels=new Color32[w*h];
            for(int j=0;j<h;j++)
            for(int i=0;i<w;i++)
            {
                uint rgba=paint((i+.5f)/scale,(j+.5f)/scale);
                pixels[(h-1-j)*w+i]=new Color32((byte)(rgba>>24),(byte)(rgba>>16),(byte)(rgba>>8),(byte)rgba);
            }
            var texture=new Texture2D(w,h,TextureFormat.RGBA32,true);
            texture.wrapMode=TextureWrapMode.Clamp;
            texture.filterMode=FilterMode.Trilinear;
            texture.SetPixels32(pixels);
            texture.Apply(true,true);
            return texture;
        }
        void PrepareDial()
        {
            dialFace=BakeDial(FightDial.Size,FightDial.Size,FightDial.Meter);
            dialNeedle=BakeDial(FightDial.NeedleWidth,FightDial.NeedleHeight,FightDial.Needle);
            brightArrow=BakeDial(FightDial.ArrowWidth,FightDial.ArrowHeight,FightDial.Active);
            quietArrow=BakeDial(FightDial.ArrowWidth,FightDial.ArrowHeight,FightDial.Quiet);
        }
        void DisposeDial()
        {
            Destroy(dialFace);Destroy(dialNeedle);Destroy(brightArrow);Destroy(quietArrow);
        }
        void DrawDial(float width,float height,float load,Rod rod)
        {
            float x=width*.5f, left=FightDial.Left(width,height), top=FightDial.Top(width,height);
            const float scale=FightDial.Scale, sizePx=FightDial.Size*scale;
            GUI.color=Color.white;
            GUI.DrawTexture(new Rect(left,top,sizePx,sizePx),dialFace);
            var pivot=new Vector2(left+FightDial.Pivot*scale,top+FightDial.Pivot*scale);
            float radius=(FightDial.Outer+FightDial.Inner(load))*.5f*scale;
            float length=FightDial.PointerScale(load)*scale;
            var previous=GUI.matrix;
            GUIUtility.RotateAroundPivot(FightDial.Angle(load),pivot);
            GUI.DrawTexture(new Rect(pivot.x+radius-33*length,pivot.y-14*scale,
                FightDial.NeedleWidth*length,FightDial.NeedleHeight*scale),dialNeedle);
            GUI.matrix=previous;
            for(int sign=-1;sign<=1;sign+=2)
            {
                bool on=guide.Turn==sign;
                float size=on ? 1:.77f;
                float w=FightDial.ArrowWidth*size,h=FightDial.ArrowHeight*size;
                float offset=Mathf.Min(width*.225f,height*.34f);
                var rect=new Rect(x+sign*offset-w*.5f,height*.40f-h*.5f,w,h);
                GUI.DrawTextureWithTexCoords(rect,on ? brightArrow:quietArrow,
                    sign<0 ? new Rect(1,0,-1,1):new Rect(0,0,1,1));
            }
            bool loose=guide.Hint==RodHint.Slack;
            if(rod.Warning || rod.Surge || loose || load>=.72f)
            {
                string status=load>=.72f ? "HIGH":loose ? "SLACK":rod.Warning ? "RUN SOON":"RUN";
                float w=rod.Warning ? 120:84;
                float badge=left+69*scale, middle=top+39*scale;
                TickMark(badge-w/2,middle,w,29,Ink);
                GUI.color=load>=.72f ? Coral:loose || rod.Warning ? Amber:Mint;
                GUI.Label(new Rect(badge-w,middle-15,w,30),status,fightText);
            }
        }

        void RodHud(Rod rod,int rail,float width,float height)
        {
            if(Event.current.type!=EventType.Repaint) return;
            var old=GUI.color;
            if(fightText==null)
            {
                fightText=new GUIStyle(GUI.skin.label){alignment=TextAnchor.MiddleCenter,
                    fontSize=20,fontStyle=FontStyle.Bold};
                fightText.normal.textColor=Color.white;
            }
            float x=width/2;
            string action;
            if(rod.Phase==RodPhase.Dip)
            {
                var v=view.fish.rods[rail].playback;
                if(v.OwnerMark && v.Age<1.2f)
                {
                    var p=eyes.WorldToScreenPoint(rod.Point.U());
                    float mx=p.z>0 ? Mathf.Clamp(p.x/GUI.matrix.m00,35,width-35):x;
                    float my=p.z>0 ? Mathf.Clamp(height-p.y/GUI.matrix.m11-56,110,height-160):height*.4f;
                    TickMark(mx,my,44,62,Ink);
                    TickMark(mx,my-8,10,29,Amber);
                    TickMark(mx,my+17,10,10,Amber);
                }
                action="LMB   Strike now";
            }
            else
            {
                float load=Mathf.Clamp01(LoadRatio(rod));
                guide.Observe(rod,pitch,load);
                DrawDial(width,height,load,rod);
                action=guide.Label;
            }
            TickMark(x,height-46,320,47,Ink);
            GUI.color=Color.white;
            GUI.Label(new Rect(x-160,height-69,320,46),action,fightText);
            GUI.color=old;
        }

        string FishingPrompt(Sailor self,float width,float height,string fallback)
        {
            PassCue(width,height);
            var fish=latest.Fishing;
            var h=fish.Hold;
            int n=fish.Owned(Me);
            var phase=fish.At(n).Phase;
            if(phase!=RodPhase.Fighting) guide=default;
            bool focused=phase==RodPhase.Dip || phase==RodPhase.Fighting;
            if(!menu && !focused)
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
                GUI.Box(new Rect(16,latest.Risk.Enabled!=0 ? 412:board==null ? 230:308,425,66),
                    $"Rail {n+1}    Hook {trace.Fish}    {trace.Phase}    Rev {trace.Revision}    Box rev {h.Revision}\n"+
                    $"Depth {trace.Depth:F2} m     Slack {trace.Slack:F2} m     Pull {trace.Pull:+0.00;-0.00;0}\n"+
                    $"Load {LoadRatio(trace):P0}    Payout {trace.Payout:F1} m    Pitch {pitch:F0}");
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
                if(nearby.Phase==RodPhase.Escaped && nearby.Owner==0) return "Fish escaped    R  Take rod again";
                if(nearby.Phase==RodPhase.Held) return "Crew carrying this catch to the chest";
                if(nearby.Handling) return "Look down on deck    R  Grab the fish before it escapes";
                if(nearby.Challenger==Me) return "Tugging the grip   /   Wait for the angler";
                if(nearby.Challenger!=0) return "Rod handoff in progress";
                if(nearby.Owner!=0) return $"R  Request rod {n+1} from {NameOf(nearby.Owner)}";
                if(h.Slots==6 && !nearby.Fishing) return "Six boxes stowed   /   Trial complete";
                return $"R  Take rod {n+1}"+(nearby.Fish!=0 ? "   /   Fish on!" : "");
            }

            var r=fish.At(n);
            if(focused && !menu)
            {
                RodHud(r,n,width,height);
                if(r.Challenger!=0)
                    GUI.Box(new Rect(width/2-205,height-256,410,32),
                        $"{NameOf(r.Challenger)} wants the rod    R  Pass    Q  Keep");
                return null; // Suppress the generic interaction strip for this frame.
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
                case RodPhase.Dip:
                case RodPhase.Fighting:return "";
                case RodPhase.Alongside:return h.Slots==6 ? "Hold full     X  Release fish" : fish.CanLift ? "LMB  Swing fish aboard" :
                    fish.Pending>0 ? "G  Park rod and collect loose fish" : "G  Park and stow the box     X  Release";
            }
            if(h.Slots==6) return "Hold full     G  Rack rod";
            string note=r.Phase==RodPhase.Escaped ? "Fish slipped the slack line" : r.Phase==RodPhase.Missed ? "Missed!" : r.Phase==RodPhase.Broken ? "Line broke!" :
                r.Phase==RodPhase.EmptyWater ? "No bites" : "Rod "+(n+1);
            if(Mathf.Abs(latest.Throttle)>.36f && Fishery.Outward(self,n) &&
                fish.FeedingAt(Fishery.CastPoint(self,n,latest.Hull))>=0)
                return "Engine noise scatters the school    LMB  Cast";
            if(!Fishery.Outward(self,n)) return note+"    Face outboard toward the birds     G  Rack";
            return note+"    LMB  Cast     B  Bait ("+(r.Bait==0 ? "Strip":"Flash jig")+")     G  Rack";
        }
    }
}

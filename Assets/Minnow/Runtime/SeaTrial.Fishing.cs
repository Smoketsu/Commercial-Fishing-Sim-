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
        // The open chest has work for the box in the tub, so E does that and R shuts the lid. Not while a fish may still be caught.
        bool BoxWork(Sailor s,CatchHold h)=>AtTub(s,h) && latest.Ice!=0 && h.Stage<Pack.Latched && (h.Stage!=Pack.Filling || latest.Fishing.Pending==0 || h.Netted);
        // The end of a prompt at the open chest. The lid only answers from right beside it.
        string LidKey(Sailor s)=>Deck.Nearby(s.Pos,s.Mode,latest.Cargo)==Fixture.Ice?"     R  "+LidWords:"";
        const string LidWords="Close ice chest";
        // What E does to the box in the tub, in the order of Pack. Words: how the prompt says it.
        static readonly (string Words,FishAction Action)[] boxJobs={("Add ice to this batch",FishAction.Ice),("Seal the iced box",FishAction.Seal),("Pick up sealed box",FishAction.Carry)};
        int boxOffer=-1;                    // Which of boxJobs the prompt on screen shows, -1 for none. DeckHud sets it, and E does that one or nothing.
        int boxRevision;                    // The box as it was then. Any change to it since makes the press do nothing.
        bool lidOffer;                      // The prompt on screen shows R for closing the lid.
        // The first action of a prompt if it is about a loose fish or the box in the ice chest, or null. It stays in sight beside the buyer's words.
        static string CatchWork(string hint,CatchHold h)
        {
            string first=hint?.Split("     ")[0]; // What the prompt offers on E.
            return first=="R  Pick up fish" || first=="E  Open ice chest" && h.Count>0 || System.Array.Exists(boxJobs,j=>first=="E  "+j.Words)?first:null;
        }
        bool FishInput(Sailor s,Keyboard k,Mouse mouse)
        {
            var fish=latest.Fishing;
            int rail=fish.Owned(Me);
            var h=fish.Hold;
            bool use=k.rKey.wasPressedThisFrame,drop=k.gKey.wasPressedThisFrame; // use: also E, wherever the prompt shows it. See PromptLine.OnUse.
            if(rail>=0)
            {
                var r=fish.At(rail);
                void Send(FishAction a)=>local.FishRpc(a,rail,r.Revision);
                if(r.Phase==RodPhase.Held)
                {
                    if(drop) Send(FishAction.DropFish);
                    else if(k.eKey.wasPressedThisFrame && Fishery.AtIce(s.Pos,latest.Cargo))
                    {
                        if(latest.Ice==0) local.UseRpc(ActionKey.OpenIce);
                        else Send(FishAction.Deposit);
                    }
                    else if(use && lidOffer) local.UseRpc(ActionKey.CloseIce);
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
            int work=k.eKey.wasPressedThisFrame?boxOffer:-1; // The job on the box in the tub that E was offered for, -1 for none.
            if(!use && work<0 || activeGesture!=0 || pendingPerson!=0 || !CrewRules.Available(s,latest.Box.Owner,latest.Line.User)
                || CrewRules.Rescue(Focus(s))) return false;
            if(work>=0)
            {
                if(BoxWork(s,h) && h.Revision==boxRevision)local.FishRpc(boxJobs[work].Action,-1,h.Revision); // Or a crewmate was faster, and the next prompt says what is left.
                return true;
            }
            int loose=fish.ClosestFish(s.Pos,latest.Cargo);
            if(loose>=0)
            {
                local.FishRpc(FishAction.GrabFish,loose,fish.At(loose).Revision);
                return true;
            }
            if(AtTub(s,h) && latest.Ice!=0)
            {
                if(lidOffer)local.UseRpc(ActionKey.CloseIce);
                return true;
            }
            int n=Fishery.Nearest(s.Pos);
            if(n<0 || Rigging.Masked(Rigged,n)) return false;
            if(fish.At(n).Handling) return true;
            local.FishRpc(FishAction.Take,n,fish.At(n).Revision);
            return true;
        }

        // Preserve tension timing and pitch with a single recorded tooth per pulse.
        float LoadRatio(Rod r)=>r.Tension/(1+.05f*(SkillsOf(r.Owner)?.LineRank??0));
        void PrepareReel()
        {
            if(!reelAudio)
            {
                reelAudio=eyes.gameObject.AddComponent<AudioSource>();
                reelAudio.volume=Level(Bus.Gear);reelAudio.priority=20;reelAudio.spatialBlend=0;
            }
        }
        void StartBite()
        {
            if(menu || wheel)return;
            PrepareReel();

            reelAudio.pitch=1;
            reelAudio.PlayOneShot(biteRatchet);
            Caption("Reel running · Your rod",1.1f);
            nextClick=Time.unscaledTime+.35f;
        }
        void ReelSound()
        {
            int rail=latest.Fishing.Owned(Me);
            if(rail<0 || Time.unscaledTime<nextClick)return;
            var rod=latest.Fishing.At(rail);
            if(rod.Phase!=RodPhase.Fighting)return;
            var playback=view.fish.rods[rail].playback;
            PrepareReel();
            bool winding=Mouse.current!=null && Mouse.current.leftButton.isPressed && !Mouse.current.rightButton.isPressed;
            float load=LoadRatio(rod);
            bool loose=playback.Slack>.25f,hot=load>.72f,drag=playback.Drag>.12f;
            if(!winding && !loose && !hot && !drag && !rod.Warning) return;
            reelAudio.pitch=hot ? 1.55f:loose ? .54f:drag || rod.Warning ? 1.18f:.8f+.36f*load;
            float tug=playback.Tug; // The line goes out in bursts, with the jerks of the rod.
            reelAudio.PlayOneShot(click,hot ? 1:loose ? .55f:Mathf.Lerp(.8f,1,tug));
            nextClick=Time.unscaledTime+(hot ? .045f:loose ? .29f:drag || rod.Warning ? Mathf.Lerp(.1f,.04f,tug):.15f);
        }

        FightFraming fightCamera;
        Quaternion pulled=Quaternion.identity; // How the fish turns the view this frame. EyeMotion adds it once the aim of a crew order is taken.
        bool focusFish=true;
        int focusEpoch;
        void FishingFocusOption()
        {
            bool enabled=MenuLook.Switch(focusFish,"Zoom and tug the view while fishing");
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
            int rail=display.Fishing.Owned(self.Id);
            var rod=display.Fishing.At(rail);
            bool active=!menu && !wheel && rod.Phase==RodPhase.Fighting;
            var eye=eyes.transform;
            var target=rod.Point.U()+Vector3.up*(.76f*rod.Depth);
            var level=Quaternion.Inverse(Quaternion.Euler(0,eye.eulerAngles.y,0))*(target-eye.position); // Place of the fish for an eye that looks level.
            fightCamera.Step(eye.InverseTransformPoint(target).N(),level.N(),active,Time.deltaTime);
            eye.rotation*=fightCamera.Rotation.U();
            if(active) pulled=FightFraming.Drawn(eye.InverseTransformPoint(target).N(),view.fish.rods[rail].playback.Tug).U(); // The pull as drawn in the last frame.
            eyes.fieldOfView=fightCamera.VerticalFov(fov);
        }

        FightGuide guide;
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
        public static Matrix4x4 DialNeedleMatrix(Matrix4x4 parent,FightDial.Layout dial)
        {
            // System.Numerics uses row vectors. Unity uses column vectors.
            // Apply the parent's scale and translation to the whole indicator,
            // including its pivot, exactly once.
            var m=dial.NeedleToHud;
            var local=Matrix4x4.identity;
            local.m00=m.M11;local.m01=m.M21;local.m03=m.M31;
            local.m10=m.M12;local.m11=m.M22;local.m13=m.M32;
            return parent*local;
        }

        void DrawDial(float width,float height,float load,Rod rod)
        {
            var dial=new FightDial.Layout(width,height,load);
            const float sizePx=FightDial.Size*FightDial.Scale;
            GUI.color=Color.white;
            GUI.DrawTexture(new Rect(dial.X,dial.Y,sizePx,sizePx),dialFace);
            var previous=GUI.matrix;
            try
            {
                GUI.matrix=DialNeedleMatrix(previous,dial);
                GUI.DrawTexture(new Rect(0,0,FightDial.NeedleWidth,FightDial.NeedleHeight),dialNeedle);
            }
            finally { GUI.matrix=previous; }
            for(int sign=-1;sign<=1;sign+=2)
            {
                bool on=guide.Turn==sign;
                float size=on ? 1:.77f;
                float w=FightDial.ArrowWidth*size,h=FightDial.ArrowHeight*size;
                var rect=new Rect(dial.ArrowX(sign)-w*.5f,dial.ArrowY-h*.5f,w,h);
                GUI.DrawTextureWithTexCoords(rect,on ? brightArrow:quietArrow,
                    sign<0 ? new Rect(1,0,-1,1):new Rect(0,0,1,1));
            }
            bool loose=guide.Hint==RodHint.Slack;
            if(rod.Warning || rod.Surge || loose || load>=.72f)
            {
                string status=load>=.72f ? "HIGH":loose ? "SLACK":rod.Warning ? "RUN SOON":"RUN";
                float w=rod.Warning ? 120:84;
                float badge=dial.BadgeRight, middle=dial.BadgeY;
                float text=TextWidth(status,20); // Ends at the badge's right edge, as before.
                Print(new Rect(badge-(w+text)/2,middle-15,text+2,30),status,20,Tone(load>=.72f ? signalRed:loose || rod.Warning ? honey:seaGlass,out _));
            }
        }

        void RodHud(Rod rod,int rail,float width,float height)
        {
            if(Event.current.type!=EventType.Repaint) return;
            var old=GUI.color;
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
                    if(layout.Place(mx-22,my-31,44,62,out var mark))
                    {
                        mx=mark.X+22;my=mark.Y+31;
                        TickMark(mx,my,44,62,Ink);
                        TickMark(mx,my-8,10,29,Amber);
                        TickMark(mx,my+17,10,10,Amber);
                    }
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
            GUI.color=old;
            Centred(action,x,height-46,27);
        }

        string FishingPrompt(Sailor self,float width,float height,string fallback)
        {
            PassCue(width,height);
            if(Deck.Big || HoldingIceTool)return fallback; // Only Tin Minnow has rods, so nobody swings a fish aboard to catch. Nor do hands on a mallet or a pusher.
            var fish=latest.Fishing;
            var h=fish.Hold;
            int n=fish.Owned(Me);
            var phase=fish.At(n).Phase;
            if(phase!=RodPhase.Fighting) guide=default;
            bool focused=phase==RodPhase.Dip || phase==RodPhase.Fighting;
            if(stats && !menu && n>=0)
            {
                var trace=fish.At(n);
                GUI.Box(new Rect(16,479,425,66),
                    $"Rail {n+1}    Hook {trace.Fish}    {trace.Phase}    Rev {trace.Revision}    Box rev {h.Revision}\n"+
                    $"Depth {trace.Depth:F2} m     Slack {trace.Slack:F2} m     Pull {trace.Pull:+0.00;-0.00;0}\n"+
                    $"Load {LoadRatio(trace):P0}    Payout {trace.Payout:F1} m    Pitch {pitch:F0}");
            }
            if(h.Carrier==Me) return Fishery.AtPad(self.Pos,h.Pad) ?
                "R  Latch the box here" : $"Carry to pad {h.Pad+1}     G  Put down";
            if(n<0)
            {
                if(!CrewRules.Available(self,latest.Box.Owner,latest.Line.User) || CrewRules.Rescue(Focus(self))) return fallback;
                if(self.Hands==HandPose.Cuff) return self.Gloves!=0 ? "Grip gloves on" : "Grip gloves returned";
                if(CanReceive(self) && IceAccess.AtRack(self,latest.Cargo))
                    return self.Gloves!=0 ? "E  Put down gloves":"E  Put on gloves";
                if(raised && CanReceive(self)) return self.Gloves!=0 ? "Hands up    /    Grip gloves":"Hands up";
                int loose=fish.ClosestFish(self.Pos,latest.Cargo);
                pickFish=loose;
                if(loose>=0)return "R  Pick up fish";
                if(CanReceive(self))
                    for(int j=0;j<6;j++) if(fish.At(j).Phase==RodPhase.Thrown) return "Hold LMB   Catch";
                if(Deck.Nearby(self.Pos,self.Mode,latest.Cargo)==Fixture.Ice && h.Count==0 && !WorkingRail(self))
                    return latest.Ice==0 ? "E  Open ice chest":"E  Close ice chest";
                if(AtTub(self,h))
                {
                    if(latest.Ice==0) return Deck.Nearby(self.Pos,self.Mode,latest.Cargo)==Fixture.Ice ?
                        "E  Open ice chest" : "Go to the ice chest on the left";
                    if(!BoxWork(self,h)) return "Hold LMB  Catch     E  "+LidWords;
                    return "E  "+boxJobs[(int)h.Stage].Words+LidKey(self);
                }
                n=Fishery.Nearest(self.Pos);
                if(n<0) return string.IsNullOrEmpty(fallback) && CanReceive(self) ? "Hold LMB   Catch":fallback;
                if(Rigging.Masked(Rigged,n))return fallback;
                var nearby=fish.At(n);
                if(nearby.Phase==RodPhase.Escaped && nearby.Owner==0) return "The fish is back in the sea    R  Take rod again";
                if(nearby.Phase==RodPhase.Held) return "Crew carrying this catch to the chest";
                if(nearby.Handling) return "Move closer to the loose fish";
                if(nearby.Challenger==Me) return "Wait for the angler to let go";
                if(nearby.Challenger!=0) return "Rod handoff in progress";
                if(nearby.Owner!=0) return $"R  Request rod {n+1} from {NameOf(nearby.Owner)}";
                bool rides=!string.IsNullOrEmpty(fallback) && Ski.Ready(latest.Hull) && Deck.Nearby(self.Pos,self.Mode,latest.Cargo)==Fixture.Board; // At the water ski, which a rod is close to.
                if(h.Full && !nearby.Fishing) return rides?fallback:"Hold is full. Return to port";
                if(rides)return fallback+$"     R  Take rod {n+1}";
                return $"R  Take rod {n+1}"+(nearby.Fish!=0 ? "   /   Fish on!" : "");
            }

            var r=fish.At(n);
            if(focused && !menu)
            {
                RodHud(r,n,width,height);
                if(r.Challenger!=0)
                {
                    Centred($"{NameOf(r.Challenger)} wants the rod    E  Pass    Q  Keep",width/2,height-240,20);
                    Keys.Lend("R");
                }
                return null; // Suppress the generic interaction strip for this frame.
            }
            if(r.Challenger!=0) return $"{NameOf(r.Challenger)} wants the rod    R  Pass    Q  Keep    {r.Tug*Motor.Dt:F1}s";
            switch(r.Phase)
            {
                case RodPhase.Held:
                    var kind=fish.Kind(r);
                    if(!RodFish.Sells(kind))return MenuWords.Fish(kind)+"  Nobody buys it     R  Throw it back";
                    if(!Fishery.AtIce(self.Pos,latest.Cargo))
                    {
                        if(self.Gloves==0 && FishGrip.Strength(r)>.15f)return windRail==n?"Release LMB  Throw · Fish thrashing":"Hold LMB  Throw · Fish thrashing";
                        return windRail==n?"Release LMB  Throw     RMB  Cancel":"Hold LMB  Throw fish     G  Put down";
                    }
                    return latest.Ice==0 ? "E  Open ice chest" : h.Netted ? "Pack the net fish first     G  Put down" : "E  Ice the fish     R  "+LidWords;
                case RodPhase.Waiting:
                    if(r.Wary && r.Source>=0) return "Fish are spooked. Wait for a dip";
                    return "Wait for a full dip     X  Reel in";
                case RodPhase.Dip:
                case RodPhase.Fighting:return "";
                case RodPhase.Alongside:return h.Full ? "Hold is full     X  Release fish" : fish.CanLift ? "LMB  Swing fish aboard" :
                    fish.Pending>0 ? "Pick up the loose fish     G  Put down rod" : "Stow the box     G  Put down rod     X  Release fish";
            }
            if(h.Full) return "Hold is full     G  Put down rod";
            string note=r.Phase==RodPhase.Escaped ? "Fish slipped the slack line" : r.Phase==RodPhase.Missed ? "Missed!" : r.Phase==RodPhase.Broken ? "Line broke!" :
                r.Phase==RodPhase.EmptyWater ? "No bites" : "Rod "+(n+1);
            if(Mathf.Abs(latest.Throttle)>Fishery.Quiet && Fishery.Outward(self,n) &&
                fish.FeedingAt(Fishery.CastPoint(self,n,latest.Hull))>=0)
                return "Engine scares the fish    LMB  Cast";
            if(!Fishery.Outward(self,n)) return "Face out over the rail     G  Put down rod";
            if(r.Phase==RodPhase.Escaped || r.Phase==RodPhase.Missed || r.Phase==RodPhase.Broken || r.Phase==RodPhase.EmptyWater)
                return note+"     LMB  Cast again     G  Put down rod";
            return "LMB  Cast     B  Bait ("+(r.Bait==0 ? "Strip":"Flash jig")+")";
        }
    }
}

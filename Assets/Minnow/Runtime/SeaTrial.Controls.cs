using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
namespace Minnow
{
    public sealed partial class SeaTrial
    {
        string address="127.0.0.1",port="7777",joinPort="7777"; // Host to join, the port this player hosts on, and that host's port.
        float orbitHeight=24;
        const float WaitNotice=.5f; // Seconds of waiting for the host before the screen says so.
        float waitFrom=-1;          // When this wait began, in Time.unscaledTime. -1 while not waiting.
        bool waiting,voiceSettings,menu,stats=false,jump,exterior,wasLocal=true,atHelm,riding; // wasLocal: yaw was measured from the bow in the last frame. riding: they were water skiing in it.
        float pitch,yaw,fov,sensitivity,roll,fps,eyeHeight=1.63f;
        static void Lock() {Cursor.lockState=CursorLockMode.Locked;Cursor.visible=false;}
        static void Unlock() {Cursor.lockState=CursorLockMode.None;Cursor.visible=true;}
        void LoadComfort()
        {
            focusFish=PlayerPrefs.GetInt("minnow.fishFocus",1)!=0;
            compact=PlayerPrefs.GetInt("minnow.compact")==1;
            showSonar=PlayerPrefs.GetInt("minnow.sonar",1)==1;
            sensitivity=PlayerPrefs.GetFloat("minnow.look",.12f);
            fov=PlayerPrefs.GetFloat("minnow.fov",78);
            roll=PlayerPrefs.GetFloat("minnow.roll",.12f);
            motion=PlayerPrefs.GetFloat("minnow.motion",.65f);
            screenWater=PlayerPrefs.GetFloat("minnow.screenWater",.75f);
            contactVolume=PlayerPrefs.GetFloat("minnow.contacts",1);
            quietCabin=PlayerPrefs.GetInt("minnow.quietCabin",0)!=0;
            guideOn=PlayerPrefs.GetInt(GuidePref,1)!=0;lessons.Marks=PlayerPrefs.GetInt(TipPref,0);
        }
        // Keeps the choices of the F1 menu and the main menu's settings on this computer.
        void SaveComfort()
        {
            PlayerPrefs.SetFloat("minnow.look",sensitivity);
            PlayerPrefs.SetFloat("minnow.fov",fov);
            PlayerPrefs.SetFloat("minnow.roll",roll);
            PlayerPrefs.SetFloat("minnow.motion",motion);
            PlayerPrefs.SetFloat("minnow.screenWater",screenWater);
            PlayerPrefs.SetFloat("minnow.contacts",contactVolume);
            PlayerPrefs.SetInt("minnow.quietCabin",quietCabin ? 1:0);
            PlayerPrefs.SetInt("minnow.compact",compact ? 1:0);
            PlayerPrefs.SetInt("minnow.sonar",showSonar ? 1:0);
            SaveDeckOptions();PlayerPrefs.Save();
        }
        // View and comfort choices, shared by the F1 menu and the main menu's settings.
        void ComfortOptions()
        {
            GraphicsOptions();
            MenuLook.Title("View");
            SetGuide(MenuLook.Switch(guideOn,"Tips"));
            compact=MenuLook.Switch(compact,"Small instruments at the wheel");
            showSonar=MenuLook.Switch(showSonar,"Sonar at the wheel");
            FishingFocusOption();
            fov=MenuLook.Slide("Field of view",fov,55,105,Mathf.RoundToInt(fov)+"°");
            sensitivity=MenuLook.Slide("Mouse speed",sensitivity,.025f,.45f);
            MenuLook.Title("Motion");
            roll=MenuLook.Slide("Tilt with the boat",roll,0,1);
            PresenceMenu();
        }
        void Update()
        {
#if DEVELOPMENT_BUILD
            if(groundsCrew!=null || lineDrill!=null || netCrew!=null || shipDrill!=null || crabDrill!=null || iceDrill)return;
#endif
            #if UNITY_EDITOR
            if(stormTake)return;
            #endif
            if(evidence!=null)return;
#if DEVELOPMENT_BUILD
            if(testCrew!=null)return; // The test script plays instead of the keyboard.
#endif
            fps=Mathf.Lerp(fps,1/Mathf.Max(.001f,Time.unscaledDeltaTime),.075f);
#if DEVELOPMENT_BUILD || UNITY_EDITOR
            if(UpdateNetTrial())return;
#endif
            var k=Keyboard.current;var mouse=Mouse.current;
            if(mouse!=null)winch.Frame(mouse.leftButton.wasPressedThisFrame,mouse.leftButton.wasReleasedThisFrame,mouse.leftButton.isPressed,
                mouse.rightButton.wasPressedThisFrame,mouse.rightButton.isPressed,k!=null && k.leftShiftKey.isPressed);
            if (k==null || local==null || !local.IsSpawned) return;
            if(ScreenState!=PortView.Sailing || menu || latest.RecoveryClock.Active || !Application.isFocused)
                CancelPass();
            if(ScreenState!=PortView.Sailing || menu){wheel=clearing=tuning=kneeling=false;aimedBolt=-1;} // Nobody keeps the hook or a bolt ashore.
            if(latest.RecoveryClock.Active)
            {
                if(k.spaceKey.wasPressedThisFrame) SkipRecovery();
                if(k.escapeKey.wasPressedThisFrame) {menu=!menu;if(menu) Unlock();else Lock();}
                return;
            }
            if(ScreenState==PortView.Waiting) {saleHeld=0;jump=false;Unlock();waiting=true;return;}
            if(waiting) {waiting=false;if((!AtPier || ashore) && !menu) Lock();}
            if(DeskInput())
            {
                if(reviewing)
                {
                    if(k.escapeKey.wasPressedThisFrame)reviewing=false;
                    else PlotInput(k,mouse);
                }
                else HarborInput(k,mouse);
                return;
            }
            if(ChartKeys(k,latest.Get(Me)))return;
            bool ask=k.escapeKey.wasPressedThisFrame || k.f1Key.wasPressedThisFrame || menuNext && !chartOpen; // Open or close the menu now.
            if(ask && chartOpen && orders.Waiting)
            {
                // The host has not answered every chart change yet. Close the chart first, so none is lost.
                chartWanted=ask=false;menuNext=true;
            }
            if (ask)
            {
                menuNext=false;saleHeld=0;
                menu=!menu;
                captionEnd=0;
                if (menu) {chartOpen=chartWanted=false;movingNode=-1;wheel=false;EndGrip();CancelPass();Unlock();}
                else ClosePause();
                return;
            }
            if (k.f3Key.wasPressedThisFrame) stats=!stats;
            if (menu) return;
            var self=latest.Get(Me);
            if (self.Id==0) return;
            if(CheckChart(k,mouse,self))return;
            if(OrderInput(mouse,self)) {CancelPass();saleHeld=0;return;}
            if(!TuneInput(self,k,mouse) && !ClearInput(self,k,mouse) && mouse!=null)
            {
                Vector2 delta=mouse.delta.ReadValue()*sensitivity*GlassSpeed;
                yaw=Mathf.Repeat(yaw+delta.x,360);turned+=Time.unscaledDeltaTime;
                if (exterior) orbitHeight=Mathf.Clamp(orbitHeight-delta.y,10,69);
                else pitch=Mathf.Clamp(pitch-delta.y,-83,83);
            }
            PelicanInput(self,mouse); // Stops no other key.
            if(SlapInput(k)){NetStop(self,k);return;} // The winch's emergency stop works in any frame.
            PowerInput(k,self);
            DamageInput(k,self);
            if(returnClock.Active) return;
            if(SkiInput(self,k,mouse))return;
            if(TrailInput(self,k))return;
            if(LookoutInput(self,k,mouse))return;
            if(PotInput(self,k))return;
            if(JunkInput(k))return;
            if(ViceInput(self,k)) return;
            if(board!=null && board.Lines!=0 && (self.Mode==Mode.Deck || self.Mode==Mode.Helm))
            {
                if(k.mKey.wasPressedThisFrame && (board.Tied || Harbor.Safe(latest.Hull,DockSkill)))
                {
                    saleHeld=0;CancelPass();
                    Request(board.Tied ? PortAction.CastOff:PortAction.Tie);
                    return;
                }
                if(board.Tied && Harbor.Safe(latest.Hull,DockSkill) && k.hKey.isPressed)
                {
                    CancelPass();
                    // Require a fresh press after tying up. Release or a menu cancels the hold.
                    if(k.hKey.wasPressedThisFrame) saleHeld=.001f;
                    if(saleHeld>0) saleHeld+=Mathf.Min(.1f,Time.unscaledDeltaTime);
                    if(saleHeld>=SaleSeconds)
                    {
                        saleHeld=0;
                        Request(PortAction.Bell);
                    }
                    return;
                }
            }
            if(saleHeld>0 && board!=null && board.Tied && !k.hKey.isPressed)cancelledUntil=Time.unscaledTime+1;
            saleHeld=0;
            // The host refuses gear to hands that are up for a catch, or for a moment after it. PassInput would lower them only after the order for the gear.
            if(k.eKey.wasPressedThisFrame || k.rKey.wasPressedThisFrame || k.gKey.wasPressedThisFrame)CancelPass();
            if(!clearing && !tuning && !KrakenInput(self,k,mouse) && !SealInput(self,mouse) && !NetStop(self,k) && !HarpoonInput(self,k,mouse) && !NetInput(self,k,mouse) && !HaulInput(self,k) && !SquidInput(self,k) && !TunaInput(self,k) && !GillInput(self,k) && !LineInput(self,k,mouse) && !ShipInput(self,k) && !IceInput(self,k,mouse))
            {
                PassInput(self,k,mouse);
                if(self.Mode==Mode.Ghost) EndGrip();
                else if(!FishInput(self,k,mouse)) CrewInput(self,k,mouse);
            }
            ReelSound();
            if (board==null && k.f6Key.wasPressedThisFrame) local.UseRpc(ActionKey.Overboard);
            if (board==null && k.f7Key.wasPressedThisFrame) local.UseRpc(ActionKey.Respawn);
            if (k.cKey.wasPressedThisFrame && latest.Pilot==Me) exterior=!exterior;
            if (k.xKey.wasPressedThisFrame && latest.Pilot==Me)
                local.UseRpc(latest.Anchored==AnchorState.Up ? ActionKey.DropAnchor:ActionKey.RaiseAnchor);
            if (k.spaceKey.wasPressedThisFrame && self.Mode==Mode.Deck && !self.Holding) jump=true;
            if (!net.IsHost || company!=null) return;
            if (k.digit1Key.wasPressedThisFrame) Preset(0);
            if (k.digit2Key.wasPressedThisFrame) Preset(1);
            if (k.digit3Key.wasPressedThisFrame) Preset(2);
            if (k.f8Key.wasPressedThisFrame) ResetTrial();
            if (k.f9Key.wasPressedThisFrame) sim.Box.Restore();
            if (k.f10Key.wasPressedThisFrame) Practice(false);
            if (k.f11Key.wasPressedThisFrame) Practice(true);
        }
        readonly WinchMouse winch=new WinchMouse(); // This player's mouse at the ring net's winch. It counts their presses for every input.
        double turned; // Running total of the frames that read the mouse, seconds. Commands carry it in milliseconds, starting over at 65,536.
        Command ReadCommand(int seq)
        {
#if DEVELOPMENT_BUILD
            if(groundsCrew!=null)return GroundsInput(seq);
            if(lineDrill!=null)return DrillInput(seq);
            if(netCrew!=null)return NetDrillInput(seq);
            if(shipDrill!=null)return ShipDrillInput(seq);
            if(crabDrill!=null)return CrabDrillInput(seq);
            if(iceDrill)return new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
#endif
            #if UNITY_EDITOR
            if(stormTake)return StormCommand(seq);
            #endif
#if DEVELOPMENT_BUILD
            if(testCrew!=null)return TestInput(seq);
#endif
            bool tap=grab;grab=false; // Used up here, so a click before the chart or a menu opened can't come out later.
            var aim=TableAim(); // Correction for their hand on a sorting table, degrees.
            var cmd=new Command{Seq=seq,Yaw=yaw,Pitch=pitch,HandYaw=aim.Yaw,HandPitch=aim.Pitch,Drawn=(ushort)(long)(turned*1000),Press=winch.Presses};
#if DEVELOPMENT_BUILD || UNITY_EDITOR
            if(netScript){cmd.Press=0;DriveNetTrial(ref cmd);return cmd;}
#endif
            var k=Keyboard.current;
            if(releaseButtons && !chartOpen)return cmd;
            if(k!=null && Application.isFocused && !menu && ScreenState==PortView.Sailing && KeepChart && HasChart(latest.Get(Me)))
            {
                cmd.Panel=1;if(k.qKey.isPressed)cmd.Keys|=Buttons.Brace;
                jump=false;return cmd;
            }
            if(chartOpen)return cmd; // Closing. The click that closed it must not reach the deck.
            if (k!=null && Application.isFocused && !menu && !wheel && (ScreenState==PortView.Sailing || Walking))
            {
                cmd.Panel=(byte)(k.bKey.isPressed ? 2:k.nKey.isPressed && !HasChart(latest.Get(Me)) ? 1:0);
                cmd.X=(k.dKey.isPressed ? 1:0)-(k.aKey.isPressed ? 1:0);
                cmd.Z=(k.wKey.isPressed ? 1:0)-(k.sKey.isPressed ? 1:0);
                if(AtLamps)cmd.X=cmd.Z=0; // These keys work the lamps.
                if (latest.Pilot==Me ? k.spaceKey.isPressed:k.leftShiftKey.isPressed) cmd.Keys|=Buttons.Sprint; // At the wheel: the hard stop.
                if (k.leftCtrlKey.isPressed) cmd.Keys|=Buttons.Duck;
                if (latest.Pilot==Me ? k.hKey.isPressed && board?.Tied!=true:k.tKey.isPressed || handwheel) cmd.Keys|=Buttons.Work; // At the wheel: the horn. Tied up, H sells the catch.
                if (k.qKey.isPressed) cmd.Keys|=Buttons.Brace;
                if (Mouse.current!=null && Mouse.current.rightButton.isPressed) cmd.Keys|=Buttons.Ease;
                if (jump) cmd.Keys|=Buttons.Jump;
                if (tap) cmd.Keys|=Buttons.Reel;
                if (activeGesture!=0 && k.eKey.isPressed) cmd.Keys|=Buttons.Grip;
                bool click=Mouse.current!=null && Mouse.current.leftButton.isPressed;
                harpoonPress=click && (harpoonPress || HarpoonMine);
                if (click && !harpoonPress && !raised && windRail<0 && activeGesture==0 && latest.Box.Owner!=Me && latest.Get(Me).Mode!=Mode.Ski) cmd.Keys|=Buttons.Reel;
                if(AtNetControl || AskedNet)cmd.Keys=winch.Keys(cmd.Keys);
                RepairCommand(latest.Get(Me),ref cmd);
            }
            jump=false;
            Stumble(ref cmd);
            if(SlapPlanted){cmd.X=cmd.Z=0;cmd.Keys=0;} // As the host does, so a guest does not predict a step.
            return cmd;
        }
        // The horizon of the camera of sailor s aboard hull f. It leans with the boat only as far as the player's own setting.
        Quaternion Tilt(Sailor s,Frame f)=>s.Local ? Quaternion.Slerp(Quaternion.Euler(0,f.Heading,0),f.Rotation.U(),HullTilt(s)) :
            s.FromBow ? Quaternion.Euler(0,f.Heading,skiTilt) : Quaternion.identity;
        void CameraPose(Sailor s,Frame f)
        {
            if (s.FromBow!=wasLocal)
            {
                yaw=Mathf.Repeat(yaw+(s.FromBow ? -f.Heading : f.Heading),360);
                wasLocal=s.FromBow;
            }
            if (s.Mode==Mode.Helm && !atHelm) yaw=pitch=0;
            if (s.Mode==Mode.Ski)
            {
                float swing=SkiView.Facing(s,f).eulerAngles.y-f.Heading; // From the bow to the way their rope pulls, degrees.
                if (!riding) {yaw=Mathf.Repeat(swing,360);pitch=0;skiSwing=swing;} // Towards the boat, so A and D are the right way round.
                if (s.Rescue==0) yaw=Mathf.Repeat(yaw+Mathf.DeltaAngle(skiSwing,swing),360); // The view turns with the rider, so the rope and hands stay in it. Not while they are reeled in: close to the boat a small step is a big turn.
                skiSwing=swing;
            }
            if (s.Mode==Mode.Trail && !trailing) {yaw=180;pitch=TrailPitch;} // Over the stern.
            atHelm=s.Mode==Mode.Helm;riding=s.Mode==Mode.Ski;trailing=s.Mode==Mode.Trail;
            if (!atHelm && !riding) exterior=false;
            eyes.fieldOfView=fov;
            if (exterior)
            {
                fightCamera=default;
                if (s.Mode==Mode.Ski) {ChaseSkier(s,f);return;}
                Vector3 focus=f.Origin.U()+Vector3.up*1.95f+Quaternion.Euler(0,f.Heading,0)*Vector3.forward*.7f;
                float distance=Mathf.Max(14.8f,8.5f/Mathf.Sin(Mathf.Deg2Rad*fov*.5f))*Deck.Pick(1,1.7f,3); // By length.
                eyes.transform.position=focus+Quaternion.Euler(orbitHeight,f.Heading+yaw,0)*Vector3.back*distance;
                eyes.transform.LookAt(focus);
                return;
            }
            if (PotCamera(s,f)) return;
            var tilt=Tilt(s,f);
            Vector3 up=s.Local ? f.Rotation.U()*Vector3.up : Vector3.up;
            bool standing=(s.Mode==Mode.Helm || s.Afoot) && s.Duck==0;
            float target=tuning || kneeling ? KneelEye:standing ? Deck.Eye(view.heightTrial) : Ski.OnDuck(s) && !Ski.Down(s) ? DuckEye : s.Height-.15f;
            eyeHeight=Mathf.MoveTowards(eyeHeight,target,Time.deltaTime*4.2f);
            eyes.transform.SetPositionAndRotation(s.World(f).U()+up*eyeHeight,tilt*Quaternion.Euler(pitch,yaw,0));
            LeanIn(s,f);
            FrameFishing(s);
            GlassView(s);
        }
        int oceanMode;
        static readonly string[] oceanNames={"Tuned","Stock","Water only","Wake only","No displacement"};
        void SetOceanMode(int mode)
        {
            oceanMode=mode;
            vessel.StockDrive=mode==1;
            if(ocean.Stock!=vessel.StockDrive)ocean.Compare(vessel.StockDrive);
            var fx=ocean.contact;
            if(!fx)return;
            fx.Clear();
            fx.enabled=mode!=2 && mode!=1;
            fx.wake=true;fx.spray=mode!=3;fx.displace=mode!=4;
        }
        void Preset(int index)
        {
            if(sim.Risk.Spatial)
            {
                sim.Risk.Practice(false);
                sim.Risk.Until=-3000;
            }
            ocean.Set(index,1,index);
        }
        void OnGUI()
        {
            GUI.matrix=Matrix4x4.Scale(Vector3.one*Mathf.Min(Screen.width/1120f,Mathf.Clamp(Screen.height/850f,.65f,1.7f)));
            float width=Screen.width/GUI.matrix.m00, height=Screen.height/GUI.matrix.m11;
            if(local==null){MainMenu(width,height);return;}
            if(latest.RecoveryClock.Active) {RecoveryHud(width,height);return;}
            if(ScreenState!=PortView.Waiting)waitFrom=-1;
            else
            {
                if(waitFrom<0)waitFrom=Time.unscaledTime;
                if(Time.unscaledTime-waitFrom<WaitNotice)return; // A new day takes a guest a frame or two.
                MenuLook.Box(new Rect(width/2-190,height/2-70,380,140),MenuLook.Panel);
                MenuLook.Head(new Rect(width/2-170,height/2-58,340,50),"Joining the crew...",28,MenuLook.Cream,TextAnchor.MiddleCenter);
                if(MenuLook.Board(new Rect(width/2-90,height/2+6,180,46),"LEAVE",MenuLook.Red))net.Shutdown();
                return;
            }
            if(AtPier)
            {
                if(reviewing)
                {
                    PaintPlot();
                    if(MenuLook.Board(new Rect(width/2-110,height-46,220,40),"CLOSE CHART  (ESC)",MenuLook.Teal,17))reviewing=false;
                }
                else if(Walking)QuayHud();
                else Desk();
                return;
            }
            Sailor self=latest.Get(Me);
            if (self.Id==0) return;
            var h=latest.Hull;
            WaterOverlay(width,height);
            InkOverlay(width,height);
            if(!menu)
            {
                float scale=DeckDisplay.Scale(Screen.width,Screen.height,hudScale);
                // Keep the full-size gauge below the flood diagnostics on short screens.
                if(stats && ShowingHelm)scale=Mathf.Min(scale,Screen.height/720f);
                GUI.matrix=Matrix4x4.Scale(Vector3.one*scale);
                width=Screen.width/scale;height=Screen.height/scale;
            }
            DeckHud(self,width,height);
            if(!menu && chartOpen)
            {
                PaintPlot();
                if(wheel && Event.current.type==EventType.Repaint)OrderHud(width,height);
                return;
            }
            if (stats && !menu)
            {
                var angles=h.Rotation.U().eulerAngles;
                ulong rtt=net.IsServer ? 0 : transport.GetCurrentRtt(NetworkManager.ServerClientId);
                GUI.Box(new Rect(16,250,421,174),
                    $"{(net.IsHost ? "HOST" : "GUEST")}    {fps:F0} fps    RTT {rtt} ms    Tick {latest.Tick}\n"+
                    $"Ack {self.Ack} / {sequence}     Correction {correction:F3} m    Max {peak:F2}\n"+
                    $"Pitch {Mathf.DeltaAngle(0,angles.x):F1}°    Lift {latest.Support/1000:F1} kN    Sea {latest.Sea+1}\n"+
                    $"Local {h.Local(self.World(h)).U():F2}    Ring {latest.Line.State}\n"+
                    $"Water queries {ocean.Samples}    Fallbacks {ocean.Misses}\n"+
                    $"Display {ocean.DisplaySamples}   Misses {ocean.DisplayMisses}   Spikes {ocean.Spikes}\n"+
                    (ocean.Unavailable?"WATER UNAVAILABLE   /   Invalid run\n":
                    $"Wake {ocean.contact?.Stations}   Drops {ocean.contact?.Drops}   Decals {ocean.contact?.ActiveDecals}\n")+
                    $"Tote {latest.Box.Mode}    Owner {latest.Box.Owner}    Revision {latest.Box.Revision}\n"+
                    $"Spray and prints {effectCount}    Entries {WaterEntries}");
            }
            if(!menu)return;
            PauseMenu();
        }
    }
}

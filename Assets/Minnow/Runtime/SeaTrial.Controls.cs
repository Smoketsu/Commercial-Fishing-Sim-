using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
namespace Minnow
{
    public sealed partial class SeaTrial
    {
        string address="127.0.0.1",port="7777";
        float orbitHeight=24;
        bool waiting,voiceSettings,menu,stats=false,jump,exterior,wasLocal=true,atHelm;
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
            if (k==null || local==null || !local.IsSpawned) return;
            if(ScreenState!=PortView.Sailing || menu || latest.RecoveryClock.Active || !Application.isFocused)
                CancelPass();
            if(ScreenState!=PortView.Sailing || menu) wheel=false;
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
                else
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
                    SaveDeckOptions();PlayerPrefs.Save();Lock();
                }
                return;
            }
            if (k.f3Key.wasPressedThisFrame) stats=!stats;
            if (menu) return;
            var self=latest.Get(Me);
            if (self.Id==0) return;
            if(CheckChart(k,mouse,self))return;
            if(OrderInput(mouse,self)) {CancelPass();saleHeld=0;return;}
            if (mouse!=null)
            {
                Vector2 delta=mouse.delta.ReadValue()*sensitivity;
                yaw=Mathf.Repeat(yaw+delta.x,360);
                if (exterior) orbitHeight=Mathf.Clamp(orbitHeight-delta.y,10,69);
                else pitch=Mathf.Clamp(pitch-delta.y,-83,83);
            }
            PowerInput(k,self);
            DamageInput(k,self);
            if(returnClock.Active) return;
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
            if(!NetInput(self,k,mouse) && !HaulInput(self,k) && !LineInput(self,k,mouse) && !ShipInput(self,k) && !IceInput(self,k,mouse))
            {
                PassInput(self,k,mouse);
                if(self.Mode==Mode.Ghost) EndGrip();
                else if(!FishInput(self,k,mouse)) CrewInput(self,k,mouse);
            }
            ReelSound();
            if (board==null && k.f6Key.wasPressedThisFrame) local.UseRpc(ActionKey.Overboard);
            if (board==null && k.f7Key.wasPressedThisFrame) local.UseRpc(ActionKey.Respawn);
            if (k.cKey.wasPressedThisFrame && latest.Pilot==Me) exterior=!exterior;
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
            var cmd=new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
#if DEVELOPMENT_BUILD || UNITY_EDITOR
            if(netScript){DriveNetTrial(ref cmd);return cmd;}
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
                if (k.leftShiftKey.isPressed) cmd.Keys|=Buttons.Sprint;
                if (k.leftCtrlKey.isPressed) cmd.Keys|=Buttons.Duck;
                if (k.tKey.isPressed || handwheel) cmd.Keys|=Buttons.Work;
                if (k.qKey.isPressed) cmd.Keys|=Buttons.Brace;
                if (Mouse.current!=null && Mouse.current.rightButton.isPressed) cmd.Keys|=Buttons.Ease;
                if (jump) cmd.Keys|=Buttons.Jump;
                if (activeGesture!=0 && k.eKey.isPressed) cmd.Keys|=Buttons.Grip;
                if (!raised && windRail<0 && activeGesture==0 && latest.Box.Owner!=Me && Mouse.current!=null && Mouse.current.leftButton.isPressed) cmd.Keys|=Buttons.Reel;
            }
            jump=false;
            return cmd;
        }
        void CameraPose(Sailor s,Frame f)
        {
            if (s.Local!=wasLocal)
            {
                yaw=Mathf.Repeat(yaw+(s.Local ? -f.Heading : f.Heading),360);
                wasLocal=s.Local;
            }
            if (s.Mode==Mode.Helm && !atHelm) yaw=pitch=0;
            atHelm=s.Mode==Mode.Helm;
            if (!atHelm) exterior=false;
            eyes.fieldOfView=fov;
            var horizon=Quaternion.Euler(0,f.Heading,0);
            if (exterior)
            {
                fightCamera=default;
                Vector3 focus=f.Origin.U()+Vector3.up*1.95f+horizon*Vector3.forward*.7f;
                float distance=Mathf.Max(14.8f,8.5f/Mathf.Sin(Mathf.Deg2Rad*fov*.5f))*Deck.Pick(1,1.7f,3); // By length.
                eyes.transform.position=focus+Quaternion.Euler(orbitHeight,f.Heading+yaw,0)*Vector3.back*distance;
                eyes.transform.LookAt(focus);
                return;
            }
            var tilt=s.Local ? Quaternion.Slerp(horizon,f.Rotation.U(),HullTilt(s)) : Quaternion.identity;
            Vector3 up=s.Local ? f.Rotation.U()*Vector3.up : Vector3.up;
            bool standing=(s.Mode==Mode.Helm || s.Afoot) && s.Duck==0;
            float target=standing ? Deck.Eye(view.heightTrial) : s.Height-.15f;
            eyeHeight=Mathf.MoveTowards(eyeHeight,target,Time.deltaTime*4.2f);
            eyes.transform.SetPositionAndRotation(s.World(f).U()+up*eyeHeight,tilt*Quaternion.Euler(pitch,yaw,0));
            FrameFishing(s);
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
        static float Slider(string label,float n,float min,float max)
        {
            GUILayout.Label(label+"   "+n.ToString("0.00"));
            return GUILayout.HorizontalSlider(n,min,max);
        }
        void OnGUI()
        {
            GUI.matrix=Matrix4x4.Scale(Vector3.one*Mathf.Min(Screen.width/1120f,Mathf.Clamp(Screen.height/850f,.65f,1.7f)));
            float width=Screen.width/GUI.matrix.m00, height=Screen.height/GUI.matrix.m11;
            if (local==null)
            {
                GUILayout.BeginArea(new Rect(34,40,360,748),GUI.skin.box);
#if MINNOW_COMMERCIAL
                GUILayout.Label("<b> COMMERCIAL LEDGER TRIAL    /    Separate save </b>");
#else
                GUILayout.Label("<b> TIN MINNOW    /    FULL LOOP    0.9 </b>");
#endif
                GUILayout.Space(8);
                GUI.enabled=!Busy; // Locks the text too, so it cannot change while a join code is looked up.
                GUILayout.Label("Callsign    /    Use the same name to rejoin");
                skipper=GUILayout.TextField(skipper,16);
                GUILayout.Label("Host save slot    /    New name for a new company");
                slotName=GUILayout.TextField(slotName,16);
                GUILayout.Label("Host's join code    /    Or their IPv4 address");
                address=GUILayout.TextField(address,48);
                GUILayout.Label("UDP port    /    Not used with a join code");port=GUILayout.TextField(port,5);
                online=GUILayout.Toggle(online,"Host online    /    Code is on the desk and in F1");
#if MINNOW_COMMERCIAL
                ledgerOnly=GUILayout.Toggle(ledgerOnly,"Host simulated fittings in this trial slot");
#endif
                allowPranks=GUILayout.Toggle(allowPranks,"Allow crew pranks when hosting");
                if (GUILayout.Button("Host company    /    Start or resume",GUILayout.Height(34))) Connect(true,true);
#if MINNOW_COMMERCIAL && (UNITY_EDITOR || DEVELOPMENT_BUILD)
                if (GUILayout.Button("New test company    /    First contract already cleared",GUILayout.Height(26))) HostTestCompany();
#endif
                if (GUILayout.Button("Join crew",GUILayout.Height(34))) Connect(false);
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("Practice    /    Moving grounds seed",GUILayout.Height(30))) DynamicTrial();
                testSeed=GUILayout.TextField(testSeed,11,GUILayout.Width(90));
                GUILayout.EndHorizontal();
                if (GUILayout.Button("Practice    /    Original fixed schools",GUILayout.Height(30))) HostTrial();
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("Practice  /  Host net rig",GUILayout.Height(30))) HostNetTrial();
                if(GUILayout.Button("Join net rig",GUILayout.Height(30))) Connect(false,false,true);
                GUILayout.EndHorizontal();
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("Practice  /  Host net fishing",GUILayout.Height(30))) HostNetFishing();
                if(GUILayout.Button("Join net fishing",GUILayout.Height(30))) Connect(false,netRig:true,catching:true);
                GUILayout.EndHorizontal();
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("Practice  /  Host longline kit",GUILayout.Height(30))) HostLineTrial();
                if(GUILayout.Button("Join longline kit",GUILayout.Height(30))) Connect(false,lineRig:true);
                GUILayout.EndHorizontal();
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("Practice  /  Host Blue Heron",GUILayout.Height(30))) HostHeronTrial();
                if(GUILayout.Button("Join Blue Heron",GUILayout.Height(30))) Connect(false,boat:Boat.BlueHeron);
                GUILayout.EndHorizontal();
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("Practice  /  Host Ice Strait",GUILayout.Height(30))) HostIceTrial(false);
                if(GUILayout.Button("On Blue Heron",GUILayout.Height(30))) HostIceTrial(true);
                if(GUILayout.Button("Join",GUILayout.Height(30))) JoinIceTrial();
                GUILayout.EndHorizontal();
                if(HasNorthbound)
                {
                    GUILayout.BeginHorizontal();
                    if(GUILayout.Button("Practice  /  Host Northbound",GUILayout.Height(30))) HostNorthboundTrial();
                    if(GUILayout.Button("Join Northbound",GUILayout.Height(30))) Connect(false,boat:Boat.Northbound);
                    GUILayout.EndHorizontal();
                }
                GUI.enabled=true;
                if ((running || dialing) && GUILayout.Button("Cancel")) CancelStart();
                GUILayout.Label(status);
                GUILayout.EndArea();return;
            }
            if(latest.RecoveryClock.Active) {RecoveryHud(width,height);return;}
            if(ScreenState==PortView.Waiting)
            {
                if(GUI.Button(new Rect(width/2-90,height/2,180,30),"Disconnect")) net.Shutdown();
                GUI.Box(new Rect(width/2-150,height/2-38,300,32),"Synchronizing crew and day…");
                return;
            }
            if(AtPier)
            {
                if(reviewing)
                {
                    PaintPlot();
                    if(GUI.Button(new Rect(width/2-78,height-27,156,25),"Close chart    Esc"))reviewing=false;
                }
                else if(Walking)QuayHud();
                else Desk(width,height);
                return;
            }
            Sailor self=latest.Get(Me);
            if (self.Id==0) return;
            var h=latest.Hull;
            WaterOverlay(width,height);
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
            GUILayout.BeginArea(new Rect(width-365,20,345,Mathf.Min(740,height-28)),GUI.skin.box);
            GUILayout.Label("<b>SEA TRIALS     /     F1 to resume</b>");
            JoinCodeRow();
            if(GUILayout.Button(deckOptions ? "Back to trial controls":"HUD, captions and sound mix")){deckOptions=!deckOptions;voiceSettings=false;}
            if(deckOptions){DeckOptions();GUILayout.EndArea();return;}
            if(GUILayout.Button(voiceSettings ? "Back to trial controls":"Crew voice and per-player volume"))voiceSettings=!voiceSettings;
            if(voiceSettings)
            {
                VoiceControls();
                GUILayout.Label("At sea only. Nearby by default. Hold V for crew radio. Ghosts use radio only. Close this menu to speak.");
                if(GUILayout.Button("Disconnect")) net.Shutdown();
                GUILayout.EndArea();return;
            }
            trialScroll=GUILayout.BeginScrollView(trialScroll);
            GUILayout.Label(latest.Pranks==0?"Rescues only":"Crew pranks on");
            GUILayout.Label("Tab  Trip summary     F3  Diagnostics\nWASD  Move     E  Use     Q  Brace     G  Drop\nR  Rod / fish / pack     LMB  Cast / strike / wind\nRMB  Ease     X  Cut     B  Bait / clear intake\nE  Take / leave helm     C  Camera     N  Monitor\nLMB  Toss / hold to catch     E  Gloves\nMMB  Ping / hold for orders     V  Radio\nP  Pump     T  Patch     Q + T  Seal seam\nM  Tie / cast off     Hold H  Sell and end day");
            if(Rigged==RailKit.Longline)
                GUILayout.Label("Longline     Hold LMB at a tub  Bait     E  Next step\nLMB  Run     Shift + LMB  Slow     RMB  Brake     R  Let out\nX  Emergency stop     Shift + X  Unlock cutting, then\nZ  Cut hook     Shift + Z  Cut line     Ctrl + Z  Abandon"+
                    (net.IsHost && company==null?"\nDelete  Hauler power on or off":""));
            if(Deck.Boat==Boat.Northbound)
                GUILayout.Label("Northbound     E  Use a station     G  Put a basket down\nPots  Stop under 3 kn. LMB  Winch and brake     RMB  Guide, hook and pull\nOne person can work both from either pot station\nSort at the table, lower through the intake, set in a well, latch");
            if(Deck.Boat==Boat.BlueHeron)
                GUILayout.Label("Blue Heron     E  Use a station     R  Open or latch a rack\nG  Put a crate down     Q + walk  Push loose crates\nNet  Stop beside a school, shoot, then haul under 3 kn\nSort, cut and pack to port, feed the chute, stow below, latch");

            if(NetFishing)
                GUILayout.Label("Net     E at the lever  Take winch, hook marker     LMB  Pay out\nShift + LMB  Close the bottom, then haul     RMB  Brake     X  Stop\nAt the well     E  Scoop, tip     R  Take fish     G  Put down"+
                    (net.IsHost && company==null?"\nDelete  Winch power on or off":""));
            if(IceNow!=null)
                GUILayout.Label("Ice     At the tool rack  E  Take mallet     R  Take pusher\nHold LMB  Swing or push     G  Put away\nLand to windward stops the spray");
            compact=GUILayout.Toggle(compact,"Compact helm instruments");
            showSonar=GUILayout.Toggle(showSonar,"Sonar at the wheel");
            fov=Slider("Field of view",fov,55,105);
            FishingFocusOption();
            sensitivity=Slider("Mouse sensitivity",sensitivity,.025f,.45f);
            roll=Slider("Hull tilt influence",roll,0,1);
            PresenceMenu();
            view.heightTrial=GUILayout.Toolbar(view.heightTrial,new[]{"Short","Average","Tall"});
            if(board==null && net.IsHost)GUILayout.Label("Insert  Power trial     Home  Warm intake     End  Jam cutter");
            if(Powered)GUILayout.Label("Aim + U  Use    Y  Select    J  Release    K  Stop    P  Board pump");
            if (board==null && GUILayout.Button("Go overboard    F6")) local.UseRpc(ActionKey.Overboard);
            if (board==null && GUILayout.Button("Respawn aboard    F7")) local.UseRpc(ActionKey.Respawn);
            if (net.IsHost && company==null)
            {
                if (net.ConnectedClientsIds.Count==1)
                    GUILayout.Label("Solo    F10  Practice mate    F11  Catch drill");
                if(GUILayout.Button("F2   Sinking and tow")) ReturnDrill(ReturnKind.Sinking);
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("Moving front")) Drill(false,true);
                if(GUILayout.Button("F4   Squall drill")) Drill(false);
                if(GUILayout.Button("F5   Two leaks")) Drill(true);
                GUILayout.EndHorizontal();
                bool enabledPranks=GUILayout.Toggle(sim.Pranks,"Allow crew pranks");
                if (enabledPranks!=sim.Pranks)
                {
                    allowPranks=enabledPranks;
                    sim.SetPranks(allowPranks);
                    PlayerPrefs.SetInt("minnow.pranks",allowPranks ? 1 : 0);
                }
                GUILayout.Space(8);
                if(net.ConnectedClientsIds.Count==1 && ocean.contact)
                {
                    if(GUILayout.Button("Ocean comparison   /   "+oceanNames[oceanMode]+"   >"))
                        SetOceanMode((oceanMode+1)%oceanNames.Length);
                }
                else GUILayout.Label("HOST     /     Ocean and vessel");
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("1   Calm")) Preset(0);
                if (GUILayout.Button("2   Swell")) Preset(1);
                if (GUILayout.Button("3   Storm")) Preset(2);
                GUILayout.EndHorizontal();
                float gain=Slider("Wave multiplier",ocean.Gain,.1f,1.35f);
                int weather=GUILayout.Toolbar(ocean.Weather,new[]{"Clear","Overcast","Fog"});
                if(!sim.Risk.Spatial)ocean.Set(ocean.SeaState,gain,weather);
                sim.Throttle=Slider("Throttle",sim.Throttle,-.55f,1);
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("Neutral")) sim.Throttle=0;
                if (GUILayout.Button("Stop motion")) {vessel.body.linearVelocity=Vector3.zero;sim.Throttle=0;}
                GUILayout.EndHorizontal();
                GUILayout.Label("Test weight   /   occupied slots block moves");
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("Port")) sim.Shift(-1,vessel.Pose);
                if (GUILayout.Button("Unload")) sim.Shift(0,vessel.Pose);
                if (GUILayout.Button("Starboard")) sim.Shift(1,vessel.Pose);
                GUILayout.EndHorizontal();
                if (GUILayout.Button("Return tote to starboard    F9")) sim.Box.Restore();
                if (GUILayout.Button("Reset hull and crew    F8")) ResetTrial();
            }
            GUILayout.Space(8);
            if (GUILayout.Button("Disconnect")) net.Shutdown();
            GUILayout.EndScrollView();
            GUILayout.EndArea();
        }
        Vector2 trialScroll;
    }
}

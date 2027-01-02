using System;
using System.Numerics;
using V = System.Numerics.Vector3;
namespace Minnow
{
    public static partial class Scenarios
    {
        public static readonly Action[] All={PoweredWater,BracedRepair,WeedGives,PlateBolts,LeakSprays,RepairGrip,BatchRelay,OverloadRace,IsolationAndStop,PowerOwnership,ParkOrWait,AgedCut,IntakeLimits,WinchAuthority,NetHeldButton,NetLostPresses,NetMouse,NetDeployment,NetBreakaway,NetClearance,HoldLimits,ContractQuotas,ContractOffers,RerollDesk,RerollBooks,ContractThreats,ContractWeather,ContractPurchase,ContractFish,ContractPrices,UpgradePurchase,CrewGearPurchase,ReelFight,UpgradeHaul,UpgradeEffects,KitForFish,BoatForFish,FishPlaces,LongTrips,SchoolsInReach,FishMovedJobs,PollockFight,PollockTub,RodFishTable,RodFishThrownBack,RodFishReserves,SalmonDay,SalmonNet,SalmonHeron,FishSizes,FishPrices,FishDistance,FishFreshness,FishTub,FishColours,FishAirborne,FishLook,JobGrounds,JobChartPicture,MenuKeys,MenuCatches,RegionSwitch,NeedleWater,WhiteShelfWater,CareerOldSaves,CareerEndless,CareerDesk,CareerWhole,CommercialTrip,LineKitLayout,LineKitPurchase,LineKitTestCompany,UnpaidGuestReturn,ExposureSurvivesThrow,RouteAndFix,ChartMarkers,ChartQueue,HelmSonar,SounderEvidence,PocketLedger,DynamicRail,CompoundClaims,ChartGeometry,Idle,Jump,Walk,Weight,Station,Recovery,LineRescue,ThrownRing,MovingRescue,RingUnderWay,Permissions,ToteAuthority,ToteMotion,ToteRest,ToteLands,ToteDrawn,ToteLetGo,ToteThrow,ToteHangs,CrewStuck,CrewNotStuck,
            PlantedBoots,LadderSightline,ImmersionRig,SprayBudget,SwimRecovery,RailTransfer,SplashDirection,BoardingPace,EntryCrown,
            CrewReach,CrewLooks,CrewBodies,CrewFeet,CrewStops,CrewStairs,CrewTurns,CrewRenew,GripLifetime,SafeCarry,ThrowAndRecover,ShoveAndCatch,GripCleanup,CrewPermissions,SlapRules,SlapInPort,SlapUnderRoof,
            SixRails,TwoCrewCircuit,AccessRules,ForepeakRecovery,
            ChestEdges,SharedGloves,GloveWindow,GripRelay,GripRecovery,GripProtection,PassSafety,ReservedThrows,HardMiss,WorkingHands,RelayFromHook,PassSettlement,
            TransferLiveFish,RecoverFishingGear,BiteAndBreak,SixRodsOneTub,IceAndStow,FirstFishCircuit,BoatPull,
            TackleKinematics,FishPullsRod,CastTimeline,PassInMotion,
            DiveAndBreach,SlackAndTransfer,SidePressure,BowLength,ContactEffects,BeginnerFight,FullSea,NetRoughSet,FightOnSwell,
            BiteEdge,PumpBudget,PauseAndRegrip,LooseHookRecovery,GuidedSix,
            FocusAndRelease,RodInFrame,DialSweep,ScaledDial,FishRoll,
            QuietApproach,BaitPlans,FalseTap,SchoolPressure,FeedingCues,LooseCatch,PendingBatch,EscapeGate,
            SoloRods,SoloLooseFirst,SoloShare,SoloNet,SoloNetFull,SoloNetMixed,SoloNetLastFish,SoloNetCrowded,SoloNetBesideWinch,SoloNetOtherBox,SoloNetYourWinch,SoloNetWaits,SoloNetCalledAway,SoloNetTakesOver,SoloSquid,SoloTuna,SoloTunaRail,SoloTunaChase,SoloGill,SoloGillMixed,SoloGillFar,SoloHeron,SoloShrimp,SoloScallop,SoloCrab,SoloEmpty,SoloBreaker,SoloRepairs,SoloContract,TestCompanyLedger,TestCompanyDays,TestCompanySaves,TestCompanyTrip,TestCompanyNet,DiceAndDrinks,RowWalk,RowDrinks,RowOdds,RowGames,RowEvening,SkiRide,SkiDuck,SkiFish,SkiPrediction,SkiAshore,JunkAboard,JunkPulls,GnomeThrown,DiscoParty,RavePressed,PartyStalls,TrophyWon,LookoutRoof,LookoutBirds,TuneEngine,TuneNotes,TrailLure,TrailSlow,TrailFlamingo,JoinCodeText,UpdatePieces,UpdateSignature,UpdateTrip,UpdateSwap,GraphicsLevels,ReceiptMath,BellSafety,ReplayRelief,BuyerTrip,TowAndDeadline,CaptainRelief,FrozenWrite,
            FloodRates,SquallResponse,FrontPassage,FrontForecast,FrontShelter,HardStopAndAnchor,AnchorRules,HornAtTheWheel,SpindriftGrowsOffshore,SpindriftFlies,ShoreDepths,RunningAground,StaysAground,GroundingRules,RescueTow,OddCorners,TowRules,LaunchKeepsClear,PatchRace,ExposureRescue,LooseLoad,SwimmerReturns,SwimmerRejoins,SoloCourse,SavedButReportedFailed,WreckLedger,ReturnRules,TowGeometry,JobRules,MateIntoCaptain,LockerTransactions,ReportOrdering,StationJobs,VoiceRoutes,ChartOrders,OperatorBonuses,
            InputAfterOutage,InputAfterFreeze,LateMoves,SharedStationTime,VacatedChart,OffManifestRelief,WalkingCredit,DeckContact,TurningLaunch,WetContacts,CameraComfort,

            WinchRescue,NetHelmRelease,NetMarkerReturn,WinchFeedback,NetPairCycle,NetCatchTrip,NetScriptedSet,NetTips,NetBellBank,NetIceStrait,NetSlowClose,NetFishCount,NetFishDrawn,NetSchoolDrawn,NetMixedRing,NetWellPile,NetForgivingTurn,NetReefClear,NetOwnWater,NetCutAndSpare,NetHands,NetMessyDeck,NetFullBoxes,NetTray,NetIceRush,NetLastTick,NetHerringStock,NetPurchase,
            ThreatPacing,ThreatWaitsForSquall,ThreatAndSquall,SharksAtTheNet,SharksEvaded,SharksScriptedSet,SharksHarpooned,HarpoonAim,HarpoonFlight,HarpoonTurn,HarpoonBuysTime,HarpoonAndRing,HarpoonAndWinch,HarpoonNotInherited,HarpoonFillsHands,
            TunaGrounds,TunaSlick,TunaLost,TunaSide,TunaDay,TunaWords,TunaContract,
            SquidGrounds,SquidLamps,SquidJigging,SquidIcing,SquidNight,SquidSharks,SquidWords,SquidContract,
            PathFollow,PathToTheSide,PathStartsBehind,PathShortNet,PathRules,PathNearLand,PathNetAlone,
            VoiceDevices,VoiceContinuity,BellBankSqualls,SeaUnderCloud,FarSqualls,
            LaunchControl,RudderBurst,PropWash,WakeContinuity,WetShoulder,NightFoam,RegionWater,SurfLines,
            MarineSpeed,MarineDrive,MarineAlarm,HelmRelief,BusyDeck,
            HeronWalk,HeronOverboard,ToteUnderWay,HeronFishing,HeronDump,HeronFullHold,HeronTrouble,HeronDrill,HeronTrawling,HeronDeckFish,HeronNetLook,HeronCraneArm,HeronNetLengths,HeronNetRise,HeronNetAgain,ShrimpTow,ShrimpSorting,ShrimpTrip,ScallopBeds,ScallopTow,ScallopBoulder,ScallopDeck,ScallopLeftRock,ScallopShucking,ScallopTrip,BenchSort,BenchGut,BenchIce,BenchPacket,GillSet,GillCatch,GillAlone,GillRail,GillSeal,GillLoss,GillWords,GillPurchase,GillPen,HeronStability,HeronPurchase,HeronLastTick,QuayWalk,QuayEdge,DisplayWalk,
            IceStraitChart,IceStraitNorthbound,IceStraitShelter,IceStraitFish,IceStraitRegion,IceStraitShapes,SoundingChart,SoundingRegion,SoundingScenery,NoioChart,NoioRegion,NoioJobs,PoleGrounds,PoleBait,PoleFrenzy,PoleSwing,PoleLastBox,PoleTrip,PoleWire,SoloPoles,SoloPolesFull,SoloHandwheel,SoloUnstuck,NoioGround,
            BoatIceDeck,BoatIceDavit,BoatIceCorners,BoatIceFull,BoatIceShapes,BoatIceTools,BoatIceGrowth,BoatIceWash,BoatIcePacket,BoatIceGuide,
            KeysTradePlaces,PromptPictures,DangerWords,FirstTripSteps,TipsRetire,
            NorthboundWalk,NorthboundChute,NorthboundOverboard,NorthboundTote,NorthboundCrab,NorthboundPrompts,NorthboundSorting,NorthboundCrew,NorthboundTrouble,NorthboundStability,NorthboundPurchase,NorthboundCareer,NorthboundLongCareer,BaitBenchWork,BaitInPot,BaitDeckhand,BaitOverboard,MendTears,MendHaul,MendOverboard,MendWaits,HullDents,HullStrikes,
            KrakenPlaces,KrakenLetsGo,KrakenSuckers,KrakenThrow,KrakenAlone,KrakenButton,KrakenAloft,KrakenGrounded,KrakenLines,KrakenSquall,KrakenNewcomers,KrakenLandings,KrakenCrates,KrakenGrooves,KrakenWords,
            TutorialWords,TutorialRods,TutorialNet,TutorialSquid,TutorialRing,TutorialTrawl,TutorialDrawnPath,TutorialShrimp,TutorialPoles,TutorialTowByLand,TutorialCrab,TutorialTuna,TutorialIce,TutorialRepairs,
            LandmarkRoute,WetBoundary,PassageClock,NoFalseMark,SceneryParity,OverBow,
            HudBounds,PanelIcons,ServicePriority,BuyerApproach,CargoForecast,SwimmerArrows,TakeAudience,VoiceEnvelope,DeckLifecycle,WiperSweep,DieselAndHull,SquallAudio,ResidentGulls,
            BirdsShared,BirdsClear,BirdsMakeWay,BirdsRare,BirdsPerched,BirdsFeeding,BirdShapes,PelicansWait,PelicanLandings,PelicanRaids,PelicanFlight,PelicanMixed,PelicanLedger,PelicanSafety,PelicanHands,LooseThings};
        sealed class Sea : ISea { public float Height(V p) => 0; }
        static readonly ISea sea=new Sea();
        /// <summary>Until it is disposed, new companies and rod fish use the first price list, with $25 for any rod fish. For tests of the books and the ice chest that were written in round dollars. They also keep that list working.</summary>
        internal sealed class OldPrices:IDisposable
        {
            readonly byte at=Prices.At;  // The list to go back to.
            public OldPrices(){Prices.Opening=Prices.First;Prices.Use(Prices.First);}
            public void Dispose(){Prices.Opening=Prices.Now;Prices.Use(at);}
        }
        static void Check(bool ok,string message) {if (!ok) throw new Exception(message);}
        static Frame Pose(int tick)
        {
            float t=tick*.02f;
            V p=new V(0,.8f+.22f*MathF.Sin(t),t*2);
            return new Frame(p,Quaternion.CreateFromYawPitchRoll(0,.07f*MathF.Sin(t),.12f*MathF.Sin(2*t)),
                new V(0,.22f*MathF.Cos(t),2),new V(.07f*MathF.Cos(t),0,.24f*MathF.Cos(2*t)),p);
        }
        static void Idle()
        {
            var w=new Watch();
            for(ulong i=1;i<=6;i++) w.Join(i);
            var inputs=new Command[6];
            for(int t=1;t<=30000;t++) w.Tick(inputs,Pose(t-1),Pose(t),sea);
            for(int i=0;i<6;i++) Check(w.Crew[i].Pos==Deck.Spawn(i),"Drift");
        }
        static void Jump()
        {
            Sailor s=default; s.Board(Deck.Spawn(0));
            Frame f=Pose(0);
            V expected=f.At(s.World(f))+V.UnitY*5.15f;
            Motor.Step(ref s,new Command{Keys=Buttons.Jump},f,f,sea,0);
            Check(s.Mode==Mode.Air && V.Distance(expected,s.Velocity)<.0001f,"Takeoff");
            for(int t=1;t<90;t++) Motor.Step(ref s,default,Pose(t-1),Pose(t),sea,0);
            Check(s.Mode==Mode.Deck && s.Pos.Y==0,"Deck catch");
        }
        static void Walk()
        {
            Sailor s=default; s.Board(V.Zero);
            void WalkFor(float x,float z,int ticks,Buttons keys=0)
            {
                for(int i=0;i<ticks;i++) Motor.Step(ref s,new Command{X=x,Z=z,Keys=keys},Pose(0),Pose(0),sea,0);
            }
            WalkFor(0,1,100);
            Check(s.Pos.Z>2.8f && s.Pos.Z<3.1f,"Cockpit");
            WalkFor(1,0,80);
            Check(s.Pos.X<1.03f,"Cabin");
            s.Board(V.Zero); WalkFor(1,0,80,Buttons.Sprint);
            Check(s.Pos.X>1.7f && s.Pos.X<1.93f,"Rail");
            V p=s.Pos; WalkFor(0,1,80,Buttons.Brace|Buttons.Jump);
            Check(s.Pos==p,"Brace");
        }
        static void Weight()
        {
            float lift=Hydro.Lift(.68f,0,6400,.68f,4)*Hydro.Points;
            Check(MathF.Abs(lift-6400*9.81f)<.02f,"Displacement");
            Check(Hydro.Centre(6400,750,-1).X<0 && Hydro.Centre(6400,750,1).X>0,"List");
            Check(Hydro.Lift(0,-10,6400,.68f,4)==0,"Dry probe");
            float speed=7,distance=0;
            for(int i=0;i<1200;i++) {speed+=Hydro.Drag(speed)*.02f;distance+=speed*.02f;}
            Check(speed<.4f && distance>20,"Coast");
        }
        static void Station()
        {
            Watch w=new Watch();
            for(ulong i=1;i<=6;i++) Check(w.Join(i)>=0,"Capacity");
            Check(w.Join(7)<0,"Seventh");
            for(int j=0;j<2;j++){w.Crew[j].Board(Deck.Pilot);w.Act(j,ActionKey.Use,Pose(0));}
            Check(w.Pilot==1 && w.Crew[1].Mode==Mode.Deck,"Double claim");
            w.Leave(1); w.Leave(1);
            w.Act(1,ActionKey.Use,Pose(0));
            Check(w.Pilot==2 && w.Join(7)==0,"Reconnect");
        }
        static void Recovery()
        {
            Watch w=new Watch();w.Join(1);w.Join(2);
            Command[] inputs=new Command[6]; int tick=0;
            void Step(){ tick++; w.Tick(inputs,Pose(tick-1),Pose(tick),sea); }
            for(int cycle=0;cycle<20;cycle++)
            {
                ref Sailor s=ref w.Crew[1]; s.Board(Deck.Landing);
                inputs[1]=new Command{Z=-1};
                for(int j=0;j<70 && s.Mode!=Mode.Swim;j++) Step();
                Check(s.Mode==Mode.Swim,"Water entry");
                inputs[1]=new Command{Z=1,Keys=Buttons.Sprint};
                for(int j=0;j<250 && s.Mode==Mode.Swim;j++){Step(); w.Act(1,ActionKey.Use,Pose(tick));}
                inputs[1]=default;
                Check(s.Mode==Mode.Climbing && s.Progress==0,"Manual ladder start");
                for(int j=1;j<Motor.ClimbTicks;j++)
                {
                    Step();
                    Check(s.Mode==Mode.Climbing && Math.Abs(s.Progress-j/(float)Motor.ClimbTicks)<.00001f,
                        "Early or stalled climb");
                }
                Step();
                Check(s.Mode==Mode.Deck && s.Pos==Deck.Landing,"Ladder cycle "+cycle);
            }
        }
        static void LineRescue()
        {
            Watch w=new Watch();w.Join(1);w.Join(2);
            var commands=new Command[6];commands[0].Seq=1; Frame f=Pose(0);
            void Step()=>w.Tick(commands,f,f,sea);
            for(int cycle=0;cycle<20;cycle++)
            {
                w.Crew[0].Board(new V(1.45f,0,-4.83f));
                w.Crew[0].Yaw=180; w.Act(0,ActionKey.Use,f); w.Act(0,ActionKey.Throw,f);
                for(int j=0;j<90;j++) Step();
                Check(w.Line.State==RingMode.Floating,"Splash");
                ref Sailor s=ref w.Crew[1];
                s.Mode=Mode.Swim;s.Pos=w.Line.Point-1.26f*V.UnitY;
                w.Act(1,ActionKey.Use,f);
                Check(s.Mode==Mode.Towed,"Hook");
                commands[0].Keys=Buttons.Reel;
                int climbing=0;
                for(int j=0;j<320;j++)
                {
                    Step();
                    if(s.Mode==Mode.Climbing) climbing++;
                }
                Check(climbing==Motor.ClimbTicks,"Tow and manual boarding clocks differ");
                commands[0].Keys=0;
                Check(w.Line.State==RingMode.Rack && s.Mode==Mode.Deck,"Ring recovery");
            }
        }
        // Standing at the ring's rack, one click throws the ring and it stays out. Only a new press hauls it in.
        static void ThrownRing()
        {
            void Throws()
            {
                var f=Alongside(V.Zero,Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float)); // Afloat in open water.
                foreach(int slot in new[]{0,1})           // The host throws, then a guest.
                foreach(int late in new[]{-1,0,3})        // Ticks from the throw to the button. A guest's throw can come first.
                foreach(int held in new[]{1,6,250})       // Ticks the button is down.
                {
                    var w=new Watch();w.Join(1);w.Join(2);var keys=new Command[6];
                    w.Crew[slot].Board(Deck.Rack-V.UnitY*1.08f);w.Crew[slot].Yaw=180;
                    w.Act(slot,ActionKey.Use,f);
                    for(int t=-1;t<300;t++)               // Ticks since the throw.
                    {
                        if(t==0)w.Act(slot,ActionKey.Throw,f);
                        // Five lost packets in a row after the landing, which the host sees as an empty command.
                        keys[slot]=t>=150 && t<155?default:new Command{Seq=t+2,Yaw=180,Keys=t>=late && t<late+held?Buttons.Reel:0};
                        w.Tick(keys,f,f,sea);
                        var want=t<0?RingMode.Held:t<120?w.Line.State:RingMode.Floating; // It lands within 120 ticks.
                        Check(w.Line.State==want && w.Line.State!=RingMode.Returning && w.Line.State!=RingMode.Rack,
                            $"{Deck.Boat} slot {slot}, button {late} ticks after the throw for {held}: ring {w.Line.State} at {t}");
                    }
                    keys[slot]=new Command{Seq=302,Yaw=180,Keys=Buttons.Reel};w.Tick(keys,f,f,sea);
                    Check(w.Line.State==RingMode.Returning,$"{Deck.Boat} slot {slot}: a new press doesn't haul");
                }
            }
            Throws();OnHeron(Throws);OnNorthbound(Throws);
            // Let a ring fall at a point, see where it floats, then haul it in. f: the boat. at: where it falls, world metres.
            // near: whether a point is on the boat's side of the land.
            void Falls(Frame f,V at,Func<V,bool> near)
            {
                var w=new Watch();w.Join(1);
                w.Crew[0].Board(Deck.Rack-V.UnitY*1.08f);w.Crew[0].Yaw=180;
                w.Line=new Ring{State=RingMode.Flying,Point=at+V.UnitY*2};
                var keys=new Command[6];int seq=0;    // The host's commands and the last one's number.
                for(int t=0;t<100;t++){keys[0]=new Command{Seq=++seq,Yaw=180};w.Tick(keys,f,f,sea);}
                V p=w.Line.Point;
                Check(w.Line.State==RingMode.Floating && InletShore.Open(p,false) && near(p),$"Ring that fell at {at} floats at {p}");
                if(InletShore.Open(at,false))Check(V.Distance(new V(p.X,0,p.Z),new V(at.X,0,at.Z))<.01f,$"Ring in open water moved from {at} to {p}");
                for(int t=0;t<500 && w.Line.State!=RingMode.Rack;t++){keys[0]=new Command{Seq=++seq,Yaw=180,Keys=Buttons.Reel};w.Tick(keys,f,f,sea);}
                Check(w.Line.State==RingMode.Rack,$"Ring that fell at {at} hauled only to {w.Line.Point}");
            }
            // On a round island in Gull Inlet, short of its middle or past it, in line with the ladder or to the side.
            foreach(var island in new[]{InletShore.Land[1],InletShore.Land[2]})
            {
                // The boat lies with her stern toward the island and the ladder 5 m off it.
                var f=Alongside(island.Center+V.UnitZ*(island.X+5-Deck.Ladder.Z)-V.UnitX*Deck.Ladder.X,.8f);
                foreach(float side in new[]{0,.4f,-1.5f,3})   // Metres to the side of the ladder's line.
                foreach(float past in new[]{-island.X-2,-2,0,.5f,3}) // Metres past the island's middle. The first is in open water.
                    Falls(f,island.Center+new V(side,0,-past),p=>p.Z>island.Center.Z);
                // Past 32 m it comes back by itself, also when it reaches that on the tick it comes down on land.
                foreach(float past in new[]{2,island.X-.1f})  // Metres past the island's middle. The last is .1 m inside its far shore.
                {
                    var at=island.Center-V.UnitZ*past;        // Where it falls.
                    f=Alongside(at+V.UnitZ*(32.1f-Deck.Ladder.Z)-V.UnitX*Deck.Ladder.X,.8f);
                    var w=new Watch();w.Join(1);
                    w.Line=new Ring{State=RingMode.Flying,Point=at};
                    w.Tick(new Command[6],f,f,sea);
                    // Rounding can work a ring round from the far shore in time, so look at the splash too.
                    Check(w.Line.Point.Z>island.Center.Z,$"Ring that fell {past} m past the middle comes out on the far side at {w.Line.Point}");
                    for(int t=0;t<500;t++)w.Tick(new Command[6],f,f,sea);
                    Check(w.Line.State==RingMode.Rack,$"Ring that fell on land 32.1 m off, {past} m past the middle, stays out at {w.Line.Point}");
                }
            }
            // Just in over the long side of a quay, 10 m along it from the ladder, it slips into the water beside it.
            var quay=InletShore.Land[5];
            var edge=quay.Center+new V(quay.X-.1f,0,-5);      // Where it falls, .1 m in.
            Falls(Alongside(edge+new V(3,0,10-Deck.Ladder.Z),.8f),edge,p=>V.Distance(new V(p.X,0,p.Z),edge)<.5f);
            // On Ice Strait's pier, or in the water off its end.
            Region.Use(RegionId.IceStrait);
            try
            {
                var f=Alongside(IceStrait.P(222,300),.8f);
                float end=IceStrait.P(213.68f,300).X;         // The pier's end, world X.
                foreach(float north in new[]{290f,300,310})
                foreach(float inside in new[]{-1f,1,5,12})    // Metres in from the end. The first is in open water.
                    Falls(f,IceStrait.P(213.68f-inside,north),p=>p.X>end);
            }
            finally{Region.Use(RegionId.GullInlet);}
        }
        static void MovingRescue()
        {
            foreach(int count in new[]{2,6})
            {
                var w=new Watch();
                for(ulong id=1;id<=(ulong)count;id++) w.Join(id);
                int tick=0;
                var inputs=new Command[6];
                void Step(){ tick++;w.Tick(inputs,Pose(tick-1),Pose(tick),sea); }
                for(int n=0;n<20;n++)
                {
                    int i=1+n%(count-1);
                    ref Sailor swimmer=ref w.Crew[i];
                    w.Crew[0].Board(new V(1.45f,0,-4.85f));
                    inputs[0]=new Command{Seq=1,Yaw=190,Pitch=12};
                    Step();
                    w.Act(0,ActionKey.Use,Pose(tick));
                    Check(w.Line.User==1,"Pickup");
                    w.Box.Restore(); AtBox(w,i);
                    Check(w.HandleTote(swimmer.Id,ToteAction.Take,w.Box.Revision,Pose(tick)),"Tote pickup");
                    w.Act(i,ActionKey.Overboard,Pose(tick));
                    Check(w.Box.Owner==0 && w.Box.Mode==ToteMode.Flight,"Tote on fall");
                    for(int j=0;j<40;j++) Step();
                    Check(swimmer.Mode==Mode.Swim,"Overboard");
                    w.Act(0,ActionKey.Throw,Pose(tick));
                    for(int j=0;j<270 && swimmer.Mode==Mode.Swim;j++)
                    {
                        if(w.Line.State==RingMode.Floating)
                        {
                            V dir=w.Line.Point-swimmer.Pos;dir.Y=0;
                            if(dir.LengthSquared()>.01f) dir=V.Normalize(dir);
                            inputs[i]=new Command{X=dir.X,Z=dir.Z,Keys=Buttons.Sprint};
                            if(dir.LengthSquared()>0 && V.Distance(swimmer.Pos+V.UnitY*1.2f,w.Line.Point)<1.95f)
                                w.Act(i,ActionKey.Use,Pose(tick));
                        }
                        Step();
                    }
                    Check(swimmer.Mode==Mode.Towed,"Attach cycle "+n);
                    inputs[i]=default;inputs[0].Keys=Buttons.Reel;
                    for(int j=0;j<400 && swimmer.Mode!=Mode.Deck;j++) Step();
                    Check(swimmer.Mode==Mode.Deck && w.Line.State==RingMode.Rack,"Moving rescue "+n);
                }
            }
        }

        // The line comes in on a boat that still has way on, as fast as on one that lies still. 5 m/s is the Blue Heron's full speed.
        static void RingUnderWay()=>EveryBoat(()=>
        {
            foreach(float knots in new[]{0f,10f})foreach(float turn in new[]{0f,130f})foreach(float from in new[]{0f,90f,180f,270f})foreach(bool towed in new[]{false,true})
            {
                var heading=Quaternion.CreateFromYawPitchRoll(turn*.01745f,0,0);V way=V.Transform(V.UnitZ,heading)*knots/Harbor.MetresToKnots; // m/s over the ground.
                Frame Hull(int t){V at=new V(1000,Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float),1000)+way*t*Motor.Dt;return new Frame(at,heading,way,V.Zero,at);}
                var w=new Watch();w.Join(1);w.Join(2);
                w.Crew[0].Board(Deck.Rack-V.UnitY*1.08f);
                V start=Hull(0).World(Deck.Ladder)+28*new V(MathF.Sin(from*.01745f),0,MathF.Cos(from*.01745f));start.Y=0; // Where the ring floats, 28 m off.
                w.Line=new Ring{State=towed?RingMode.Attached:RingMode.Floating,User=towed?2u:0,Point=start};
                if(towed){w.Crew[1].Mode=Mode.Towed;w.Crew[1].Pos=start-V.UnitY*1.3f;}
                var input=new Command[6];int t=0;
                for(;t<750 && (towed?w.Crew[1].Mode!=Mode.Climbing:w.Line.State!=RingMode.Rack);t++)
                {
                    input[0]=new Command{Seq=t+1,Yaw=180,Keys=Buttons.Reel};input[1]=new Command{Seq=t+1};
                    w.Tick(input,Hull(t),Hull(t+1),sea);
                }
                Check(t<750,$"{(towed?"Swimmer":"Ring")} still out after 15 s at {knots} knots, {from} degrees round, turned {turn}, {Hull(t).Local(w.Line.Point)}");
            }
        });

        static readonly Frame Level=new Frame(new V(0,.8f,0),Quaternion.Identity,V.Zero,V.Zero,V.Zero);
        static void AtBox(Watch w,int i)
        {
            w.Crew[i].Board(new V(Tote.Home.X,0,Tote.Home.Z+.9f));
            w.Crew[i].Yaw=180;
        }
        static void ToteAuthority()
        {
            var w=new Watch();
            for(ulong id=1;id<=6;id++) {w.Join(id);AtBox(w,(int)id-1);}
            int rev=w.Box.Revision;
            Check(!w.HandleTote(99,ToteAction.Take,rev,Level),"Unknown connection");
            w.Crew[0].Yaw=0;
            Check(!w.HandleTote(1,ToteAction.Take,rev,Level),"Facing away");
            w.Crew[0].Board(Deck.Pilot);
            Check(!w.HandleTote(1,ToteAction.Take,rev,Level),"Out of reach");
            AtBox(w,0);
            for(ulong id=1;id<=6;id++)
                Check(w.HandleTote(id,ToteAction.Take,rev,Level)==(id==1),"Competing claims");
            Check(w.Box.Owner==1 && w.Box.Mode==ToteMode.Held,"Missing owner");
            Check(!w.HandleTote(2,ToteAction.Throw,w.Box.Revision,Level),"Stolen throw");
            w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,Level);
            Check(w.Pilot==0,"Busy hands at wheel");
            w.Crew[0].Board(new V(1.45f,0,-4.83f));w.Act(0,ActionKey.Use,Level);
            Check(w.Line.State==RingMode.Rack,"Two held objects");
            w.Leave(1);int released=w.Box.Revision;w.Leave(1);
            Check(w.Box.Mode==ToteMode.Flight && w.Box.Owner==0 && w.Box.Revision==released,"Disconnect release");
            w.Join(7);
            var inputs=new Command[6];
            for(int i=0;i<80;i++) w.Tick(inputs,Level,Level,sea);
            Check(w.Box.Mode==ToteMode.Deck,"Dropped tote never landed");
            w.Crew[1].Yaw=180;
            Check(!w.HandleTote(2,ToteAction.Take,rev,Level),"Delayed duplicate");
            Check(w.HandleTote(2,ToteAction.Take,w.Box.Revision,Level),"Handoff after disconnect");
            int stale=w.Box.Revision; w.Box.Restore();
            Check(!w.HandleTote(2,ToteAction.Drop,stale,Level) && w.Box.Point==Tote.Home,"Late drop after reset");
            w.Line=new Ring{User=2,State=RingMode.Held};
            Check(!w.HandleTote(2,ToteAction.Take,w.Box.Revision,Level),"Ring carrier took tote");
            // It leaves the hands the way a guest faced when they asked, whatever became of the move in which they turned that way.
            foreach(string turn in new[]{"lost","after the request","played, and they turned on"})
            {
                var g=new Watch();g.Join(1);AtBox(g,0);          // They face 180 degrees.
                Check(g.HandleTote(1,ToteAction.Take,g.Box.Revision,Level),"Pickup before a turn");
                var moves=new InputWindow();
                void Play(Command move){moves.Push(move);inputs[0]=moves.Take();g.Tick(inputs,Level,Level,sea);}
                Play(new Command{Seq=1,Yaw=180});
                if(turn=="played, and they turned on"){Play(new Command{Seq=2,Yaw=90});Play(new Command{Seq=3,Yaw=270,Pitch=-44});}
                foreach(var (yaw,pitch) in new[]{(float.NaN,0f),(0f,float.NaN),(361f,0f),(0f,-91f),(float.PositiveInfinity,0f)})
                    Check(!g.HandleTote(1,ToteAction.Throw,g.Box.Revision,Level,(yaw,pitch)) && g.Box.Owner==1,"Thrown nowhere");
                float faced=g.Crew[0].Yaw;
                var asked=g.Crew[0];asked.Yaw=90;                // As they faced when they asked, from where the host has them.
                Check(g.HandleTote(1,ToteAction.Throw,g.Box.Revision,Level,(90,13)),"Throw in a turn");
                Check(V.Distance(g.Box.Point,Level.World(Tote.Hand(asked,0)))<.001f && V.Distance(g.Box.Velocity,7.4f*Motor.Wish(new Command{Yaw=90,Z=1}))<.01f,"Thrown another way than asked, move "+turn);
                Check(g.Crew[0].Yaw==faced,"A throw turned the player");
                if(turn=="after the request"){Play(new Command{Seq=2,Yaw=90});Check(g.Box.Owner==0 && g.Crew[0].Yaw==90,"The move that came later is not played");}
            }
            inputs[0]=default;
        }

        // A carried tote is drawn outside the head of whoever stands against something, and where the host has it everywhere else.
        static void ToteRest()
        {
            foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
            {
                Deck.Use(boat);
                int over=0,hugged=0;                                // Places where it is held up over something, and hugged.
                for(float x=-5;x<5;x+=.3f)
                for(float z=-18;z<18;z+=.3f)
                for(int yaw=0;yaw<360;yaw+=45)
                {
                    var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(x,0,z),Yaw=yaw};
                    if(!Deck.Supported(s.Pos) || Deck.Blocked(s.Pos,1.78f,0))continue;
                    V hand=Tote.Hand(s,0),rest=Tote.Rest(s,0,.849f,out _),way=Motor.Wish(new Command{Yaw=yaw,Z=1}); // .849: the round body's shoulders, metres.
                    float far=V.Dot(hand-s.Pos,way),ahead=V.Dot(rest-s.Pos,way),top=rest.Y+Tote.HalfHeight; // Metres ahead of the feet, then the height of its rim.
                    if(far>.73f){Check(rest==hand,"Moved in the open");continue;}
                    Check(ahead>.73f || ahead>.23f && top<.85f,"Tote in the head");
                    if(ahead>.73f && rest.Y>1.06f)over++;else hugged++;
                }
                Check(over>20 && hugged>20,"Rail or wall missing");
            }
            Deck.Use(Boat.TinMinnow);
        }
        // The drawn tote does not jump when it is taken, let go or lands, and nothing is left of an earlier carry or voyage.
        static void ToteDrawn()
        {
            Deck.Use(Boat.TinMinnow);
            const float dt=1/60f;
            static float Angle(Quaternion a,Quaternion b)=>2*MathF.Acos(MathF.Min(1,MathF.Abs(Quaternion.Dot(a,b))))*57.29578f; // Degrees between them.
            // Heading 90 and heeled 20 degrees. t: seconds, in which she turns 20 degrees each.
            static Frame Sail(float t)=>new Frame(new V(40,1,-7),Quaternion.CreateFromAxisAngle(V.UnitY,(90+20*t)/57.29578f)*Quaternion.CreateFromAxisAngle(V.UnitZ,.35f),V.Zero,V.Zero,new V(40,1,-7));
            // Somebody pressed against something tall, and somebody in the open.
            Sailor hug=default,open=default,aft=default,free=default; // aft: in the open too, facing the stern. free: the same, with room to starboard as well.
            const float margin=.01f;                             // Metres. A place counts only if they can stand this far to each side too. Exactly at an edge, Unity and .NET round a tote to different sides of it.
            static bool Stands(V p)                              // p: feet, deck metres.
            {
                foreach(var side in new[]{V.Zero,V.UnitX,-V.UnitX,V.UnitZ,-V.UnitZ})
                    if(!Deck.Supported(p+side*margin) || Deck.Blocked(p+side*margin,1.78f,0))return false;
                return true;
            }
            for(int i=0;i<=40;i++)                               // i, k: places .1 m apart to starboard and to the bow. Whole numbers, because a sum of floats can end in another place in Unity.
            for(int k=0;k<=100;k++)
            for(int yaw=0;yaw<360;yaw+=90)
            {
                var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(-2+i*.1f,0,-5+k*.1f),Yaw=yaw};
                if(!Stands(s.Pos))continue;
                float far=V.Distance(Tote.Hand(s,0),s.Pos+V.UnitY*1.05f);
                if(far>.73f){if(yaw==90)open=s;else if(yaw==180){aft=s;if(open.Pos==s.Pos)free=s;}}
                else if(far<.01f && Tote.Rest(s,0,.849f,out float up).Y<.7f && up==0)hug=s;
            }
            Check(hug.Id!=0 && open.Id!=0 && aft.Id!=0 && free.Id!=0,"No wall or no open deck");
            open.Id=2;aft.Id=3;free.Id=4;
            Tote Held(Sailor s,int revision)=>new Tote{Mode=ToteMode.Held,Owner=s.Id,Revision=revision,Point=Tote.Hand(s,0)};

            var look=new ToteLook();
            look.Step(Tote.Initial,Sail(0),default,true,1.127f,0,1,0,dt);
            Check(V.Distance(look.Middle,Sail(0).World(Tote.Home))<.001f && Angle(look.Turn,Sail(0).Rotation)<.1f,"Tote at home");
            // Taken at a wall: out of the head from the first frame.
            look.Step(Held(hug,2),Sail(0),hug,true,.849f,0,1,0,dt);
            Check(V.Distance(look.Middle,Sail(0).World(Tote.Rest(hug,0,.849f,out _)))<.001f,"Pickup in the head");
            // Somebody else has it after missed updates, even in the same place: nothing is left of the first carry.
            look.Step(Held(open,4),Sail(0),open,true,1.127f,0,1,0,dt);
            Check(V.Distance(look.Middle,Sail(0).World(Tote.Hand(open,0)))<.001f,"Offset of another carrier");
            // A crouch eases, with the palms staying where they are on it.
            var low=open;low.Duck=1;
            var palm=look.Palm;var before=look.Middle;
            look.Step(Held(low,4),Sail(0),low,true,1.127f,0,1,0,dt);
            Check(V.Distance(look.Middle,before)<2.5f*dt+.001f && V.Distance(look.Palm,palm)<.001f,"Jump on a crouch");
            // Their own view shows it where the host has it.
            look.Step(Held(hug,6),Sail(0),hug,false,.849f,0,1,0,dt);
            Check(V.Distance(look.Middle,Sail(0).World(Tote.Hand(hug,0)))<.001f,"Own view");

            // A quick turn from the open to the wall eases too.
            var turned=hug;turned.Id=2;
            look.Step(Held(open,5),Sail(0),open,true,.849f,0,1,0,dt);
            var reach=look.Middle-Sail(0).World(open.Pos);        // From the feet, where the reach was still full.
            look.Step(Held(turned,5),Sail(0),turned,true,.849f,0,1,0,dt);
            Check(MathF.Abs((look.Middle-Sail(0).World(turned.Pos)).Length()-reach.Length())<2.5f*dt+.001f,"Jump on a quick turn");

            // Let go on a boat that sails at 7.2 m/s, heeled, turning and rising or sinking on a wave, and seen by a guest through Playback at 60 frames a second.
            float wave=.4f;                                      // Its height, metres. Below 0 she sinks first.
            float pace=1;                                        // Share of all her motion. 0: she lies still.
            Frame Way(float t){t*=pace;var f=Sail(t);var at=f.Origin+new V(7.2f*t,wave*MathF.Sin(1.5f*t),0);return new Frame(at,f.Rotation,new V(7.2f,1.5f*wave*MathF.Cos(1.5f*t),0)*pace,new V(0,20/57.29578f,0)*pace,at);}
            // The tote on the host after each step. carrier: whoever has it, at each step. They let it go at step at.
            Tote[] Host(Func<float,Sailor> carrier,ToteAction action,int at)
            {
                var host=new Tote[141];host[0]=Held(carrier(0),8);
                for(int i=0;i<140;i++)
                {
                    if(i<=at){host[i]=Held(carrier(i),8);host[i].Velocity=(carrier(i).Pos-carrier(i-1).Pos)/Motor.Dt;} // As fast as they walk, as in Watch.Tick.
                    var next=host[i];
                    if(i==at)Check(next.Request(action,8,carrier(i),Way(i*Motor.Dt),0,default),"Not let go");
                    next.Step(Way(i*Motor.Dt),Way((i+1)*Motor.Dt),sea,0);
                    host[i+1]=next;
                }
                return host;
            }
            // gap: steps between updates. lost: whether the one of a step never arrives. late: seconds that it comes too late. own: the guest is the one who lets it go.
            // off: the most the drawn tote was from its real place at the time on screen, both on deck. behind: the most it was behind the hands, against the throw,
            // and back: the most it went back toward them in one frame, both before it hit anything. rise: the most it rose from the boat. low: how much lower its peak was. All in metres.
            (float off,float behind,float back,float rise,float low) Guest(Sailor s,Tote[] host,int at,int gap,Func<int,bool> lost=null,Func<int,float> late=null,bool own=false)
            {
                float tall=s.Id==1 ? .849f:1.127f;
                V way=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
                int hit=at+1;                                    // The step before it hits something: until then it goes away from the hands.
                while(hit<139 && host[hit+1].Mode==ToteMode.Flight && V.Dot(Way((hit+1)*Motor.Dt).Local(host[hit+1].Point)-Way(hit*Motor.Dt).Local(host[hit].Point),way)>-.001f)hit++;
                var updates=new Playback<int>();                 // Holds the step of each update.
                (float off,float behind,float back,float rise,float low) most=default;
                float peak=0,top=0,ahead=0,first=float.NaN;int seen=0,sent=0;
                V hands=default;                                 // Where they held it, on deck.
                look.Clear();
                for(float now=.01f;now<2.7f;now+=dt)
                {
                    for(;sent<=140 && sent*Motor.Dt+.01f+(late?.Invoke(sent) ?? 0)<=now;sent+=gap)
                        if(lost==null || !lost(sent))updates.Arrive(sent,sent,now,sent==0);
                    var (from,to,share)=updates.Show(now);
                    var (a,b)=(Way(from*Motor.Dt),Way(to*Motor.Dt));
                    var hull=new Frame(V.Lerp(a.Origin,b.Origin,share),Quaternion.Slerp(a.Rotation,b.Rotation,share),b.Velocity,b.Angular,b.Centre); // As in Snapshot.Blend.
                    var shown=Tote.Blend(host[from],host[to],hull,b,share,(to-from)*Motor.Dt,out float left);
                    var turn=look.Turn;
                    look.Step(shown,hull,shown.Mode==ToteMode.Held ? s:default,!own,tall,0,1,left,dt);
                    V drawn=hull.Local(look.Middle);
                    if(shown.Mode==ToteMode.Held){hands=drawn;first=look.Middle.Y-hull.Origin.Y;ahead=V.Dot(drawn,way);continue;}
                    Check(Angle(look.Turn,turn)<=360*dt+.5f,"Turn jumps after it is let go");
                    float time=(float)updates.Tick;int step=Math.Clamp((int)time,0,139); // Host time on screen, steps.
                    if(shown.Mode==ToteMode.Flight && host[step+1].Mode<=ToteMode.Flight && host[step+1].Mode!=ToteMode.Deck)
                    {
                        V Real(int i)=>Way(i*Motor.Dt).Local(host[i].World(Way(i*Motor.Dt)));
                        V real=V.Lerp(Real(step),Real(step+1),time-step);
                        seen++;
                        if(s.Id!=1 || own)most.off=MathF.Max(most.off,V.Distance(drawn,real)); // Drawn clear of a wall, it starts out of its place on purpose. Their own view shows it where it is.
                        if(time<hit)
                        {
                            most.behind=MathF.Max(most.behind,V.Dot(hands-drawn,way));
                            most.back=MathF.Max(most.back,ahead-V.Dot(drawn,way));
                        }
                        most.rise=MathF.Max(most.rise,look.Middle.Y-hull.Origin.Y-first);
                        peak=MathF.Max(peak,look.Middle.Y);top=MathF.Max(top,Way(time*Motor.Dt).World(real).Y);
                    }
                    ahead=V.Dot(drawn,way);
                    if(now>2.6f)Check(V.Distance(look.Middle,shown.World(hull))<.001f,"Offset left at the end");
                }
                Check(seen>10,"No flight on screen");
                most.low=top-peak;
                return most;
            }
            var stern=aft;stern.Pitch=13;                        // Thrown level toward the stern, so that it nearly stands still in the world.
            var high=open;high.Pitch=-44;                        // The steepest throw, 57 degrees.
            var tight=hug;tight.Pitch=-44;
            var ways=new[]{(open,ToteAction.Drop),(hug,ToteAction.Drop),(high,ToteAction.Throw),(tight,ToteAction.Throw),(stern,ToteAction.Throw)};
            // r: what the guest saw. off: the most that it may be off its place, metres.
            void Judge((float off,float behind,float back,float rise,float low) r,Sailor s,ToteAction action,float off,string when)
            {
                Check(r.off<off,$"Drawn beside its flight, {when}");
                Check(r.back<.04f && (s.Id==1 || r.behind<.01f),$"Runs back or starts behind the hands, {when}"); // One that was hugged starts ahead of the host's place, and eases to it.
                Check(action==ToteAction.Drop ? r.rise<.03f:MathF.Abs(r.low)<.03f,$"A drop rises or a throw is too low, {when}"); // She can sink a little under one that waits for a late update.
            }
            foreach(float height in new[]{.4f,-.4f})
            foreach(var (s,action) in ways)
            {
                wave=height;
                foreach(int at in new[]{20,21})                  // Let go at an update, and halfway between two.
                    Judge(Guest(s,Host(_=>s,action,at),at,2),s,action,.08f,"updates on time");
                foreach(int at in new[]{20,23})                  // 100 ms is longer than Playback waits, so the tote stops at each update and the boat sails on.
                    Judge(Guest(s,Host(_=>s,action,at),at,5),s,action,.45f,"updates 100 ms apart");
                // The second update with it in flight comes 60 ms late and the next one never, so that the late one arrives alone, after the picture has passed it.
                Judge(Guest(s,Host(_=>s,action,20),20,2,i=>i==26,i=>i==24 ? .06f:0),s,action,.45f,"a late update");
                // No update for 320 ms, and it is let go in the last 20 of them.
                Judge(Guest(s,Host(_=>s,action,19),19,2,i=>i>4 && i<20),s,action,.16f,"a long gap");
                Judge(Guest(s,Host(_=>s,action,20),20,2,own:true),s,action,.2f,"their own");
            }
            // Less than a thousandth of a millimetre from the wheelhouse, rounding puts the tote inside the wall, so that it bumps and hops. The drawn one, held low, waits for it.
            var edge=hug;edge.Yaw=270;edge.Pos=new V(1.70000052f,0,4.79999542f);
            Check(Tote.Rest(edge,0,.849f,out _).Y<.7f,"Not hugged at the wall");
            foreach(float height in new[]{.4f,-.4f})
            for(int at=17;at<27;at++)                            // Unity and .NET round differently, so the hop comes after another step.
            {
                wave=height;
                Check(Guest(edge,Host(_=>edge,ToteAction.Drop,at),at,2).rise<.03f,$"A drop at the wall hops, let go at {at}, wave {height}");
            }
            wave=.4f;
            // The same without the wall, so that no rounding decides it. Hugged low, and then in flight .386 m higher: the hop of a dropped one, or a throw of 24 degrees that is first seen .28 s later.
            foreach(bool thrown in new[]{false,true})
            {
                look.Step(Held(hug,40),Sail(0),hug,true,.849f,0,1,1,dt);
                float start=look.Middle.Y,top=start,real=0;      // Heights in the world, metres: where it was drawn in the hands, the highest since, and the highest of the tote itself.
                var fly=new Tote{Mode=ToteMode.Flight,Revision=41,Point=Sail(0).World(Tote.Hand(hug,0))+(thrown ? .431f:0)*V.UnitY,Velocity=(thrown ? .263f:.37f)*V.UnitY};
                for(float t=0,left=thrown ? .28f:.02f;t<.8f;t+=dt)
                {
                    left=MathF.Max(0,left-dt);
                    if(left==0){fly.Velocity.Y-=9.81f*dt;fly.Point+=fly.Velocity*dt;}
                    look.Step(fly,Sail(0),default,true,1.127f,0,1,left,dt);
                    top=MathF.Max(top,look.Middle.Y);real=MathF.Max(real,fly.Point.Y);
                }
                Check(thrown ? real-top<.03f:top-start<.03f,thrown ? $"A hugged throw stays {real-top} m too low":$"A hop is drawn {top-start} m high");
            }
            // Every kind of release, on a still boat and at 7.2 m/s, with updates lost around it, against how version 31 drew it: at the newest update in the world.
            var rail=new Sailor{Id=5,Mode=Mode.Deck,Pos=new V(-1.79f,0,-3.34f),Yaw=253}; // Beside it. They turn to it and throw it over the side.
            Check(Stands(rail.Pos),"No room at the rail");
            foreach(var (even,uneven) in new[]{(dt,0),(1/30f,0),(.02f,0),(.025f,.015f)}) // Seconds a frame takes, and how much longer and shorter every other one is.
            for(float first=.01f;first<.03f;first+=.007f)        // When the first frame is drawn, seconds.
            foreach(bool own in new[]{false,true})               // A guest lets it go themselves, and sees their own hands ahead of the host's.
            foreach(float speed in new[]{0,1f})
            foreach(var (s,turn,quick,walk,stand) in new[]{(free,0,5,0,false),(free,0,5,2.4f,false),(free,-90,5,0,false),(free,-90,1,0,false),(free,-120,1,0,true),(free,180,5,0,false),(rail,164,3,0,true),(hug,0,5,0,false)}) // turn: how far they turn just before it, degrees, and quick: in how many steps. walk: how fast they walk on all the time, m/s. stand: they crouch until the step in which they let it go.
            foreach(float pitch in new[]{0,45,30,13,-44})        // 0: dropped. The others are thrown 32 and 17 degrees down, level and 57 up.
            foreach(bool early in new[]{false,true})            // The updates are lost before it is let go, or after.
            for(int lost=0;lost<=(pitch==30 ? 0:6);lost++)
            {
                const int at=30;                                 // The step in which it is let go.
                pace=speed;
                Sailor Turned(float i){var c=s;c.Pitch=pitch;c.Yaw+=turn*Math.Clamp((i-at+quick)/quick,0,1);c.Duck=(byte)(stand && i<at ? 1:0);c.Pos+=Motor.Wish(new Command{Yaw=c.Yaw,Z=1})*(walk*(i-at)*Motor.Dt);return c;} // At step i on the host.
                var host=Host(Turned,pitch==0 ? ToteAction.Drop:ToteAction.Throw,at);
                var updates=new Playback<int>();                 // Holds the step of each update.
                float tall=s.Id==1 ? .849f:1.127f;
                V hands=Tote.Hand(Turned(at),0),past=turn==0 ? default:Vector3.Normalize(hands-Tote.Hand(Turned(0),0)); // Where it is let go, and the way the turn took it, on deck.
                V was=default,old=default;                       // Where it was drawn in the last frame, now and in version 31, on deck.
                float go=0,step=0,oldStep=0,over=0,land=0,off=0; // Largest step in the first 3 frames and in any, how far it went past the hands, and how far it was from its place when it came down and before, metres.
                float under=0,snap=0,least=9,dip=0;               // How far it was drawn below its place on deck, how much farther it moved in the frame it came down than at its speed in the frame before, the lowest it was above the boat's origin, and the most it rose from there, metres.
                int sent=0,seen=0;bool down=false;float fell=0; // fell: how fast it was drawn moving over the deck in the last frame, m/s.
                look.Clear();
                float now=first,frame=even+uneven;               // frame: seconds since the last one.
                for(;now<3.4f && !down;frame=2*even-frame,now+=frame)
                {
                    for(;sent<=140 && sent*Motor.Dt+.01f<=now;sent+=2)
                        if(early ? sent<=at-2*lost || sent>at:sent<=at || sent>at+2*lost)updates.Arrive(sent,sent,now,sent==0);
                    var (from,to,share)=updates.Show(now);
                    var (a,b)=(Way(from*Motor.Dt),Way(to*Motor.Dt));
                    var hull=new Frame(V.Lerp(a.Origin,b.Origin,share),Quaternion.Slerp(a.Rotation,b.Rotation,share),b.Velocity,b.Angular,b.Centre);
                    var shown=Tote.Blend(host[from],host[to],hull,b,share,(to-from)*Motor.Dt,out float left);
                    var plain=host[to];if(host[from].Revision==plain.Revision)plain.Point=V.Lerp(host[from].Point,plain.Point,Math.Min(share,1)); // Version 31.
                    var self=Turned(own ? (float)updates.Tick+10:from+(to-from)*Math.Min(share,1)); // As drawn. 10: steps that a guest's own hands are ahead, .2 s.
                    bool held=shown.Mode==ToteMode.Held;
                    if(held && own)shown.Point=plain.Point=Tote.Hand(self,0); // As in ShipView.
                    look.Step(shown,hull,held ? self:default,!own,tall,0,1,left,frame);
                    V drawn=hull.Local(look.Middle),then=hull.Local(plain.World(hull));
                    if(!held)
                    {
                        seen++;
                        if(seen<4)go=MathF.Max(go,V.Distance(drawn,was));
                        step=MathF.Max(step,V.Distance(drawn,was));oldStep=MathF.Max(oldStep,V.Distance(then,old));
                        over=MathF.Max(over,V.Dot(drawn-hands,past));
                        down=shown.Mode!=ToteMode.Flight;
                        if(Deck.Supported(drawn))under=MathF.Max(under,MathF.Min(Deck.Floor(drawn)+Tote.HalfHeight,hull.Local(shown.World(hull)).Y)-drawn.Y); // Unless the tote itself is that low, such as outside the rail.
                        if(!down){least=MathF.Min(least,look.Middle.Y-hull.Origin.Y);dip=MathF.Max(dip,look.Middle.Y-hull.Origin.Y-least);}
                        if(down){land=V.Distance(look.Middle,shown.World(hull));snap=V.Distance(drawn,was)-fell*frame;}
                        else if(updates.Tick<140)
                        {
                            int i=(int)updates.Tick;
                            V Real(int n)=>Way(n*Motor.Dt).Local(host[n].World(Way(n*Motor.Dt)));
                            off=MathF.Max(off,V.Distance(drawn,V.Lerp(Real(i),Real(i+1),(float)updates.Tick-i)));
                        }
                    }
                    fell=V.Distance(drawn,was)/frame;was=drawn;old=then;
                }
                string when=$"own {own}, speed {speed}, player {s.Id}, turn {turn} in {quick}, walk {walk}, stands up {stand}, pitch {pitch}, before {early}, lost {lost}, frames {even} {uneven} from {first}";
                Check(seen>0 && step<oldStep+(even>dt ? .1f:.05f)+walk*(even+uneven),$"Jumps {step} m in a frame, and {oldStep} in version 31, "+when);
                Check(lost>0 || go<(pitch==0 ? .06f:.18f)*(even>dt ? 2.2f:1)+walk*(even+uneven),"Jumps out of the hands, "+when);
                Check(land<.001f,"Not in its place when it is down, "+when);
                Check(pitch!=0 || turn>90 || stand || over<.001f,"Drawn past the hands after a turn, "+when);
                Check(under<.001f,$"Drawn {under} m into the deck, "+when);
                Check(down || host[140].Mode==ToteMode.Flight,"Never comes down, "+when); // One thrown steeply up can still be in the air at the last step.
                Check(lost>0 && seen==1 || snap<.07f,$"Jumps {snap} m when it comes down, "+when); // seen 1: its whole flight fell into the lost updates.
                Check(pitch!=0 || stand || dip<.01f,$"A drop dips and rises {dip} m, "+when); // Whoever stands up lifts it.
                Check(off<(lost>0 ? 1.25f:turn!=0 || walk!=0 || !own && s.Id==1 ? 1:.2f),"Drawn beside its flight, "+when); // It eases from the hands on screen to where the host let it go.
            }
            pace=1;
            // Thrown level at something close, so that it bounces off before the first update that has it in flight.
            int walls=0;
            for(int i=0;i<14;i++)                                // The same, .3 m apart.
            for(int k=0;k<34;k++)
            for(int yaw=0;yaw<360;yaw+=90)
            {
                var s=new Sailor{Id=2,Mode=Mode.Deck,Pos=new V(-2+i*.3f,0,-5+k*.3f),Yaw=yaw,Pitch=13};
                if(!Stands(s.Pos) || V.Distance(Tote.Hand(s,0),s.Pos+V.UnitY*1.05f)<.73f)continue;
                var host=Host(_=>s,ToteAction.Throw,20);
                V Place(int n)=>Way(n*Motor.Dt).Local(host[n].Point);
                if(host[24].Mode!=ToteMode.Flight || V.Dot(Place(24)-Place(23),Motor.Wish(new Command{Yaw=yaw,Z=1}))>-.01f)continue;
                walls++;
                var r=Guest(s,host,20,2,n=>n==22);
                Check(r.off<.3f && r.behind<.01f && r.back<.01f,"Recoils before the wall");
            }
            Check(walls>10,"No wall to throw at");

            // After missed updates somebody else has thrown it, less than 1.5 m away: nothing is left of the earlier hands.
            look.Step(Held(hug,20),Sail(0),hug,true,.849f,0,1,0,dt);
            var other=new Tote{Mode=ToteMode.Flight,Revision=24,Point=Sail(0).World(hug.Pos+new V(0,1.6f,0)),Velocity=V.UnitY};
            look.Step(Tote.Blend(Held(hug,20),other,Sail(0),Sail(0),.2f,.04f,out float soon),Sail(0),default,true,1.127f,0,1,soon,dt);
            Check(V.Distance(look.Middle,other.Point)<.001f && Angle(look.Turn,Sail(0).Rotation)<.1f,"Thrown out of earlier hands");

            // Nor later, while the boat sails on to the update that has it in flight. cleared: nothing was drawn just before, and it was let go between the two updates.
            foreach(bool cleared in new[]{false,true})
            {
                look.Step(Held(hug,20),Way(0),hug,true,.849f,0,1,0,dt);
                if(cleared)look.Clear();
                other.Point=Way(.04f).World(hug.Pos+new V(1,1.6f,0));
                foreach(float share in new[]{.1f,.5f,.9f,1.3f})
                {
                    var (a,b)=(Way(0),Way(.04f));
                    var hull=new Frame(V.Lerp(a.Origin,b.Origin,share),Quaternion.Slerp(a.Rotation,b.Rotation,share),b.Velocity,b.Angular,b.Centre);
                    var shown=Tote.Blend(Held(hug,cleared ? 23:20),other,hull,b,share,.04f,out float left);
                    Check(left>0==(cleared && share<1),"Line of somebody else's throw");
                    look.Step(shown,hull,default,true,1.127f,0,1,left,dt);
                    Check(V.Distance(look.Middle,shown.World(hull))<.001f,"Drawn back to earlier hands");
                }
            }

            // Put back home: at once, not from where the hands had it.
            look.Step(Held(hug,20),Sail(0),hug,true,.849f,0,1,0,dt);
            var home=Held(hug,20);home.Restore();
            look.Step(home,Sail(0),default,true,1.127f,0,1,0,dt);
            Check(V.Distance(look.Middle,Sail(0).World(Tote.Home))<.001f && Angle(look.Turn,Sail(0).Rotation)<.1f,"Offset kept when put back home");
            // On a new voyage the same crew member carries it, at the same revision: it starts in the new place.
            look.Step(Held(hug,30),Sail(0),hug,true,.849f,0,1,0,dt);
            var again=open;again.Id=1;
            look.Step(Held(again,30),Sail(0),again,true,.849f,0,2,0,dt);
            Check(V.Distance(look.Middle,Sail(0).World(Tote.Hand(again,0)))<.001f,"Offset kept on a new voyage");
        }
        // Tote.Blend while it comes down between two updates, a and b, on a boat that moves and turns between them.
        static void ToteLands()
        {
            var early=new Frame(new V(3,1,-7),Quaternion.CreateFromAxisAngle(V.UnitY,.4f),new V(0,0,7),V.Zero,new V(3,1,-7)); // The boat at a.
            var later=new Frame(new V(3.2f,1.1f,-6.8f),Quaternion.CreateFromYawPitchRoll(.5f,.1f,.2f),new V(0,0,7),V.Zero,new V(3.2f,1.1f,-6.8f)); // The boat at b.
            var a=new Tote{Mode=ToteMode.Flight,Revision=9,Point=early.World(new V(.5f,.6f,-2)),Velocity=new V(1,-3,7)};
            foreach(var mode in new[]{ToteMode.Deck,ToteMode.Floating})
            foreach(int step in new[]{1,2,3})                    // How far b's revision is ahead. Only 1 is a landing.
            foreach(float share in new[]{0,.5f,.999f,1,1.5f})
            {
                var local=new V(.6f,Tote.HalfHeight,-1.9f);      // Where it lies at b, deck metres.
                var b=new Tote{Mode=mode,Revision=9+step,Point=mode==ToteMode.Deck ? local:later.World(new V(4,-.8f,-2))};
                V end=mode==ToteMode.Deck ? later.World(local):b.Point; // The same in the world.
                var hull=new Frame(V.Lerp(early.Origin,later.Origin,share),Quaternion.Slerp(early.Rotation,later.Rotation,share),later.Velocity,later.Angular,later.Centre);
                var shown=Tote.Blend(a,b,hull,later,share,.04f,out float left);
                bool falls=step==1 && share<1;                   // Still in the air on screen.
                string when=$"{mode}, revision +{step}, share {share}";
                Check(left==0,"A landing is taken for a release, "+when);
                Check(shown.Mode==(falls ? ToteMode.Flight:mode) && shown.Revision==(falls ? 9:9+step),"Wrong state, "+when);
                Check(V.Distance(shown.Point,falls ? a.Point+(end-a.Point)*share:b.Point)<.0001f,"Wrong place, "+when);
            }
            // Put back home out of the air on a boat that heels 26 degrees, where it slides on before the next update: there at once, not flown there.
            var tilt=new Frame(early.Origin,Quaternion.CreateFromAxisAngle(V.UnitZ,.45f),V.Zero,V.Zero,early.Origin);
            var home=a;home.Restore();
            home.Step(tilt,tilt,sea,0);home.Step(tilt,tilt,sea,0);
            Check(home.Mode==ToteMode.Deck && V.Distance(home.Point,Tote.Home)>.001f,"Does not slide");
            var look=new ToteLook();
            look.Step(a,tilt,default,true,1.127f,0,1,0,.016f);
            var back=Tote.Blend(a,home,tilt,tilt,.3f,.04f,out _);
            look.Step(back,tilt,default,true,1.127f,0,1,0,.016f);
            Check(back.Mode==ToteMode.Deck && V.Distance(look.Middle,tilt.World(home.Point))<.001f && MathF.Abs(Quaternion.Dot(look.Turn,tilt.Rotation))>.99999f,"Flies home");
        }
        // How it leaves the hands all over every boat, beside how version 33 drew it: in a straight line from the last drawn hands to where the next update has it.
        // Updates come every second step, so it is let go both at one and between two. What each case measures comes from its number, n.
        static void ToteLetGo()
        {
            try
            {
                foreach(Boat boat in Enum.GetValues(typeof(Boat)))
                {
                    Deck.Use(boat);
                    float water=Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float); // How high the deck is over the sea, metres.
                    // The boat at t seconds. sails: she runs at 4.5 m/s, rolls 8.6 degrees and rises and sinks .3 m. Otherwise she lies still.
                    Frame Way(float t,bool sails)
                    {
                        float on=sails ? 1:0;t*=on;
                        var o=new V(0,water+.3f*MathF.Sin(.9f*t),4.5f*t);
                        return new Frame(o,Quaternion.CreateFromAxisAngle(V.UnitZ,.15f*MathF.Sin(1.25f*t)),new V(0,.27f*MathF.Cos(.9f*t),4.5f)*on,new V(0,0,.1875f*MathF.Cos(1.25f*t))*on,o);
                    }
                    // One release, seen by somebody else. s: how they stand before. at: the step in which they let go, after they turn by turn degrees in quick steps.
                    // before, after: whether they crouch until then, and from then on. pitch: how they look, degrees. even: seconds a frame takes. first: when the first one is drawn.
                    // step and old: the farthest it moves in a frame once it is let go, now and in version 33. snap: how much farther than the tote itself it moves in the frame in which that is down.
                    // under: how far it is drawn into the deck. All in metres.
                    (float step,float old,float snap,float under) See(Sailor s,int at,float turn,int quick,bool before,bool after,float pitch,bool drop,float even,float first,bool sails)
                    {
                        Sailor At(float i){var c=s;c.Pitch=pitch;c.Yaw+=turn*Math.Clamp((i-at+quick)/quick,0,1);c.Duck=(byte)((i<at ? before:after) ? 1:0);return c;}
                        var host=new Tote[141];                  // The tote on the host after each step.
                        for(int i=0;i<140;i++)
                        {
                            if(i<=at)host[i]=new Tote{Mode=ToteMode.Held,Owner=4,Revision=8,Point=Tote.Hand(At(i),0)};
                            var next=host[i];
                            if(i==at)Check(next.Request(drop ? ToteAction.Drop:ToteAction.Throw,8,At(i),Way(i*Motor.Dt,sails),0,default),"Not let go");
                            next.Step(Way(i*Motor.Dt,sails),Way((i+1)*Motor.Dt,sails),sea,0);
                            host[i+1]=next;
                        }
                        var updates=new Playback<int>();var look=new ToteLook(); // updates holds the step of each one.
                        V was=default,line=default,past=default;  // In the last frame: where it was drawn, now and in version 33, and where the tote was, on deck.
                        (float step,float old,float snap,float under) most=default;
                        int sent=0;bool down=false;
                        for(float now=first;now<2.7f && !down;now+=even)
                        {
                            for(;sent<=140 && sent*Motor.Dt+.01f<=now;sent+=2)updates.Arrive(sent,sent,now,sent==0);
                            var (from,to,share)=updates.Show(now);
                            var (a,b)=(Way(from*Motor.Dt,sails),Way(to*Motor.Dt,sails));
                            var hull=new Frame(V.Lerp(a.Origin,b.Origin,share),Quaternion.Slerp(a.Rotation,b.Rotation,share),b.Velocity,b.Angular,b.Centre);
                            var shown=Tote.Blend(host[from],host[to],hull,b,share,(to-from)*Motor.Dt,out float left);
                            bool held=shown.Mode==ToteMode.Held;
                            look.Step(shown,hull,held ? At(from+(to-from)*Math.Min(share,1)):default,true,1.127f,0,1,left,even);
                            V drawn=hull.Local(look.Middle),real=hull.Local(shown.World(hull)),then=held ? drawn:left>0 ? V.Lerp(line,real,even/(left+even)):real;
                            if(!held)
                            {
                                down=shown.Mode!=ToteMode.Flight;
                                most.step=MathF.Max(most.step,V.Distance(drawn,was));most.old=MathF.Max(most.old,V.Distance(then,line));
                                if(down)most.snap=V.Distance(drawn,was)-V.Distance(real,past);
                                if(Deck.Supported(drawn))most.under=MathF.Max(most.under,(Deck.Supported(real) ? MathF.Min(real.Y,Deck.Floor(drawn)+Tote.HalfHeight):Deck.Floor(drawn)+Tote.HalfHeight)-drawn.Y);
                            }
                            was=drawn;line=then;past=real;
                        }
                        return most;
                    }
                    Sailor Stand(V at,float yaw)=>new Sailor{Id=4,Mode=Mode.Deck,Pos=at,Yaw=yaw};
                    if(boat==Boat.TinMinnow)
                        foreach(bool sails in new[]{false,true})
                        foreach(int at in new[]{30,31})
                        foreach(int quick in new[]{1,2,3})
                        foreach(float even in new[]{.02f,1/60f,.01f})
                        for(float first=.01f;first<.03f;first+=.005f)
                        {
                            string when=$"sails {sails}, at {at}, turned in {quick}, frames {even} from {first}";
                            // Thrown down over the stern, through the gap at the ladder: past the edge before it sinks, and no jump at the water.
                            var r=See(Stand(new V(0,0,-4.66f),0),at,180,quick,true,true,45,false,even,first,sails);
                            Check(r.under<.001f && r.snap<.05f && r.step<r.old+.1f,$"Over the stern: {r}, "+when);
                            // Stands up, turns round and drops it.
                            r=See(Stand(new V(0,0,-2.5f),0),at,180,quick,true,false,0,true,even,first,sails);
                            Check(r.under<.001f && r.snap<.05f && r.step<r.old+.05f,$"Up, round and dropped: {r}, "+when);
                        }
                    int n=0,worse=0,better=0;                    // Cases, those in which it jumps .2 m farther than in version 33 or .3 m when it comes down, and those in which it jumps .2 m less far.
                    foreach(float storey in new[]{0,-1.2f,-2.4f,1.5f,2.5f}) // Where to look for a floor, metres: the main deck, stairs, and what is below and above.
                    for(int i=-8;i<=8;i++)
                    for(int k=-36;k<=36;k++)
                    {
                        V p=new V(i*.45f,storey,k*.45f);p.Y=Deck.Floor(p);
                        if(storey!=0 && MathF.Abs(p.Y)<.01f || !Deck.Supported(p) || Deck.Blocked(p,1.78f,0))continue;
                        n++;
                        float pitch=new[]{0,45,30,13,-44}[n%5],turn=new[]{180,-120,0,90}[n%4],even=new[]{1/60f,.02f,1/144f,1/30f}[n/4%4];
                        var r=See(Stand(p,n*67%360),30+n%2,turn,1+n%6,n%3==1,n%3==2,pitch,pitch==0,even,.01f+n%7*.005f,n%8<4);
                        string when=$"{boat}, case {n} at {p}: {r}";
                        Check(r.under<.001f,"Drawn into the deck, "+when);
                        Check(r.step<r.old+.8f,"Jumps, "+when);        // A tote that bounces onto a stair beside it comes down sooner than anybody could tell, about half a metre away. Whether it does hangs on rounding.
                        if(r.step>r.old+.2f || r.snap>.3f)worse++;
                        if(r.step<r.old-.2f)better++;
                    }
                    Check(n>50 && worse*100<n && better>worse*5,$"{boat}: of {n} releases {worse} jump, and {better} jump less far than in version 33");
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }
        static void ToteMotion()
        {
            Watch w=new Watch();w.Join(1);AtBox(w,0);
            var cmd=new Command[6];cmd[0]=new Command{Z=1,Yaw=180};
            Frame f=Pose(0);
            Check(w.HandleTote(1,ToteAction.Take,w.Box.Revision,f),"Pickup");
            w.Tick(cmd,f,Pose(1),sea);
            Check(MathF.Abs(w.Box.Velocity.Z+3.35f*.72f)<.0001f,"Carry speed");
            V expected=Pose(1).At(w.Box.World(Pose(1)))+Pose(1).Direction(w.Box.Velocity);
            Check(w.HandleTote(1,ToteAction.Drop,w.Box.Revision,Pose(1)),"Drop");
            Check(V.Distance(w.Box.Velocity,expected)<.0001f,"Point velocity");
            for(int t=2;t<150;t++) w.Tick(new Command[6],Pose(t-1),Pose(t),sea);
            Check(w.Box.Mode==ToteMode.Deck && w.Box.Point.Y==Tote.HalfHeight,"Moving deck landing");
            V rest=w.Box.Point;
            for(int t=150;t<650;t++) w.Tick(cmd,Pose(t-1),Pose(t),sea);
            Check(w.Box.Point==rest,"Uncommanded slide");
            w.Reset();AtBox(w,0);
            Check(w.HandleTote(1,ToteAction.Take,w.Box.Revision,Level),"Second pickup");
            cmd[0].Keys=Buttons.Jump;
            w.Tick(cmd,Level,Level,sea);
            Check(w.Box.Owner==0 && w.Box.Mode==ToteMode.Flight,"Airtime release");
            w.Reset();
            w.Box.Point=new V(1.65f,Tote.HalfHeight,-2.5f);
            Check(!w.Shift(1,Level),"Ballast occupied");
            w.Box.Point=new V(0,Tote.HalfHeight,-2);
            var tilt=new Frame(Level.Origin,Quaternion.CreateFromAxisAngle(V.UnitZ,.45f),V.Zero,V.Zero,Level.Origin);
            for(int t=0;t<100;t++) w.Box.Step(tilt,tilt,sea,0);
            Check(w.Box.Point.X<-.5f && w.Box.Point.X>=-1.93f,"Slide into rail");
        }

        // A tote in the air always comes down, also from where rounding once held it for good: just inside something it touched, or with its middle just above the deck in a stairway.
        static void ToteHangs()
        {
            var still=new Frame(V.Zero,Quaternion.Identity,V.Zero,V.Zero,V.Zero);
            // boat: whose fittings. at: the tote's middle where it hung in random throws, deck metres.
            foreach(var (boat,at) in new (Boat,V)[]
            {
                (Boat.TinMinnow,new V(-1.7780836f,2.3988206f,1.4710977f)),(Boat.TinMinnow,new V(.32074666f,1.00527f,-5.506365f)),(Boat.TinMinnow,new V(1.6991282f,.7155624f,1.8604839f)),
                (Boat.BlueHeron,new V(-2.0209618f,-1.6119889f,3.9261403f)),(Boat.BlueHeron,new V(-1.5921888f,1.0462939f,-6.1394024f)),(Boat.BlueHeron,new V(-2.1663792f,.87078327f,.17836106f)),
                (Boat.Northbound,new V(3.7797475f,.63387585f,-12.905628f)),(Boat.Northbound,new V(2.112473f,3.4300027f,11.299883f)),
                (Boat.Northbound,new V(-1.2535768f,.0017243288f,9.652039f)),(Boat.Northbound,new V(.39926386f,.00029405951f,-7.237821f)),(Boat.Northbound,new V(-1.2547822f,.00063967705f,-10.904619f)),
            })
            {
                Deck.Use(boat);
                var box=new Tote{Mode=ToteMode.Flight,Revision=1,Point=at};
                for(int i=0;i<500 && box.Mode==ToteMode.Flight;i++)box.Step(still,still,sea,0); // 10 seconds.
                Check(box.Mode!=ToteMode.Flight,$"{boat}: a tote hangs at {at}");
            }
            Deck.Use(Boat.TinMinnow);
        }
        static void ToteThrow()
        {
            Watch w=new Watch();w.Join(1);
            void Launch(V feet,float yaw,float pitch)
            {
                w.Reset();AtBox(w,0);
                Check(w.HandleTote(1,ToteAction.Take,w.Box.Revision,Level),"Throw setup");
                w.Crew[0].Board(feet);
                var cmd=new Command[6];cmd[0]=new Command{Yaw=yaw,Pitch=pitch};
                w.Tick(cmd,Level,Level,sea);
                Check(w.HandleTote(1,ToteAction.Throw,w.Box.Revision,Level),"Throw rejected");
                for(int t=0;t<250;t++) w.Tick(cmd,Level,Level,sea);
                Check(w.Box.Owner==0 && w.Box.Mode!=ToteMode.Flight,"Stuck throw");
            }
            Launch(new V(0,0,-3.5f),180,-18);
            Check(w.Box.Mode==ToteMode.Floating && w.Box.Point.Z< -5.5f,"Stern throw");
            Launch(new V(0,0,-2),90,38);
            Check(w.Box.Mode==ToteMode.Deck && w.Box.Point.X<1.93f,"Low throw through rail");
            Launch(new V(0,0,2),90,0);
            Check(w.Box.Mode==ToteMode.Deck && MathF.Abs(w.Box.Point.X)<1.1f,"Through cabin wall");
            Launch(new V(0,0,-2),90,-30);
            Check(w.Box.Mode==ToteMode.Floating,"High throw should clear the rail");
        }

        static void Permissions()
        {
            var w=new Watch();w.Join(1);w.Join(2);
            Frame f=Pose(0);
            w.Act(0,ActionKey.Use,f);
            Check(w.Pilot==0,"Claim from stern");
            w.Crew[0].Board(new V(1.45f,0,-4.83f));
            w.Crew[1].Board(w.Crew[0].Pos);
            w.Act(0,ActionKey.Use,f);w.Act(1,ActionKey.Use,f);
            Check(w.Line.User==1,"Duplicate ring");
            w.Leave(1);Check(w.Line.State==RingMode.Rack,"Lost ring on disconnect");
            w.Crew[1].Board(new V(1.6f,0,-2.5f));
            Check(!w.Shift(1,f),"Cargo overlap");
            var gnome=new Watch();gnome.Gnome.Out=1;gnome.Gnome.Body=new Tote{Mode=ToteMode.Deck,Point=new V(Deck.Cargo(1).X,.3f,Deck.Cargo(1).Z)}; // Lying where the weight goes.
            Check(!gnome.Shift(1,f) && gnome.Shift(-1,f),"The weight goes onto the gnome");
            w.Crew[1].Board(new V(-.89f,0,1.4f));w.Act(1,ActionKey.Use,f);
            Check(!w.Lamp,"Lamp switch");
            var input=new InputWindow();
            input.Push(new Command{Seq=1,X=float.NaN});
            Check(input.Take().Seq==0,"Invalid move");
            input.Push(new Command{Seq=1,Z=1,Keys=Buttons.Jump});
            Check(input.Take().Has(Buttons.Jump),"Jump missing");
            Check(!input.Take().Has(Buttons.Jump),"Duplicate jump");
            for(int i=0;i<8;i++) input.Take();
            Check(input.Take().Z==0,"Stuck input");
        }
    }
}

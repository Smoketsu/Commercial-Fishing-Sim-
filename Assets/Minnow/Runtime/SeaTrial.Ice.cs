using Minnow.Icing;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Freezing trips in the main game. Core/IceStrait owns the ice on the host.
    // This file starts the Ice Strait practice, freezes the trips of contracts that ask for it, carries orders and ice between players, and shows keys and prompts.
    public sealed partial class SeaTrial
    {
        public const ushort IcePracticeProtocol=686;
        bool iceRequest;              // The next connection is the Ice Strait practice. Set only while Connect runs.
        bool icePractice;             // Hosting or joining that practice, without a company.
        bool polePractice;            // Hosting the lesson for the poles, which is in Noio Bay.
        IceState iceSeen;             // What this screen knows about the ice. Null on a trip without any.
        BoatIceView iceView;          // Ice and tools on deck. Built the first time ice is seen.
        public Material[] iceSurfaces; // Textures of Ice Strait, in the order of IceArt.Surfaces, set when the scene is generated. Older scenes get flat colours.
        public GameObject icePier;    // Prefab with the gear on the end of her pier, or null in older scenes. See IceBuilder.Pier.
        IceScenery iceCoast;          // Shores, bergs and pier. Built on the first visit.
        float iceRetry;               // Unscaled game time before which building iceCoast is not tried again, seconds. 0 unless it failed.
        AudioClip breakIce,ringMetal; // A mallet on ice and on bare steel.
        float nextIceWork;            // Unscaled time in seconds when a held button may act again.

        // Spray freezes to the boat on this trip. Host only.
        bool Freezing=>icePractice || company!=null && company.Book.Contract.Weather==TripWeather.Freezing;
        IceState IceNow=>iceSeen!=null && iceSeen.Sea==latest.Epoch && iceSeen.Attached.Length==BoatIce.Plan.Patches.Length?iceSeen:null;
        public IceState LatestIce=>iceSeen;

        public void HostIceTrial(Boat boat)
        {
            if(boat==Boat.Northbound && !HasNorthbound){status="Generate the Northbound's model first";return;}
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;iceRequest=true;
            Connect(true,boat:boat);
            iceRequest=false;
        }
        // Guests learn which boat it is from the first ice they receive.
        void JoinIceTrial(){iceRequest=true;Connect(false);iceRequest=false;}
        // Called by ConfigureRig once the protocol for the boat is set.
        void StartIce()
        {
            icePractice=iceRequest;
            if(!icePractice)return;
            Region.Use(RegionId.IceStrait);
            net.NetworkConfig.ProtocolVersion=IcePracticeProtocol;
        }
        void RemoveIce()
        {
            iceView?.Dispose();iceView=null;iceSeen=null;
            if(icePractice || polePractice)Region.Use(RegionId.GullInlet);
            icePractice=polePractice=false;
        }
        // Host, before the crew tick. A reset takes the ice away, so a new trip gets a clean boat here.
        void FreezeTrip()
        {
            if(!Freezing || sim.Ice!=null)return;
            sim.FitIce(true);
            if(!icePractice)return;
            sim.Fishing.TripSeed=practiceSeed;sim.Risk=Danger.Start(practiceSeed); // The same squalls and pumps as a paid trip.
        }
        public void HandleIce(ulong id,int seenEpoch,IceAct act,int patch,int revision)
        {
            if(net.IsServer && Sailing && seenEpoch==epoch)sim.WorkIce(id,act,patch,revision);
        }
        void ShareIce()
        {
            if(sim.Ice==null){iceSeen=null;return;}
            bool change=sim.IceChanged;sim.IceChanged=false;
            if(change || tick%2==0)iceSeen=sim.ShowIce(tick,epoch);
            if(net.ConnectedClientsIds.Count<2)return;
            // Orders go reliably at once. In between, five full copies a second may be lost safely.
            if(change)local.IceChangeRpc(iceSeen.Write());
            else if(tick%10==4)local.IceMotionRpc(iceSeen.Write());
        }
        public void ReadIce(byte[] data)
        {
            if(net.IsServer || data==null)return;
            if(icePractice && IceState.BoatOf(data) is Boat boat)
            {
                if(boat==Boat.Northbound && !HasNorthbound){status=HostNorthbound;net.Shutdown();return;}
                FitBoat(boat);
            }
            var next=IceState.Read(data);
            if(next!=null && (iceSeen==null || next.Tick>iceSeen.Tick && next.Sea>=iceSeen.Sea))iceSeen=next;
        }

        // True when the ice tools used this frame's keys. Walking and the camera still work.
        bool IceInput(Sailor self,Keyboard k,Mouse mouse)
        {
            var s=IceNow;int seat=LineSeat()-1;
            if(s==null || seat<0 || mouse==null || !Application.isFocused || self.Mode!=Mode.Deck || !LineHandsFree(self))return false;
            // A person in trouble always comes before the ice.
            if(CrewRules.Rescue(Focus(self)))return false;
            void Send(IceAct act,int patch=0)=>local.IceOrderRpc(latest.Epoch,act,patch,s.Revision[patch]);
            var h=s.Hands[seat];
            if(!h.Has)
            {
                bool mallet=k.eKey.wasPressedThisFrame;
                if(!IceGuide.AtRack(self.Pos) || !mallet && !k.rKey.wasPressedThisFrame)return false;
                Send(mallet?IceAct.TakeMallet:IceAct.TakePusher);return true;
            }
            if(k.gKey.wasPressedThisFrame){Send(IceAct.PutAway);return true;}
            bool work=mouse.leftButton.isPressed,ready=Time.unscaledTime>=nextIceWork;
            if(h.Tool==Tool.Pusher)
            {
                if(work!=h.Down && ready){nextIceWork=Time.unscaledTime+.25f;Send(work?IceAct.Lower:IceAct.Raise);} // Asks again if the order is lost.
            }
            else if(work && ready)
            {
                int aim=IceGuide.Aim(s,self.Pos,yaw,pitch,eyeHeight);
                if(aim>=0){nextIceWork=Time.unscaledTime+IceTrial.Swing*Motor.Dt+.04f;iceView?.Strike(seat);Send(IceAct.Strike,aim);}
            }
            return work;
        }
        string IceHint(Sailor self,string fallback)
        {
            var s=IceNow;int seat=LineSeat()-1;
            if(s==null || seat<0 || self.Mode!=Mode.Deck || !LineHandsFree(self))return fallback;
            var h=s.Hands[seat];
            // Whatever else E does here still shows, unless there is ice to hit. Beside Tin Minnow's rack nothing else uses E.
            int aim=h.Has?IceGuide.Aim(s,self.Pos,yaw,pitch,eyeHeight):-1;
            if(!h.Has && Deck.Big && !string.IsNullOrWhiteSpace(fallback))return fallback;
            return IceGuide.Hint(s,h,aim,self.Pos,h.Has && aim<0?fallback:null)??fallback;
        }
        // The deck, net and longline readouts share the column and start below these two.
        void IceHud(float w)
        {
            var s=IceNow;
            if(s==null || chartOpen || wheel || latest.Fishing.Busy(Me))return;
            const float width=316; // Same column width as the voice and caption tiles.
            string load=IceGuide.Load(s,out bool heavy),sky=IceGuide.Sky(s,out bool wet);
            Tile(w-width-18,96,width,32,load,heavy?honey:seaGlass,DeckIcon.Ice,16);
            Tile(w-width-18,133,width,32,sky,s.Wash!=0?signalRed:wet?honey:seaGlass,DeckIcon.Ice,16);
        }
        void ShowIce(Sailor self)
        {
            if(iceView!=null && !iceView.Fits){iceView.Dispose();iceView=null;} // The boat changed.
            var s=IceNow;
            if(s==null || latest.DayClock<0){iceView?.Hide();return;}
            if(iceView==null)iceView=new BoatIceView(view,eyes.transform);
            iceView.Show(s,display,Me,self,yaw,exterior,HearStrike);
        }
        // Closes this player's own hands round the mallet or the pusher that iceView just placed.
        void IceHands()
        {
            armRenderer.enabled=presenceActive && iceView!=null && iceView.Holding;
            if(!armRenderer.enabled)return;
            var eye=eyes.transform;                              // The camera.
            var body=iceView.HoldingMallet?eye.rotation:display.Hull.Rotation.U()*Quaternion.Euler(0,yaw,0); // The frame the arms move with.
            armRenderer.transform.SetPositionAndRotation(eye.position,body);
            V Way(Vector3 v)=>(Quaternion.Inverse(body)*v).N();  // A world direction in that frame.
            oilskins.Begin();
            for(int side=0;side<2;side++)                        // Left, right.
            {
                iceView.OwnGrip(side,out var held,out var fingers,out var thumb);
                var hand=SeaMotion.Palm.Round(2*side-1,Way(held-eye.position),Way(fingers),Way(thumb));
                var elbow=SeaMotion.Bend(2*side-1,hand.Wrist,0,out var shoulder);
                oilskins.Arm(2*side-1,shoulder,elbow,hand);
            }
            oilskins.FinishPair();ShowOwnArms();
        }
        void HearStrike(int slot,Reply said)
        {
            if(!breakIce){breakIce=FieldAudio.Load("HitIce");ringMetal=FieldAudio.Load("HitMetal");}
            var clip=said==Reply.Broke?breakIce:said==Reply.Bare?ringMetal:null;
            if(clip)Spot(clip,latest.At(slot).Pos+V.UnitY,.8f,Bus.Gear,null);
        }
        bool HoldingIceTool{get{var s=IceNow;int seat=LineSeat()-1;return s!=null && seat>=0 && s.Hands[seat].Has;}}
        // Shows this coast while the boat is here. Kept once built, because building it again would take seconds.
        void ShowIceCoast()
        {
            bool here=Region.Now.Id==RegionId.IceStrait;
            if((iceCoast!=null && iceCoast.Shown)==here)return;
            if(iceCoast==null)
            {
                if(Time.unscaledTime<iceRetry)return;
                iceRetry=Time.unscaledTime+5; // Stands only if the next line fails.
                iceCoast=new IceScenery(iceSurfaces,icePier);iceRetry=0;
            }
            iceCoast.Show(here);
        }
        // The crew may be on its way here, so have the coast ready.
        void ExpectIceCoast(){if(iceCoast==null)IceScenery.Prepare();}
    }
}

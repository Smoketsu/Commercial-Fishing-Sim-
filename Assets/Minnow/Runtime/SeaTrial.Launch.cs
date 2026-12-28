using Unity.Netcode;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The rescue launch as the host sends it.
    public struct TowImage : INetworkSerializeByMemcpy
    {
        public int Tick,Epoch;  // Host tick when it was sent, and the trial it belongs to.
        public byte Held;       // 1 while the boat is hard aground and only a tow can free her.
        public TowLaunch State; // See TowLaunch in Core.
    }

    // Shows the rescue launch at sea: the tug, her deckhand, the line and the words for the crew.
    // Core/TowLaunch.cs decides where she goes. The same tug, line and beacon play the tow home in SeaTrial.Recovery.cs.
    public sealed partial class SeaTrial
    {
        TowImage towSeen;       // Last state this screen received.
        float towReceived;      // Unscaled time in seconds when it arrived.
        int towIdle=1000;       // Host only. Ticks since there was last anything to tell.
        bool launchDrawn;       // The launch is on screen now, outside the tow home.
        Vector3 launchAt;       // Where she is drawn, before the swell. Glides to the host's place.
        float launchYaw;        // Heading she is drawn with, degrees.
        Transform mate;         // Her deckhand. A copy of a crew figure, made the first time he is needed.
        Transform[] mateArms;   // His two shoulders.

        // The launch as this player knows her.
        TowLaunch Tow=>towSeen.Epoch==latest.Epoch?towSeen.State:default;
        bool CanCallTow(Sailor s)=>(s.Mode==Mode.Deck || s.Mode==Mode.Helm) && Tow.Stage==TowStage.None && !KrakenNow.Carries &&
            (HardAground || Keel(latest).Touch);

        public TowStage TowNow=>Tow.Stage;                      // What the launch is doing, as this player sees it.
        public bool HardAground=>towSeen.Held!=0 && towSeen.Epoch==latest.Epoch; // Only a tow can free the boat.
        // This player asks the host to send the launch. False when there is no call for one.
        public bool CallTow()
        {
            if(local==null)return false;
            var s=latest.Get(Me); // This player's sailor.
            if(s.Id==0 || !CanCallTow(s))return false;
            local.SafetyRpc(SafetyAction.CallTow,s.Revision,latest.Epoch);
            return true;
        }

        // Host physics. pose: the hull this tick.
        void PullTow(Frame pose)
        {
            // Dug in: the same spring that holds her at the pier. Her engine strains but cannot move her.
            if(sim.Held)vessel.HoldLines(sim.HeldAt);
            V pull=sim.Tug.Pull(pose);
            if(pull!=V.Zero)vessel.body.AddForceAtPosition(pull.U()*vessel.body.mass,pose.World(sim.Tug.Grip).U());
        }
        // Host, once per tick.
        void ShareTow()
        {
            towIdle=sim.Tug.Stage!=TowStage.None || sim.Held?0:towIdle+1;
            // Repeat the end for two seconds, then once a second for good, so no lost message leaves a guest with a launch that is gone.
            if(towIdle>100?tick%50!=0:tick%5!=0 && sim.Tug.Stage==towSeen.State.Stage)return;
            var next=new TowImage{Tick=tick,Epoch=epoch,Held=(byte)(sim.Held?1:0),State=sim.Tug};
            ReadTow(next);
            if(net.ConnectedClientsIds.Count>1)local.TowRpc(next);
        }
        public void ReadTow(TowImage next)
        {
            if(next.Epoch<latest.Epoch || next.Epoch<towSeen.Epoch || next.Epoch==towSeen.Epoch && next.Tick<=towSeen.Tick)return;
            var was=next.Epoch==towSeen.Epoch?towSeen.State.Stage:TowStage.None;
            towSeen=next;towReceived=Time.unscaledTime;
            var now=next.State.Stage;
            if(now==was || latest.RecoveryClock.Active)return;
            PrepareDangerAudio();
            if(now==TowStage.Coming || now==TowStage.Leaving){warning.PlayOneShot(tugHorn,.6f);Caption("Launch horn",2);}
            if(now==TowStage.Towing)warning.PlayOneShot(knock,.7f);
        }
        // Words for the warning strip. False when no launch is about.
        bool TowNotice(out string text)
        {
            var t=Tow;
            text=t.Stage switch
            {
                TowStage.Coming=>$"Launch on her way  {Inlet.Range(t.Point,latest.Hull.Origin):F0} m",
                TowStage.Backing=>"Launch backing up to you",
                TowStage.Tying=>"Launch hand making the line fast",
                TowStage.Towing=>"Under tow, engine off",
                _=>null
            };
            return text!=null;
        }

        void HideLaunch()
        {
            launchDrawn=false;
            tug.gameObject.SetActive(false);
            foreach(var piece in hawser)piece.gameObject.SetActive(false);
            if(mate)mate.gameObject.SetActive(false);
            if(motor)motor.Stop();
        }
        void ShowLaunch()
        {
            var t=Tow;
            if(t.Stage==TowStage.None){if(launchDrawn)HideLaunch();return;}
            float age=Mathf.Min(Time.unscaledTime-towReceived,.5f); // Seconds since the host's word. She stops if it dries up.
            Vector3 at=(t.Point+t.Velocity*age).U();
            float follow=1-Mathf.Exp(-Time.deltaTime*8);            // Share of the gap closed this frame.
            bool cut=!launchDrawn || (at-launchAt).sqrMagnitude>100;
            launchAt=cut?at:Vector3.Lerp(launchAt,at,follow);
            launchYaw=cut?t.Heading:Mathf.LerpAngle(launchYaw,t.Heading,follow);
            if(!launchDrawn)
            {
                launchDrawn=true;tug.gameObject.SetActive(true);
            }
            // Ride the swell on three points: middle, bow and starboard side.
            var level=Quaternion.Euler(0,launchYaw,0);
            float Sea(Vector3 p)=>ocean.DisplayHeight(p.N());
            float middle=Sea(launchAt),bow=Sea(launchAt+level*Vector3.forward*4),side=Sea(launchAt+level*Vector3.right*2);
            var up=Vector3.Cross(level*new Vector3(0,0,4)+Vector3.up*(bow-middle),level*new Vector3(2,0,0)+Vector3.up*(side-middle)).normalized;
            var spin=Quaternion.FromToRotation(Vector3.up,Vector3.Slerp(Vector3.up,up,.6f))*level;
            tug.SetPositionAndRotation(new Vector3(launchAt.x,middle+.08f,launchAt.z),spin);
            beacon.intensity=reducedFlashes?95:35+470*Mathf.Pow(Mathf.Max(0,Mathf.Sin(Time.unscaledTime*8)),4);

            float ticks=t.Ticks+age/Motor.Dt;                       // This stage's clock, running on between messages.
            V deck=tug.TransformPoint(new Vector3(.6f,1.48f,-3.6f)).N(); // The hand's feet, on the afterdeck of HarborTug beside her towing post.
            bool shown=t.Hand(ticks,display.Hull,deck,out var feet,out float yaw,out bool busy);
            ShowMate(shown,feet.U(),t.Stage==TowStage.Tying?yaw:launchYaw+180,busy);

            bool rope=t.Tied(ticks),held=t.Carrying(ticks);         // The line is fast, or its end is in the hand's grip.
            var end=rope?display.Hull.World(t.Cleat).U():feet.U()+Vector3.up;
            RopeBetween(end,tug.TransformPoint(Recovery.Bitt.U()),rope || held,rope?TowLaunch.Line:0);

            float range=(eyes.transform.position-launchAt).magnitude; // Metres from this player's ears.
            float work=t.Stage==TowStage.Towing?1:Mathf.Clamp01(t.Velocity.Length()/8);
            Mix(motor,Level(Bus.Machinery)*(.25f+.6f*work)*Mathf.Clamp01(1-range/160),.65f+.3f*work);
        }
        // feet: where he stands. busy: bent over the line.
        void ShowMate(bool shown,Vector3 feet,float yaw,bool busy)
        {
            if(!shown){if(mate)mate.gameObject.SetActive(false);return;}
            if(!mate)
            {
                mate=view.Spare(2,0);mate.name="Launch hand";
                mateArms=new[]{mate.Find("Left shoulder"),mate.Find("Right shoulder")};
            }
            mate.gameObject.SetActive(true);
            mate.SetPositionAndRotation(feet,Quaternion.Euler(busy?32:0,yaw,0));
            mate.localScale=new Vector3(1,busy?.8f:1,1);
            foreach(var arm in mateArms)if(arm)arm.localRotation=Quaternion.Euler(busy?-55-12*Mathf.Sin(Time.unscaledTime*9):-20,0,0);
        }
        // Draws the tow line from a to b. length: its metres when fast, so it sags while slack. Zero for a line in the hand.
        void RopeBetween(Vector3 a,Vector3 b,bool shown,float length)
        {
            float sag=Mathf.Clamp((length-(b-a).magnitude)*.4f,.06f,1.3f); // Metres it hangs in the middle.
            var from=a;                                                  // Start of the piece being placed.
            for(int i=0;i<hawser.Length;i++)
            {
                var piece=hawser[i];
                if(piece.gameObject.activeSelf!=shown)piece.gameObject.SetActive(shown);
                if(!shown)continue;
                float u=(i+1f)/hawser.Length;                            // Share of the way along.
                var to=Vector3.Lerp(a,b,u)+Vector3.down*(4*u*(1-u)*sag);
                piece.SetPositionAndRotation((from+to)*.5f,Quaternion.LookRotation(to-from));
                piece.localScale=new Vector3(.08f,.08f,(to-from).magnitude+.016f);
                from=to;
            }
        }
    }
}

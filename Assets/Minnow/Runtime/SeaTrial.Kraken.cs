using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The kraken as the host sends it. Complete every time, so a lost one needs no repair.
    public struct KrakenImage : INetworkSerializeByMemcpy
    {
        public int Tick,Epoch;  // Host tick when it was sent, and the trial it belongs to.
        public Kraken State;    // See Kraken in Core.
    }

    // Shows the kraken: its words, sounds and arm, and the prompt for the suckers. Core/Kraken.cs decides everything it does,
    // and Vessel.Carry moves the boat. Guide with every name and value: Docs/Kraken.md.
    public sealed partial class SeaTrial
    {
        KrakenImage krakenSeen;     // Last state this screen received.
        float krakenReceived;       // Unscaled time in seconds when it arrived.
        KrakenView krakenView;      // The arm and the gaffs. Built at the first sign of it.

        // The kraken as this player knows it.
        Kraken KrakenNow=>krakenSeen.Tick!=0 && krakenSeen.Epoch==latest.Epoch?krakenSeen.State:default;
        // Ticks left of its stage now. Runs on by itself between updates.
        float KrakenLeft=>Mathf.Max(0,KrakenNow.Left-(Time.unscaledTime-krakenReceived)/Motor.Dt);

        void RemoveKraken()
        {
            krakenView?.Dispose();krakenView=null;krakenSeen=default;
        }
        // Practice and test companies on the Blue Heron only, like SharkDrill. It takes hold after the usual warning.
        // Refused while she is tied up, while it or another danger is about, and where the throw would find no deep water.
        public bool KrakenDrill()
        {
            if(returnClock.Active || !net.IsHost || company!=null && !company.Book.Testing || local==null || !Sailing || company!=null && company.Book.Tied || !sim.CallKraken(vessel.Pose))return false;
            if(sim.Risk.Enabled==0){sim.Risk.Practice(false);sim.Risk.Until=-3000;} // A practice without dangers yet. Leaks need them on, but no squall may come with it.
            return true;
        }
        // Host, once per tick.
        void ShareKraken()
        {
            ref var now=ref sim.Kraken;
            var was=KrakenNow; // What everybody last heard.
            if(!now.Busy && was.Stage==now.Stage)return;
            bool change=was.Stage!=now.Stage || was.Suckers!=now.Suckers || was.Prying!=now.Prying;
            if(!change && tick%(now.Here?5:50)!=3)return; // Ten times a second while it is about, for the bar. Once a second afterwards, for late joiners.
            var next=new KrakenImage{Tick=tick,Epoch=epoch,State=now};
            ReadKraken(next);
            if(net.ConnectedClientsIds.Count>1)local.KrakenRpc(next);
        }
        public void ReadKraken(KrakenImage next)
        {
            if(next.Tick<=krakenSeen.Tick || next.Epoch<latest.Epoch || next.Epoch<krakenSeen.Epoch)return;
            bool first=krakenSeen.Tick==0 || next.Epoch!=krakenSeen.Epoch; // Joined or rejoined: what is over is not news.
            var was=first?default:krakenSeen.State;
            krakenSeen=next;krakenReceived=Time.unscaledTime;
            var now=next.State;
            for(int i=0;i<Kraken.Most;i++)
                if(!first && now.Stage==KrakenStage.Grip && now[i].Left<was[i].Left)
                    Spot("Smack0",Kraken.Stand(i)+V.UnitY*1.5f,.9f,Bus.Gear,now[i].Left==0?"The arm comes loose":"A sucker pops off");
            if(now.Stage==was.Stage)return;
            PrepareDangerAudio();
            switch(now.Stage)
            {
                case KrakenStage.Warning:warning.PlayOneShot(horn);Caption("Alarm · Something below",3);break;
                case KrakenStage.Grip:warning.PlayOneShot(crash);Caption("A huge arm grabs the boat",3);break;
                case KrakenStage.Leaving:Spot("Splash",new V(4,-1,-2),1,Bus.Environment,null);Caption("The kraken lets go",3);break;
                case KrakenStage.Lift:Spot("Groan",V.Zero,1,Bus.Gear,null);Caption("Water pours off the hull",3);break;
                case KrakenStage.Flight:Spot("Whoosh",new V(0,1.5f,0),1,Bus.Environment,null);Caption("Wind roars past",3);break;
                case KrakenStage.Over:
                    if(first)break;
                    if(was.Stage==KrakenStage.Warning)Caption("The shape sinks away",3);
                    else if(was.Carries){warning.PlayOneShot(crash);Caption("The boat hits the water",3);bottomQuiet=Time.unscaledTime+3;} // The dents of the landing make no second crash.
                    break;
            }
        }
        // Its line in the warning strip.
        void KrakenNotice(Sailor self)
        {
            var k=KrakenNow;
            if(!k.Here)return;
            float whole=k.Stage switch{KrakenStage.Warning=>Kraken.Warning,KrakenStage.Grip=>Kraken.Hold,_=>Kraken.Lift+Kraken.Flight}; // Length of this stage in ticks. The lift and the flight share one bar.
            float left=KrakenLeft+(k.Stage==KrakenStage.Lift?Kraken.Flight:0);
            dangers.Kraken(k.Stage,left*Motor.Dt,k.Suckers,!Kraken.Throws(self),left/whole);
        }
        // Patch of suckers this player can work on now, or -1.
        int KrakenPatchBy(Sailor self)=>KrakenNow.Stage==KrakenStage.Grip && Watch.CanPry(self,latest.Box,latest.Line,latest.Fishing)?KrakenNow.At(self.Pos):-1;
        // The prompt beside the arm and while she is thrown. hint: the prompt so far. progress: gets the work done on the sucker, 0 to 1.
        string KrakenHint(Sailor self,string hint,ref float progress)
        {
            var k=KrakenNow;
            if(k.Carries && (self.Mode==Mode.Deck || self.Mode==Mode.Helm)) // Most of what the deck and the wheel offer is refused then.
            {
                junkOffer=danceOffer=false;          // Those prompts are hidden too, so E and a click must not act on them.
                return Kraken.Throws(self)?"Hold Q  Brace":"";
            }
            int patch=KrakenPatchBy(self);
            if(patch<0)return hint;
            if(k[patch].Pried>0)progress=k[patch].Pried/(float)Kraken.Pop;
            const string pry="Hold LMB  Pry the sucker off";
            return hint.StartsWith("E  ")?pry+"     "+hint:pry; // E still works here, such as on the ladder down to the leaks.
        }
        // Keeps the left button for the suckers, so the gear beside the arm doesn't take it too. The host reads the button itself.
        // True: no gear may act on this frame's keys. E and a grip on a crewmate go first, so that a rescue still works.
        bool KrakenInput(Sailor self,Keyboard k,Mouse mouse)
        {
            if(mouse==null || !mouse.leftButton.isPressed || k.eKey.isPressed || pendingPerson!=0 || activeGesture!=0 || KrakenPatchBy(self)<0)return false;
            CancelPass();return true;
        }
        // Shows where suckers are left.
        void KrakenPins()
        {
            if(krakenView==null || KrakenNow.Stage!=KrakenStage.Grip)return;
            for(int i=0;i<Kraken.Most;i++)
                if(KrakenNow[i].Left>0 && krakenView.Ready(i))PinWorld(krakenView.Next(i)+Vector3.up*.35f,KrakenNow[i].Left==1?"1 sucker":KrakenNow[i].Left+" suckers",honey);
        }
        // White water where it rises, in the last part of the warning.
        void KrakenBoil()
        {
            if(KrakenNow.Stage!=KrakenStage.Warning)return;
            float force=1-KrakenLeft/Kraken.Warning; // 0 at the first sign, 1 when it takes hold.
            for(int side=-1;side<=1;side+=2)
            {
                var at=KrakenNow.From+new V(side*6,0,Kraken.Along); // Beside the boat, where she was at the first sign.
                Boil(new Vector3(at.X,ocean.DisplayHeight(at),at.Z),force);
            }
        }
        void ShowKraken()
        {
            var k=KrakenNow;
            if(krakenSeen.Epoch!=latest.Epoch){krakenView?.Hide();return;} // The trial started over, so nothing slides away round the new boat.
            if(krakenView==null)
            {
                if(!k.Here || k.Stage==KrakenStage.Flight)return;
                krakenView=new KrakenView(view,k.Stage!=KrakenStage.Warning);
            }
            krakenView.Show(k,KrakenLeft,display,Me,exterior?null:eyes.transform,ocean);
        }
    }
}

using Unity.Collections;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        // Named messages keep the practice payload out of the production snapshot.
        const string AskPower="minnow.power.ask.1",SeePower="minnow.power.view.1";
        struct SupplyPacket:INetworkSerializeByMemcpy {public BenchState Value;}
        struct SwitchPacket:INetworkSerializeByMemcpy {public SwitchRequest Value;}
        PowerTrial trialPower;
        BenchState bench;
        int switchSequence;
        public BenchState EngineeringState=>bench;
        bool Powered=>bench.Tick>0 && bench.Epoch==latest.Epoch && latest.DayClock==0 && !latest.RecoveryClock.Active;
        void RegisterPower()
        {
            var messages=net.CustomMessagingManager;
            if(net.IsServer)messages.RegisterNamedMessageHandler(AskPower,ReceiveSwitch);
            else messages.RegisterNamedMessageHandler(SeePower,ReceivePower);
        }
        void ReceiveSwitch(ulong sender,FastBufferReader input)
        {
            if(!net.IsServer || trialPower==null || company!=null || !Sailing ||
                input.Length-input.Position!=Unity.Collections.LowLevel.Unsafe.UnsafeUtility.SizeOf<SwitchPacket>())return;
            input.ReadValueSafe(out SwitchPacket msg);
            if(trialPower.View.Epoch==epoch)trialPower.Submit(sim,sender+1,msg.Value);
        }
        void ReceivePower(ulong sender,FastBufferReader input)
        {
            if(net.IsServer || sender!=NetworkManager.ServerClientId ||
                input.Length-input.Position!=Unity.Collections.LowLevel.Unsafe.UnsafeUtility.SizeOf<SupplyPacket>())return;
            input.ReadValueSafe(out SupplyPacket msg);
            if(msg.Value.Epoch==latest.Epoch && latest.Tick>0 && latest.DayClock==0 &&
                !latest.RecoveryClock.Active && msg.Value.Tick>bench.Tick)ReadSupply(msg.Value);
        }
        public bool StartPowerPractice()
        {
            if(Deck.Big || !net.IsHost || company!=null || local==null || !Sailing || returnClock.Active ||
                trialPower!=null || sim.Risk.End!=Loss.None || sim.Risk.Water.Total!=0 || sim.Risk.Water.Holes!=0)return false;
            sim.Risk=new Danger{Enabled=1,Until=-5000};
            trialPower=new PowerTrial(epoch);
            return true;
        }
        void RunBoard()
        {
            if(trialPower==null || company!=null || trialPower.View.Epoch!=epoch)return;
            trialPower.Step(sim);
            ReadSupply(trialPower.View);
            // Odd ticks avoid the ordinary 25 Hz world send.
            if((tick+1)%6!=1 || net.ConnectedClientsIds.Count<=1)return;
            using var buffer=new FastBufferWriter(256,Allocator.Temp);
            buffer.WriteValueSafe(new SupplyPacket{Value=bench});
            foreach(ulong peer in net.ConnectedClientsIds)if(peer!=net.LocalClientId)
                net.CustomMessagingManager.SendNamedMessage(SeePower,peer,buffer,NetworkDelivery.UnreliableSequenced);
        }
        void ReadSupply(BenchState next)
        {
            var prior=bench;bench=next;
            if(prior.Tick==0 || prior.Epoch!=next.Epoch || next.Tick-prior.Tick>24)return;
            if(next.Power.Warning!=0 && prior.Power.Warning==0)
                Spot(buzzClip,PowerTrial.Board,.55f,Bus.Alerts,"Starboard · Overload");
            if(next.Power.Trips!=prior.Power.Trips)
                Spot(relayClip,PowerTrial.Board,.76f,Bus.Machinery,next.Power.Trips!=0?"Cutter tripped":"Breaker reset");
            else if(next.LastTick!=prior.LastTick)
            {
                Spot(relayClip,PowerTrial.Point(next.LastStation),.34f,Bus.Machinery,null);
                if(next.LastSender==Me)
                {
                    stroke=Time.unscaledTime;strokeStation=next.LastStation;lastPress=next.Last;
                }
            }
            if(prior.Power.Units(Circuit.Cutter)>0 && next.Power.Units(Circuit.Cutter)==0)
                Spot(coastClip,PowerTrial.Line,.47f,Bus.Gear,next.CutStatus);
            if(prior.Power.Units(Circuit.Winch)>0 && next.Power.Units(Circuit.Winch)==0)
                Spot(coastClip,PowerTrial.Drum,.39f,Bus.Gear,"Drum braked");
        }
        void ClearPower()
        {
            ResetSeams();nearStation=-1;trialPower=null;bench=default;stroke=-5;choiceIndex=-1;
            foreach(var kit in fixtures)if(kit!=null)kit.Root.gameObject.SetActive(false);
            if(service!=null)service.Root.gameObject.SetActive(false);
            if(choked)choked.Stop();
        }
        static readonly Switch[][] ButtonsAt={
            new[]{Switch.Preview,Switch.Priority,Switch.PumpOn,Switch.TripReset,Switch.CutOff,Switch.Stop,Switch.DriveOff},
            new[]{Switch.Haul,Switch.Brake,Switch.ArmDrive,Switch.Stop},
            new[]{Switch.Divert,Switch.HoldCut,Switch.ClearJam,Switch.Inspect,Switch.Resume,Switch.Stop,Switch.ArmLine}
        };
        static Vector3 ButtonPoint(int station,Switch key)
        {
            if(key==Switch.Normal)key=Switch.Priority;
            if(key==Switch.PumpOff)key=Switch.PumpOn;
            if(key==Switch.CutOn)key=Switch.CutOff;
            if(key==Switch.DriveOn)key=Switch.DriveOff;
            int i=System.Array.IndexOf(ButtonsAt[station],key);
            if(key==Switch.DriveOff)return new Vector3(-.46f,-.186f,-.09f);
            if(key==Switch.ArmLine)return new Vector3(.52f,.36f,-.04f);
            if(station==1)return new Vector3((i-1.5f)*.22f,-.248f,-.06f);
            return new Vector3((i-2.5f)*.2f,station==0?-.372f:-.272f,-.06f);
        }
        int nearStation=-1,choiceIndex=-1;
        Switch selected,lastPress;
        float stroke=-5;
        int strokeStation;
        void PowerInput(Keyboard k,Sailor self)
        {
            if(net.IsHost && company==null)
            {
                if(k.insertKey.wasPressedThisFrame)StartPowerPractice();
                if(k.endKey.wasPressedThisFrame)trialPower?.Obstruct();
                if(k.homeKey.wasPressedThisFrame && sim.Risk.End==Loss.None)sim.PracticeIntake();
            }
            int index=-1;float best=PowerTrial.Reach;
            if(Powered && self.Mode==Mode.Deck && self.Patch==0 && DeckDisplay.Free(self,latest.Fishing,latest.Box.Owner,latest.Line.User))
                for(int i=0;i<3;i++)
                {
                    float d=V.Distance(self.Pos,PowerTrial.Point(i));
                    if(d<best){best=d;index=i;}
                }
            if(index!=nearStation){choiceIndex=-1;nearStation=index;}
            if(index<0 || fixtures[index]==null)return;
            var keys=ButtonsAt[index];
            if(k.yKey.wasPressedThisFrame)choiceIndex=(choiceIndex+1)%keys.Length;
            if(k.backspaceKey.wasPressedThisFrame)choiceIndex=-1;
            int hit=choiceIndex;
            if(hit<0)
            {
                float score=.92f;
                for(int j=0;j<keys.Length;j++)
                {
                    var delta=fixtures[index].Root.TransformPoint(ButtonPoint(index,keys[j]))-eyes.transform.position;
                    float value=Vector3.Dot(eyes.transform.forward,delta.normalized);
                    if(value>score){hit=j;score=value;}
                }
            }
            selected=hit<0?Switch.Leave:keys[hit];
            if(selected==Switch.PumpOn && bench.Pump)selected=Switch.PumpOff;
            if(selected==Switch.Priority && bench.Priority)selected=Switch.Normal;
            if(selected==Switch.CutOff && (bench.Power.Isolated&Circuit.Cutter)!=0)selected=Switch.CutOn;
            if(selected==Switch.DriveOff && (bench.Power.Isolated&Circuit.Winch)!=0)selected=Switch.DriveOn;
            var key=selected;
            if(k.kKey.wasPressedThisFrame)key=Switch.Stop;
            else if(k.jKey.wasPressedThisFrame)key=Switch.Leave;
            else if(index==0 && k.pKey.wasPressedThisFrame)key=bench.Pump?Switch.PumpOff:Switch.PumpOn;
            else if(!k.uKey.wasPressedThisFrame || hit<0)return;
            var r=new SwitchRequest{Epoch=bench.Epoch,Actor=self.Revision,Sequence=++switchSequence,
                Station=index,Lease=bench.Lease(index),Key=key};

            if(net.IsHost)trialPower?.Submit(sim,Me,r);
            else
            {
                using var writer=new FastBufferWriter(48,Allocator.Temp);
                writer.WriteValueSafe(new SwitchPacket{Value=r});
                net.CustomMessagingManager.SendNamedMessage(AskPower,NetworkManager.ServerClientId,writer,NetworkDelivery.ReliableSequenced);
            }
        }
        string PowerName(Anchor a)
        {
            if(a==Anchor.Pump && latest.Panel.Blocked!=0)return "Intake blocked";
            if(Powered)
            {
                if(a==Anchor.Rail5)return bench.Pump?"Pump requested":"Aux board";
                if(a==Anchor.Rail2)return "Cutter "+bench.CutStatus;
                if(a==Anchor.Rail3)return bench.Ready?"Winch ready":"Drum";
            }
            return Callouts.Names[(int)a];
        }
        void BoardHud(float w,float h)
        {
            if(!Powered || menu || nearStation<0)return;
            var p=bench.Power;int seat=bench.Seat(nearStation);
            string owner=seat==0?"Free":NameOf(latest.At(seat-1).Id);
            string use=selected==Switch.Leave?"Aim at control":("U  "+selected);
            if(nearStation==1 && selected==Switch.Haul && bench.Projected>6 && !bench.Priority)use="Free two units first";
            if(nearStation==2 && bench.Held && selected==Switch.Resume && !bench.Guard)use="Check guard first";
            if(nearStation==0 && selected==Switch.TripReset && p.Trips==0)use="No trip";
            if(nearStation==0 && selected==Switch.TripReset && p.Trips!=0 && p.Requested>4)use="Free two units first";
            string summary=nearStation==0 ? $"Bus {p.Used}/6    Lift {(bench.Preview?bench.Projected+"/6":"?")}    Pump "+(p.Units(Circuit.Pump)>0?"RUN":bench.Pump?"WAIT":"OFF"):
                nearStation==1 ? (bench.StopDrive?"STOPPED":bench.Brake?"BRAKE SET":"HAULING")+(bench.Ready?"   ·   Ready":""):
                $"Lot {bench.CutLot}   {bench.Cut/50f:F1}/8s   {bench.CutStatus}   Hand {bench.Bypass}   {bench.CutGrade}%";
            Tile(w/2-268,h*.66f+10,536,37,summary,honey,DeckIcon.None,18);
            Tile(w/2-268,h*.66f+52,536,37,$"{owner}    {use}    Y  Select    J  Leave    K  Stop",seaGlass,DeckIcon.None,17);
        }
    }
}

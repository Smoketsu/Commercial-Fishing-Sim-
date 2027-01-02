using Unity.Netcode;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    public struct InputPacket : INetworkSerializeByMemcpy { public Command A,B,C; }
    // Single-version Windows test protocol. All fields are unmanaged, with no object identities on the wire.
    public struct Snapshot : INetworkSerializeByMemcpy
    {
        public int Tick, Epoch, Cargo, DayClock, BookRevision;
        public Instruments Panel;
        public float Gain, Throttle, Rudder, OceanTime, Support;
        public byte Lamp,Pranks,Hatch,Ice,Sea,Weather;
        public const byte LampLit=1,HornOn=2; // Bits of Lamp, which has room to spare, so the snapshot keeps its size.
        public bool Horn=>(Lamp&HornOn)!=0; // The captain sounds the horn.
        public AnchorState Anchored; // Fills a spare byte, so the snapshot keeps its size.
        public byte BookGeneration;  // Lowest 8 bits of the number of the company's trip. Fills the last spare byte before Risk.
        public Danger Risk;
        public ReturnClock RecoveryClock;
        public Frame Hull;
        public ulong Pilot;
        public Ring Line;
        public Tote Box;
        public Fishery Fishing;
        public Sailor A,B,C,D,E,F;
        public Sailor At(int i) => i switch {0=>A,1=>B,2=>C,3=>D,4=>E,5=>F,_=>default};
        public Sailor Get(ulong id)
        {
            for(int i=0;i<6;i++) if (At(i).Id==id) return At(i);
            return default;
        }
        // t: how far from a to b. Above 1, usually up to 2.5, it carries the boat on along her course while the next update is late. The rest waits at b.
        // left: seconds until b for a tote that was let go between them, for ToteLook. See Tote.Blend.
        public static Snapshot Blend(Snapshot a,Snapshot b,float t,out float left)
        {
            left=0;
            if (a.Tick==0 || a.Epoch!=b.Epoch) return b;
            var h=b.Hull;
            b.Hull=new Frame(V.Lerp(a.Hull.Origin,h.Origin,t),Q.Slerp(a.Hull.Rotation,h.Rotation,t),
                h.Velocity,h.Angular,h.Centre);
            b.Box=Tote.Blend(a.Box,b.Box,b.Hull,h,t,(b.Tick-a.Tick)*Motor.Dt,out left);
            t=System.Math.Min(t,1);
            b.A=Mix(a.A,b.A,t); b.B=Mix(a.B,b.B,t); b.C=Mix(a.C,b.C,t);
            b.D=Mix(a.D,b.D,t); b.E=Mix(a.E,b.E,t); b.F=Mix(a.F,b.F,t);
            // Only interpolate within one uninterrupted trajectory.
            // Across lift or deposit Point may refer to a different coordinate space.
            void Catch(Rod before,ref Rod after)
            {
                if(after.Handling && before.Revision==after.Revision && before.Fish==after.Fish && before.Phase==after.Phase)
                    after.Point=V.Lerp(before.Point,after.Point,t);
            }
            Catch(a.Fishing.A,ref b.Fishing.A); Catch(a.Fishing.B,ref b.Fishing.B);
            Catch(a.Fishing.C,ref b.Fishing.C); Catch(a.Fishing.D,ref b.Fishing.D);
            Catch(a.Fishing.E,ref b.Fishing.E); Catch(a.Fishing.F,ref b.Fishing.F);
            if (a.Line.State==b.Line.State) b.Line.Point=V.Lerp(a.Line.Point,b.Line.Point,t);
            return b;
        }
        static Sailor Mix(Sailor a,Sailor b,float t)
        {
            if (a.Id==b.Id && a.Mode==b.Mode && V.DistanceSquared(a.Pos,b.Pos)<9)
            {
                b.Pos=V.Lerp(a.Pos,b.Pos,t);
                b.Yaw=UnityEngine.Mathf.LerpAngle(a.Yaw,b.Yaw,t);
                if (b.Mode==Mode.Ski) b.Velocity=V.Lerp(a.Velocity,b.Velocity,t); // Their lean follows it.
            }
            return b;
        }
    }

    public sealed class CrewPeer : NetworkBehaviour
    {
        public ulong Key=>OwnerClientId+1;
        // How this player looks: the CrewLook number they chose, or 0 for the usual look of their place. The host keeps it, so every PC draws the same.
        public readonly NetworkVariable<ulong> Look=new NetworkVariable<ulong>(0,NetworkVariableReadPermission.Everyone,NetworkVariableWritePermission.Server);
        public override void OnNetworkSpawn()
        {
            if(IsOwner)LookRpc(CrewWardrobe.Mine);
            SeaTrial.Active.Register(this);
        }
        // look: a CrewLook number. Only the first real one counts, because each change makes every PC rebuild the figure.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void LookRpc(ulong look,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId && Look.Value==0)Look.Value=look;
        }
        public override void OnNetworkDespawn()
        {
            if (SeaTrial.Active!=null) SeaTrial.Active.Unregister(this);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void NetOrderRpc(NetOrder order,int revision,int epoch,int by,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleNet(Key,order,revision,epoch,by);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void NetChangeRpc(NetImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadNet(image);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void NetMotionRpc(NetImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadNet(image);
        }
        // Longline kit. epoch: trial the player sees. set, revision, lease, seq: what their order was based on.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void LineOrderRpc(int epoch,int set,int revision,int lease,int seq,Longline.Act act,int slot,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleLine(Key,epoch,set,revision,lease,seq,act,slot);
        }
        // data: a KitPacket, about 650 bytes. Every packet is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void LineChangeRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadLine(data);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void LineMotionRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadLine(data);
        }
        // Net catch. epoch: trial the player sees. act: what they asked for.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void HaulOrderRpc(HaulAct act,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleHaul(Key,act,epoch);
        }
        // data: a HaulState, at most HaulState.MostBytes. Every packet is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void HaulChangeRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadHaul(data);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void HaulMotionRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadHaul(data);
        }
        // Squid gear. act: what they asked for. place: rod socket it is about, -1 for none. epoch: trial the player sees.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void SquidOrderRpc(SquidAct act,sbyte place,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleSquid(Key,act,place,epoch);
        }
        // data: a SquidState, always SquidState.Bytes long. Every packet is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void SquidChangeRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadSquid(data);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void SquidMotionRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadSquid(data);
        }
        // Gillnet. act: what they asked for. epoch: trial the player sees.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void GillOrderRpc(GillAct act,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleGill(Key,act,epoch);
        }
        // data: a GillState, at most GillState.MostBytes. Every packet is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void GillChangeRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadGill(data);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void GillMotionRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadGill(data);
        }
        // Tuna gear. act: what they asked for. place: socket of the rod it is about, -1 for none. epoch: trial the player sees.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void TunaOrderRpc(TunaAct act,sbyte place,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleTuna(Key,act,place,epoch);
        }
        // data: a TunaState, always TunaState.Bytes long. Every packet is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void TunaChangeRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadTuna(data);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void TunaMotionRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadTuna(data);
        }
        // Rock paper scissors. target: the crewmate asked or answered, or 0 when sign is this player's pick.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void SlapRpc(ulong target,HandSign sign,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleSlap(Key,target,sign);
        }
        // The round at each change. The picks are only in it once both hands are out.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void SlapChangeRpc(SlapImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadSlap(image);
        }
        // The day's threat, at each change and once a second while it matters.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void ThreatRpc(ThreatImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadThreat(image);
        }
        // The harpoon against sharks. act: what they asked for. shark: the one that a throw hit on their screen, from 0, -1 for none, or SharkHarpoon.Blocked. epoch: trial the player sees.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void HarpoonRpc(HarpoonAct act,sbyte shark,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleHarpoon(Key,act,shark,epoch);
        }
        // The kraken, at each change and ten times a second while it is about.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void KrakenRpc(KrakenImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadKraken(image);
        }
        // The pelicans' raid, at each change and ten times a second while it goes on.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void RaidRpc(RaidImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadRaid(image);
        }
        // Dents in the hull. data: a HullBlows, at most 405 bytes and always complete. fresh: a hit just happened.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void HullRpc(byte[] data,bool fresh,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadBlows(data,fresh);
        }
        // Blue Heron deck. epoch: trial the player sees. click: rises with every press. job, alt: what the press was for.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void ShipOrderRpc(int epoch,int click,byte job,bool alt,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleShip(Key,epoch,click,job,alt);
        }
        // data: a ShipPacket, about 450 bytes, and more with fish loose on deck. One over ShipPacket.Datagram bytes always comes this way. Every packet is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void ShipChangeRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadShip(data);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void ShipMotionRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadShip(data);
        }
        // Ice tools. epoch: trial the player sees. act: what they asked for. patch, revision: the ice they aimed at and its strikes so far.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void IceOrderRpc(int epoch,Icing.IceAct act,int patch,int revision,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleIce(Key,epoch,act,patch,revision);
        }
        // data: an IceState, at most IceState.MostBytes. Every packet is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void IceChangeRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadIce(data);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void IceMotionRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadIce(data);
        }
        [Rpc(SendTo.Server,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void MoveRpc(InputPacket packet,RpcParams info=default)
        {
            if (IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.Receive(Key,packet);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void UseRpc(ActionKey action,RpcParams info=default)
        {
            if (IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.Use(Key,action);
        }
        // A stale pickup must never operate a nearby station or reclaim a released tote.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        // yaw, pitch: the way the player faces as they ask, degrees.
        public void ToteRpc(ToteAction action,int revision,float yaw,float pitch,RpcParams info=default)
        {
            if (IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleTote(Key,action,revision,(yaw,pitch));
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void CrewRpc(CrewAction action,ulong target,int actorVersion,int targetVersion,int gesture,RpcParams info=default)
        {
            if (IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.CrewRequest(Key,action,target,actorVersion,targetVersion,gesture);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void FishRpc(FishAction action,int rail,int revision,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleFish(Key,action,rail,revision);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void HandRpc(HandAction action,int seq,int actor,int rail,int version,int fish,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleHands(Key,action,seq,actor,rail,version,fish,epoch);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void SafetyRpc(SafetyAction action,int revision,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.SafetyRequest(Key,action,revision,epoch);
        }
        // Beer, cigarettes and dice. act: what they asked for. target: the other player of a bet, else 0. value: dollars, the
        // stake or the price of a round on their screen, or the number of the offer they accept. epoch: trial the player sees.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void ViceOrderRpc(ViceAct act,ulong target,int value,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleVice(Key,act,target,value,epoch);
        }
        // At each change and once a second. Each one is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void ViceRpc(ViceImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadVices(image);
        }
        // The engine's tuning, at each change of hands, ten times a second while somebody is at it, and else once. Each one is complete.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void TuneRpc(TuneImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadTuning(image);
        }
        // A lookout clicked on birds. school: which of the drawn ones. epoch: trial the player sees.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void SpotRpc(byte school,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleSpot(Key,school,epoch);
        }
        // Flocks on the chart, at each change and once a second. Each one is complete.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void LookoutRpc(LookoutImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadLookout(image);
        }
        // Mugs, plates and other loose things, up to ten times a second while they slide. data: from LooseProps.Write, at most 353 bytes. Each one is complete.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void LooseRpc(byte[] data,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadLoose(data);
        }
        // Sea junk. act: throw the hook, pull or pry. number: the piece they mean. epoch: trial the player sees.
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void JunkOrderRpc(JunkAct act,int number,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleJunk(Key,act,number,epoch);
        }
        // At each change, once a second, and ten times a second while it is on the rope. Each one is complete.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void JunkRpc(JunkImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadJunk(image);
        }
        // The rescue launch, ten times a second while she is out. Each one is complete, so a lost one needs no repair.
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void TowRpc(TowImage image,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadTow(image);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void PortRpc(PortOrder order,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.PortRequest(Key,order);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void RequestReportRpc(RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.RequestReport(Key);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void CallRpc(Anchor point,Order order,int epoch,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.HandleOrder(Key,point,order,epoch);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void MarkRpc(ulong sender,Anchor point,Order order,int epoch,int issued,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ShowOrder(sender,point,order,epoch,issued);
        }
        [Rpc(SendTo.Server,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void SpeakRpc(int epoch,int sequence,bool radio,byte[] frame,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.RouteSpeech(Key,epoch,sequence,radio,frame);
        }
        public void Deliver(ulong recipient,ulong sender,int epoch,int sequence,bool radio,byte[] frame)
        {
            if(IsServer && IsOwnedByServer)
                ListenRpc(sender,epoch,sequence,radio,frame,RpcTarget.Single(recipient-1,RpcTargetUse.Temp));
        }
        [Rpc(SendTo.SpecifiedInParams,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void ListenRpc(ulong sender,int epoch,int sequence,bool radio,byte[] frame,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.Listen(sender,epoch,sequence,radio,frame);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void PlotChangeRpc(PlotChange change,RpcParams info=default)
        {
            if(IsServer && info.Receive.SenderClientId==OwnerClientId)
                SeaTrial.Active.ChangePlot(Key,change);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void PlotRpc(PlotPacket packet,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReceivePlot(packet);
        }
        // The itemized ledger changes on pier decisions, mooring changes and roster events.
        [Rpc(SendTo.NotServer,RequireOwnership=true)]
        public void ReportRpc(byte[] report,RpcParams info=default)
        {
            if(!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.ReadBoard(report);
        }
        [Rpc(SendTo.NotServer,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void WorldRpc(Snapshot snapshot,RpcParams info=default)
        {
            if (!IsServer && IsOwnedByServer && info.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                SeaTrial.Active.Accept(snapshot);
        }
    }
}

using Unity.Netcode;

namespace Minnow.Heron
{
    public sealed class HeronPeer : NetworkBehaviour
    {
        public int Seat {get;set;}=-1;
        public override void OnNetworkSpawn()
        {
            if(IsServer)HeronStation.Active.Register(this);
            if(IsOwner)HeronStation.Active.Local=this;
        }
        public override void OnNetworkDespawn()
        {
            if(HeronStation.Active)HeronStation.Active.Remove(this);
        }
        [Rpc(SendTo.Server,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void MoveRpc(int sequence,float x,float z,float yaw,float pitch,byte buttons,RpcParams rpc=default)
        {
            if(IsServer&&Seat>=0&&rpc.Receive.SenderClientId==OwnerClientId)
                HeronStation.Active.InputReceived(Seat,new Command{Seq=sequence,X=x,Z=z,Yaw=yaw,Pitch=pitch,Keys=(Buttons)buttons});
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void UseRpc(int sequence,byte job,bool alternate,RpcParams rpc=default)
        {
            if(IsServer&&Seat>=0&&rpc.Receive.SenderClientId==OwnerClientId)
                HeronStation.Active.Interact(Seat,sequence,(Job)job,alternate);
        }
        [Rpc(SendTo.Owner,Delivery=RpcDelivery.Unreliable)]
        public void StateRpc(byte[] packet,RpcParams rpc=default)
        {
            if(IsOwner&&rpc.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                HeronStation.Active.Receive(packet);
        }
    }
}

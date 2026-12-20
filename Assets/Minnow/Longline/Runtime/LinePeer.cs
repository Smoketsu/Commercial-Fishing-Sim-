using Unity.Netcode;
namespace Minnow.Longline
{
    public sealed class LinePeer:NetworkBehaviour
    {
        public int Seat {get;set;}
        public override void OnNetworkSpawn()
        {
            if(IsServer)LineStation.Active.Register(this);
            if(IsOwner)LineStation.Active.Local=this;
        }
        public override void OnNetworkDespawn()
        {
            if(LineStation.Active)LineStation.Active.Remove(this);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void WorkRpc(int epoch,int revision,int lease,int seq,Act action,int index,RpcParams rpc=default)
        {
            if(IsServer&&Seat>0&&rpc.Receive.SenderClientId==OwnerClientId)
                LineStation.Active.Host.Command(Seat,epoch,revision,lease,seq,action,index);
        }
        [Rpc(SendTo.Server,RequireOwnership=true,Delivery=RpcDelivery.Unreliable)]
        public void WalkRpc(int epoch,int lease,int seq,float x,float z,float yaw,float pitch,bool duck,RpcParams rpc=default)
        {
            if(IsServer&&Seat>0&&rpc.Receive.SenderClientId==OwnerClientId)
                LineStation.Active.Host.Move(Seat,epoch,lease,seq,x,z,yaw,pitch,duck);
        }
        [Rpc(SendTo.Owner,Delivery=RpcDelivery.Unreliable)]
        public void StateRpc(byte[] packet,RpcParams rpc=default)
        {
            if(IsOwner&&rpc.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                LineStation.Active.Receive(packet);
        }
    }
}

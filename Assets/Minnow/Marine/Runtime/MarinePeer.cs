using Unity.Netcode;
namespace Minnow.Marine
{
    public sealed class MarinePeer:NetworkBehaviour
    {
        public int Seat;
        public override void OnNetworkSpawn(){
            if(IsServer)MarineStation.Active.Register(this);
            if(IsOwner)MarineStation.Active.Local=this;
        }
        public override void OnNetworkDespawn(){
            if(MarineStation.Active)MarineStation.Active.Remove(this);
        }
        [Rpc(SendTo.Server,RequireOwnership=true)]
        public void IntentRpc(int epoch,int sequence,int keys,float aim,float lift,RpcParams rpc=default){
            if(IsServer&&Seat>0&&rpc.Receive.SenderClientId==OwnerClientId)
                MarineStation.Active.Host.Input(Seat,epoch,sequence,(Keys)keys,aim,lift);
        }
        [Rpc(SendTo.Owner,Delivery=RpcDelivery.Unreliable)]
        public void ViewRpc(int seat,byte[] data,RpcParams rpc=default){
            if(IsOwner&&rpc.Receive.SenderClientId==Unity.Netcode.NetworkManager.ServerClientId)
                MarineStation.Active.Receive(seat,data);
        }
    }
}

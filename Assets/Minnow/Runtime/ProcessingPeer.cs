using Unity.Netcode;
namespace Minnow.Processing
{
    public struct Intent : INetworkSerializeByMemcpy
    {
        public int Epoch, Sequence, Revision, Hold, Arg;
        public float Yaw, Pitch;
        public Work Job;
        public Station At;
    }
    public sealed class ProcessingPeer : NetworkBehaviour
    {
        ProcessingDeck deck;
        public override void OnNetworkSpawn()
        {
            deck = ProcessingDeck.Active;
            if (IsServer)
                deck.Join(OwnerClientId + 1);
            if (IsOwner)
                deck.Bind(this);
        }
        public override void OnNetworkDespawn()
        {
            if (deck && IsServer)
                deck.Leave(OwnerClientId + 1);
            if (deck && IsOwner)
                deck.Bind(null);
        }
        [Rpc(SendTo.Server, RequireOwnership = true, Delivery = RpcDelivery.Unreliable)]
        public void WalkRpc(InputPacket sample, int epoch, RpcParams info = default)
        {
            if (IsServer && info.Receive.SenderClientId == OwnerClientId)
                deck.Walk(OwnerClientId + 1, sample.C, epoch);
        }
        [Rpc(SendTo.Server, RequireOwnership = true)]
        public void WorkRpc(Intent cmd, RpcParams info = default)
        {
            if (IsServer && info.Receive.SenderClientId == OwnerClientId)
                ResultRpc(deck.Execute(OwnerClientId + 1, cmd));
        }
        [Rpc(SendTo.Owner, RequireOwnership = false)]
        void ResultRpc(Cause reason, RpcParams info = default)
        {
            if (IsOwner && info.Receive.SenderClientId == Unity.Netcode.NetworkManager.ServerClientId)
                deck.Feedback(reason);
        }
        [Rpc(SendTo.NotServer, RequireOwnership = true, Delivery = RpcDelivery.Unreliable)]
        public void PictureRpc(byte[] frame, RpcParams info = default)
        {
            if (!IsServer && IsOwnedByServer && info.Receive.SenderClientId == Unity.Netcode.NetworkManager.ServerClientId)
                deck.Receive(frame);
        }
    }
}

using Unity.Netcode;

namespace Minnow.Spill
{
    public sealed class SpillPeer : NetworkBehaviour
    {
        SpillDeck deck;
        public override void OnNetworkSpawn()
        {
            deck = SpillDeck.Active;
            if (IsServer) deck.Arrive(OwnerClientId + 1, IsOwnedByServer ? 0 : 1);
            if (IsOwner) deck.Bind(this);
        }
        public override void OnNetworkDespawn()
        {
            if (deck && IsServer) deck.Leave(OwnerClientId + 1);
            if (deck && IsOwner) deck.Bind(null);
        }

        [Rpc(SendTo.Server, RequireOwnership = true, Delivery = RpcDelivery.Unreliable)]
        public void DriveRpc(int epoch, int seq, float x, float z, float yaw, bool press, RpcParams info = default)
        {
            if (IsServer && deck && info.Receive.SenderClientId == OwnerClientId)
                deck.Drive(OwnerClientId + 1, epoch, seq, x, z, yaw, press);
        }

        [Rpc(SendTo.NotServer, RequireOwnership = true, Delivery = RpcDelivery.Unreliable)]
        public void FrameRpc(byte[] frame, RpcParams info = default)
        {
            if (!IsServer && deck && IsOwnedByServer && info.Receive.SenderClientId == Unity.Netcode.NetworkManager.ServerClientId)
                deck.Receive(frame);
        }
    }
}

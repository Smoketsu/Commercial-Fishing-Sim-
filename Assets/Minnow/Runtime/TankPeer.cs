using Unity.Netcode;

namespace Minnow.LiveCatch
{
    // One player's network link in the live crab practice. It only carries messages. TankTrial decides.
    public sealed class TankPeer : NetworkBehaviour
    {
        TankDeck deck; // The practice scene this link belongs to.
        public override void OnNetworkSpawn()
        {
            deck = TankDeck.Active;
            if (IsServer) deck.Arrive(OwnerClientId + 1);
            if (IsOwner) deck.Bind(this);
        }
        public override void OnNetworkDespawn()
        {
            if (deck && IsServer) deck.Leave(OwnerClientId + 1);
            if (deck && IsOwner) deck.Bind(null);
        }

        // Walking, sent 50 times a second. A lost message is replaced by the next one.
        // epoch = run number, seq = message number, x and z = wanted direction, yaw = facing in radians.
        [Rpc(SendTo.Server, RequireOwnership = true, Delivery = RpcDelivery.Unreliable)]
        public void DriveRpc(int epoch, int seq, float x, float z, float yaw, RpcParams info = default)
        {
            if (IsServer && deck && info.Receive.SenderClientId == OwnerClientId)
                deck.Drive(OwnerClientId + 1, epoch, seq, x, z, yaw);
        }
        // One action, delivered reliably. verb = what to do, arg = which lot, slot or circuit.
        [Rpc(SendTo.Server, RequireOwnership = true)]
        public void ActRpc(int epoch, int seq, byte verb, int arg, RpcParams info = default)
        {
            if (IsServer && deck && info.Receive.SenderClientId == OwnerClientId)
                deck.Act(OwnerClientId + 1, epoch, seq, (Verb)verb, arg);
        }
        // The whole practice state from the host, about 17 times a second.
        [Rpc(SendTo.NotServer, RequireOwnership = true, Delivery = RpcDelivery.Unreliable)]
        public void FrameRpc(byte[] frame, RpcParams info = default)
        {
            if (!IsServer && deck && IsOwnedByServer && info.Receive.SenderClientId == NetworkManager.ServerClientId)
                deck.Receive(frame);
        }
    }
}

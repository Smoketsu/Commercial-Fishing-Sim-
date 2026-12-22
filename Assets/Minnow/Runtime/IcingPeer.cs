using Unity.Netcode;

namespace Minnow.Icing
{
    // One per player. Carries that player's controls to the host and the host's picture back, separate from the main game's messages.
    public sealed class IcingPeer : NetworkBehaviour
    {
        IcingDeck deck; // the drill in this scene
        public override void OnNetworkSpawn()
        {
            deck = IcingDeck.Active;
            if (IsServer) deck.Arrive(OwnerClientId + 1);
            if (IsOwner) deck.Bind(this);
        }
        public override void OnNetworkDespawn()
        {
            if (deck && IsServer) deck.Leave(OwnerClientId + 1);
            if (deck && IsOwner) deck.Bind(null);
        }

        // Held controls, every tick. epoch is the run, seq the message count, walk -1..1, yaw rad.
        [Rpc(SendTo.Server, RequireOwnership = true, Delivery = RpcDelivery.Unreliable)]
        public void DriveRpc(int epoch, int seq, float walkS, float walkF, float yaw, bool act, RpcParams info = default)
        {
            if (deck && info.Receive.SenderClientId == OwnerClientId) deck.Drive(OwnerClientId + 1, epoch, seq, walkS, walkF, yaw, act);
        }

        // One-off orders such as a strike. number rises with every order so a repeat is ignored.
        [Rpc(SendTo.Server, RequireOwnership = true)]
        public void OrderRpc(int epoch, int number, byte what, int arg, int revision, RpcParams info = default)
        {
            if (deck && info.Receive.SenderClientId == OwnerClientId) deck.Do(OwnerClientId + 1, epoch, number, (Order)what, arg, revision);
        }

        // A complete picture, at most IceFrame.Limit bytes.
        [Rpc(SendTo.NotServer, RequireOwnership = true, Delivery = RpcDelivery.Unreliable)]
        public void FrameRpc(byte[] frame, RpcParams info = default)
        {
            if (deck && IsOwnedByServer && info.Receive.SenderClientId == NetworkManager.ServerClientId) deck.Receive(frame);
        }
    }
}

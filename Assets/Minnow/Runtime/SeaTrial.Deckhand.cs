using Minnow.Longline;

namespace Minnow
{
    // Brings the hired deckhand aboard when a player leaves the pier alone, and shows what it does. Core/Deckhand.cs decides what that is.
    // It exists on the host only, and a player who sails alone is the host. Guide: Docs/Deckhand.md.
    public sealed partial class SeaTrial
    {
        Deckhand hand;                            // The deckhand of this trip, or null when a crew sails together.

        // Host, every tick at sea, just before the crew moves. pose: the hull now.
        void StepHand(Frame pose)
        {
            // A day that began alone admits nobody else, see Payday.Admits. If someone were here anyway, the deckhand makes room.
            if(company==null || !company.Book.Hired || net.ConnectedClientsIds.Count!=1){DismissHand();return;}
            int slot=sim.Find(PracticeId);        // Its crew slot, or -1 when it is not aboard.
            if(slot<0)
            {
                slot=sim.Join(PracticeId);
                if(slot<0)return;
                streams[slot]=new InputWindow();
                hand=null;
            }
            // The net waits for the player, who has to steer a ring round the fish. Everything else it starts by itself.
            hand??=new Deckhand(sim,slot){Working=sim.Fitted!=RailKit.Net};
            hand.Target=company.Book.Contract.Fish;
            hand.Net=haul!=null && haul.For(sim.Grounds,sim.NetRig)?haul:null; // The last trip's gear is still there in the first tick.
            hand.Squid=squid!=null && squid.For(sim.Grounds)?squid:null;
            hand.Tuna=tuna!=null && tuna.For(sim.Grounds)?tuna:null;
            if(kit==null || !kit.For(sim.Grounds))hand.Line=null;
            else if((hand.Line as LineHand)?.Kit!=kit)hand.Line=new LineHand(kit);
            commands[slot]=hand.Step(tick+1,pose);
        }
        // Host. The deckhand goes ashore, or makes room for a friend.
        void DismissHand()
        {
            if(hand==null)return;
            hand=null;sim.Leave(PracticeId);
        }
        // What the deckhand is doing and the key that gives it the other order, at the bottom right. w, h: screen size in readout units.
        void HandHud(float w,float h)
        {
            if(hand==null)return;
            if(hand.Doing.Length>0)Tile(w-334,h-140,316,32,"Deckhand: "+hand.Doing,seaGlass,DeckIcon.None,16);
            Tile(w-334,h-103,316,32,"V  Deckhand: "+hand.Next,honey,DeckIcon.None,16);
        }
    }
}

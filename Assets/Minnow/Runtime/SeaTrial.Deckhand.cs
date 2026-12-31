using Minnow.Longline;
using UnityEngine;

namespace Minnow
{
    // Brings the hired deckhand aboard when a player leaves the pier alone, and shows what it does. Core/Deckhand.cs decides what that is.
    // It exists on the host only, and a player who sails alone is the host. Guide: Docs/Deckhand.md.
    public sealed partial class SeaTrial
    {
        Deckhand hand;                            // The deckhand of this trip, or null when a crew sails together.
        Hire hire;                                // Who the player picked on the crew tab since the game was opened, or None.
        // Who comes along on the next trip alone: the pick, else whoever was hired last, else the plain deckhand. A player alone is the host, so the full books are here.
        Hire Hiring=>hire!=Hire.None?hire:company!=null && company.Book.LastHire!=Hire.None?company.Book.LastHire:Hire.Deckhand;
        // One of those for hire, on the crew tab. one: a row of Deckhand.ForHire. card: where, at full size. free: its button can be pressed.
        void HireCard((Hire Who,string Name,int Share,int Pause,float Pace,string Note) one,Rect card,bool free)
        {
            PaperLook.Say(new Rect(card.x+22,card.y+26,306,60),Loud(one.Name),46,PaperLook.Ink,PaperLook.Type.Slab,TextAnchor.MiddleCenter);
            PaperLook.Say(new Rect(card.x+22,card.y+120,306,120),one.Share+"%",110,PaperLook.Green,PaperLook.Type.Slab,TextAnchor.MiddleCenter);
            PaperLook.Say(new Rect(card.x+22,card.y+240,306,44),"of each day's sale",32,PaperLook.Ink,PaperLook.Type.Plain,TextAnchor.MiddleCenter);
            PaperLook.Lines(new Rect(card.x+30,card.y+310,290,100),one.Note,30,PaperLook.Ink,TextAnchor.UpperCenter);
            if(Hiring==one.Who)PaperLook.Stamp(new Vector2(card.x+175,card.y+500),"HIRED",38,PaperLook.Crimson);
            else if(PaperLook.Button(new Rect(card.x+22,card.y+482,306,58),"HIRE",30,on:free))hire=one.Who;
        }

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
            hand??=new Deckhand(sim,slot,company.Book.Last.Hand){Working=sim.Fitted!=RailKit.Net};
            hand.Target=company.Book.Contract.Fish;
            hand.Net=haul!=null && haul.For(sim.Grounds,sim.NetRig)?haul:null; // The last trip's gear is still there in the first tick.
            hand.Squid=squid!=null && squid.For(sim.Grounds)?squid:null;
            hand.Tuna=tuna!=null && tuna.For(sim.Grounds)?tuna:null;
            hand.Gill=gill!=null && gill.For(sim.Grounds)?gill:null;
            if(kit==null || !kit.For(sim.Grounds))hand.Line=null;
            else if((hand.Line as LineHand)?.Kit!=kit)hand.Line=new LineHand(kit,company.Book.Last.Hand);
            commands[slot]=hand.Step(tick+1,pose);
        }
        // Host. The deckhand goes ashore, or makes room for a friend.
        void DismissHand()
        {
            if(hand==null)return;
            hand=null;sim.Leave(PracticeId);
        }
        // What the deckhand is doing and the key that gives it the other order, at the bottom right. w, h: screen size in readout units. sonar: the sonar panel is up, so both tiles go above it.
        void HandHud(float w,float h,bool sonar)
        {
            if(hand==null || board?.Last==null)return;
            float y=sonar?SonarBox(w,h).y-40:h-103; // Top of the lower tile.
            string who=Deckhand.Terms(board.Last.Hand).Name; // What the tiles call them.
            if(hand.Doing.Length>0)Tile(w-334,y-37,316,32,who+": "+hand.Doing,seaGlass,DeckIcon.None,16);
            Tile(w-334,y,316,32,$"V  {who}: {hand.Next}",honey,DeckIcon.None,16);
        }
    }
}

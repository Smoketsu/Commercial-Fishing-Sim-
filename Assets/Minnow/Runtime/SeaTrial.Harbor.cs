using UnityEngine;
using UnityEngine.InputSystem;
using Box=Minnow.DeckLayout.Box;
using DeckKit=Minnow.Longline.DeckKit;
using KitPacket=Minnow.Longline.KitPacket;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Walking around the harbor between trips. Quayside owns the rules for feet, Payday owns every purchase.
    // The desk still opens first on arrival, so a crew in a hurry can sell, sign and leave without walking.
    public sealed partial class SeaTrial
    {
        bool ashore;                      // This player closed the desk and is walking.
        Stop section=Stop.Desk;           // Part of the desk on screen. Stop.Desk shows all of it.

        // This screen shows the harbor instead of the desk.
        bool Walking=>ashore && AtPier && latest.DayClock==-1;
        // Host only. The crew is in port and free to walk.
        bool AtQuay=>net.IsServer && company!=null && !company.Frozen && !Sailing && !returnClock.Active;

        RailKit tryKit;                   // Kit this player asked to see on Tin Minnow. Only on this screen.
        KitPacket idleLine;               // A stowed line kit to draw in port. Built the first time one is shown.
        // The kit drawn on Tin Minnow's rail in port: the one being looked at, or else the one for the next trip.
        // shortcut: a kit in port is not solid, because each player may look at another one. Make it solid if both must agree.
        RailKit PortKit=>latest.DayClock>=0 || Deck.Big || board?.Trade==null?RailKit.None:
            tryKit!=RailKit.None?tryKit:board.Trade.Fit(board.Rail);
        void ShowPortNet()
        {
            lineKitView?.Hide();          // First, because it puts back the rods that the net then hides.
            if(netRigView==null)netRigView=new NetRigView(view);
            NetImage stowed=default;
            netRigView.Show(in stowed,in stowed,1);
        }
        void ShowPortLine()
        {
            if(idleLine==null)
            {
                var bench=new Watch();    // Never ticks. A kit needs a boat and a day to exist.
                bench.FitLine(true);bench.EnableGrounds(1);
                idleLine=new KitPacket();idleLine.Follow(new DeckKit(bench,1,1),0);
            }
            if(lineKitView==null)lineKitView=new LineKitView(view);
            lineKitView.Show(idleLine,display,Me,eyes.transform,0);
        }
        // Buttons at the gear stand. Looking costs nothing and changes nothing for the others.
        void KitPreview()
        {
            if(Deck.Big)return;
            GUILayout.BeginHorizontal();
            void Look(RailKit kit,string name)
            {
                if(GUILayout.Button(tryKit==kit?name+" is on the boat now":"Look at the "+name+" on the boat"))tryKit=tryKit==kit?RailKit.None:kit;
            }
            Look(RailKit.Net,"net");Look(RailKit.Longline,"line kit");
            GUILayout.EndHorizontal();
        }

        // Host, once per tick in port. hull: the moored boat.
        void WalkQuay(Frame hull)
        {
            for(int i=0;i<6;i++)
            {
                ref var s=ref sim.Crew[i];
                if(s.Id==0)continue;
                // Everyone arrives standing on the deck.
                if(s.Mode!=Mode.Ashore && s.Mode!=Mode.Swim)Quayside.Place(ref s,s.World(hull));
                Quayside.Step(ref s,commands[i],hull,ocean,Quayside.OnShow(company.Book));
                if(commands[i].Seq>0)s.Ack=commands[i].Seq;
            }
            previous=hull;
        }
        // Host. Another boat takes the berth. Anyone who stood on the old one is put on the quay.
        void Remoor()
        {
            Moor(false);
            for(int i=0;i<6;i++)
            {
                ref var s=ref sim.Crew[i];
                if(s.Id!=0 && (s.Mode!=Mode.Ashore || !Quayside.Ashore(s.Pos)))Quayside.Place(ref s,Quayside.Spot(i));
            }
        }
        // Host. A swimmer asks to be put back on the quay, or someone takes a ladder inside the Blue Heron.
        // id: the player's network key.
        void QuayAction(ulong id,ActionKey action)
        {
            int slot=sim.Find(id);
            if(slot<0)return;
            ref var s=ref sim.Crew[slot];
            if(action==ActionKey.Respawn && s.Mode==Mode.Swim)Quayside.Place(ref s,Quayside.Head);
            if(action==ActionKey.Use && s.Mode==Mode.Ashore && s.Thrown==0 && // Not while flying from a slap.
                Quayside.Ladder(s.Pos,vessel.Pose,Quayside.OnShow(company.Book),out var to))Quayside.Place(ref s,to);
        }

        // Opens part of the desk, or closes it to walk. place: Stop.None walks.
        void OpenDesk(Stop place)
        {
            ashore=place==Stop.None;jump=false;quoteRevision=-1;scroll=Vector2.zero;
            section=ashore?Stop.Desk:place;
            if(ashore)Lock();else Unlock();
            if(section!=Stop.Outfitter)return;
            outfitting=true;previewRank=1;
            var kit=SkillsOf(Me);
            if(kit!=null)inspectJob=(int)kit.Focus;
        }
        // Every frame in port, except while the chart is open.
        void HarborInput(Keyboard k,Mouse mouse)
        {
            if(latest.DayClock!=-1){if(ashore)OpenDesk(Stop.Desk);return;} // The save failed. The desk explains it.
            if(k.escapeKey.wasPressedThisFrame){OpenDesk(ashore?Stop.Desk:Stop.None);return;}
            if(!ashore || !Application.isFocused)return;
            if(mouse!=null)
            {
                Vector2 delta=mouse.delta.ReadValue()*sensitivity;
                yaw=Mathf.Repeat(yaw+delta.x,360);pitch=Mathf.Clamp(pitch-delta.y,-83,83);
            }
            var self=net.IsServer?latest.Get(Me):predicted;
            if(self.Mode==Mode.Swim){if(k.rKey.wasPressedThisFrame)local.UseRpc(ActionKey.Respawn);return;}
            if(SlapInput(k))return;
            if(k.spaceKey.wasPressedThisFrame)jump=true;
            if(ViceInput(self,k))return;
            var near=Quayside.Near(self.Pos);
            if(!k.eKey.wasPressedThisFrame)return;
            if(near!=Stop.None)OpenDesk(near);
            else if(Quayside.Ladder(self.Pos,latest.Hull,Quayside.OnShow(board),out _))local.UseRpc(ActionKey.Use);
        }

        // The part of the desk that belongs to the stop this player walked up to. b: the company.
        void StopDesk(Company b)
        {
            int seat=b.Seat(Me);
            GUILayout.Label($"<size=20><b>Company ${b.Cash}{(seat<0?"":$"      Your wallet ${b.Members[seat].Wallet}")}</b></size>");
            if(section==Stop.Gear && b.Trade!=null)KitPreview(); // Looking is free, so it works before the counter opens.
            if(b.Stage==TripStage.Settlement)GUILayout.Label("Payroll comes first. The captain signs it at the buyer's desk.");
            else if(section==Stop.Outfitter)OutfitDesk(b);
            else if(b.Trade==null || !b.AtCounter)GUILayout.Label(b.Trade==null?"Nothing on sale here now.":"This counter opens when the crew has been paid after a trip.");
            else CommercialDesk(b);
        }
        // Start of the depart button while crew are still on the quay.
        string Stragglers()
        {
            int count=0; // Crew on the quay.
            for(int i=0;i<6;i++)
            {
                var s=latest.At(i);
                if(s.Id!=0 && s.Mode==Mode.Ashore && Quayside.Ashore(s.Pos))count++;
            }
            return count==0?"":$"Call {count} aboard from the quay    /    ";
        }

        void QuayHud()
        {
            float scale=DeckDisplay.Scale(Screen.width,Screen.height,hudScale); // Same text size as at sea.
            GUI.matrix=Matrix4x4.Scale(Vector3.one*scale);
            float w=Screen.width/scale,h=Screen.height/scale;                   // Screen size in readout units.
            if(Event.current.type!=EventType.Repaint)return;
            WaterOverlay(w,h);
            ReadyType();
            layout.Begin(w,h);
            layout.Reserve(new Box(w/2-25,h/2-25,50,50)); // Middle of the view.
            Solid(w/2-3,h/2-3,6,6,deep);
            Solid(w/2-2,h/2-2,4,4,paper);
            var self=net.IsServer?latest.Get(Me):predicted;
            Tile(16,16,300,38,$"Company ${board.Cash}   ·   Esc  Full desk",honey,DeckIcon.None,17);
            VoiceHud(w);
            Tile(16,59,300,34,"I  Take a break",seaGlass,DeckIcon.None,17);
            SlapHud(w,h);
            ViceHud(self,w,h);
            var near=self.Mode==Mode.Ashore?Quayside.Near(self.Pos):Stop.None;
            foreach(var stop in Quayside.Stops)
                if(stop.kind==near)ActionHint("E  "+stop.name);
            bool show=Quayside.OnShow(board),below=Quayside.Below(self.Pos,display.Hull,show); // Heron on display, and in a hold.
            if(self.Mode==Mode.Ashore && self.Thrown==0 && Quayside.Ladder(self.Pos,display.Hull,show,out var end)) // end: where the ladder leads, world metres.
                ActionHint(end.Y>self.Pos.Y?"E  Climb up":"E  Climb down");
            if(self.Mode==Mode.Swim)
            {
                ActionHint("R  Return to the quay");
                PinWorld(Quayside.Foot.U()+Vector3.up*1.3f,"Ladder",honey);
            }
            if(below)return;              // Signs on the quay would show through her hull.
            if(show)PinWorld(Quayside.Display.World(new V(2.63f,2.4f,-9)).U(),$"Blue Heron   ${Commercial.Cost(Installation.Heron)}   ·   Step aboard",honey,false);
            foreach(var stop in Quayside.Stops)
                if(stop.kind!=near)PinWorld(stop.point.U()+Vector3.up*2.9f,stop.name,seaGlass,false);
            CrewNames();
        }
    }
}

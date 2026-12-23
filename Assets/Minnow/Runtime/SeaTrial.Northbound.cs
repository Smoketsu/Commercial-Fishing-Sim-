using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The Northbound as the working boat of the main game. NorthboundShip owns the rules on the host.
    // This file carries her state between players, and shows her prompts and readouts. SeaTrial.Heron.cs calls it.
    public sealed partial class SeaTrial
    {
        NorthboundShip crabSeen;             // Guest: the working deck in the newest packet, null before the first.
        int crabEpoch=-1,crabTick=-1;        // Guest: trial and tick of that packet. Older ones are ignored.
        int heardRail=-1,heardTable;         // Pot at the rail and crab on the table in the last frame.
        int heardDown;                       // Pots on the bottom in the last frame.

        // Her working deck now, or null aboard another boat and before the first packet of this trial.
        NorthboundShip Crab=>Deck.Boat!=Boat.Northbound?null:net.IsServer?sim.Crab:crabEpoch==latest.Epoch?crabSeen:null;

        void ForgetCrab(){crabSeen=null;crabEpoch=crabTick=-1;ForgetBlows();}
        void ShareCrab()
        {
            shipReceived=Time.unscaledTime;
            if(net.ConnectedClientsIds.Count<2)return;
            bool change=shipSent!=sim.Crab.Revision;
            if(!change && tick%4!=1)return;
            byte[] data=sim.Crab.Write(epoch,tick);
            // Presses go reliably at once. Between those a lost packet does no harm.
            if(change){shipSent=sim.Crab.Revision;local.ShipChangeRpc(data);}
            else local.ShipMotionRpc(data);
        }
        bool ReadCrab(byte[] data)
        {
            var next=NorthboundShip.Read(data,ref crabEpoch,ref crabTick);
            if(next!=null)crabSeen=next;
            return next!=null;
        }
        // Crew slot of this player at her stations, or -1 while the hands are needed elsewhere.
        int CrabSeat(Sailor self)=>Crab==null || self.Mode!=Mode.Deck || self.Partner!=0 || activeGesture!=0 ||
            latest.Box.Owner==Me || latest.Line.User==Me?-1:LineSeat()-1;
        V CrabFeet(Sailor self)=>net.IsServer?self.Pos:predicted.Pos;
        // What E would do. Someone holding a patch can only change decks or reset the power.
        CrabJob CrabTask(Sailor self,int seat)
        {
            var job=Crab.Context(seat,CrabFeet(self),Crab.Hooks(latest.Hull),latest.Panel.Red!=0,out _);
            return self.Patch==0 || job==CrabJob.Ladder || job==CrabJob.Power?job:CrabJob.None;
        }
        // True when the working deck used this frame's keys. The held winch and guide buttons travel with ReadCommand.
        bool CrabInput(Sailor self,Keyboard k)
        {
            int seat=CrabSeat(self);
            if(seat<0 || !Application.isFocused)return false;
            bool crate=self.Hands==HandPose.Crate;
            if(crate && k.gKey.wasPressedThisFrame){local.UseRpc(ActionKey.Drop);return true;}
            // A person in trouble always comes before the gear.
            if(!crate && k.eKey.isPressed)
            {
                var person=Focus(self);
                if(CrewRules.Rescue(person)){StartGrip(self,person);return true;}
            }
            var job=CrabTask(self,seat);
            if(k.eKey.wasPressedThisFrame && job!=CrabJob.None)local.ShipOrderRpc(latest.Epoch,++shipClick,(byte)job,false);
            // The mouse works the winch at the pot stations, so it must not also start a throw or a shove.
            return crate || job!=CrabJob.None && k.eKey.isPressed || Crab.Rail>=0 && NorthboundShip.AtPots(CrabFeet(self));
        }
        string CrabHint(Sailor self,string fallback)
        {
            int seat=CrabSeat(self);
            if(seat<0 || self.Patch!=0 && CrabTask(self,seat)==CrabJob.None)return fallback;
            return CrabGuide.Hint(Crab,seat,CrabFeet(self),Crab.Hooks(latest.Hull),latest.Panel.Red!=0)??fallback;
        }
        void CrabHud(float w)
        {
            var s=Crab;
            if(s==null)return;
            shipColumn=w-ShipWidth-18;
            float y=ColumnTop;
            if(!net.IsServer && Time.unscaledTime-shipReceived>.45f){ShipRow(ref y,"DECK   Link lost",true);return;}
            int aboard=0;foreach(var p in s.Pots)if(p.State==CrabPotState.Aboard)aboard++;
            if(s.Rail>=0)ShipRow(ref y,"POT   "+CrabGuide.Pot(s),s.TooFast || !s.Power);
            else ShipRow(ref y,$"Pots   {aboard} aboard    {NorthboundShip.PotCount-aboard} down",false);
            var here=latest.Hull.Origin;
            var ground=CrabGround.All[CrabGround.Nearest(here)];
            float range=Inlet.Range(here,ground.Point);
            int bearing=(Mathf.RoundToInt(Mathf.Atan2(ground.Point.X-here.X,ground.Point.Z-here.Z)*Mathf.Rad2Deg)+360)%360;
            if(aboard>0 && CrabGround.Here)ShipRow(ref y,range<=CrabGround.Radius?"On "+ground.Name:$"{ground.Name}   {range:0} m   {bearing:000}°",false);
            if(s.Rail<0 && s.BuoyRange>=0)ShipRow(ref y,$"Buoy   {s.BuoyCrab} crab   {s.BuoyRange} m   {s.BuoyBearing:000}°",false);
            if(s.Table>0)ShipRow(ref y,$"{s.Table} crab on the table",false);
            int open=0,left=CrabWater.Limit; // Baskets the buyer would not count, and the shortest time left without water, in ticks.
            foreach(var b in s.Live)
            {
                if(b.Place==BasketPlace.None)continue;
                if(!b.Booked)open++;
                if(b.Clock && b.LostAt==0)left=Mathf.Min(left,CrabWater.Limit-b.Debt);
            }
            if(open+s.Booked>0)ShipRow(ref y,$"Wells {s.Booked}/{NorthboundShip.Baskets}    {CrabGuide.Water(s)}",!s.Flow);
            if(left<CrabWater.Limit)ShipRow(ref y,$"Crab needs water within {(left+49)/50} s",left<30*50);
            if(open>0 && board!=null && board.Tied)ShipRow(ref y,$"{open} not latched   Will not sell",true);
            if(!s.Power)ShipRow(ref y,"Breaker tripped   Engine room",true);
        }
        // below: the camera is under her main deck.
        void ShowCrab(Sailor self,bool below)
        {
            var s=Crab;
            view.ShowNorthbound(s,!net.IsServer,display,self,Me,below,ocean);
            if(s==null){if(netWinch)netWinch.Stop();return;}
            ShipWinch(s.Winding,NorthboundHull.Brake.U()+Vector3.up);
            int down=0;foreach(var p in s.Pots)if(p.State==CrabPotState.Down)down++; // Pots on the bottom now.
            var rail=NorthboundHull.Guide+V.UnitY; // Where pots go over the side and come back.
            bool joined=heardRevision==0; // Just came aboard, so pots already down are not news.
            if(s.Revision>heardRevision)
            {
                if(joined)Spot("Latch",self.Pos+V.UnitY,.3f);
                else if(down>heardDown)Spot("Splash",rail,.8f,Bus.Gear,"Pot over the side");
                else if(s.Table>heardTable)Spot("Clunk",rail,.7f,Bus.Gear,"Pot landed");
                else if(s.Rail>=0 && heardRail<0)Spot("Clunk",rail,.35f);
                else Spot("Latch",self.Pos+V.UnitY,.3f);
            }
            heardRevision=s.Revision;heardRail=s.Rail;heardTable=s.Table;heardDown=down;
        }
    }
}

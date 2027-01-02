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
        int heardRail=-1;                    // Pot at the rail in the last frame, -1 when it was clear.
        int heardBack;                       // Crab still to throw back in the last frame.
        bool heardPinch;                     // This player's hand hurt in the last frame.
        int heardInside=-1;                  // Crew slot of whoever was in the pot in the last frame, or -1.
        int heardChops=-1;                   // Blows on all the fish on the bait bench in the last frame, -1 before the first.
        float chopAt;                        // When this player's knife can come down again, seconds.
        bool inPot;                          // This player lay in the pot in the last frame.
        int heardDown;                       // Pots on the bottom in the last frame.

        // Her working deck now, or null aboard another boat and before the first packet of this trial.
        NorthboundShip Crab=>Deck.Boat!=Boat.Northbound?null:net.IsServer?sim.Crab:crabEpoch==latest.Epoch?crabSeen:null;

        void ForgetCrab(){crabSeen=null;crabEpoch=crabTick=heardRevision=-1;ForgetBlows();}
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
            return crate || job!=CrabJob.None && k.eKey.isPressed || Crab.Rail>=0 && NorthboundShip.AtPots(CrabFeet(self)) ||
                self.Patch==0 && (Crab.Back.Count>0 && CrabTable.At(CrabFeet(self)) || Crab.Bench.Busy && BaitBench.At(CrabFeet(self))); // It also sorts the crab and chops bait.
        }
        // True while this player lies in the pot, so no other key does anything. LMB travels with ReadCommand.
        bool PotInput(Sailor self,Keyboard k)
        {
            if(self.Mode!=Mode.InPot)return false;
            if(k.eKey.wasPressedThisFrame)local.UseRpc(ActionKey.Use);
            return true;
        }
        // Puts the camera at the eyes of whoever lies in the pot. It tips with the pot and the boat, which is the point. s: this player. f: the boat as shown.
        bool PotCamera(Sailor s,Frame f)
        {
            bool first=!inPot;
            inPot=s.Mode==Mode.InPot;
            if(!inPot)return false;
            if(first){yaw=90;pitch=-10;}         // Head to starboard, with the hook a little above.
            yaw=90+Mathf.Clamp(Mathf.DeltaAngle(90,yaw),-60,60);pitch=Mathf.Clamp(pitch,-50,35); // They can't look behind them in there.
            var pot=net.IsServer && Crab!=null?Crab.Pose:view.Pot; // A guest's pot moves smoothly between two packets.
            var turn=f.Rotation.U();
            eyes.transform.SetPositionAndRotation(f.World(InPot.Place(pot,InPot.Eye)).U(),turn*Quaternion.Euler(0,0,(float)pot.Angle*Mathf.Rad2Deg)*Quaternion.Euler(pitch,yaw,0));
            return true;
        }
        bool OnHook=>inPot && InPot.On(yaw,pitch,view.HookClock,InPot.Aim); // The hook is in this player's crosshair.
        string CrabHint(Sailor self,string fallback)
        {
            if(self.Mode==Mode.InPot && Crab!=null)return CrabGuide.Inside(Crab,LineSeat()-1);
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
            if(s.Rail<0 && s.BuoyRange>=0)ShipRow(ref y,$"Buoy   {Prices.Count(NorthboundShip.Kind,s.BuoyCrab)} crab   {s.BuoyRange} m   {s.BuoyBearing:000}°",false);
            if(s.Jars>0)ShipRow(ref y,s.Jars==1?"Bait   1 jar ready":$"Bait   {s.Jars} jars ready",false);
            if(s.Table>0)ShipRow(ref y,(s.Back.Count>0?$"{Prices.Count(NorthboundShip.Kind,s.Table)} crab to keep    {s.Back.Count} to throw back":$"{Prices.Count(NorthboundShip.Kind,s.Table)} crab to pack"),false);
            int open=0; // Baskets the buyer would not count.
            foreach(var b in s.Live)
            {
                if(b.Place==BasketPlace.None)continue;
                if(!b.Booked)open++;
            }
            if(open+s.Booked>0)ShipRow(ref y,$"Baskets {s.Booked}/{NorthboundShip.Baskets}    {CrabGuide.Water(s)}",!s.Flow);
            string dry=CrabGuide.Dry(s,out int left); // left: seconds until the price drops.
            if(dry!=null)ShipRow(ref y,dry,left<30);
            if(open>0 && board!=null && board.Tied)ShipRow(ref y,$"{open} not latched   Will not sell",true);
            if(!s.Power)ShipRow(ref y,"Breaker tripped   Engine room",true);
        }
        // below: the camera is under her main deck or in one of her closed rooms.
        void ShowCrab(Sailor self,bool below)
        {
            var s=Crab;
            int seat=CrabSeat(self);
            System.Numerics.Vector2? hand=null; // Where this player's hand is over the sorting table, model metres.
            if(seat>=0 && self.Patch==0 && self.Hands<HandPose.Crate && s.Back.Count>0 && CrabTable.At(CrabFeet(self)))
            {
                var aim=TableAim();hand=CrabTable.Aim(CrabFeet(self),yaw+aim.Yaw,pitch+aim.Pitch);
            }
            System.Numerics.Vector2? chop=null; // The same over the bait bench.
            if(seat>=0 && self.Patch==0 && self.Hands<HandPose.Crate && s.Bench.Busy && BaitBench.At(CrabFeet(self)))
            {
                var aim=TableAim();chop=BaitBench.Aim(CrabFeet(self),yaw+aim.Yaw,pitch+aim.Pitch);
                var mouse=Mouse.current;
                if(mouse!=null && !menu && Application.isFocused && mouse.leftButton.wasPressedThisFrame && Time.time>chopAt && !s.Bench.Hurt(seat))
                {
                    view.Chop(seat);chopAt=Time.time+.3f; // As long as BaitBench makes them wait.
                    grab=true;                        // So a click that ends before the next command still counts.
                    Spot("Thud",BaitBench.Spot-V.UnitX*.6f+V.UnitY*BaitBench.Top,.2f);
                }
            }
            view.ShowNorthbound(s,!net.IsServer,display,self,Me,below,ocean,seat,hand,chop,OnHook);
            if(s==null){heardRevision=heardChops=heardInside=-1;if(netWinch)netWinch.Stop();return;}
            ShipWinch(s.Winding,NorthboundHull.Brake.U()+Vector3.up);
            int down=0;foreach(var p in s.Pots)if(p.State==CrabPotState.Down)down++; // Pots on the bottom now.
            var rail=NorthboundHull.Guide+V.UnitY; // Where pots go over the side and come back.
            if(heardRevision>=0 && s.Revision>heardRevision) // On the first frame aboard nothing is news.
            {
                if(down>heardDown)Spot("Splash",rail,.8f,Bus.Gear,"Pot over the side");
                else if(s.Rail<0 && heardRail>=0)Spot("Clunk",rail,.7f,Bus.Gear,"Pot landed"); // Empty or full.
                else if(s.Rail>=0 && heardRail<0)Spot("Clunk",rail,.35f);
                else Spot("Latch",self.Pos+V.UnitY,.3f);
            }
            int chops=s.Bench.Batch*1000;foreach(var f in s.Bench.Fish)chops+=f.Hits;
            if(heardChops>=0 && chops!=heardChops && chops/1000==heardChops/1000)Spot("Slap2",BaitBench.Spot-V.UnitX*.6f+V.UnitY*BaitBench.Top,.3f); // The fish hops.
            heardChops=chops;
            if(heardInside>=0 && s.Inside<0 && s.Rail>=0 && s.Pose.Phase>Pots.SetPhase.Released && latest.At(heardInside).Id is var gone && gone!=0) // Nobody climbs out of a pot that sinks.
            {
                Caption(gone==Me?"You went over with the pot!":NameOf(gone)+" went over with the pot!",4);
                Spot("Splash",NorthboundHull.Guide+V.UnitX,.9f);
            }
            heardInside=s.Inside;
            bool cut=seat>=0 && s.Bench.Hurt(seat),pinch=cut || seat>=0 && s.Back.Hurt(seat);
            if(heardRevision>=0 && s.Back.Count<heardBack)Spot("Splash",new V(5.2f,-1,NorthboundHull.Sorting.Z),.35f);
            if(pinch && !heardPinch)Spot("Slap1",self.Pos+V.UnitY,.5f,Bus.Gear,cut?"A knife nicks your glove":"A crab pinches you");
            heardBack=s.Back.Count;heardPinch=pinch;
            heardRevision=s.Revision;heardRail=s.Rail;heardDown=down;
        }
    }
}

using System;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The raid as the host sends it. Complete every time, so a lost one needs no repair.
    public struct RaidImage : INetworkSerializeByMemcpy
    {
        public int Tick,Epoch;      // Host tick when it was sent, and the trial it belongs to.
        public PelicanRaid State;   // See PelicanRaid in Core.
    }

    // The pelicans that steal from the catch while the crew sells it: when that begins, the slap, and what everybody sees and hears.
    // Core/Pelicans.cs decides everything the birds do. Guide with every name and value: Docs/Pelicans.md.
    public sealed partial class SeaTrial
    {
        const int RaiderId=1<<30;   // Added to the number of a raiding bird, so that it never shares one with a bird of BirdLife.
        const float SwatFrom=.12f,SwatFor=.7f; // The part of the slap's motion that is shown: from the hand drawn back. Seconds.
        RaidImage raidSeen;         // Last state this screen received.
        float raidReceived;         // Unscaled time in seconds when it arrived.
        Func<MarketFish> steal;     // Takes one fish for a pelican. Kept so that passing it on makes no new object every tick.
        readonly float[] swatAt={-9,-9,-9,-9,-9,-9}; // By crew slot: unscaled time in seconds of the last slap at a pelican.
        readonly Vector3[] raiderWay=new Vector3[PelicanRaid.Most]; // Where each drawn raider looks. Zero while it is not in the raid.
        readonly Transform[] raiderFish=new Transform[PelicanRaid.Most]; // The fish in each one's bill. Null until it has stolen one.

        // The raid as this player knows it.
        PelicanRaid RaidNow=>raidSeen.Tick!=0 && raidSeen.Epoch==latest.Epoch?raidSeen.State:default;

        void RemoveRaid()
        {
            raidSeen=default;       // The fish are children of the bird view and go with it.
        }
        // Test companies only. The pelicans come at the next sale, on whatever trip.
        public bool PelicanDrill()
        {
            if(!net.IsHost || company==null || !company.Book.Testing || !Sailing || sim.Raid.Busy)return false;
            sim.Raid=new PelicanRaid{Stage=RaidStage.Called};
            return true;
        }
        // Host, when the crew asks to sell. True: the pelicans come first, and StepRaid sells once they are gone.
        bool RaidFirst()
        {
            var book=company.Book;
            bool called=sim.Raid.Stage==RaidStage.Called; // From the test menu.
            // Never on a company's first day, which teaches the sale, nor for a script, which would wait for the receipt.
            bool due=sim.Raid.Stage==RaidStage.None && PelicanRaid.Due(sim.Fishing.TripSeed) && !(book.Period==1 && book.Last.Day==1) && !Scripted;
            return (called || due) && company.Left>PelicanRaid.Spare && sim.StartRaid(company.Loot(sim.Fishing));
        }
        // Host, once per tick before the crew move.
        void StepRaid()
        {
            if(!sim.Raid.Busy){sim.StepRaid(null);return;} // Only counts down how long a refused sale is told.
            if(!Sailing || company==null){sim.Raid.Stage=RaidStage.Over;sim.Raid.Left=0;return;} // The trip was lost.
            if(!company.Moored(vessel.Pose,sim.DockRank)){sim.RefuseSale();return;} // She drifted off. Asked of the hull itself: the books notice only later in this tick.
            if(!sim.StepRaid(steal??=()=>company.Steal(ref sim.Fishing,Region.Now.Rod)))return;
            var before=company.Book.Stage;
            Sell(1,company.Book.Generation,company.Book.Lines); // 1: the host, for the whole crew.
            PortTransition(before);
            if(Sailing)sim.RefuseSale(); // A box found no room, for example. A save that failed is not Sailing, and has its own message.
        }
        // Host, once per tick.
        void ShareRaid()
        {
            var now=sim.Raid;var was=RaidNow; // was: what everybody last heard.
            bool change=was.Stage!=now.Stage || now.Stage==RaidStage.Refused && was.Left>0 && now.Left==0; // The second: a refused sale has been told long enough.
            for(int i=0;i<PelicanRaid.Most && !change;i++)change=was[i].Act!=now[i].Act;
            if(!change && !(now.Busy && tick%5==3) && !(now.Stage!=RaidStage.None && tick%50==3))return; // Ten times a second while it goes on. Once a second otherwise, for late joiners.
            var next=new RaidImage{Tick=tick,Epoch=epoch,State=now};
            ReadRaid(next);
            if(net.ConnectedClientsIds.Count>1)local.RaidRpc(next);
        }
        public void ReadRaid(RaidImage next)
        {
            if(next.Tick<=raidSeen.Tick || next.Epoch<latest.Epoch || next.Epoch<raidSeen.Epoch)return;
            bool first=raidSeen.Tick==0 || next.Epoch!=raidSeen.Epoch; // Joined or rejoined: what is over is not news.
            var was=first?default:raidSeen.State;
            raidSeen=next;raidReceived=Time.unscaledTime;
            var now=next.State;
            if(now.Here && !was.Here)Caption("Pelicans! They are after the catch",3);
            if(was.Here && !now.Here)Caption(now.Stolen==0?"The pelicans leave hungry":now.Stolen==1?"The pelicans got one piece of the catch":$"The pelicans got {now.Stolen} pieces of the catch",3);
            if(!was.Here || !now.Here)return;
            for(int i=0;i<PelicanRaid.Most;i++)
            {
                var a=was[i];var b=now[i]; // Before and after.
                var at=b.Spot+V.UnitY*.6f; // Its head, deck metres.
                if(b.Nerve<a.Nerve && b.By>0)
                {
                    swatAt[b.By-1]=Time.unscaledTime;
                    Spot(variant++%2==0?"Smack0":"Smack1",at,1,Bus.Gear,NameOf(latest.At(b.By-1).Id)+" slapped a pelican"+(b.Nerve==0?". It gives up":""));
                }
                else if(b.Fish!=0 && a.Fish==0)Spot("Fish0",at,1,Bus.Gear,"A pelican stole a "+MenuWords.Fish(b.Fish).ToLowerInvariant());
                else if(b.Act==PelicanAct.Dive && a.Act!=PelicanAct.Dive)Spot("Whoosh",at,.5f,Bus.Environment,null);
            }
        }
        // Host. Player id slaps the pelican beside them. Asks the live game and gear, because the last pictures sent can be a moment old.
        void Shoo(ulong id)
        {
            int i=sim.Find(id);             // Their crew slot.
            if(!net.IsServer || !Sailing || id==0 || i<0)return;
            sim.Swat(i,commands[i],kit?.Gear.Working(i+1)==true,haul==null?null:HaulState.From(haul,tick,epoch),squid==null?null:SquidState.From(squid,sim,tick,epoch),
                tuna==null?null:TunaState.From(tuna,sim,vessel.Pose,tick,epoch),gill==null?null:GillState.From(gill,tick,epoch));
        }
        // The pelican this player can slap now, or -1. The same rule as the host's, with what this computer last heard.
        int PelicanBy(Sailor self)
        {
            int i=LineSeat()-1;             // Their crew slot, or -1.
            return RaidNow.Here && i>=0 && Watch.CanSwat(self,i,history[sequence%128],latest.Fishing,latest.Box.Owner,latest.Line.User,slapSeen,Menace.Harpooner,
                NetAboard && netNow.Epoch==latest.Epoch?netNow.Owner:0,Rope?.Working(i+1)==true,HaulNow,SquidNow,TunaNow,GillNow)?RaidNow.At(self.Pos):-1;
        }
        // A right click slaps the pelican in reach. CrewInput leaves the click alone then, so that it shoves nobody.
        void PelicanInput(Sailor self,Mouse mouse)
        {
            if(mouse!=null && mouse.rightButton.wasPressedThisFrame && PelicanBy(self)>=0)local.UseRpc(ActionKey.Shoo);
        }
        string PelicanHint(Sailor self,string hint)=>PelicanBy(self)<0?hint:"RMB  Slap the pelican";
        // Its line in the warning strip.
        void PelicanNotice()
        {
            var r=RaidNow;
            if(r.Here)dangers.Pelicans(r.Left*Motor.Dt,r.Stolen,r.Left/(float)PelicanRaid.Long);
            else if(r.Stage==RaidStage.Refused && r.Left>0)dangers.NotSold(board?.Tied==true);
        }
        // Seconds into the slap that player id gives a pelican, as SlapMotion counts them, or -1.
        float SwatTime(ulong id)
        {
            for(int i=0;i<6;i++)
                if(latest.At(i).Id==id && Time.unscaledTime-swatAt[i]<SwatFor)return SwatFrom+Time.unscaledTime-swatAt[i];
            return -1;
        }
        // Every frame, just before the birds are drawn. Hands the raiders to the bird view and takes them off their perches.
        void FlyRaiders()
        {
            birdView.Raiders.Clear();birdLife.Flown=0;
            var r=RaidNow;
            float late=Mathf.Clamp((Time.unscaledTime-raidReceived)/Motor.Dt,0,25); // Ticks since that state. A lost connection must not fly them off.
            for(int i=0;i<PelicanRaid.Most;i++)
            {
                if(!r.Busy || r[i].Act==PelicanAct.Away)
                {
                    raiderWay[i]=Vector3.zero;
                    if(raiderFish[i])raiderFish[i].gameObject.SetActive(false);
                    continue;
                }
                birdLife.Flown|=1<<i;
                var bird=r.Show(i,late,display.Hull,birdLife.Roost(i,birdTime,latest.Hull.Origin),RaiderId|i);
                var way=bird.Heading.U();
                raiderWay[i]=raiderWay[i]==Vector3.zero?way:Vector3.RotateTowards(raiderWay[i],way,7*Time.deltaTime,0); // It turns instead of jumping round, at most 7 radians a second.
                birdView.Raiders.Add(new Sighting(bird.Id,bird.Kind,false,false,bird.Point,raiderWay[i].N(),bird.Bank,bird.Wing,bird.Perched));
                bool carries=r[i].Fish!=0;
                if(carries && !raiderFish[i])raiderFish[i]=view.AddGear("PackingMackerel",birdView.transform,Vector3.zero); // shortcut: every stolen fish looks like a mackerel, until somebody minds.
                if(!raiderFish[i])continue;
                raiderFish[i].gameObject.SetActive(carries);
                var side=Vector3.Cross(Vector3.up,raiderWay[i]).normalized; // The fish lies across the bill.
                raiderFish[i].SetPositionAndRotation(bird.Point.U()+raiderWay[i]*(.4f*BirdType.Of(bird.Kind).Length)-side*.05f,Quaternion.LookRotation(side,raiderWay[i]));
            }
        }
    }
}

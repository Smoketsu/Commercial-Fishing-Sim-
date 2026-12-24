using System;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    // Host side of the small longline kit on Tin Minnow. Set holds the line, hook and fish rules.
    // Watch holds the crew, hull, helm and rescue rules. This class only joins the two:
    // crew slot 0-5 in Watch is seat 1-6 in Set.
    public sealed class DeckKit
    {
        public const int HookCount=8;     // Hooks on Tin Minnow's line. Chosen by the project owner.
        public const int BoxFish=4;       // Fish in one full box. Same limit as CommercialHold.
        public const int MaxBoxes=6;      // Deck pads on Tin Minnow, shared with rod boxes.

        readonly Watch watch;             // The boat this kit is fitted to.
        readonly Population day;          // Fish stock of the current trip.
        readonly int seed;                // Trip seed. Decides snags and bites with the set number.
        readonly ulong[] seats=new ulong[7]; // Crew id last seen in each seat, 0 when empty.
        readonly List<CargoItem> iced=new List<CargoItem>(); // Iced fish not yet in a closed box.
        long operation;                   // Last stock claim number used this trip, across all sets.

        public Set Gear {get;private set;}
        public int Boxes {get;private set;}    // Closed longline boxes on the pads.
        public int Cod {get;private set;}      // Cod iced this trip.
        public int Halibut {get;private set;}  // Halibut iced this trip.
        public bool SwitchedOff;               // Practice switch that cuts the hauler's power.
        public IReadOnlyList<CargoItem> Iced=>iced;
        public bool For(Population grounds)=>ReferenceEquals(day,grounds); // False once a new trip has begun.
        public bool Overboard {get;private set;} // Someone is in the water. The hauler stays braked.
        // The hauler runs off the engine: an overheated or half-flooded engine cannot drive it.
        public bool Powered=>!SwitchedOff && watch.Readings.Red==0 && !watch.Risk.Water.Slow;

        // epoch must be higher than any earlier kit's in this session, so guests can drop old packets.
        public DeckKit(Watch watch,int epoch,int seed)
        {
            if(watch.Fitted!=RailKit.Longline)throw new InvalidOperationException("Fit the longline kit first");
            this.watch=watch;this.seed=seed;
            day=watch.Grounds??throw new InvalidOperationException("Start the trip first");
            Rack(epoch);
        }
        void Rack(int epoch)
        {
            Gear=new Set(epoch,unchecked(seed+epoch*7919),HookCount,
                stock:new GroundsBridge(watch,Identify,()=>++operation),fit:Fitting.TinMinnow)
            {
                Protected=Protected,PhysicalRack=true,PhysicalDeployment=true,Bottom=Soundings.Depth,
                Deadline=int.MaxValue,Tick=day.Tick // The trip clock ends the day, not the set.
            };
            Array.Clear(seats,0,seats.Length);
        }
        // The two enums number their species differently. Always go by name.
        static Species Identify(StockKind kind)=>kind switch {
            StockKind.Cod=>Species.Cod,StockKind.Halibut=>Species.Halibut,_=>Species.None};
        /// <summary>The fish that must be let go alive in the region the game is in, or None.</summary>
        public static Species Protected=>Identify((StockKind)(byte)Region.Now.Protected); // MarketFish and StockKind number fish alike.
        static MarketFish Market(Species kind)=>kind switch {
            Species.Cod=>MarketFish.Cod,Species.Halibut=>MarketFish.Halibut,
            _=>throw new ArgumentOutOfRangeException(nameof(kind))};
        // Weight in grams. Typical 72 cm cod of 3.55 kg and 110 cm halibut of 16.3 kg, from FishBase's length-weight curves and as long as the models. Varied by its place in the school.
        public static int Grams(Species kind,int group,int index)
        {
            uint n=unchecked((uint)(group*19349663^index*83492791)); // n: scrambled identity of this fish.
            n^=n>>16;n*=0x7feb352d;n^=n>>15;
            return (int)((kind==Species.Halibut?16300:3550)*(.7f+.6f*(n&65535)/65535f));
        }

        void Sync()
        {
            Overboard=false;
            for(int slot=0;slot<6;slot++)
            {
                int seat=slot+1;var s=watch.Crew[slot];var hand=Gear.Crew[seat];
                if(seats[seat]!=s.Id)
                {
                    // A guest who left drops their fish on deck and brakes a hauler they were running.
                    Gear.Leave(seat);
                    seats[seat]=s.Id;
                    if(s.Id!=0)Gear.Join(seat);
                }
                if(s.Id==0)continue;
                Overboard|=Danger.Wet(s.Mode);
                // Keep the last place on deck, so a fish dropped in a fall stays on the boat.
                if(s.Mode==Mode.Deck)hand.Pos=s.Pos;
                hand.Yaw=s.Yaw;hand.Pitch=s.Pitch;hand.Duck=s.Duck!=0;
                if(!watch.FreeForLine(slot) && Working(seat))Gear.StandDown(seat);
            }
            if(Overboard)Gear.Halt(Call.Rescue);
        }
        bool Working(int seat)=>Gear.Driver==seat || Gear.Handler==seat || Gear.Steadier==seat ||
            Gear.Crew[seat].Portion || Gear.Crew[seat].Target!=0 || Gear.Carry(seat)!=null;

        // Call once after every Watch.Tick, on the same hull pose.
        public void Step(Frame hull,ISea sea)
        {
            Sync();
            // Stock claims are accepted only for the current stock tick, so the two clocks must agree.
            Gear.Tick=day.Tick-1;
            Gear.Step(hull,sea,Powered?2:0);
        }

        // A crew order. id: sender. epoch, revision, lease and seq: what the sender last saw. slot: hook index.
        public bool Request(ulong id,int epoch,int revision,int lease,int seq,Act act,int slot=0)
        {
            int crew=watch.Find(id),seat=crew+1;
            if(id==0 || crew<0 || seats[seat]!=id || watch.Crew[crew].Mode!=Mode.Deck)return false;
            if(!watch.FreeForLine(crew) && act!=Act.Emergency)return false;
            var hand=Gear.Crew[seat];hand.Pos=watch.Crew[crew].Pos;
            hand.Yaw=watch.Crew[crew].Yaw;hand.Pitch=watch.Crew[crew].Pitch;
            if(act==Act.Restow)
            {
                if(epoch!=Gear.Epoch || lease!=hand.Lease || !CanRestow || !Set.InReach(hand.Pos,LineRig.Control))return false;
                Rack(epoch+1);Sync();return true;
            }
            // The brake always works. Moving the line needs power and nobody in the water.
            if((Overboard || !Powered) && (act==Act.Slow || act==Act.Run || act==Act.Ease || act==Act.Neutral))return false;
            // Giving up a line closes the set, so landed fish must be iced first or they would be stranded.
            if(act==Act.Abandon && KitGuide.OnDeck(Gear))return false;
            // Tin Minnow has no key for handing over a fish, and one pushed on the hauler driver would block the brake.
            if(act==Act.Pass)return false;
            bool atChest=act==Act.Lay || act==Act.Ice || act==Act.Portion;
            if(atChest && (!watch.IceOpen || !Fishery.AtIce(hand.Pos,watch.Cargo)))return false;
            var fish=act==Act.Ice?Gear.At(Cargo.Table):null; // The fish about to be iced.
            if(act==Act.Ice && (fish==null || !Room(fish.Kind)))return false;
            // Drop with empty hands at the open chest throws back a fish that no box has room for.
            // It is dead, so it does not return to the stock.
            var scrap=act==Act.Drop && Full && watch.IceOpen && Fishery.AtIce(hand.Pos,watch.Cargo) &&
                Gear.Carry(seat)==null && !hand.Portion && hand.Target==0?Gear.At(Cargo.Table):null;
            bool free=act==Act.Support && Gear.Stage==Stage.Rail && Gear.Freeing(Gear.Current); // This order lets a protected fish go.
            if(!Gear.Send(seat,epoch,revision,lease,seq,act,slot))return false;
            if(free)watch.Duties[crew]?.Credit(Contribution.Release);
            if(scrap!=null)scrap.Cargo=Cargo.Lost;
            hand.Gesture=act;hand.GestureTick=Gear.Tick;hand.GestureSlot=slot;
            if(fish!=null)Pack(fish);
            return true;
        }
        // A finished or abandoned line can be racked again once every fish is off the deck.
        // shortcut: fresh bait and lost hooks are replaced free of charge, until gear upkeep has a price.
        public bool CanRestow=>(Gear.Stage==Stage.Done || Gear.Stage==Stage.Closed) && !KitGuide.OnDeck(Gear);
        int Open(MarketFish kind){int n=0;foreach(var f in iced)if(f.Kind==kind)n++;return n;}
        // Pads promised to longline boxes: closed ones and enough for all loose iced fish of each species,
        // which can be more than one box when several people ice between two ticks.
        int Reserved=>Boxes+(Open(MarketFish.Cod)+BoxFish-1)/BoxFish+(Open(MarketFish.Halibut)+BoxFish-1)/BoxFish;
        public bool Room(Species kind)
        {
            if(kind==Species.None)return false;
            var hold=watch.Fishing.Hold;
            int rods=hold.Slots+(hold.Count+watch.Fishing.Pending>0?1:0); // Pads used or promised to rod fish.
            return Open(Market(kind))%BoxFish>0 || Reserved+rods<MaxBoxes; // An open box has room, or a pad is free.
        }
        // The fish lying on the chest cannot be iced, because no box or pad is left for its kind.
        public bool Full{get{var fish=Gear.At(Cargo.Table);return fish!=null && !Room(fish.Kind);}}
        void Pack(Hook h)
        {
            iced.Add(new CargoItem(h.Sample.Operation,0,h.Sample.Group,h.Sample.Index,Market(h.Kind),h.Air,
                Grams(h.Kind,h.Sample.Group,h.Sample.Index),Custody.Table,ice:Gear.Tick,supported:true));
            if(h.Kind==Species.Halibut)Halibut++;else Cod++;
            Reserve();
        }
        void Reserve()
        {
            ref var hold=ref watch.Fishing.Hold;
            if(hold.ReservedSlots==Reserved)return;
            hold.ReservedSlots=(byte)Reserved;hold.Revision++;
        }
        // Close every full box, and part-full ones too when sealAll is set, just before a sale or the deadline.
        // commit records one box in the company's books and returns false to try again later.
        // Without a company it is null and boxes are only counted.
        public void Stow(Func<CargoItem[],bool> commit,bool sealAll)
        {
            foreach(var kind in new[]{MarketFish.Cod,MarketFish.Halibut})
                while(Open(kind)>=BoxFish || sealAll && Open(kind)>0)
                {
                    var box=new List<CargoItem>(BoxFish);
                    foreach(var f in iced)
                        if(f.Kind==kind && box.Count<BoxFish)box.Add(f.Move(Custody.Box,Boxes,f.Ice));
                    if(commit!=null && !commit(box.ToArray()))return;
                    foreach(var f in box)iced.RemoveAll(x=>x.Lot==f.Lot);
                    Boxes++;Reserve();
                }
        }

        // Weights to hang on the hull, as deck position and kilograms. Boxes recorded in the company's books
        // are already weighed there, so booked leaves them out.
        public void Loads(Action<V,float> add,bool booked)
        {
            add(LineRig.Centre,LineRig.Mass);
            foreach(var h in Gear.Hooks)
            {
                if(h.Cargo==Cargo.None || h.Cargo==Cargo.Iced || h.Cargo==Cargo.Bait || h.Cargo==Cargo.Lost)continue;
                V at=h.Cargo switch {
                    Cargo.Cradle=>LineRig.Guide,Cargo.Tray=>LineRig.Control,Cargo.Table=>IceStation.Tray,
                    Cargo.Dropped=>h.Drop,_=>Gear.Crew[h.HeldBy].Pos};
                add(at,Grams(h.Kind,h.Sample.Group,h.Sample.Index)*.001f);
            }
            float loose=0; // Kilograms of iced fish still in the chest.
            foreach(var f in iced)loose+=f.Grams*.001f;
            if(loose>0)add(IceStation.Tray,loose);
            // shortcut: practice boxes use one typical weight, because practice keeps no list of boxed fish.
            if(!booked)for(int i=0;i<Boxes;i++)add(Deck.Pad(5-i),20);
        }
    }
}

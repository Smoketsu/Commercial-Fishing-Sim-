using System;
using System.Collections.Generic;
using V=System.Numerics.Vector3;
using Minnow.Marine.Hauler;
using Minnow.Marine.Intake;

namespace Minnow.Marine
{
    public sealed class Catch
    {
        public readonly Specimen Fish;
        public readonly int Epoch,Item;
        public readonly long Op;
        public readonly Method Gear;
        public int Hook{get;internal set;}
        public int Air{get;internal set;}=-1;
        public int Secured{get;internal set;}=-1;
        public Fate State{get;internal set;}
        public Item Product{get;internal set;}
        internal Catch(int epoch,long op,int item,Specimen fish,Method gear)
        {Epoch=epoch;Op=op;Item=item;Fish=fish;Gear=gear;}
        public string Identity=>$"{Epoch}/{Fish.Group}/{Fish.Index}";
        public void Expose(int tick){if(Air<0 && tick>=0)Air=tick;}
    }

    // One per disposable host trip. Never accept a population, kind, sample mask
    // or payment from a remote player. All operations execute on the host tick.
    public sealed class Voyage:IStock
    {
        public readonly Watch Host=new Watch();
        public readonly Population Sea;
        public readonly Line Receiver;
        public readonly int Epoch;
        public int Tick=>Sea.Tick;
        public readonly int Initial;
        readonly FishSample[] buffer=new FishSample[32];
        readonly Dictionary<long,List<Catch>> lots=new Dictionary<long,List<Catch>>();
        public IEnumerable<List<Catch>> Lots=>lots.Values;
        long serial;
        internal long Next()=>serial+1<(1L<<48)?++serial:throw new OverflowException();
        public readonly Waters Area;
        public readonly Season Season;
        public Specimen Identify(StockKind kind,int group,int index)=>new Specimen(kind,Sea.Seed,group,index,Area,Season);
        public FishSample Locate(Population.School s,FishSample sample,int tick)=>Regional.Habitat(s,sample,tick,Area,Season);
        public Voyage(int epoch,int seed=27,Waters area=Waters.Unspecified,Season season=Season.Summer)
        {
            Area=area;Season=season;Epoch=epoch;Host.EnableGrounds(seed);Sea=Host.Grounds;
            Receiver=new Line(Host,true,seed,epoch);
            foreach(var s in Sea.Groups){
                if(s.Id>=1&&s.Id<=5){
                    s.Species=(StockKind)s.Id;s.SampleProfile=Locate;
                    s.Start(s.Id==5?12:16,s.Id<=2?16:s.Id==3?4:0);
                    s.Radius=s.Id==2?3.25f:s.Id==5?9:5;
                }
                if(area!=Waters.Unspecified&&s.Id>0){
                    // Reuse existing groups and masks. Unavailable families become
                    // secondary schools of the local stock, with no extra fish.
                    if(!Regional.Has(area,s.Species)){
                        s.Species=area switch {
                            Waters.BellBank=>StockKind.Herring,Waters.NeedleSound=>StockKind.Cod,
                            Waters.WhiteShelf=>StockKind.Pollock,Waters.IceStrait=>StockKind.Herring,_=>StockKind.Mackerel};
                        s.Start(s.Capacity,s.Species==StockKind.Cod?0:s.Capacity/2);
                    }
                    s.SetHabitat(Regional.Route(s.Species,area,season,s.Radius));
                    s.SampleProfile=Locate;
                }
                Initial+=s.Stock;
            }
        }
        public void Advance()
        {
            if(Host.Grounds!=Sea)throw new InvalidOperationException("Expired trip");
            Sea.Advance(Harbor.Berth,0,0);Host.Fishing.Hold.Clock=Tick;
        }
        public List<Catch> Lot(long op)=>lots.TryGetValue(op,out var rows)?rows:null;
        public long Claim(Method gear,int group,uint mask,int observed)
        {
            if(Host.Grounds!=Sea||observed!=Tick||mask==0)return 0;
            int n=Sea.Query(group,observed,buffer,out var view);
            uint eligible=0;
            for(int i=0;i<n;i++){
                var f=buffer[i];var k=view.Species;
                bool reachable=gear switch {
                    Method.Rod=>f.Depth<=2.5f&&(k==StockKind.Mackerel||k==StockKind.Pollock),
                    Method.Net=>f.Depth<=5&&(k==StockKind.Herring||k==StockKind.Mackerel),
                    Method.Longline=>Map(k)!=Species.None && Soundings.Depth(f.Point)-f.Depth<=1.65f,
                    _=>false};
                if(reachable)eligible|=1u<<f.Index;
            }
            if((mask&eligible)==0)return 0;
            long op=gear==Method.Rod?Sea.NextRodOperation():Next();
            uint bits=Sea.Reserve(op,group,observed,mask&eligible,gear==Method.Net?12:1);
            if(bits==0)return 0;
            var lot=new List<Catch>();
            for(int j=0;j<32;j++)if((bits&(1u<<j))!=0)
                lot.Add(new Catch(Epoch,op,lot.Count,Identify(view.Species,group,j),gear));
            lots.Add(op,lot);return op;
        }
        public bool Resolve(long op,bool take)
        {
            var lot=Lot(op);
            if(Host.Grounds!=Sea||lot==null||lot[0].State!=Fate.Reserved)return false;
            if(Sea.Close(op,take)!=lot.Count)throw new InvalidOperationException("Stock ownership");
            foreach(var row in lot){
                row.State=take?Fate.Gear:Fate.Released;
                if(take)row.Secured=Tick;
            }
            return true;
        }
        static Species Map(StockKind k)=>k==StockKind.Cod?Species.Cod:k==StockKind.Halibut?Species.Halibut:Species.None;
        public bool Find(V point,int tick,out Sample sample)
        {
            sample=default;if(tick!=Tick||Host.Grounds!=Sea)return false;
            float best=9;
            for(int g=1;g<Sea.Groups.Length;g++){
                int n=Sea.Query(g,tick,buffer,out var school);
                if(Map(school.Species)==0)continue;
                for(int j=0;j<n;j++){
                    var f=buffer[j];
                    // Rare incidental encounter on unscripted Needle Sound sets.
                    // Hook 07 remains a deterministic training exercise.
                    if(Area==Waters.NeedleSound&&school.Species==StockKind.Halibut&&f.Index!=0)continue;
                    V p=f.Point-V.UnitY*f.Depth;
                    float d=V.DistanceSquared(point,p);
                    if(Math.Abs(p.Y-point.Y)>1.2f||d>=best)continue;
                    best=d;sample=new Sample{Group=g,Index=f.Index,Tick=tick,Kind=Map(school.Species)};
                }
            }
            return sample.Kind!=0;
        }
        public bool Reserve(ref Sample s)
        {
            if(s.Group<1||s.Group>=Sea.Groups.Length||s.Index<0||s.Index>=32||
               s.Operation!=0||s.Kind!=Map(Sea.Groups[s.Group].Species))return false;
            s.Operation=Claim(Method.Longline,s.Group,1u<<s.Index,s.Tick);
            return s.Operation>0;
        }
        public bool Close(Sample s,bool landed){
            var lot=Lot(s.Operation);
            return lot!=null&&lot[0].Gear==Method.Longline&&lot[0].Fish.Index==s.Index&&
              lot[0].Fish.Group==s.Group&&Map(lot[0].Fish.Kind)==s.Kind&&Resolve(s.Operation,landed);
        }
        public bool Receive(Set set,Hook h)
        {
            if(set.Stock!=this||set.Epoch!=Epoch||set.Tick!=Tick||set.Overboard!=0||
               h==null||h.Id<1||h.Id>set.Hooks.Length||set.Hooks[h.Id-1]!=h||
               h.Cargo!=Cargo.Table||h.Reserved||h.Air<0||h.Air>Tick)return false;
            var row=Lot(h.Sample.Operation)?[0];
            if(row==null||row.State!=Fate.Gear||row.Gear!=Method.Longline||
               row.Fish.Index!=h.Sample.Index||row.Fish.Group!=h.Sample.Group||Map(row.Fish.Kind)!=h.Kind)return false;
            row.Hook=h.Id;row.Expose(h.Air);
            if(!Receiver.Place(row))return false;
            h.Cargo=Cargo.Received;set.Revision++;return true;
        }
        public bool Deposit(Catch row){
            if(row==null||row.Gear!=Method.Rod||Lot(row.Op)?[0]!=row||!Receiver.Room(row)||row.Air<0||row.Air>Tick)return false;
            return Resolve(row.Op,true)&&Receiver.Place(row);
        }
        // If cargo washes away after support, never put it back in free stock.
        public bool Lose(Catch row){
            if(row==null||row.State!=Fate.Gear||row.Epoch!=Epoch||Lot(row.Op)?[row.Item]!=row)return false;
            row.State=Fate.Lost;return true;
        }
        // Static load probe for an occupied hold slot. Do not add Watch.Cargo.
        public V HoldCentre(float dryKg,int side,out float fishKg){
            int grams=0;
            foreach(var lot in Lots)foreach(var row in lot)
                if(row.State==Fate.Iced)grams+=row.Fish.Grams;
            fishKg=grams*.001f;return Hydro.Centre(dryKg,fishKg,side);
        }
        public void Reconcile()
        {
            int free=0,reserved=0,taken=0;
            var seen=new HashSet<string>();
            foreach(var s in Sea.Groups)free+=s.Available;
            foreach(var lot in Lots)foreach(var row in lot){
                if(row.State==Fate.Released)continue;
                if(!seen.Add(row.Identity)||(Sea.Groups[row.Fish.Group].Free&(1u<<row.Fish.Index))!=0)
                    throw new InvalidOperationException("Duplicate/free identity");
                if(row.State==Fate.Reserved)reserved++;else taken++;
            }
            if(free+reserved+taken!=Initial||Sea.Captured!=taken)throw new InvalidOperationException("Unbalanced stock");
        }
    }
}

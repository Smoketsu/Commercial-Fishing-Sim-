using System;
using V=System.Numerics.Vector3;
using static Minnow.BellWater;

namespace Minnow
{
    // A local two-seat rehearsal. Never connect it to the company store or a network session.
    public sealed class BellTrip
    {
        public readonly Watch Boat=new Watch();
        public readonly Payday Day;
        public readonly int Seed;
        public Population Sea=>Boat.Grounds;
        public Navigator Nav=>Boat.Mate;
        public int Left=>Day.Left;
        public bool Done=>Day.Book.Stage==TripStage.Settlement;
        public bool Tied=>Day.Book.Tied;
        public int Warning=>Left<=1500?2:Left<=6000?1:0;
        public int Fish{get;private set;}
        public int Pending{get;private set;}
        public int Loose{get;private set;}
        public int Boxes{get;private set;}
        public int Transfers{get;private set;}
        public bool Braked{get;private set;}
        public bool Setting{get;private set;}
        public int Progress{get;private set;}
        public int Sold=>Done?Preview.Gross:0;
        public int Credit=>Done?Preview.Credit:0;
        public int OnBoard=>Fish+Loose+Pending;
        public int HoldTicks{get;private set;}
        public int HaulTicks{get;private set;}
        public string Log{get;private set;}="Clear the four lamps. Keep a way back.";
        public V SetPoint{get;private set;}
        public int SetAge{get;private set;}
        public int LeadUntil{get;private set;}
        public int TrayCents{get;private set;}
        public int Revision{get;private set;}
        public ulong Operator{get;private set;}
        public readonly Receipt Preview=new Receipt{Boxes=Array.Empty<int>()};
        readonly FishSample[] samples=new FishSample[32];
        readonly uint[] retained=new uint[5];
        int catchId;
        long operation;
        readonly int[] values=new int[6];

        public BellTrip(int seed)
        {
            Seed=seed;
            Boat.OpenBank(seed);
            Boat.Join(1);Boat.Join(2);
            Day=new Payday(new Company(),_=>{},seed);
            Day.Join(Guid.NewGuid(),"Skipper",1);Day.Join(Guid.NewGuid(),"Mate",2);
            if(!Day.Depart(1,Day.Book.Revision))throw new InvalidOperationException("Practice departure");
        }
        public void Step(Frame f,ulong mate,bool holdSale=false,bool haul=false)
        {
            if(Done)return;
            Day.Observe(f);
            Operator=mate;
            Sea.Advance(f.Origin,Boat.Throttle,Harbor.Speed(f));
            Nav.Scan(Sea,f,mate,0,0,0);
            ref var p=ref Nav.Display;
            if(p.MarkNumber!=0 && Sea.Tick-p.MarkTick>1200)p.MarkNumber=0;
            if(LeadUntil!=0&&(Sea.Tick>LeadUntil||p.Route.Count==0))
            {p.Route=default;LeadUntil=0;p.Revision++;}
            if(Setting)Sweep(f);
            if(Pending>0 && haul && !Braked && !Tied && Harbor.Speed(f)<=2)
            {
                if(++HaulTicks>=100)Transfer(Revision);
            }
            else if(!haul||Harbor.Speed(f)>2)HaulTicks=0;
            // Bell is evaluated before the closing tick, matching the final positive Left.
            HoldTicks=mate==0&&Tied&&holdSale&&Harbor.Safe(f)?HoldTicks+1:0;
            var b=Day.Book;
            if(HoldTicks>=43 && Day.Bell(1,b.Generation,b.Lines,f,default))Finish();
            else if(Day.Tick(default))Finish();
        }
        void Finish()
        {
            Cut();
            // No species values enter CFY4. Payday owns eligibility, lines and the deadline.
            Preview.Late=Day.Book.Last.Late;
            Preview.Boxes=new int[Boxes];Array.Copy(values,Preview.Boxes,Boxes);
            Preview.LooseCents=TrayCents;
            Log=Preview.Late?"Tow / secured cargo only":"Bell accepted / practice estimate";
        }
        public bool Tie(Frame f)
        {
            if(Done||Operator!=0)return false;
            var b=Day.Book;
            bool ok=Day.SetLines(1,b.Generation,b.Lines,f,!b.Tied);
            Log=!ok?"Inside lamps, below 2 kn":Tied?"Tied / hold H to confirm":"Lines clear";
            return ok;
        }
        public bool PlotAt(Plot verb,Frame f,V point=default,int index=0)
        {
            if(Done||Operator==0)return false;
            var p=Nav.Display;
            if(!Nav.Edit(verb,index,point,p.Revision,p.Lease,verb==Plot.Select?p.At(index).Number:p.Focus.Number,f))return false;
            if(verb==Plot.Lead)LeadUntil=p.Focus.Seen+1200;
            else if(verb!=Plot.Mark&&verb!=Plot.Select)LeadUntil=0;
            return true;
        }
        internal V[] ReturnTrack;
        public bool Route(int i,bool reverse,V from)
        {
            if(i<0||i>=Routes.Length||Done)return false;
            var r=reverse && ReturnTrack!=null?ReturnTrack:Routes[i];
            Course c=default;
            if(!reverse)for(int k=1;k<r.Length;k++)c.Insert(c.Count,r[k]);
            else
            {
                // Join at the nearest point of the return polyline, then follow its bends.
                float best=float.MaxValue;int j=-1;V join=default;
                for(int k=1;k<r.Length;k++)
                {
                    V d=r[k]-r[k-1];
                    V a=r[k-1]+d*Math.Clamp(V.Dot(from-r[k-1],d)/d.LengthSquared(),0,1);
                    float m=Inlet.Range(from,a);
                    if(m<best&&Map.Leg(from,a)){best=m;j=k;join=a;}
                }
                if(j<0){Nav.Display.Route=default;Nav.Display.Revision++;return false;}
                if(best>=7&&V.Distance(join,r[j-1])>=7)c.Insert(0,join);
                for(int k=j-1;k>=0;k--)c.Insert(c.Count,r[k]);
            }
            Nav.Display.Route=c;LeadUntil=0;Nav.Display.Revision++;
            return Length(from,c,out _);
        }
        public static bool Length(V start,Course c,out float m)
        {
            m=0;
            for(int j=0;j<c.Count;j++)
            {
                V q=c.At(j);
                if(!Map.Leg(start,q)){m=0;return false;}
                m+=Inlet.Range(start,q);start=q;
            }
            return true;
        }
        public float HomeSeconds(Frame f)
        {
            Course c=Nav.Display.Route;
            if(c.Count==0 || Inlet.Range(c.At(c.Count-1),Harbor.Berth)>.01f)
            {
                c=default;c.Insert(0,Harbor.Berth);
            }
            if(!Length(f.Origin,c,out float m))return -1;
            return 15+m/Course.Cruise(f,Boat.Readings.Red!=0,0,OnBoard);
        }
        public static float Margin(int route,float minutes,int boxes,bool front=false,bool slow=false)
        {
            float sail=Distance(Routes[route])/4.6f;
            return 1245-minutes*60-sail*(2+.056f*boxes)*(slow?1.24f:1)-(front?120:0);
        }

        // Regional gear fixture. A timed pocket tests moving, submerged samples through the set.
        // No motor, bridle, purchase, production inventory or additional school budget.
        public bool Cast(Frame f,bool rod)
        {
            if(Done||Tied||Setting||Pending>0||Boxes>=6||Loose>=4)return false;
            SetPoint=Fishery.Flat(f.Origin)+Soundings.Unit(f.Heading)*(rod?12:18);
            if(!Map.Leg(f.Origin,SetPoint)||Map.Clearance(SetPoint)<(rod?4:17))
            {Log="Set blocked / clear the bank";return false;}
            if(rod)
            {
                operation=Sea.NextRodOperation();
                catchId=Sea.Dip(SetPoint,0,Revision,operation);
                if(catchId<1){Log="No bite in the top 2.5 m";return false;}
                Pending=1;Braked=false;Revision++;Log="Fish on / hold J under 2 kn";return true;
            }
            Array.Clear(retained,0,retained.Length);
            Setting=true;SetAge=0;Braked=false;Progress=0;Log="Pocket sinking / keep within 38 m";return true;
        }
        int netId;
        void Sweep(Frame f)
        {
            if(Braked)return;
            if(Inlet.Range(f.Origin,SetPoint)>38){Cut();Log="Lead out of reach";return;}
            SetAge++;
            for(int k=1;k<Sea.Groups.Length;k++)
            {
                int n=Sea.Query(k,Sea.Tick,samples,out _);
                uint mask=0;
                for(int i=0;i<n;i++)
                {
                    var s=samples[i];
                    if(Inlet.Range(SetPoint,s.Point)<16 && s.Depth<=Math.Min(5,SetAge*.025f))
                        mask|=1u<<s.Index;
                }
                // Must stay inside the curtain for the last two seconds.
                if(SetAge>=300)retained[k]=SetAge==300?mask:mask&retained[k];
            }
            Progress=SetAge/4;
            if(SetAge<400)return;
            Setting=false;
            for(int k=1;k<Sea.Groups.Length;k++)
            {
                if(retained[k]==0 || !Compatible(k))continue;
                operation=++netId;
                uint bits=Sea.Reserve(operation,k,Sea.Tick,retained[k],Math.Min(12,(6-Boxes)*4-Loose));
                while(bits!=0){Pending++;bits&=bits-1;}
                if(Pending==0)continue;
                catchId=k;Revision++;Log="Pocket ready / hold J under 2 kn";return;
            }
            Log="Empty set / check depth and drift";
        }
        bool Compatible(int id)=>Loose==0 || TrayCents/Loose==UnitPrice(id);
        int UnitPrice(int id)=>Sea.Groups[id].Species==Ribbon?3750:2500;
        public void Brake(){if(!Setting&&Pending==0)return;Braked=!Braked;HaulTicks=0;Log=Braked?"Brake set":"Rearmed";}
        public void Cut()
        {
            if(Pending>0)Sea.Close(operation,false);
            Pending=0;Setting=false;Braked=false;HaulTicks=0;Revision++;Log="Gear clear";
        }
        public bool Transfer(int revision)
        {
            if(Done||revision!=Revision||Pending==0||Braked||HaulTicks<100)return false;
            if(!Compatible(catchId)){Log="Latch the other species first";return false;}
            // One accepted transfer into a local wet tote. Latch one tray at a time.
            int n=Sea.Close(operation,true);
            if(n!=Pending)throw new InvalidOperationException("Claim mismatch");
            Transfers++;Revision++;Pending=0;HaulTicks=0;
            Loose+=n;ReflectLoad();TrayCents+=n*UnitPrice(catchId);Log="On deck / K to ice and latch";return true;
        }
        // Vessel.Drive reads count and slot occupancy only. All values stay out of the
        // byte-packed mackerel amounts and this weight proxy is never passed to Payday.
        void ReflectLoad()
        {
            Boat.Fishing.Hold.Slots=(byte)Boxes;
            Boat.Fishing.Hold.Count=(byte)Math.Min(4,Loose);
        }
        public bool Pack()
        {
            if(Done||Pending>0||Setting||Loose==0||Boxes>=6)return false;
            int n=Math.Min(Loose,4),value=TrayCents/Loose*n;
            Boat.Fishing.Hold.Packed|=n<<(3*Boxes);
            values[Boxes++]=value;Fish+=n;Loose-=n;TrayCents-=value;ReflectLoad();
            Log="Latched / "+Fish+" secured";return true;
        }
    }
}

using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;

// Lets the edit mode tests build companies and older saves that the shop no longer allows.
[assembly:System.Runtime.CompilerServices.InternalsVisibleTo("Minnow.Tests")]
namespace Minnow
{
    public static partial class PortCodec
    {
        enum Format : byte { Checkpoint=1, Public=2, Copy=3 }
        public static byte[] Report(Company b)=>Encode(b,Format.Public);
        public static Company ReadReport(byte[] bytes)=>Decode(bytes,Format.Public);
        internal static Company Copy(Company b)=>Decode(Encode(b,Format.Copy),Format.Copy);

        static byte[] Encode(Company book,Format format)
        {
            using var stream=new MemoryStream();
            using var w=new BinaryWriter(stream,Encoding.UTF8,true);
            bool trade=book.Trade!=null;
            w.Write(book.Testing?CFYG:trade?CFYF:CFYE);
            w.Write((byte)format);
            w.Write((byte)book.Stage);
            w.Write(book.list);w.Write(book.Generation);w.Write(book.Revision);w.Write(book.Target);
            w.Write(book.Captain);w.Write(book.Mate);
            w.Write((byte)book.Members.Count);
            foreach(var person in book.Members)
            {
                if(format!=Format.Public) w.Write(person.Profile.ToByteArray());
                if(format!=Format.Checkpoint) w.Write(person.Peer);
                w.Write(person.Name);w.Write(person.Wallet);
                var t=person.Training;
                w.Write((byte)t.Focus);w.Write((byte)t.Kit);
                for(int j=0;j<4;j++)
                {
                    w.Write((ushort)t.XP[j]);w.Write(t.Best[j]);w.Write(t.Pick[j]);w.Write(t.Rank[j]);
                }
            }
            if(trade) WriteTrade(w,book,format);
            if(book.Testing) w.Write(book.Start);
            w.Write((byte)book.Days.Count);
            void Numbers(int[] a) {w.Write((byte)a.Length);foreach(int value in a) w.Write(value);}
            // Guests get no receipts from finished contracts, so the report stays small however long the career is.
            foreach(var d in trade && format!=Format.Public ? book.Trade.history.Concat(book.Days) : book.Days)
            {
                w.Write(d.Day);w.Write(d.Seed);w.Write(d.Opening);w.Write(d.Signer);
                w.Write(d.Ticks);w.Write(d.LooseCount);w.Write(d.LooseCents);w.Write(d.Escaped);w.Write(d.Packed);w.Write(d.Uncollected);w.Write(d.Late);w.Write((byte)d.Disaster);
                Numbers(d.Crew);Numbers(d.Wages);Numbers(d.Boxes);Numbers(d.Awards);w.Write((byte)d.Hand);
                if(trade) {w.Write(d.Other);WriteCargo(w,d,format);}
            }
            if(format==Format.Public) w.Write(book.Lines);
            w.Flush();
            return stream.ToArray();
        }
        static void Check(bool valid)
        {
            if(!valid) throw new InvalidDataException("Incompatible or damaged Payday record.");
        }
        static Company Decode(byte[] bytes,Format format)
        {
            using var stream=new MemoryStream(bytes);
            using var r=new BinaryReader(stream);
            int version=r.ReadInt32();
            bool listed=version==CFYE || version==CFYF || version==CFYG; // Contracts say which price list they sell by.
            bool strict=listed || version==CFYD || version==CFYZ; // Contracts say whether only their own fish counts, and receipts what the others brought.
            bool sized=strict || version==CFYC || version==CFY9 || version==CFYX; // Fish are priced by their size, and receipts say who was hired.
            bool test=version==CFYT || version==CFYU || version==CFYX || version==CFYZ || version==CFYG;
            bool trade=version==CFY5 || version==CFY6 || version==CFY9 || version==CFYD || version==CFYF || test;
            bool training=trade || version==CFYC || version==CFYE || version==0x34594643;
            Check((training || version==0x33594643 || version==0x32594643) && r.ReadByte()==(byte)format);
            var b=new Company{Testing=test,Stage=(TripStage)r.ReadByte(),list=listed?r.ReadByte():Prices.First,Generation=r.ReadInt32(),Revision=r.ReadInt32(),
                Target=r.ReadInt32(),Captain=r.ReadInt32(),Mate=r.ReadInt32()};
            int count=r.ReadByte();
            Check(Prices.Known(b.list) && count<=18 && b.Captain>=-1 && b.Captain<count && b.Mate>=-1 && b.Mate<count);
            for(int i=0;i<count;i++)
            {
                var m=new Account();
                if(format!=Format.Public) m.Profile=new Guid(r.ReadBytes(16));
                if(format!=Format.Checkpoint) m.Peer=r.ReadUInt64();
                m.Name=r.ReadString();m.Wallet=r.ReadInt32();
                Check(Payday.ValidName(m.Name) && m.Wallet>=0);
                if(training)
                {
                    var t=m.Training;
                    t.Focus=(Job)r.ReadByte();t.Kit=(Gear)r.ReadByte();
                    Check((byte)t.Focus<4 && (byte)t.Kit<64 && Array.TrueForAll(CrewGear.All,g=>!t.Has(g.Item) || g.After==0 || t.Has(g.After))); // No better gear without the first step.
                    for(int j=0;j<4;j++)
                    {
                        t.XP[j]=r.ReadUInt16();t.Best[j]=r.ReadByte();t.Pick[j]=r.ReadByte();t.Rank[j]=r.ReadByte();
                        Check(t.XP[j]<=2400 && t.Best[j]>=t.Level(j) && t.Best[j]<=20 && t.Pick[j]<3 && t.Rank[j]<=4);
                    }
                    b.Folded|=t.FoldMate();
                    foreach(Job job in Training.Jobs) Check(t.Free((int)job)>=0);
                }
                b.Members.Add(m);
            }
            if(trade) ReadTrade(r,b,format,version!=CFY5 && version!=CFYT,strict,listed);
            if(test) {b.Start=r.ReadInt32();Check(b.Start>=0 && b.Start<=Payday.TestStartLimit);}
            int days=r.ReadByte();
            if(!listed && days==0)b.list=Prices.Opening; // It never sailed, so nothing was signed or sold at the old prices.
            Check(days<=b.Contract.Days && (days==0)==(b.Stage==TripStage.Pier) && (int)b.Stage<=(int)TripStage.Failed);
            int[] Numbers()
            {
                int length=r.ReadByte();Check(length<=6);
                var result=new int[length];
                for(int j=0;j<length;j++) result[j]=r.ReadInt32();
                return result;
            }
            int archived=format==Format.Public?0:b.Trade?.Archived??0;
            // Day number each receipt must carry: 1, 2, 3 and so on, starting again with each contract.
            var order=(archived>0?b.Trade.signed.Select(c=>c.Days):Enumerable.Empty<int>()).Append(days).SelectMany(n=>Enumerable.Range(1,n)).ToArray();
            // The price list of each of those days.
            var lists=(archived>0?b.Trade.signed.SelectMany(c=>Enumerable.Repeat(c.List,c.Days)):Enumerable.Empty<byte>()).Concat(Enumerable.Repeat(b.Contract.List,days)).ToArray();
            for(int i=0;i<days+archived;i++)
            {
                var d=new Receipt{Day=r.ReadInt32(),Seed=r.ReadInt32(),Opening=r.ReadInt32(),Signer=r.ReadInt32(),
                    Ticks=r.ReadInt32(),LooseCount=r.ReadInt32(),LooseCents=r.ReadInt32(),Escaped=r.ReadInt32(),
                    Packed=r.ReadInt32(),Uncollected=r.ReadInt32(),Late=r.ReadBoolean(),
                    Disaster=version==0x32594643 ? Loss.None:(Loss)r.ReadByte(),Crew=Numbers(),Wages=Numbers(),Boxes=Numbers()};
                if(training)
                {
                    d.Awards=Numbers();
                    Check((d.Awards.Length==0 || d.Awards.Length==d.Crew.Length) &&
                        d.Awards.All(x=>x>=0 && x/1000<4 && x%1000<=100));
                    // Job times 1000 plus experience. A First mate's trip counts for the captain.
                    d.Awards=d.Awards.Select(x=>x/1000==Training.Sonar ? x%1000:x).ToArray();
                }
                if(sized)d.Hand=(Hire)r.ReadByte();
                Check(d.Hand==Hire.None || d.Hand<=Hire.OldHand && d.Crew.Length==1 && !test);
                Check((byte)d.Disaster<=(byte)Loss.Wipe && (!d.Late || d.Disaster==Loss.None));
                if(!sized) // Every rod fish was worth the same fresh, so what they lost follows from how many there were.
                {
                    Check(d.Packed>=0 && d.Packed<=CatchHold.BoxBits);
                    int loss=(d.LooseCount+Enumerable.Range(0,d.Boxes.Length).Sum(d.InBox))*Prices.Rod(Prices.First)-d.Boxes.Sum()-d.LooseCents; // Cents.
                    Check(loss>=0);d.Packed|=loss/50<<18;
                }
                if(strict && trade) d.Other=r.ReadInt32();
                if(trade) ReadCargo(r,d,format,sized,lists[i]);
                Check(d.Day==order[i] && (trade || d.Opening==b.Cash) && d.Crew.Length>=1 &&
                    d.Crew.Distinct().Count()==d.Crew.Length && d.Crew.All(k=>k>=0 && k<count));
                Check(d.Signer>=-1 && d.Signer<count && d.Wages.Length==(d.Signer==-1 ? 0:d.Crew.Length) &&
                    d.Wages.All(v=>v>=0 && v<=Payday.MaxWage) && d.Boxes.All(v=>v>0 && v<=4*TopRod(lists[i])) &&
                    d.LooseCount>=0 && d.LooseCount<=4 && d.LooseCents>=0 && d.LooseCents<=4*TopRod(lists[i]) && d.Closing>=0);
                if(i<archived)b.Trade.history.Add(d);else b.Days.Add(d);
            }
            if(format==Format.Public) b.Lines=r.ReadInt32();
            if(trade) ValidateTrade(b,format);
            Check(stream.Position==stream.Length);
            return b;
        }

        public static Company Load(string path)
        {
            if(!File.Exists(path)) return new Company();
            var data=File.ReadAllBytes(path);
            Check(data.Length>32 && data.Length<(BitConverter.ToInt32(data,0) is CFY5 or CFYT or CFY6 or CFYU or CFY9 or CFYX or CFYD or CFYZ or CFYF or CFYG?Largest:8192));
            int n=data.Length-32;
            using var hash=SHA256.Create();
            Check(hash.ComputeHash(data,0,n).SequenceEqual(data.Skip(n)));
            return Decode(data.Take(n).ToArray(),Format.Checkpoint);
        }
        // Write, flush, then replace in the same directory. An old backup could
        // undo a completed sale, so never automatically roll back on corruption.
        public static void Save(string path,Company next)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
            using var guard=new FileStream(path+".lock",FileMode.OpenOrCreate,FileAccess.Write,FileShare.None);
            var prior=Load(path);
            // Lost acknowledgement after atomic replacement. Only this pending intent may retry successfully.
            if(next.Trade!=null && prior.Trade?.Id==next.Trade.Id && prior.Generation==next.Generation &&
                prior.Trade.CommitId==next.Trade.CommitId)return;
            // An ordinary company's file has no CommitId, so compare the contents instead. prior is the file on
            // disk, next is the save being retried. A guest leaving while play is frozen changes only the
            // revision, captain and mate of next, so copy those three across before comparing.
            if(next.Trade==null && prior.Trade==null && prior.Generation==next.Generation)
            {
                prior.Revision=next.Revision;prior.Captain=next.Captain;prior.Mate=next.Mate;
                if(Encode(prior,Format.Checkpoint).SequenceEqual(Encode(next,Format.Checkpoint)))return;
            }
            // An ordinary company that has just cleared contract one starts keeping commercial books in the same file.
            // The file's own days give the id, so another company in this file is never overwritten.
            bool opens=prior.Trade==null && next.Trade!=null && !next.Testing && prior.Members.Count>0 &&
                next.Trade.Id==BooksId(prior) && prior.Members[0].Profile==next.Members[0].Profile;
            if(prior.Generation!=next.Generation-1 || (File.Exists(path) && prior.Trade?.Id!=next.Trade?.Id && !opens))
                throw new IOException("Another session changed this company. Reopen it.");
            byte[] data=Encode(next,Format.Checkpoint);
            if(next.Trade!=null)
            {
                Check(data.Length+32<Largest);
                Decode(data,Format.Checkpoint);
            }
            using var hash=SHA256.Create();
            string temp=path+".new";
            using(var output=new FileStream(temp,FileMode.Create,FileAccess.Write,FileShare.None))
            {
                output.Write(data,0,data.Length);
                output.Write(hash.ComputeHash(data),0,32);
                output.Flush(true);
            }
            // The first save without a First mate keeps the file from before, for anyone who goes back to an older build.
            // The number is how often the company had been saved.
            if(prior.Folded) File.Copy(path,$"{path}.first-mate-{prior.Generation}",true);
            if(File.Exists(path)) File.Replace(temp,path,null);
            else File.Move(temp,path);
        }
    }
}

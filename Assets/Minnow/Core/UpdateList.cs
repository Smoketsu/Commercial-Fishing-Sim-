using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;

namespace Minnow
{
    /// <summary>
    /// What one version of the game is made of: every file as a row of pieces, and where on the internet each piece can be fetched.
    /// Two versions share most of their pieces, so a player only downloads the ones they lack. Guide: Docs/Updates.md.
    /// </summary>
    public sealed class UpdateList
    {
        /// <summary>One piece of a file. Hash: its SHA-256. Size: bytes in the file. Pack: which pack holds it. At, Packed: its place and length there.</summary>
        public struct Piece { public byte[] Hash; public int Size,Pack,Packed; public long At; }
        /// <summary>One file. Path: from the game's folder, with forward slashes. Hash: its SHA-256. Pieces: numbers into the list's pieces, in order.</summary>
        public sealed class Item { public string Path; public byte[] Hash; public int[] Pieces; }

        public const string Name="Minnow.update";           // The list's own file name in every release.
        const string Mark="MinnowUpdate1";                  // First words of the contents. Another number means another layout.
        public const int Least=16<<10,Most=256<<10;         // Smallest and largest piece, bytes. The last one of a file may be smaller.
        const int EdgeBits=16;                              // An edge comes after 2^16 bytes on average, once a piece has its smallest size.

        public int Version;                                 // A whole number that only goes up.
        public string Notes="";                             // What is new, shown to the player.
        public readonly List<string> Packs=new List<string>(); // Release and file name of each pack, such as v36/Minnow-36.pack.
        public readonly List<Piece> Pieces=new List<Piece>();
        public readonly List<Item> Files=new List<Item>();

        /// <summary>A hash as text, to look a piece up by.</summary>
        public static string Key(byte[] hash)=>Convert.ToBase64String(hash);

        /// <summary>
        /// A new private key, as RSA XML. It holds the public one too. bits: its size.
        /// The constructor sets the size, because Unity's Mono ignores one that is set later and makes a weak key of 1024 bits.
        /// </summary>
        public static string NewKey(int bits=3072)
        {
            using(var rsa=new RSACryptoServiceProvider(bits)){rsa.PersistKeyInCsp=false;return Strong(rsa,bits).ToXmlString(true);}
        }
        /// <summary>The public half of a private key. Stops when the key is weaker than NewKey makes them.</summary>
        public static string PublicHalf(string key,int bits=3072){using(var rsa=RSA.Create()){rsa.FromXmlString(key);return Strong(rsa,bits).ToXmlString(false);}}
        static RSA Strong(RSA rsa,int bits)
        {
            int real=rsa.ExportParameters(false).Modulus.Length*8; // Counted in the key itself, not what the class says.
            return real>=bits?rsa:throw new CryptographicException($"The key has {real} bits and needs {bits}");
        }

        /// <summary>Whether a text holds a private key, in the form NewKey gives or the usual text form.</summary>
        public static bool IsSecret(string text)=>text.Contains("<RSAKeyValue>") && text.Contains("<D>") || text.Contains("-----BEGIN") && text.Contains("PRIVATE KEY-----");

        /// <summary>The list as a signed file. key: the private key, as RSA XML.</summary>
        public byte[] Sign(string key)
        {
            var packed=new MemoryStream();
            using(var w=new BinaryWriter(new DeflateStream(packed,CompressionLevel.Optimal,true)))
            {
                w.Write(Mark);w.Write(Version);w.Write(Notes);
                w.Write(Packs.Count);foreach(string pack in Packs)w.Write(pack);
                w.Write(Pieces.Count);foreach(var p in Pieces){w.Write(p.Hash);w.Write(p.Size);w.Write(p.Pack);w.Write(p.Packed);w.Write(p.At);}
                w.Write(Files.Count);
                foreach(var file in Files){w.Write(file.Path);w.Write(file.Hash);w.Write(file.Pieces.Length);foreach(int piece in file.Pieces)w.Write(piece);}
            }
            byte[] body=packed.ToArray(),signature;          // body: the contents, packed.
            using(var rsa=RSA.Create()){rsa.FromXmlString(key);signature=rsa.SignData(body,HashAlgorithmName.SHA256,RSASignaturePadding.Pkcs1);}
            var all=new MemoryStream();
            using(var w=new BinaryWriter(all)){w.Write(signature.Length);w.Write(signature);w.Write(body);}
            return all.ToArray();
        }

        /// <summary>
        /// Reads a signed list, or throws InvalidDataException. Nothing in it is looked at before the signature fits.
        /// key: the public key, as RSA XML.
        /// </summary>
        public static UpdateList Open(byte[] file,string key)
        {
            int length=file.Length>4?BitConverter.ToInt32(file,0):0; // Of the signature.
            if(length<=0 || length>1024 || file.Length<=4+length)throw new InvalidDataException("This is not an update list");
            byte[] signature=new byte[length],body=new byte[file.Length-4-length];
            Buffer.BlockCopy(file,4,signature,0,length);Buffer.BlockCopy(file,4+length,body,0,body.Length);
            using(var rsa=RSA.Create())
            {
                rsa.FromXmlString(key);
                if(!rsa.VerifyData(body,signature,HashAlgorithmName.SHA256,RSASignaturePadding.Pkcs1))throw new InvalidDataException("The update list's signature is wrong");
            }
            var list=new UpdateList();
            using(var r=new BinaryReader(new DeflateStream(new MemoryStream(body),CompressionMode.Decompress)))
            {
                if(r.ReadString()!=Mark)throw new InvalidDataException("The update list has a layout this version cannot read");
                list.Version=r.ReadInt32();list.Notes=r.ReadString();
                for(int n=r.ReadInt32();n>0;n--)list.Packs.Add(Safe(r.ReadString()));
                for(int n=r.ReadInt32();n>0;n--)
                {
                    var p=new Piece{Hash=r.ReadBytes(32),Size=r.ReadInt32(),Pack=r.ReadInt32(),Packed=r.ReadInt32(),At=r.ReadInt64()};
                    if(p.Hash.Length!=32 || p.Size<1 || p.Size>Most || p.Packed<1 || p.Packed>2*Most || p.At<0 || p.Pack<0 || p.Pack>=list.Packs.Count)
                        throw new InvalidDataException("The update list has a wrong piece");
                    list.Pieces.Add(p);
                }
                for(int n=r.ReadInt32();n>0;n--)
                {
                    var item=new Item{Path=Safe(r.ReadString()),Hash=r.ReadBytes(32),Pieces=new int[r.ReadInt32()]};
                    for(int i=0;i<item.Pieces.Length;i++)
                        if((item.Pieces[i]=r.ReadInt32())<0 || item.Pieces[i]>=list.Pieces.Count)throw new InvalidDataException("The update list names a piece it lacks");
                    list.Files.Add(item);
                }
            }
            return list;
        }
        // Keeps a path inside the folder it is meant for. path: with forward slashes.
        static string Safe(string path)
        {
            // Windows drops spaces and dots at the end of a name, so "x." and "x" would be the same file there.
            foreach(string part in path.Split('/'))
                if(part.Trim()=="" || part.EndsWith(".") || part.EndsWith(" ") || part.Any(c=>c<' ') || part.IndexOfAny(new[]{'\\',':','*','?','"','<','>','|'})>=0)
                    throw new InvalidDataException("The update list has a wrong path: "+path);
            return path;
        }

        // A fixed scramble of each byte value, so that edges fall where the contents say. Changing it makes every old piece useless.
        static readonly uint[] Scramble=MakeScramble();
        static uint[] MakeScramble()
        {
            var table=new uint[256];uint x=1;               // x: a simple run of random numbers.
            for(int i=0;i<256;i++){x=x*1664525u+1013904223u;uint y=x;y^=y>>15;y*=0x2c1b3c6d;y^=y>>12;table[i]=y;}
            return table;
        }
        /// <summary>
        /// Cuts a file into pieces where its own bytes say so, not every so many bytes. When something is added near the start,
        /// the cuts after it move along and those pieces stay the same. Each piece is only valid until the next one is asked for.
        /// </summary>
        public static IEnumerable<ArraySegment<byte>> Cut(Stream file)
        {
            var bytes=new byte[Most*16];                    // A window on the file.
            int from=0,to=0;bool end=false;                 // The part of it not cut yet, and whether the file is read to its end.
            while(true)
            {
                if(!end && to-from<Most)
                {
                    Buffer.BlockCopy(bytes,from,bytes,0,to-from);to-=from;from=0;
                    while(to<bytes.Length && !end){int n=file.Read(bytes,to,bytes.Length-to);if(n==0)end=true;to+=n;}
                }
                if(from==to)yield break;
                int at=from+Least,last=Math.Min(to,from+Most);uint sum=0; // at: the byte looked at. sum: depends on the 32 bytes before it.
                if(at>=last)at=last;
                else
                {
                    for(int i=at-32;i<at;i++)sum=(sum<<1)+Scramble[bytes[i]];
                    while(at<last){sum=(sum<<1)+Scramble[bytes[at++]];if(sum>>(32-EdgeBits)==0)break;}
                }
                yield return new ArraySegment<byte>(bytes,from,at-from);
                from=at;
            }
        }

        /// <summary>
        /// Makes the files to publish for one build, and gives the list back unsigned.
        /// build: folder with Minnow.exe. before: the list of the version published before it, or null. Pieces it has are not packed again.
        /// folder: where the packs go, such as .../v36. Its name must be the release's tag. most: largest pack, bytes. GitHub takes less than 2 GiB.
        /// </summary>
        public static UpdateList Make(string build,int version,string notes,UpdateList before,string folder,long most=1900000000)
        {
            if(before!=null && before.Version>=version)throw new InvalidOperationException($"Version {before.Version} is already published. The next number must be higher than that.");
            if(IsSecret(notes??""))throw new InvalidOperationException("There is a private key in the notes");
            var list=new UpdateList{Version=version,Notes=notes??""};
            var known=new Dictionary<string,int>();         // Hash of every piece so far, and its number.
            if(before!=null)
            {
                list.Packs.AddRange(before.Packs);
                foreach(var p in before.Pieces){known[Key(p.Hash)]=list.Pieces.Count;list.Pieces.Add(p);}
            }
            if(!File.Exists(Path.Combine(build,"Minnow.exe")))throw new FileNotFoundException("There is no Minnow.exe in "+build);
            Directory.CreateDirectory(folder);
            string tag=Path.GetFileName(Path.GetFullPath(folder).TrimEnd('/','\\'));
            FileStream pack=null;int packs=0;               // The pack being written, and how many there are.
            var paths=new List<string>();
            foreach(string path in Directory.GetFiles(build,"*",SearchOption.AllDirectories))
            {
                string name=path.Substring(build.Length).TrimStart('/','\\').Replace('\\','/'),top=name.Split('/')[0];
                // Unity puts notes for the developer beside the game, in folders with these words in their names.
                if(top.Contains("DontShip") || top.Contains("DoNotShip") || top==Updater.Work)continue;
                // Only small files, because the game's own libraries name the parts of a key as well.
                if(new FileInfo(path).Length<1<<16 && IsSecret(File.ReadAllText(path)))throw new InvalidOperationException("There is a private key in the build: "+name);
                paths.Add(Safe(name));
            }
            paths.Sort(StringComparer.Ordinal);             // The same order every time, so pieces that belong together lie together.
            try
            {
                using(var sha=SHA256.Create())foreach(string path in paths)
                {
                    var pieces=new List<int>();byte[] whole; // The file's own hash.
                    using(var file=File.OpenRead(Path.Combine(build,path)))whole=sha.ComputeHash(file);
                    using(var file=File.OpenRead(Path.Combine(build,path)))foreach(var part in Cut(file))
                    {
                        byte[] hash=sha.ComputeHash(part.Array,part.Offset,part.Count);
                        if(!known.TryGetValue(Key(hash),out int number))
                        {
                            var small=new MemoryStream();
                            using(var z=new DeflateStream(small,CompressionLevel.Optimal,true))z.Write(part.Array,part.Offset,part.Count);
                            if(pack==null || pack.Length+small.Length>most)
                            {
                                pack?.Dispose();
                                string name="Minnow-"+version+(packs++==0?"":"-"+packs)+".pack";
                                pack=new FileStream(Path.Combine(folder,name),FileMode.Create,FileAccess.Write);
                                list.Packs.Add(tag+"/"+name);
                            }
                            number=list.Pieces.Count;known[Key(hash)]=number;
                            list.Pieces.Add(new Piece{Hash=hash,Size=part.Count,Pack=list.Packs.Count-1,Packed=(int)small.Length,At=pack.Position});
                            small.WriteTo(pack);
                        }
                        pieces.Add(number);
                    }
                    list.Files.Add(new Item{Path=path,Hash=whole,Pieces=pieces.ToArray()});
                }
            }
            finally{pack?.Dispose();}
            list.Trim();
            return list;
        }
        // Drops pieces no file uses any more, so the list doesn't grow with every version. Packs stay, because their numbers count.
        void Trim()
        {
            var number=new Dictionary<int,int>();           // Old number of each piece in use, and its new one.
            var kept=new List<Piece>();
            foreach(var file in Files)for(int i=0;i<file.Pieces.Length;i++)
            {
                if(!number.TryGetValue(file.Pieces[i],out int to)){to=number[file.Pieces[i]]=kept.Count;kept.Add(Pieces[file.Pieces[i]]);}
                file.Pieces[i]=to;
            }
            Pieces.Clear();Pieces.AddRange(kept);
        }
    }
}

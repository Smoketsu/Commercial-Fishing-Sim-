using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Threading;
namespace Minnow
{
    public static partial class Scenarios
    {
        // Bytes that look like nothing in particular, the same for the same seed.
        static byte[] Noise(int seed,int count){var bytes=new byte[count];new Random(seed).NextBytes(bytes);return bytes;}
        static bool Throws<T>(Action act) where T:Exception {try{act();}catch(T){return true;}return false;}
        static (string secret,string open) UpdateKeys()     // A private and a public key.
        {
            string secret=UpdateList.NewKey(2048);return (secret,UpdateList.PublicHalf(secret,2048));
        }

        // A few bytes added near the start of a file change one or two pieces, not all that come after.
        static void UpdatePieces()
        {
            byte[] old=Noise(1,3000000),changed=old.Take(100000).Concat(new byte[]{1,2,3}).Concat(old.Skip(100000)).ToArray();
            List<string> Pieces(byte[] file)
            {
                var pieces=new List<string>();var again=new MemoryStream();
                using(var sha=SHA256.Create())foreach(var part in UpdateList.Cut(new MemoryStream(file)))
                {
                    Check(part.Count<=UpdateList.Most,"piece of "+part.Count);
                    again.Write(part.Array,part.Offset,part.Count);pieces.Add(UpdateList.Key(sha.ComputeHash(part.Array,part.Offset,part.Count)));
                }
                Check(again.ToArray().SequenceEqual(file),"the pieces are the file");
                Check(again.Length-(pieces.Count-1L)*UpdateList.Least>0,"small pieces");
                return pieces;
            }
            var before=Pieces(old);
            Check(before.Count>20 && Pieces(changed).Except(before).Count()<=2,"an insertion stays local");
            Check(Pieces(new byte[0]).Count==0 && Pieces(new byte[1]).Count==1 && Pieces(new byte[UpdateList.Most*20]).Count>=20,"empty, tiny and even files");
        }

        // A list that was changed, signed by somebody else, or that points outside the game's folder is refused.
        static void UpdateSignature()
        {
            var (secret,open)=UpdateKeys();
            byte[] Signed(string path)
            {
                var list=new UpdateList{Version=2,Notes="New"};
                list.Files.Add(new UpdateList.Item{Path=path,Pieces=new int[0]});return list.Sign(secret);
            }
            Check(Throws<CryptographicException>(()=>UpdateList.PublicHalf(secret)),"a weak key");
            Check(!open.Contains("<D>") && secret.Contains("<D>"),"the public half holds no secret");
            byte[] good=Signed("Minnow_Data/level0");
            var read=UpdateList.Open(good,open);
            Check(read.Version==2 && read.Notes=="New" && read.Files[0].Path=="Minnow_Data/level0","a good list");
            foreach(int at in new[]{0,3,4,100,good.Length-1})
            {
                var bad=(byte[])good.Clone();bad[at]^=1;
                Check(Throws<InvalidDataException>(()=>UpdateList.Open(bad,open)),"changed byte "+at);
            }
            Check(Throws<InvalidDataException>(()=>UpdateList.Open(new byte[0],open)),"an empty answer");
            Check(Throws<InvalidDataException>(()=>UpdateList.Open(good,UpdateKeys().open)),"another key");
            foreach(string path in new[]{"../x","a/../../x","/x","C:/x","a\\x","a//x","a/.. /x","","x."})
                Check(Throws<InvalidDataException>(()=>UpdateList.Open(Signed(path),open)),"path "+path);
        }

        // A small web server with the releases, as GitHub serves them.
        sealed class Releases : IDisposable
        {
            readonly HttpListener server=new HttpListener();
            public readonly string Site,Folder;             // Its address, and the folder with a folder for each release.
            public string Latest="";                        // Tag of the newest release.
            public long Sent;                               // Bytes of packs sent so far.
            public int Break;                               // How many of the next answers end half way.
            public Releases(string folder)
            {
                Folder=folder;
                var free=new System.Net.Sockets.TcpListener(IPAddress.Loopback,0);free.Start();
                Site="http://localhost:"+((IPEndPoint)free.LocalEndpoint).Port+"/";free.Stop();
                server.Prefixes.Add(Site);server.Start();
                new Thread(Serve){IsBackground=true}.Start();
            }
            void Serve()
            {
                while(true)
                {
                    HttpListenerContext call;
                    try{call=server.GetContext();}catch(Exception){return;} // Closed.
                    try
                    {
                        string path=call.Request.Url.AbsolutePath.TrimStart('/');
                        path=path.StartsWith("latest/download/")?Latest+path.Substring("latest/download".Length):path.Substring("download/".Length);
                        string file=Path.Combine(Folder,path);
                        if(Latest=="" || !File.Exists(file)){call.Response.StatusCode=404;call.Response.Close();continue;}
                        byte[] bytes=File.ReadAllBytes(file);
                        string range=call.Request.Headers["Range"]; // bytes=from-to
                        if(range!=null)
                        {
                            var ends=range.Substring(6).Split('-').Select(int.Parse).ToArray();
                            bytes=bytes.Skip(ends[0]).Take(ends[1]-ends[0]+1).ToArray();
                            call.Response.StatusCode=206;Interlocked.Add(ref Sent,bytes.Length);
                        }
                        call.Response.ContentLength64=bytes.Length;
                        if(range!=null && Break>0){Break--;call.Response.OutputStream.Write(bytes,0,bytes.Length/2);call.Response.OutputStream.Flush();call.Response.Abort();continue;}
                        call.Response.OutputStream.Write(bytes,0,bytes.Length);call.Response.Close();
                    }
                    catch(Exception){}                      // The game hung up.
                }
            }
            public void Dispose()=>server.Close();
        }
        static void WriteBuild(string folder,params (string path,byte[] bytes)[] files)
        {
            foreach(var (path,bytes) in files)
            {
                string file=Path.Combine(folder,path);Directory.CreateDirectory(Path.GetDirectoryName(file));File.WriteAllBytes(file,bytes);
            }
        }
        static bool SameBuild(string a,string b)
        {
            string[] Names(string folder)=>Directory.GetFiles(folder,"*",SearchOption.AllDirectories).Select(f=>f.Substring(folder.Length+1)).OrderBy(f=>f,StringComparer.Ordinal).ToArray();
            return Names(a).SequenceEqual(Names(b)) && Names(a).All(f=>File.ReadAllBytes(Path.Combine(a,f)).SequenceEqual(File.ReadAllBytes(Path.Combine(b,f))));
        }

        // From one version to the next over the network: only the difference is downloaded, and nothing wrong is ever put together.
        static void UpdateTrip()
        {
            string root=Path.Combine(Path.GetTempPath(),"MinnowUpdateTest-"+Guid.NewGuid().ToString("N"));
            var (secret,open)=UpdateKeys();
            string one=Path.Combine(root,"one"),two=Path.Combine(root,"two"),game=Path.Combine(root,"game"); // Two builds, and a player's copy of the first.
            byte[] big=Noise(2,4000000),late=big.Take(1000000).Concat(Noise(3,50000)).Concat(big.Skip(1000000)).ToArray();
            try
            {
                foreach(string folder in new[]{one,game})WriteBuild(folder,("Minnow.exe",Noise(4,5000)),("Minnow_Data/level0",big),("Minnow_Data/gone",Noise(5,300000)),("Minnow_Data/empty",new byte[0]));
                WriteBuild(one,("Minnow_BackUpThisFolder_ButDontShipItWithYourGame/x",Noise(6,1000)));
                WriteBuild(two,("Minnow.exe",Noise(7,5000)),("Minnow_Data/level0",late),("Minnow_Data/sub/new",Noise(8,20000)),("Minnow_Data/empty",new byte[0]));
                using(var web=new Releases(Path.Combine(root,"web")))
                {
                    void Publish(string build,int version,byte[] before)
                    {
                        string folder=Path.Combine(web.Folder,"v"+version);
                        var list=UpdateList.Make(build,version,"Notes "+version,before==null?null:UpdateList.Open(before,open),folder,3000000);
                        File.WriteAllBytes(Path.Combine(folder,UpdateList.Name),list.Sign(secret));
                    }
                    Updater New(int version=1,string key=null)=>new Updater(web.Site,game,version,key??open,_=>{});
                    string fresh=Path.Combine(game,Updater.Work,"new");

                    var player=New();player.Look().Wait();
                    Check(player.Now==Updater.Step.None,"nothing published");
                    Publish(one,1,null);web.Latest="v1";
                    var first=UpdateList.Open(Updater.Newest(web.Site),open);
                    Check(first.Packs.Count==2 && first.Files.Count==4,"two packs, without the developer's folder");
                    player=New();player.Look().Wait();Check(player.Now==Updater.Step.None,"already the newest");
                    Check(Throws<InvalidOperationException>(()=>Publish(two,1,Updater.Newest(web.Site))),"the same number twice");
                    Publish(two,2,Updater.Newest(web.Site));web.Latest="v2";

                    player=New(1,UpdateKeys().open);player.Look().Wait();
                    Check(player.Now==Updater.Step.None && player.NewVersion==0,"a list signed by somebody else");
                    player=New();player.Look().Wait();
                    Check(player.Now==Updater.Step.Found && player.NewVersion==2 && player.Notes=="Notes 2","version 2 found");
                    Check(player.Download>70000 && player.Download<500000,"only the difference: "+player.Download);
                    web.Break=1;                            // The connection breaks once.
                    player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Ready && SameBuild(two,fresh),"version 2 is whole: "+player.Problem);
                    Check(web.Sent<player.Download*2,"sent "+web.Sent);
                    var other=New();other.Look().Wait();
                    Check(other.Now==Updater.Step.Found && Directory.Exists(fresh),"another window leaves the update alone");
                    other.Fetch().Wait();
                    Check(other.Now==Updater.Step.Failed && other.Problem.Contains("another window"),"two windows at once");
                    player.Dispose();

                    // A file of the player's own copy was damaged, and another is gone.
                    using(var file=File.OpenWrite(Path.Combine(game,"Minnow_Data/level0"))){file.Position=2500000;file.WriteByte(1);file.WriteByte(2);}
                    player=New();player.Look().Wait();
                    Check(!Directory.Exists(Path.Combine(game,Updater.Work)),"the last update is cleared away");
                    player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Ready && SameBuild(two,fresh),"a damaged copy is mended: "+player.Problem);
                    player.Dispose();

                    // The last swap was cut short: what it had set aside stays until there is a whole new version again.
                    string work=Path.Combine(game,Updater.Work),aside=Path.Combine(work,"old","Minnow_Data");
                    void CutShort(string note){WriteBuild(work,("old/Minnow_Data/level0",Noise(9,100)),(note,new byte[0]));}
                    CutShort("started");
                    Check(!Updater.Swapping(game),"that script is gone");
                    player=New();player.Look().Wait();
                    Check(player.Now==Updater.Step.Found && Directory.Exists(aside) && !Directory.Exists(fresh),"the old files are kept");
                    CutShort("stuck");player=New();player.Look().Wait();
                    Check(player.Now==Updater.Step.Failed && player.Problem.Contains("not all") && Directory.Exists(aside),"kept when not all was put back");
                    player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Ready && !Directory.Exists(aside),"gone once the new version is whole: "+player.Problem);
                    // A script that holds the lock is swapping. Its folder is not to be touched.
                    player.Dispose();CutShort("started");
                    using(new FileStream(Path.Combine(work,"lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None))
                    {
                        Check(Updater.Swapping(game),"swapping");
                        player=New();player.Look().Wait();Check(Directory.Exists(aside) && Directory.Exists(fresh),"nothing goes during a swap");
                    }
                    CutShort("done");player=New();player.Look().Wait();Check(!Directory.Exists(work),"all is cleared after a good swap");

                    // The pack on the server is not what was signed.
                    string pack=Path.Combine(web.Folder,"v2","Minnow-2.pack");
                    byte[] bytes=File.ReadAllBytes(pack);bytes[bytes.Length/2]^=1;File.WriteAllBytes(pack,bytes);
                    player=New();player.Look().Wait();player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Failed && player.Problem.Contains("damaged"),"a wrong pack: "+player.Now);
                    bytes[bytes.Length/2]^=1;File.WriteAllBytes(pack,bytes);
                    player.Fetch().Wait();Check(player.Now==Updater.Step.Ready && SameBuild(two,fresh),"trying again works");
                    player.Dispose();

                    // The list of the player's version was never published, so everything is fetched.
                    Directory.Delete(Path.Combine(web.Folder,"v1"),true);
                    player=New();player.Look().Wait();
                    Check(player.Now==Updater.Step.Found && player.Download>4000000,"everything: "+player.Download);
                }
            }
            finally{try{Directory.Delete(root,true);}catch(Exception){}}
        }

        // The swap itself, with a real script and a small Windows program in place of the game. Only Windows can do it.
        static void UpdateSwap()
        {
            if(Path.DirectorySeparatorChar!='\\')return;
            string root=Path.Combine(Path.GetTempPath(),"Minnow [test] é "+Guid.NewGuid().ToString("N")); // Awkward on purpose.
            byte[] program=File.ReadAllBytes(Path.Combine(Environment.SystemDirectory,"hostname.exe")); // Ends at once.
            var (secret,open)=UpdateKeys();
            string two=Path.Combine(root,"two"),game=Path.Combine(root,"game"),work=Path.Combine(game,Updater.Work);
            try
            {
                foreach(bool busy in new[]{true,false})     // busy: another window has a file open the whole time.
                {
                    WriteBuild(game,("Minnow.exe",program),("Minnow_Data/level0",Noise(1,50000)),("Minnow_Data/gone",Noise(2,10)),("Mine.txt",Noise(3,10)));
                    WriteBuild(two,("Minnow.exe",program),("Minnow_Data/level0",Noise(4,50000)),("Added/x",Noise(5,10)));
                    using(var web=new Releases(Path.Combine(root,"web")))
                    {
                        string folder=Path.Combine(web.Folder,"v2");
                        File.WriteAllBytes(Path.Combine(Directory.CreateDirectory(folder).FullName,UpdateList.Name),UpdateList.Make(two,2,"",null,folder).Sign(secret));
                        web.Latest="v2";
                        var player=new Updater(web.Site,game,1,open,_=>{});
                        player.Look().Wait();player.Fetch().Wait();Check(player.Now==Updater.Step.Ready,"ready: "+player.Problem);
                        var gone=System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"hostname.exe")){UseShellExecute=false,CreateNoWindow=true});
                        int number=gone.Id;gone.WaitForExit(); // Stands for the game that has just quit.
                        using(var held=busy?File.OpenRead(Path.Combine(game,"Minnow_Data/level0")):null)
                        {
                            player.Install(number,2).Wait();Check(player.Now==Updater.Step.Leaving,"the script runs: "+player.Problem);
                            Check(!busy || Updater.Swapping(game),"a game opened now would quit");
                            string sign=busy?Path.Combine(work,"undone"):Path.Combine(game,"Minnow_Data","level0");
                            bool Over()=>busy?File.Exists(sign):File.Exists(sign) && File.ReadAllBytes(sign).SequenceEqual(Noise(4,50000));
                            for(int wait=0;!Over();wait++){Check(wait<300,"the swap took over 30 s");Thread.Sleep(100);}
                        }
                        Check(File.Exists(Path.Combine(game,"Mine.txt")),"the player's own file");
                        Check(File.Exists(Path.Combine(game,"Minnow_Data","gone"))==busy && Directory.Exists(Path.Combine(game,"Added"))!=busy,busy?"everything is put back":"the new version is in place");
                        Check(File.ReadAllBytes(Path.Combine(game,"Minnow_Data","level0")).SequenceEqual(Noise(busy?1:4,50000)),"the right version");
                        Thread.Sleep(1500);                 // The script starts the program, which must have ended before its folder goes.
                        player=new Updater(web.Site,game,busy?1:2,open,_=>{});player.Look().Wait();
                        Check(player.Now==(busy?Updater.Step.Failed:Updater.Step.None),"what the player hears next: "+player.Now);
                        if(busy){player.Fetch().Wait();Check(player.Now==Updater.Step.Ready,"trying again: "+player.Problem);player.Dispose();}
                    }
                    Directory.Delete(Path.Combine(root,"web"),true);
                    if(busy)Thread.Sleep(500);
                }
            }
            finally{try{Directory.Delete(root,true);}catch(Exception){}}
        }
    }
}

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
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
                list.Files.Add(new UpdateList.Item{Path=path,Hash=new byte[32],Pieces=new int[0]});return list.Sign(secret);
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
            foreach(string path in new[]{"../x","a/../../x","/x","C:/x","a\\x","a//x","a/.. /x","","x.","a\nb"})
                Check(Throws<InvalidDataException>(()=>UpdateList.Open(Signed(path),open)),"path "+path);
        }

        // A small web server with the releases, as GitHub serves them.
        sealed class Releases : IDisposable
        {
            readonly HttpListener server=new HttpListener();
            public readonly string Site,Folder;             // Its address, and the folder with a folder for each release.
            public string Latest="";                        // Tag of the newest release.
            public string Down="-";                         // Answers for a path that starts with this are errors.
            public long Sent;                               // Bytes of packs sent so far.
            public int Break;                               // How many of the next answers end half way.
            public Action Asked;                            // Happens once, at the next question.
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
                        Interlocked.Exchange(ref Asked,null)?.Invoke();
                        string path=call.Request.Url.AbsolutePath.TrimStart('/');
                        path=path.StartsWith("latest/download/")?Latest+path.Substring("latest/download".Length):path.Substring("download/".Length);
                        if(path.StartsWith(Down)){call.Response.StatusCode=503;call.Response.Close();continue;}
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
        // Makes a link to a folder.
        static void LinkTo(string link,string folder)
        {
            var make=Path.DirectorySeparatorChar=='\\'?new System.Diagnostics.ProcessStartInfo("cmd.exe",$"/c mklink /J \"{link.Replace('/','\\')}\" \"{folder.Replace('/','\\')}\""):new System.Diagnostics.ProcessStartInfo("ln",$"-s \"{folder}\" \"{link}\"");
            make.UseShellExecute=false;make.CreateNoWindow=true;
            using(var run=System.Diagnostics.Process.Start(make))run.WaitForExit();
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

                    Check(Updater.TimeLeft(1,.01f)<0 && Math.Abs(Updater.TimeLeft(25,.25f)-75)<.01,"the time left");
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

                    // What an update left behind is read-only, as in a folder of OneDrive.
                    foreach(string left in new[]{"Minnow_Data/level0","Minnow_Data",""})File.SetAttributes(Path.Combine(fresh,left),FileAttributes.ReadOnly);
                    player=New();player.Look().Wait();player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Ready && SameBuild(two,fresh),"read-only leftovers: "+player.Problem);
                    player.Dispose();
                    // Windows does not let the empty folder itself go.
                    string at=Directory.GetCurrentDirectory();
                    Directory.SetCurrentDirectory(fresh);
                    try{player=New();player.Look().Wait();player.Fetch().Wait();}
                    finally{Directory.SetCurrentDirectory(at);}
                    Check(player.Now==Updater.Step.Ready && SameBuild(two,fresh),"a folder that cannot be deleted: "+player.Problem);
                    player.Dispose();

                    // A script up to version 49 left a file of the player's in "old". It is saved before the old version goes, once the list of that version can be read.
                    string rest=Path.Combine(game,Updater.Work,"rest"),before=Path.Combine(game,Updater.Work,"old","Minnow_Data");
                    void Left(){if(Directory.Exists(fresh))Directory.Delete(fresh,true);WriteBuild(before,("level0",big),("mine",Noise(20,10)));File.WriteAllText(rest,"old");}
                    Left();Updater.Stamp(before,1,open);
                    web.Down="v1/";player=New();player.Look().Wait();web.Down="-";
                    Check(File.Exists(rest) && File.Exists(Path.Combine(before,"mine")),"nothing goes unchecked");
                    player=New();player.Look().Wait();
                    string Spare(string name)=>Path.Combine(game,name,"Minnow_Data");
                    Check(player.Now==Updater.Step.Found && !Directory.Exists(before) && !File.Exists(rest),"cleared after the check: "+player.Problem);
                    Check(File.ReadAllBytes(Path.Combine(Spare("Your files"),"mine")).SequenceEqual(Noise(20,10)) && !File.Exists(Path.Combine(Spare("Your files"),"level0")),"the player's file is saved, the game's is not");
                    // While the game asks for the list, another file of the player's arrives, as OneDrive could bring one.
                    void Clean()                            // Takes away what was saved so far.
                    {
                        foreach(string path in Directory.GetDirectories(game,"Your files*"))Directory.Delete(path,true);
                    }
                    Clean();Left();Updater.Stamp(before,1,open);
                    web.Asked=()=>WriteBuild(before,("late",Noise(22,10)));
                    player=New();player.Look().Wait();
                    Check(File.Exists(rest) && File.ReadAllBytes(Path.Combine(before,"late")).SequenceEqual(Noise(22,10)),"what was not checked stays, and the note too");
                    Check(!File.Exists(Path.Combine(before,"level0")) && File.Exists(Path.Combine(Spare("Your files"),"mine")),"what was checked is done");
                    player=New();player.Look().Wait();
                    Check(!Directory.Exists(before) && !File.Exists(rest) && File.ReadAllBytes(Path.Combine(Spare("Your files 2"),"late")).SequenceEqual(Noise(22,10)),"the next start saves it");
                    // Meanwhile somebody replaces the folder with a link to another one, which even has a file of the game's.
                    string outside=Path.Combine(root,"outside"),aside=Path.Combine(root,"aside");
                    WriteBuild(outside,("level0",big),("mine",Noise(20,10)));
                    Clean();Left();Updater.Stamp(before,1,open);
                    web.Asked=()=>{Directory.Move(before,aside);LinkTo(before,outside);};
                    player=New();player.Look().Wait();
                    Check((File.GetAttributes(before)&FileAttributes.ReparsePoint)!=0 && File.Exists(rest),"stopped at the link");
                    Check(File.Exists(Path.Combine(outside,"level0")) && File.Exists(Path.Combine(outside,"mine")) && !Directory.Exists(Path.Combine(game,"Your files")),"nothing goes through the link");
                    Directory.Delete(before);Directory.Delete(aside,true);
                    // While "new" is checked, a file arrives in "old", which was empty.
                    WriteBuild(Path.Combine(fresh,"Minnow_Data"),("level0",late));Updater.Stamp(Path.Combine(fresh,"Minnow_Data"),2,open);
                    web.Asked=()=>WriteBuild(before,("late",Noise(22,10)));
                    player=New();player.Look().Wait();
                    Check(!Directory.Exists(fresh) && File.Exists(rest) && File.Exists(Path.Combine(before,"late")),"the note stays for the other folder");
                    player=New();player.Look().Wait();player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Ready && !File.Exists(rest) && File.ReadAllBytes(Path.Combine(Spare("Your files 2"),"late")).SequenceEqual(Noise(22,10)),"saved at the next start, before the next download: "+player.Problem);
                    player.Dispose();
                    if(Path.DirectorySeparatorChar=='\\')   // While a file of the game's is checked, another program keeps trying to put one of the player's in its place.
                    {
                        string theirs=Path.Combine(root,"theirs"),target=Path.Combine(before,"level0"),ahead=Path.Combine(before,"empty"); // ahead: goes just before.
                        Clean();Left();WriteBuild(before,("empty",new byte[0]));Updater.Stamp(before,1,open);
                        File.WriteAllBytes(theirs,Noise(23,10));
                        var swap=new Thread(()=>
                        {
                            while(File.Exists(ahead))Thread.Yield();
                            while(File.Exists(target) && File.Exists(theirs))
                                try{File.Move(target,aside);File.Move(theirs,target);}catch(Exception e) when(e is IOException || e is UnauthorizedAccessException){}
                        }){IsBackground=true};
                        web.Asked=()=>swap.Start();
                        player=New();player.Look().Wait();
                        Check(swap.Join(30000),"the other program ends");
                        player=New();player.Look().Wait();
                        Check(!File.Exists(rest) && Directory.GetFiles(root,"*",SearchOption.AllDirectories).Any(f=>new FileInfo(f).Length==10 && File.ReadAllBytes(f).SequenceEqual(Noise(23,10))),"a file put in place of a checked one is not lost");
                    }
                    Clean();WriteBuild(Spare("Your files"),("mine",Noise(20,10)));
                    // The number in the folder is that of another version, whose list has files of the same names. The note says "new", but was cut off.
                    string undone=Path.Combine(fresh,"Minnow_Data");
                    WriteBuild(undone,("level0",late),("sub/new",Noise(21,10)));
                    Updater.Stamp(undone,2,open);File.WriteAllText(rest,"n");
                    if(Path.DirectorySeparatorChar=='\\')   // Another program keeps everybody from looking into it at first.
                        using(var held=CreateFileW(undone,0x80000000,0,IntPtr.Zero,3,0x02000000,IntPtr.Zero)) // Read, shared with nobody, an existing folder.
                        {
                            Check(!held.IsInvalid && Throws<IOException>(()=>Directory.GetFiles(undone)),"the folder is shut");
                            player=New();player.Look().Wait();
                            Check(player.Now==Updater.Step.Found && File.Exists(rest) && Directory.Exists(undone),"a folder that cannot be read stays: "+player.Now);
                            player.Fetch().Wait();
                            Check(player.Now==Updater.Step.Failed && File.Exists(rest) && Directory.Exists(undone),"also when asked to download: "+player.Problem);
                        }
                    player=New();player.Look().Wait();
                    Check(!Directory.Exists(undone) && !File.Exists(rest) && File.ReadAllBytes(Path.Combine(Spare("Your files 2"),"sub","new")).SequenceEqual(Noise(21,10)) && !File.Exists(Path.Combine(Spare("Your files 2"),"level0")),"a name on the list is not enough");
                    Left();                                 // Nothing tells which version this was, so all of it is kept.
                    player=New();player.Look().Wait();
                    Check(!Directory.Exists(before) && File.Exists(Path.Combine(Spare("Your files 3"),"mine")) && File.Exists(Path.Combine(Spare("Your files 3"),"level0")),"an unknown version is kept whole");

                    // A file of the player's own copy was damaged, and another is gone.
                    using(var file=File.OpenWrite(Path.Combine(game,"Minnow_Data/level0"))){file.Position=2500000;file.WriteByte(1);file.WriteByte(2);}
                    player=New();player.Look().Wait();
                    string work=Path.Combine(game,Updater.Work),old=Path.Combine(work,"old","Minnow_Data","level0");
                    Check(Directory.GetDirectories(work).Length==0 && !File.Exists(Path.Combine(work,"parts")),"the last update is cleared away");
                    player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Ready && SameBuild(two,fresh),"a damaged copy is mended: "+player.Problem);
                    player.Dispose();

                    // A swap was cut short. The old files may be the only ones, so they stay until it is finished.
                    WriteBuild(work,("old/Minnow_Data/level0",Noise(9,100)),("plan",new byte[0]));
                    player=New();player.Look().Wait();
                    Check(player.Now==Updater.Step.Failed && player.Problem.Contains(Updater.Repair),"told how to finish the swap");
                    player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Failed && File.Exists(old),"kept while a swap is open");
                    File.Delete(Path.Combine(work,"plan"));
                    using(new FileStream(Path.Combine(work,"swap"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None))
                    {
                        Check(Updater.Swapping(game),"swapping");
                        player=New();player.Look().Wait();player.Fetch().Wait();
                        Check(player.Now==Updater.Step.Failed && File.Exists(old),"nothing goes while the script runs");
                    }
                    player=New();player.Look().Wait();
                    Check(!Updater.Swapping(game) && player.Now==Updater.Step.Found && !File.Exists(old),"cleared once the swap is over");

                    // Somebody else's folder with the same name is left alone.
                    Directory.Delete(work,true);WriteBuild(work,("old/mine",new byte[1]));
                    player=New();player.Look().Wait();player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Failed && player.Problem.Contains("did not make") && File.Exists(Path.Combine(work,"old","mine")),"a folder of the player's own");
                    Directory.Delete(work,true);

                    // A private key never gets into a version.
                    WriteBuild(two,("Minnow_Data/key.txt",System.Text.Encoding.UTF8.GetBytes(secret)));
                    Check(Throws<InvalidOperationException>(()=>UpdateList.Make(two,3,"",null,Path.Combine(root,"no"))),"a key in the build");
                    File.Delete(Path.Combine(two,"Minnow_Data","key.txt"));
                    Check(Throws<InvalidOperationException>(()=>UpdateList.Make(two,3,secret,null,Path.Combine(root,"no"))),"a key in the notes");
                    Check(Throws<InvalidOperationException>(()=>Updater.Stamp(two,3,secret)),"a key in the stamp");

                    // The pack on the server is not what was signed.
                    string pack=Path.Combine(web.Folder,"v2","Minnow-2.pack");
                    byte[] bytes=File.ReadAllBytes(pack);bytes[bytes.Length/2]^=1;File.WriteAllBytes(pack,bytes);
                    player=New();player.Look().Wait();player.Fetch().Wait();
                    Check(player.Now==Updater.Step.Failed && player.Problem.Contains("damaged"),"a wrong pack: "+player.Now);
                    bytes[bytes.Length/2]^=1;File.WriteAllBytes(pack,bytes);
                    player.Fetch().Wait();Check(player.Now==Updater.Step.Ready && SameBuild(two,fresh),"trying again works");
                    player.Dispose();

                    // The list of the player's version is damaged, that of another version, or is not there. Then nothing tells the player's own files from the game's, so there is no update.
                    string own=Path.Combine(web.Folder,"v1",UpdateList.Name);
                    foreach(byte[] there in new[]{Noise(10,1000),UpdateList.Make(one,5,"",null,Path.Combine(root,"five")).Sign(secret),null})
                    {
                        if(there!=null)File.WriteAllBytes(own,there);else File.Delete(own);
                        player=New();player.Look().Wait();
                        Check(player.Now==Updater.Step.Failed && player.Problem.Contains("whole game"),"no list, no update: "+player.Now);
                        player.Fetch().Wait();Check(player.Now==Updater.Step.Failed,"nor when asked again: "+player.Now);
                    }
                    web.Down="v1/";player=New();player.Look().Wait();
                    Check(player.Now==Updater.Step.None,"a server in trouble: nothing is offered this time");
                    File.WriteAllBytes(Path.Combine(web.Folder,"v2",UpdateList.Name),new byte[(64<<20)+1]);
                    Check(Throws<InvalidDataException>(()=>Updater.Newest(web.Site)),"a list without end");
                }
            }
            finally{try{Directory.Delete(root,true);}catch(Exception){}}
        }

        // Puts a mark on a Windows folder that is neither a link nor one of OneDrive, or takes it off.
        [DllImport("kernel32",CharSet=CharSet.Unicode,SetLastError=true)] static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFileW(string path,uint access,uint share,IntPtr security,uint how,uint flags,IntPtr template);
        [DllImport("kernel32",SetLastError=true)] static extern bool DeviceIoControl(Microsoft.Win32.SafeHandles.SafeFileHandle file,uint order,byte[] give,int given,IntPtr take,int taken,out int got,IntPtr later);
        static void Odd(string folder,bool on)
        {
            byte[] mark=BitConverter.GetBytes(0x10004D4Eu).Concat(new byte[]{(byte)(on?4:0),0,0,0}).Concat(new Guid("6f0c1f0e-3a52-4c1e-9d0b-4d696e6e6f77").ToByteArray()).Concat(new byte[on?4:0]).ToArray(); // Tag, length, owner and 4 bytes of data.
            using(var file=CreateFileW(folder,0x40000000,7,IntPtr.Zero,3,0x02200000,IntPtr.Zero)) // Write, shared with all, an existing folder itself.
                Check(!file.IsInvalid && DeviceIoControl(file,on?0x900A4u:0x900ACu,mark,mark.Length,IntPtr.Zero,0,out _,IntPtr.Zero),"marking a folder: "+Marshal.GetLastWin32Error());
        }

        // Makes folders real cloud folders, with the part of Windows that OneDrive uses. The sizes and numbers are those of cfapi.h.
        [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)] struct CloudName{public int Size;public string Name,Version;public IntPtr Root;public int RootSize;public IntPtr File;public int FileSize;public Guid Id;}
        [StructLayout(LayoutKind.Sequential)] struct CloudRules{public int Size;public short Hydration,HydrationMore,Population,PopulationMore;public int InSync,HardLink,Placeholders;}
        [DllImport("cldapi",CharSet=CharSet.Unicode)] static extern int CfRegisterSyncRoot(string path,ref CloudName name,ref CloudRules rules,int flags);
        [DllImport("cldapi",CharSet=CharSet.Unicode)] static extern int CfUnregisterSyncRoot(string path);
        [DllImport("cldapi")] static extern int CfConvertToPlaceholder(Microsoft.Win32.SafeHandles.SafeFileHandle file,byte[] id,int size,int flags,IntPtr usn,IntPtr later);
        static void Cloud(string root)
        {
            var name=new CloudName{Size=Marshal.SizeOf<CloudName>(),Name="MinnowTest",Version="1",Id=Guid.NewGuid()};
            var rules=new CloudRules{Size=Marshal.SizeOf<CloudRules>(),Hydration=2,Population=3,Placeholders=7}; // Everything is on this PC, and every program may change it.
            int wrong=CfRegisterSyncRoot(root,ref name,ref rules,6);
            Check(wrong==0,"a cloud folder: "+wrong.ToString("x"));
            foreach(string path in Directory.GetFileSystemEntries(root,"*",SearchOption.AllDirectories))
                using(var file=CreateFileW(path,0x40000000,7,IntPtr.Zero,3,0x02200000,IntPtr.Zero))
                {
                    if(file.IsInvalid)continue;             // The updater's lock.
                    wrong=CfConvertToPlaceholder(file,new byte[]{1,2,3,4},4,1,IntPtr.Zero,IntPtr.Zero);
                    Check(wrong==0,"into the cloud: "+path+" "+wrong.ToString("x"));
                }
        }

        // The swap itself, with the real script and a small Windows program in place of the game. Needs the PowerShell of Windows.
        // It is also stopped before every single move, as a power cut would, and must then finish from there. And files vanish or change under it.
        static void UpdateSwap()
        {
            if(!File.Exists(Path.Combine(Environment.SystemDirectory,"WindowsPowerShell","v1.0","powershell.exe")))return;
            string root=Path.Combine(Path.GetTempPath(),"Minnow [test] é "+Guid.NewGuid().ToString("N")); // Awkward on purpose.
            string small=Path.Combine(Environment.SystemDirectory,"hostname.exe"); // Ends at once.
            byte[] program=File.ReadAllBytes(small);
            var (secret,open)=UpdateKeys();
            string one=Path.Combine(root,"one"),two=Path.Combine(root,"two");
            System.Diagnostics.Process Start(string file,string words="")=>System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(file,words){UseShellExecute=false,CreateNoWindow=true});
            try
            {
                WriteBuild(one,("Minnow.exe",program.Concat(new byte[]{1}).ToArray()),("Minnow_Data/level0",Noise(1,50000)),("Minnow_Data/gone",Noise(2,10)),("Dropped.dll",Noise(3,10)));
                WriteBuild(two,("Minnow_Data/new",Noise(8,10)));
                Updater.Stamp(Path.Combine(one,"Minnow_Data"),1,open);Updater.Stamp(Path.Combine(two,"Minnow_Data"),2,open);
                WriteBuild(two,("Minnow.exe",program.Concat(new byte[]{2}).ToArray()),("Minnow_Data/level0",Noise(4,50000)),("Added/x",Noise(5,10)));
                using(var web=new Releases(Path.Combine(root,"web")))
                {
                    foreach(int number in new[]{1,2})
                    {
                        string folder=Path.Combine(web.Folder,"v"+number);
                        File.WriteAllBytes(Path.Combine(Directory.CreateDirectory(folder).FullName,UpdateList.Name),UpdateList.Make(number==1?one:two,number,"",null,folder).Sign(secret));
                    }
                    web.Latest="v2";
                    // Stands for the game that has just quit. It stays open here, or Windows could give its number to one of the scripts.
                    using var ended=Start(small);
                    int gone=ended.Id;ended.WaitForExit();

                    // busy: another window has a file open. When busy the 6th move fails, and moves 7 to 11 put everything back.
                    // Otherwise there are 8 moves. Cut 9 is before the check that follows, and cut 10 between the two files that then go to "Your files".
                    // The second one goes to "Your files 2" then, because a folder that is there already could hold something in its way.
                    // cut: the move before which the power fails, or 0.
                    // lose: what goes wrong before the script starts or goes on, with | between: "level0" is changed, the old version's "gone" lies there again,
                    // something else lies in the place of the player's "mine", "late" is new,
                    // "odd" marks the old version's data as something Windows does not know. "parent" replaces a folder of the player's in it with a link to another folder.
                    // "later" does that to the folder "old", while a move waits. "named" puts one where a file of the old version was.
                    // "closed" keeps the script from looking into the old version's data when it goes on. That is before the 10th move.
                    // "cloud" makes the game's folder one like in OneDrive. With "refused" the script also fails to ask Windows to hide that.
                    // "link" replaces the folder "old" with a link to another folder, others vanish. With "old" goes the last of the player's own files.
                    const string Fresh=Updater.Work+"/new/",Old=Updater.Work+"/old/",Mine="Minnow_Data/Mods/mine",Late="Minnow_Data/late",Level="Minnow_Data/level0",Gone="Minnow_Data/gone";
                    foreach(var (busy,cut,lose) in new[]{(false,0,""),(true,0,""),(false,0,Fresh+"Minnow.exe"),(false,0,Fresh+Level),(false,5,Fresh+"Minnow.exe"),(false,9,Level),
                            (false,6,Old+"Minnow.exe"),(false,6,Old+"Minnow.exe|"+Fresh+Level),(false,8,Old+"Minnow_Data|Minnow_Data/gone|"+Level),(false,9,"Minnow_Data/gone"),
                            (false,8,Mine),(false,8,Mine+"|"+Level),(false,6,Late),(false,10,Updater.Work+"/old"),(false,10,Level),(false,10,"link"),(false,8,"parent"),(false,10,"named"),(true,0,"later")}
                        .Concat(Path.DirectorySeparatorChar=='\\'?new[]{(false,9,"odd"),(false,10,"odd"),(false,10,"closed"),(false,0,"cloud"),(false,0,"cloud|refused"),(false,3,"cloud|refused")}:new (bool,int,string)[0]).Concat(Enumerable.Range(1,10).Select(i=>(false,i,""))).Concat(Enumerable.Range(7,5).Select(i=>(true,i,""))))
                    {
                        string game=Path.Combine(root,$"game {busy} {cut} {lose.Length}"),work=Path.Combine(game,Updater.Work),name=$"busy {busy}, cut {cut}, lose {lose}: ";
                        string repair=Path.Combine(game,Updater.Repair),plan=Path.Combine(work,"plan");
                        // The player's own files. The new version needs the places of the last two: one for a folder, and one for a file.
                        var own=new (string path,byte[] bytes)[]{("Mine.txt",Noise(6,10)),("Minnow_Data/Mods/mine",Noise(7,10)),("Added",Noise(9,10)),("Minnow_Data/new",Noise(10,10))};
                        Microsoft.Win32.SafeHandles.SafeFileHandle shut=null;
                        void Lose()
                        {
                            foreach(string file in lose.Split(new[]{'|'},StringSplitOptions.RemoveEmptyEntries))
                                if(file=="refused")continue;
                                else if(file=="odd")Odd(Path.Combine(work,"old","Minnow_Data"),true);
                                else if(file=="cloud")
                                {
                                    Cloud(game);
                                    using(var look=Start(Path.Combine(Environment.SystemDirectory,"WindowsPowerShell","v1.0","powershell.exe"),$"-NoProfile -Command \"exit ([int][IO.File]::GetAttributes('{work}') -band 1024)\""))
                                    {
                                        look.WaitForExit();Check(look.ExitCode==1024,name+"PowerShell sees something odd: "+look.ExitCode);
                                    }
                                }
                                else if(file=="closed")shut=CreateFileW(Path.Combine(work,"old","Minnow_Data"),0x80000000,0,IntPtr.Zero,3,0x02000000,IntPtr.Zero); // As in UpdateTrip.
                                else if(file=="link" || file=="parent" || file=="later" || file=="named")
                                {
                                    string at=Path.Combine(work,file=="parent"?"old/Minnow_Data/Mods":file=="named"?"old/Minnow_Data/level0":"old");
                                    WriteBuild(game+" other",("x",Noise(15,10)),("mine",Noise(16,10)));
                                    string link=game+" link";  // Made elsewhere first, so that the folder is gone for a moment only. A waiting script would make it again.
                                    LinkTo(link,game+" other");
                                    if(file=="link")Directory.Delete(at,true);else if(file=="named")File.Delete(at);else Directory.Move(at,game+" aside");
                                    Directory.Move(link,at);
                                    Check(File.Exists(Path.Combine(at,"x")),name+"the link");
                                }
                                else if(file==Late)WriteBuild(game,(file,Noise(13,10)),("Your files",Noise(14,10))); // And a plain file has the folder's name.
                                else if(file.EndsWith("level0"))WriteBuild(game,(file,Noise(11,50000))); // The same length, other bytes.
                                else if(file==Mine)WriteBuild(game,(file,Noise(12,10)));
                                else if(file.EndsWith("gone"))File.Copy(Path.Combine(one,file),Path.Combine(game,file));
                                else if(Directory.Exists(Path.Combine(game,file)))Directory.Delete(Path.Combine(game,file),true);
                                else File.Delete(Path.Combine(game,file));
                        }
                        void Wait(){for(int wait=0;Updater.Swapping(game);wait++){Check(wait<300,name+"the swap took over 30 s");Thread.Sleep(100);}}
                        void Is(string build)               // The game is this build and the player's own files, and nothing else.
                        {
                            string should=game+" should";
                            foreach(string file in Directory.GetFiles(build,"*",SearchOption.AllDirectories))WriteBuild(should,(file.Substring(build.Length+1),File.ReadAllBytes(file)));
                            string spare=lose==Late?"Your files 2/":"Your files/";
                            WriteBuild(should,own.Take(lose.EndsWith("/old") || lose=="link"?3:4).Select((o,i)=>((build==two && (i>1 || o.path==lose)?!busy && cut==10 && i==3?"Your files 2/":spare:"")+o.path,o.bytes)).ToArray());
                            if(lose.Contains(Mine))WriteBuild(should,((build==one?spare:"")+Mine,Noise(12,10)));
                            if(lose==Level && cut==10)WriteBuild(should,(Level,Noise(11,50000))); // Damaged after it was checked. That is no longer the script's business.
                            if(lose=="link")Check(File.Exists(Path.Combine(game+" other","x")),name+"what a link leads to is left alone");
                            if(lose==Gone)WriteBuild(should,(Gone,Noise(2,10))); // It stays, because the script never deletes a file of the game itself.
                            if(lose==Late)WriteBuild(should,(spare+Late,Noise(13,10)),("Your files",Noise(14,10)));
                            string[] Names(string folder)=>Directory.GetFiles(folder,"*",SearchOption.AllDirectories).Select(f=>f.Substring(folder.Length+1)).Where(f=>!f.StartsWith(Updater.Work)).OrderBy(f=>f,StringComparer.Ordinal).ToArray();
                            Check(Names(game).SequenceEqual(Names(should)),name+"files: "+string.Join(", ",Names(game)));
                            Check(Names(should).All(f=>File.ReadAllBytes(Path.Combine(game,f)).SequenceEqual(File.ReadAllBytes(Path.Combine(should,f)))),name+"contents");
                        }
                        foreach(string file in Directory.GetFiles(one,"*",SearchOption.AllDirectories))WriteBuild(game,(file.Substring(one.Length+1),File.ReadAllBytes(file)));
                        WriteBuild(game,own);
                        var player=new Updater(web.Site,game,1,open,_=>{});
                        player.Look().Wait();player.Fetch().Wait();Check(player.Now==Updater.Step.Ready,name+"ready: "+player.Problem);
                        bool later=lose=="later",refused=lose=="cloud|refused";
                        if(cut==0 && !later)Lose();
                        using(var held=busy?File.OpenRead(Path.Combine(game,"Minnow_Data/level0")):null)
                        {
                            player.Install(gone,later?20:2,refused && cut==0?99:cut).Wait();Check(player.Now==Updater.Step.Leaving,name+"the script runs: "+player.Problem);
                            if(later)                       // The 5th move is done, and the 6th one waits for the open file.
                            {
                                for(int wait=0;!File.Exists(Path.Combine(game,"Minnow.exe")) || File.Exists(Path.Combine(game,Fresh+"Minnow.exe"));wait++){Check(wait<300,name+"the 5th move");Thread.Sleep(100);}
                                Lose();
                            }
                            Check(!busy || cut>0 || Updater.Swapping(game),name+"a game opened now would quit");
                            Wait();
                        }
                        player.Dispose();
                        Check(File.Exists(plan)==(cut>0 || later) && File.Exists(repair)==(cut>0 || later),name+"the repair file is there only while it is needed. "+(File.Exists(Path.Combine(work,"undone"))?File.ReadAllText(Path.Combine(work,"undone")):""));
                        if(later)                           // Neither forward nor back through the link. Once the folder is there again, it goes on.
                        {
                            Check(Directory.GetFileSystemEntries(game+" other").Length==2,name+"nothing went through the link");
                            Directory.Delete(Path.Combine(work,"old"));Directory.Move(game+" aside",Path.Combine(work,"old"));
                            Check(Updater.Resume(game,gone,1),name+"goes on once it is right");
                        }
                        if(cut>0)Lose();
                        if(lose==Mine+"|"+Level)            // The power fails again, after the undo and before its 8th move, which saves the player's file.
                        {
                            using(var script=Start(Path.Combine(Environment.SystemDirectory,"WindowsPowerShell","v1.0","powershell.exe"),$"-NoProfile -ExecutionPolicy Bypass -File \"{Path.Combine(work,"swap.ps1")}\" -Patience 2 -Cut 8"))script.WaitForExit();
                            Check(File.Exists(plan) && File.ReadAllText(Path.Combine(work,"rest"))=="new" && File.Exists(Path.Combine(game,Fresh+Mine)),name+"stopped after the undo");
                        }
                        if(cut==2)                          // A plan that was cut off is not finished, and not forgotten either.
                        {
                            string[] lines=File.ReadAllLines(plan);
                            foreach(var bad in new[]{new string[0],lines.Take(lines.Length-1),new[]{lines[0],"end 1"},lines.Where((line,i)=>i!=lines.Length/2),lines.Select(line=>line.EndsWith("level0")?line.Replace("file","fike"):line)})
                            {
                                File.WriteAllLines(plan,bad);
                                Check(!Updater.Resume(game,gone) && File.Exists(plan) && File.Exists(repair),name+"a damaged plan");
                            }
                            File.WriteAllLines(plan,lines);
                            using(new FileStream(Path.Combine(work,"swap"),FileMode.Open,FileAccess.ReadWrite,FileShare.None))
                                Check(Updater.Resume(game,gone),name+"a second window closes while the first one's script is at work");
                        }
                        if(cut==1 && Path.DirectorySeparatorChar=='\\')
                            using(var cmd=System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("cmd.exe","/c \"\""+repair+"\"\""){UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true}))
                            {
                                string wrong=cmd.StandardError.ReadToEnd();cmd.WaitForExit();
                                Check(wrong=="",name+"the repair file says: "+wrong);
                            }
                        else if(refused && cut>0)Start(Path.Combine(Environment.SystemDirectory,"WindowsPowerShell","v1.0","powershell.exe"),$"-NoProfile -ExecutionPolicy Bypass -File \"{Path.Combine(work,"swap.ps1")}\" -Patience 1 -Cut 99").WaitForExit();
                        else if(cut>0)Check(Updater.Resume(game,gone,1),name+"goes on");
                        Wait();
                        if(shut!=null)                      // The new version is whole, so it may open. The game saves the last file when it can.
                        {
                            Check(!shut.IsInvalid && !File.Exists(plan) && File.Exists(Path.Combine(work,"rest")) && File.Exists(Path.Combine(work,"old","Minnow_Data","new")),name+"the note stays");
                            shut.Dispose();Thread.Sleep(1500);
                            player=new Updater(web.Site,game,2,open,_=>{});player.Look().Wait();
                            Check(player.Now==Updater.Step.None,name+"the game checks: "+player.Now);
                        }
                        if(refused)
                        {
                            if(cut>0)                       // Some moves are done, so it waits with the plan until PowerShell can ask again.
                            {
                                Check(File.Exists(plan) && File.Exists(repair),name+"stopped with the plan");
                                Check(Updater.Resume(game,gone,1),name+"goes on once it is right");Wait();
                            }
                            else Check(File.Exists(Path.Combine(work,"undone")) && File.ReadAllText(Path.Combine(work,"undone")).Contains("not an ordinary folder"),name+"why nothing moved");
                        }
                        if(lose.Contains("/old/") && lose.Contains("|"))              // The new version is damaged and a file of the old one is gone. That must not count as done.
                        {
                            Check(File.Exists(plan) && File.Exists(repair),name+"not forgotten");continue;
                        }
                        if(lose=="odd" && cut==9)           // Neither forward nor back without going through it. So the plan waits until that is put right.
                        {
                            Check(File.Exists(plan) && File.Exists(repair),name+"stopped with the plan");
                            Odd(Path.Combine(work,"old","Minnow_Data"),false);
                            Check(Updater.Resume(game,gone,1),name+"goes on once it is right");Wait();
                        }
                        Check(!File.Exists(plan) && !File.Exists(repair),name+"finished");
                        if(lose=="parent")                  // The last move would go through the link, so the old version comes back, with the link as it is.
                        {
                            Check(File.Exists(Path.Combine(game+" other","mine")) && Updater.ReadStamp(Path.Combine(game,"Minnow_Data"),out int now,out _) && now==1 && (File.GetAttributes(Path.Combine(game,"Minnow_Data","Mods"))&FileAttributes.ReparsePoint)!=0,name+"what the link leads to is left alone");
                            continue;
                        }
                        if(lose=="odd" && cut==10)          // It goes to the player's files as one thing.
                        {
                            string kept=Path.Combine(game,"Your files 2","Minnow_Data");Odd(kept,false);
                            Check(File.ReadAllBytes(Path.Combine(kept,"new")).SequenceEqual(own[3].bytes),name+"kept whole");continue;
                        }
                        Check(!File.Exists(Path.Combine(work,"rest")),name+"nothing left to check");
                        if(lose=="named")                   // It goes to the player's files as one thing, although a file of the game had that name.
                        {
                            Check((File.GetAttributes(Path.Combine(game,"Your files 2","Minnow_Data","level0"))&FileAttributes.ReparsePoint)!=0 && File.Exists(Path.Combine(game+" other","x")),name+"kept whole");continue;
                        }
                        bool back=busy && cut==0 && !later || refused && cut==0 || lose.Contains("/new/") || lose.Contains(Level) && cut<10; // Everything was put back. A swap that was cut short goes forward instead.
                        Is(back?one:two);
                        if(lose.StartsWith("cloud")){Thread.Sleep(1500);Check(CfUnregisterSyncRoot(game)==0,name+"back from the cloud");}
                        if(cut>0 && !back)continue;
                        Thread.Sleep(1500);                 // The script starts the program, which must have ended before its folder goes.
                        player=new Updater(web.Site,game,back?1:2,open,_=>{});player.Look().Wait();
                        Check(player.Now==(back?Updater.Step.Failed:Updater.Step.None),name+"what the player hears next: "+player.Now);
                        Check(!Directory.Exists(Path.Combine(work,"old")),name+"the old version goes once the game has started");
                        if(back){player.Fetch().Wait();Check(player.Now==Updater.Step.Ready,"trying again: "+player.Problem);player.Dispose();}
                    }
                }
            }
            finally{try{Directory.Delete(root,true);}catch(Exception){}}
        }
    }
}

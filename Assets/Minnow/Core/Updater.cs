using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace Minnow
{
    /// <summary>
    /// Looks for a newer version of the game, fetches the pieces this copy lacks, builds the new version beside the old one and swaps
    /// the two while the game is closed. All slow work runs in the background, and only the public members are for other threads.
    /// It knows nothing of Unity, so it is tested without it. Guide: Docs/Updates.md.
    /// </summary>
    public sealed class Updater : IDisposable
    {
        /// <summary>
        /// Looking: asking for the newest version. None: this is it, or nobody answered. Found: there is a newer one. Fetching: downloading.
        /// Building: putting the files together. Ready: waits for a restart. Starting: the swap script is being started. Leaving: the game must quit now. Failed: see Problem.
        /// </summary>
        public enum Step { Looking,None,Found,Fetching,Building,Ready,Starting,Leaving,Failed }
        /// <summary>Folder beside Minnow.exe for everything the updater needs for a while.</summary>
        public const string Work="MinnowUpdate";
        /// <summary>Where the versions are published. The page a person can open, too.</summary>
        public const string Site="https://github.com/Smoketsu/Commercial-Fishing-Sim-/releases/";
        const int Tries=3;                                  // How often a download is tried before giving up.
        const long Run=16<<20,Gap=128<<10;                  // Most bytes to ask for at once, and unneeded ones worth fetching to save a request.
        const int Silence=30;                               // Seconds without a byte before a download counts as stuck.
        static readonly HttpClient web=new HttpClient{Timeout=TimeSpan.FromSeconds(Silence)};

        readonly string site,folder,work,key;               // Address of the releases, folder of the game, the work folder, and the public key.
        readonly int version;                               // Of this copy.
        readonly Action<string> log;
        volatile Step now=Step.Looking;
        volatile string problem="";
        volatile bool stop;                                 // The player cancelled.
        long done,total;                                    // Bytes of the current step, and of all of it.
        UpdateList next;                                    // The newer version.
        List<int> missing;                                  // Numbers of its pieces this copy lacks, in the order they lie in the packs.
        Dictionary<string,(string path,long at)> here=new Dictionary<string,(string,long)>(); // Where this copy has each piece, by its hash.
        readonly Dictionary<string,long> got=new Dictionary<string,long>(); // Place in the parts file of each piece fetched.
        FileStream hold;                                    // Kept open while this window updates, so another window of the game cannot.

        public Step Now=>now;
        /// <summary>Why it failed, in words for the player.</summary>
        public string Problem=>problem;
        public int NewVersion=>next?.Version??0;
        public string Notes=>next?.Notes??"";
        /// <summary>Bytes to download.</summary>
        public long Download {get;private set;}
        /// <summary>How far the current step is, 0 to 1.</summary>
        public float Share {get{long all=Interlocked.Read(ref total);return all>0?Math.Min(1,(float)Interlocked.Read(ref done)/all):0;}}

        /// <summary>site: address of the releases, ending in a slash. folder: where Minnow.exe is. key: the public key, as RSA XML. log: takes notes for the player log, on any thread.</summary>
        public Updater(string site,string folder,int version,string key,Action<string> log)
        {
            this.site=site;this.folder=folder;this.version=version;this.key=key;this.log=log;work=Path.Combine(folder,Work);
        }

        const string StampName="Update.txt";                // In Minnow_Data. Its first line is the version, the rest the public key.
        /// <summary>Marks a finished build as a version that updates itself. data: its Minnow_Data folder. key: the public key, as RSA XML.</summary>
        public static void Stamp(string data,int version,string key)=>File.WriteAllText(Path.Combine(data,StampName),version+"\n"+key);
        /// <summary>Takes such a mark off, so that a test build in the same folder never updates itself.</summary>
        public static void Unstamp(string data)=>File.Delete(Path.Combine(data,StampName));
        /// <summary>Reads the mark. False when the build has none.</summary>
        public static bool ReadStamp(string data,out int version,out string key)
        {
            version=0;key="";
            string path=Path.Combine(data,StampName);
            if(!File.Exists(path))return false;
            var parts=File.ReadAllText(path).Split(new[]{'\n'},2);
            if(parts.Length<2 || !int.TryParse(parts[0].Trim(),out version) || version<1)return false;
            key=parts[1];return true;
        }

        /// <summary>Asks for the newest version. A game that is offline just goes on without.</summary>
        public Task Look()
        {
            now=Step.Looking;
            return Task.Run(()=>
            {
                try
                {
                    if(!Tidy())return;
                    byte[] file=Get(site+"latest/download/"+UpdateList.Name);
                    var list=file==null?null:UpdateList.Open(file,key);
                    if(list==null || list.Version<=version){now=Step.None;return;}
                    next=list;Compare();now=Step.Found;
                }
                catch(Exception e){log("No update: "+e);now=Step.None;}
            });
        }
        // Clears away the last update. False when that one failed, which the player should hear first.
        bool Tidy()
        {
            if(!Directory.Exists(work))return true;
            if(!Lock())return true;                         // Another window is updating.
            try
            {
                string old=Path.Combine(work,"old");        // The version before. It may be the only whole one, so it goes only when the script noted that all went well.
                string undone=Path.Combine(work,"undone"),stuck=Path.Combine(work,"stuck"),words=null; // The script's other two notes, each with its reason.
                object why=null;
                if(File.Exists(undone)){words="Some files were in use, so nothing was changed. Close every window of the game and try again.";why=File.ReadAllText(undone);}
                else if(File.Exists(stuck)){words="Some files were in use, and not all could be put back. Close every other window of the game and try again.";why=File.ReadAllText(stuck);}
                bool keep=!File.Exists(Path.Combine(work,"done")) && Directory.Exists(old) && Directory.EnumerateFileSystemEntries(old).Any();
                foreach(string folder in Directory.GetDirectories(work))if(folder!=old || !keep)Directory.Delete(folder,true);
                foreach(string file in Directory.GetFiles(work))if(Path.GetFileName(file)!="lock")File.Delete(file);
                Unlock();                                   // Its own file can only go now.
                if(!keep)Directory.Delete(work,true);
                if(words==null)return true;
                Fail(words,"The swap failed: "+why);return false;
            }
            catch(Exception e) when(e is IOException || e is UnauthorizedAccessException){log("Could not clear "+work+": "+e.Message);return true;}
            finally{Unlock();}
        }
        /// <summary>
        /// True while the script swaps the files of the game in this folder. A game opened then must quit at once, or it would hold on to files
        /// that have to move. The script opens the game when it is done.
        /// </summary>
        public static bool Swapping(string folder)
        {
            string work=Path.Combine(folder,Work),held=Path.Combine(work,"lock");
            if(!File.Exists(Path.Combine(work,"started")) || !File.Exists(held))return false;
            try{new FileStream(held,FileMode.Open,FileAccess.ReadWrite,FileShare.None).Dispose();return false;} // Nobody holds it, so that script is long gone.
            catch(IOException){return true;}
        }
        void Fail(string words,object why){log(words+" "+why);problem=words;now=Step.Failed;}
        bool Lock()
        {
            if(hold!=null)return true;
            try{hold=new FileStream(Path.Combine(work,"lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);return true;}
            catch(IOException){return false;}
        }
        void Unlock(){hold?.Dispose();hold=null;}
        /// <summary>Stops the work and lets another window of the game update.</summary>
        public void Dispose(){stop=true;Unlock();}

        // Works out which pieces to fetch, from the published list of the version this copy is. Without that list it is all of them.
        void Compare()
        {
            here.Clear();
            byte[] file=null;
            try{file=Get(site+"download/v"+version+"/"+UpdateList.Name);}catch(Exception e){log("The list of this version could not be fetched: "+e.Message);}
            if(file!=null)
            {
                var mine=UpdateList.Open(file,key);
                foreach(var item in mine.Files)
                {
                    long at=0;
                    foreach(int number in item.Pieces){var p=mine.Pieces[number];here[UpdateList.Key(p.Hash)]=(item.Path,at);at+=p.Size;}
                }
            }
            missing=Enumerable.Range(0,next.Pieces.Count).Where(i=>!here.ContainsKey(UpdateList.Key(next.Pieces[i].Hash)))
                .OrderBy(i=>next.Pieces[i].Pack).ThenBy(i=>next.Pieces[i].At).ToList();
            Download=missing.Sum(i=>(long)next.Pieces[i].Packed);
        }

        /// <summary>Downloads and builds the new version. It ends in Ready, Found when cancelled, or Failed. Pieces fetched before are not fetched again.</summary>
        public Task Fetch()
        {
            if(now!=Step.Found && now!=Step.Failed)return Task.CompletedTask;
            stop=false;Count(Download);now=Step.Fetching;
            return Task.Run(()=>
            {
                try
                {
                    if(next==null){Look().Wait();if(now!=Step.Found)return;Count(Download);now=Step.Fetching;} // After a failed swap nothing is known yet.
                    Prepare();
                    using(var parts=new FileStream(Path.Combine(work,"parts"),got.Count>0?FileMode.Open:FileMode.Create,FileAccess.ReadWrite))
                    {
                        FetchMissing(parts);
                        Count(next.Files.Sum(f=>f.Pieces.Sum(i=>(long)next.Pieces[i].Size)));now=Step.Building;
                        Build(parts);
                    }
                    Empty("old");                           // Only now is there a whole new version to replace whatever was kept there.
                    now=Step.Ready;
                }
                catch(OperationCanceledException){Unlock();now=Step.Found;}
                catch(UnauthorizedAccessException e){Unlock();Fail("The game may not write in its own folder. Move that folder to Documents or another drive.",e);}
                catch(HttpRequestException e){Unlock();Fail("The download stopped. Check the internet connection.",e);}
                catch(InvalidDataException e){Unlock();Fail("The download was damaged. Try again later.",e);}
                catch(Exception e){Unlock();Fail("The update did not work: "+e.Message,e);}
            });
        }
        /// <summary>Stops a download or a build. What was fetched is kept until the game closes.</summary>
        public void Cancel(){stop=true;}
        void Count(long all){Interlocked.Exchange(ref done,0);Interlocked.Exchange(ref total,all);}
        void Watch(){if(stop)throw new OperationCanceledException();}

        void Prepare()
        {
            Directory.CreateDirectory(work);
            if(!Lock())throw new IOException("another window of the game is updating.");
            foreach(string note in new[]{"started","done","undone","stuck"})File.Delete(Path.Combine(work,note)); // Of an earlier swap.
            Empty("new");
            if(!File.Exists(Path.Combine(work,"parts")))got.Clear();
            long need=next.Files.Sum(f=>f.Pieces.Sum(i=>(long)next.Pieces[i].Size))+missing.Sum(i=>(long)next.Pieces[i].Size),free=long.MaxValue;
            try{free=new DriveInfo(Path.GetPathRoot(Path.GetFullPath(folder))).AvailableFreeSpace;}
            catch(ArgumentException){}                      // A folder on the network has no drive to ask.
            if(free<need)throw new IOException($"it needs {need/1e9:0.0} GB free on this drive, and there is {free/1e9:0.0} GB.");
        }

        // Makes an empty folder in the work folder. name: new or old.
        void Empty(string name)
        {
            string path=Path.Combine(work,name);
            if(Directory.Exists(path))Directory.Delete(path,true);
            Directory.CreateDirectory(path);
        }

        // Fetches every missing piece, many at a time where they lie side by side.
        void FetchMissing(FileStream parts)
        {
            for(int i=0;i<missing.Count;)
            {
                var first=next.Pieces[missing[i]];int to=i+1;long end=first.At+first.Packed; // One request: pieces i up to to, ending at byte end.
                for(;to<missing.Count;to++)
                {
                    var p=next.Pieces[missing[to]];
                    if(p.Pack!=first.Pack || p.At-end>Gap || p.At+p.Packed-first.At>Run)break;
                    end=p.At+p.Packed;
                }
                FetchTries(missing.GetRange(i,to-i),parts);i=to;
            }
        }
        // One request, asked again after a pause when it breaks. run: numbers of pieces from the same pack, in order.
        void FetchTries(List<int> run,FileStream parts)
        {
            for(int attempt=1;;attempt++)
            {
                try{FetchRun(run,parts);return;}
                catch(Exception e) when(!(e is OperationCanceledException) && !(e is UnauthorizedAccessException) && attempt<Tries)
                {
                    log($"Download attempt {attempt} failed: {e.Message}");
                    for(int wait=0;wait<attempt*10;wait++){Watch();Thread.Sleep(100);}
                }
            }
        }
        // Every piece is checked against the signed list before it is kept.
        void FetchRun(List<int> run,FileStream parts)
        {
            run=run.Where(i=>!got.ContainsKey(UpdateList.Key(next.Pieces[i].Hash))).ToList(); // A second attempt goes on where the first one ended.
            if(run.Count==0)return;
            Watch();
            var last=next.Pieces[run[run.Count-1]];long at=next.Pieces[run[0]].At; // at: the byte of the pack that comes next.
            var ask=new HttpRequestMessage(HttpMethod.Get,site+"download/"+next.Packs[last.Pack]);
            ask.Headers.Range=new RangeHeaderValue(at,last.At+last.Packed-1);
            using(var answer=Send(ask))
            {
                if(answer.StatusCode!=HttpStatusCode.PartialContent)throw new HttpRequestException("The server answered "+(int)answer.StatusCode+" for "+next.Packs[last.Pack]);
                // Closing the answer from outside is the one sure way to end a read that waits for bytes that never come.
                using(var clock=new Timer(_=>answer.Dispose(),null,Silence*1000,Timeout.Infinite))
                using(var stream=answer.Content.ReadAsStreamAsync().GetAwaiter().GetResult())
                using(var sha=SHA256.Create())
                {
                    var packed=new byte[2*UpdateList.Most];
                    void Read(int count)                    // Fills the start of packed.
                    {
                        for(int have=0;have<count;)
                        {
                            Watch();
                            int n;
                            try{n=stream.Read(packed,have,count-have);}
                            catch(Exception e) when(!(e is OperationCanceledException)){throw new HttpRequestException("The connection broke",e);}
                            if(n==0)throw new HttpRequestException("The connection ended early");
                            have+=n;clock.Change(Silence*1000,Timeout.Infinite);
                        }
                    }
                    foreach(int number in run)
                    {
                        var p=next.Pieces[number];
                        for(;at<p.At;){int skip=(int)Math.Min(p.At-at,packed.Length);Read(skip);at+=skip;}
                        Read(p.Packed);at+=p.Packed;
                        var bytes=new byte[p.Size];int size=0;
                        using(var z=new DeflateStream(new MemoryStream(packed,0,p.Packed),CompressionMode.Decompress))
                            for(int n;size<p.Size && (n=z.Read(bytes,size,p.Size-size))>0;)size+=n;
                        if(size!=p.Size || !Same(sha.ComputeHash(bytes),p.Hash))throw new InvalidDataException("Piece "+number+" of "+next.Packs[p.Pack]+" is not what the list says");
                        long place=parts.Seek(0,SeekOrigin.End);
                        parts.Write(bytes,0,size);got[UpdateList.Key(p.Hash)]=place;
                        Interlocked.Add(ref done,p.Packed);
                    }
                }
            }
        }
        // Puts every file of the new version together. A piece whose bytes in this copy are not what they should be is fetched after all.
        void Build(FileStream parts)
        {
            string fresh=Path.Combine(work,"new"),open=null; // open: the file of this copy that source reads.
            FileStream source=null;
            var bytes=new byte[UpdateList.Most];
            try
            {
                using(var sha=SHA256.Create())foreach(var item in next.Files)
                {
                    string path=Path.Combine(fresh,item.Path);
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    using(var file=new FileStream(path,FileMode.CreateNew,FileAccess.Write))foreach(int number in item.Pieces)
                    {
                        Watch();
                        var p=next.Pieces[number];string hash=UpdateList.Key(p.Hash);
                        bool Take(FileStream from,long at)  // Reads the piece, and tells whether it is the right one.
                        {
                            from.Position=at;
                            for(int have=0;have<p.Size;){int n=from.Read(bytes,have,p.Size-have);if(n==0)return false;have+=n;}
                            return Same(sha.ComputeHash(bytes,0,p.Size),p.Hash);
                        }
                        bool right=false;
                        if(!got.ContainsKey(hash) && here.TryGetValue(hash,out var mine))
                        {
                            try
                            {
                                if(open!=mine.path){source?.Dispose();source=null;open=null;source=new FileStream(Path.Combine(folder,mine.path),FileMode.Open,FileAccess.Read,FileShare.ReadWrite);open=mine.path;}
                                right=Take(source,mine.at);
                            }
                            catch(IOException e){log("Fetching a piece of "+mine.path+" again: "+e.Message);} // The file is gone or cannot be read.
                        }
                        if(!right)
                        {
                            if(!got.ContainsKey(hash))FetchTries(new List<int>{number},parts);
                            if(!Take(parts,got[hash])){got.Clear();throw new InvalidDataException("A downloaded piece changed on the disk");}
                        }
                        file.Write(bytes,0,p.Size);
                        Interlocked.Add(ref done,p.Size);
                    }
                }
            }
            finally{source?.Dispose();}
        }
        static bool Same(byte[] a,byte[] b){for(int i=0;i<32;i++)if(a[i]!=b[i])return false;return true;}

        // The contents behind an address, or null when there is nothing there.
        static byte[] Get(string address)
        {
            using(var answer=Send(new HttpRequestMessage(HttpMethod.Get,address)))
            {
                if(answer.StatusCode==HttpStatusCode.NotFound)return null;
                answer.EnsureSuccessStatusCode();
                using(var clock=new Timer(_=>answer.Dispose(),null,Silence*2000,Timeout.Infinite)) // Lists are a few MB at most.
                    return answer.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult();
            }
        }
        /// <summary>The newest published list as it was sent, or null when nothing is published. For the tool that makes the next one.</summary>
        public static byte[] Newest(string site)=>Get(site+"latest/download/"+UpdateList.Name);
        static HttpResponseMessage Send(HttpRequestMessage ask)
        {
            try{return web.SendAsync(ask,HttpCompletionOption.ResponseHeadersRead).GetAwaiter().GetResult();}
            catch(OperationCanceledException e){throw new HttpRequestException("No answer from "+ask.RequestUri.Host,e);} // How HttpClient reports its own timeout.
        }

        /// <summary>
        /// Starts the script that swaps the versions once the game has closed. It ends in Leaving, and then the game must quit, or in Failed.
        /// game: number of the process to wait for. patience: how often the script tries to move a file that is in use, half a second apart.
        /// </summary>
        public Task Install(int game,int patience=60)
        {
            if(now!=Step.Ready)return Task.CompletedTask;
            now=Step.Starting;
            return Task.Run(()=>
            {
                try
                {
                    string script=Path.Combine(work,"swap.ps1"),started=Path.Combine(work,"started");
                    File.WriteAllText(script,Swap);File.Delete(started);
                    Unlock();                               // The script takes it over before it says that it has started.
                    // Windows has this version of PowerShell built in. It must not keep a folder of the game as its own.
                    var start=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"WindowsPowerShell","v1.0","powershell.exe"),
                        $"-NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"{script}\" -Game {game} -Patience {patience}")
                        {UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Environment.SystemDirectory};
                    using(Process.Start(start))
                    for(int wait=0;!File.Exists(started);wait++)
                    {
                        if(wait==200)throw new IOException("The script did not start"); // After 20 seconds.
                        Thread.Sleep(100);
                    }
                    now=Step.Leaving;
                }
                catch(Exception e){Fail("Windows did not let the update start. Download the whole game instead.",e);}
            });
        }
        // Moves whole folders, never single files, so there are only a few steps to undo when one fails. The folder with the game's data
        // comes last, because it holds the version number: a swap cut short by a power failure is then offered again.
        // It holds the lock until it is done, and leaves one note: done, undone when everything was put back, or stuck when that failed too.
        const string Swap=@"param([int]$Game,[int]$Patience)
$ErrorActionPreference='Stop'
$work=$PSScriptRoot
$root=Split-Path -Parent $work
$lock=$null
for($try=0;$try -lt 50 -and !$lock;$try++){try{$lock=[IO.File]::Open(""$work\lock"",'OpenOrCreate','ReadWrite','None')}catch{Start-Sleep -Milliseconds 100}}
if(!$lock -or ![IO.File]::Exists(""$work\new\Minnow.exe"")){exit}
[IO.File]::WriteAllText(""$work\started"",'')
try{Wait-Process -Id $Game -Timeout 120}catch{}
if(Get-Process -Id $Game -ErrorAction SilentlyContinue)
{
    [IO.File]::WriteAllText(""$work\undone"",'The game did not close')
    $lock.Dispose()
    exit
}
function Move-Soon($from,$to)
{
    for($try=1;;$try++)
    {
        try{[IO.Directory]::Move($from,$to);return}
        catch{if($try -ge $Patience){throw};Start-Sleep -Milliseconds 500}
    }
}
$moved=New-Object Collections.ArrayList
$note='done'
$why=''
try
{
    $names=[IO.Directory]::GetFileSystemEntries(""$work\new"")|ForEach-Object{[IO.Path]::GetFileName($_)}|Sort-Object {$_ -like '*_Data'},{$_}
    foreach($name in $names)
    {
        $here=[IO.Path]::Combine($root,$name)
        if([IO.File]::Exists($here) -or [IO.Directory]::Exists($here))
        {
            Move-Soon $here ""$work\old\$name""
            [void]$moved.Add(@(""$work\old\$name"",$here))
        }
        Move-Soon ""$work\new\$name"" $here
        [void]$moved.Add(@($here,""$work\new\$name""))
    }
}
catch
{
    $note='undone'
    $why=$_.Exception.Message
    for($i=$moved.Count-1;$i -ge 0;$i--){try{Move-Soon $moved[$i][0] $moved[$i][1]}catch{$note='stuck';$why+="" Not put back: ""+$moved[$i][1]}}
}
[IO.File]::WriteAllText(""$work\$note"",$why)
$lock.Dispose()
$start=New-Object Diagnostics.ProcessStartInfo ([IO.Path]::Combine($root,'Minnow.exe'))
$start.WorkingDirectory=$root
[void][Diagnostics.Process]::Start($start)
";
    }
}

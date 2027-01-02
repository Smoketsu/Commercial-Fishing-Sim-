using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Runtime.InteropServices;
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
        /// <summary>Folder beside Minnow.exe for everything the updater needs. The folder itself, its mark and its two locks stay.</summary>
        public const string Work="MinnowUpdate";
        /// <summary>Where the versions are published. The page a person can open, too.</summary>
        public const string Site="https://github.com/Smoketsu/Commercial-Fishing-Sim-/releases/";
        /// <summary>File beside Minnow.exe while the versions are swapped. A power cut can leave a game that does not start, and this finishes the swap without it.</summary>
        public const string Repair="Repair Minnow.cmd";
        const string Mark="About this folder.txt";          // Shows that the updater made the folder, so it may delete what is in it.
        const int Largest=64<<20;                           // Of a list, bytes. A real one has a few MB.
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
        HashSet<string> mine;                               // Every file of the version this copy is.
        FileStream hold;                                    // The file "lock", kept open while this window updates, so another window of the game cannot.

        public Step Now=>now;
        /// <summary>Why it failed, in words for the player.</summary>
        public string Problem=>problem;
        public int NewVersion=>next?.Version??0;
        public string Notes=>next?.Notes??"";
        /// <summary>Bytes to download.</summary>
        public long Download {get;private set;}
        /// <summary>How far the current step is, 0 to 1.</summary>
        public float Share {get{long all=Interlocked.Read(ref total);return all>0?Math.Min(1,(float)Interlocked.Read(ref done)/all):0;}}

        readonly Stopwatch clock=new Stopwatch();           // Since the current step began.
        /// <summary>Seconds the current step still takes if it goes on like this, or -1 while it is too early to tell.</summary>
        public double Left=>TimeLeft(clock.Elapsed.TotalSeconds,Share);
        /// <summary>The same for a step that has run for some seconds and got as far as share, 0 to 1.</summary>
        public static double TimeLeft(double seconds,float share)=>share<.05f?-1:seconds*(1-share)/share;

        /// <summary>site: address of the releases, ending in a slash. folder: where Minnow.exe is. key: the public key, as RSA XML. log: takes notes for the player log, on any thread.</summary>
        public Updater(string site,string folder,int version,string key,Action<string> log)
        {
            this.site=site;this.folder=folder;this.version=version;this.key=key;this.log=log;work=Path.Combine(folder,Work);
        }

        const string StampName="Update.txt";                // In Minnow_Data. Its first line is the version, the rest the public key.
        /// <summary>Marks a finished build as a version that updates itself. data: its Minnow_Data folder. key: the public key, as RSA XML.</summary>
        public static void Stamp(string data,int version,string key)
        {
            if(UpdateList.IsSecret(key))throw new InvalidOperationException("That is the private key. A build gets the public one.");
            File.WriteAllText(Path.Combine(data,StampName),version+"\n"+key);
        }
        /// <summary>Reads the mark. False when the build has none.</summary>
        public static bool ReadStamp(string data,out int version,out string key)
        {
            version=0;key="";
            string path=Path.Combine(data,StampName);
            if(!File.Exists(path))return false;
            string text;
            try{text=File.ReadAllText(path);}
            catch(Exception e) when(e is IOException || e is UnauthorizedAccessException){return false;} // Such a game still opens, without updates.
            var parts=text.Split(new[]{'\n'},2);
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
                    next=list;if(Compare())now=Step.Found;
                }
                catch(Exception e){log("No update: "+e);now=Step.None;}
            });
        }
        // Clears away the last update. False when that one failed, which the player should hear first.
        bool Tidy()
        {
            if(!Directory.Exists(work))return true;
            try
            {
                if(!Owned(work))throw new IOException("It is not a folder of the updater");
                if(!Lock())return true;                     // Another window is updating.
                if(There(Path.Combine(work,"plan"))){Fail(CutShort,"The plan is still there");return false;}
                string undone=Path.Combine(work,"undone");  // The script leaves its reason here when it put everything back.
                string why=File.Exists(undone)?File.ReadAllText(undone):null;
                // Without a plan every swap is over, and this game has started. So nobody needs the version before any more.
                if(!Rescue())foreach(string path in Directory.GetDirectories(work))Clear(path);
                File.Delete(Path.Combine(folder,Repair));   // Without a plan it does nothing.
                foreach(string path in Directory.GetFiles(work))if(!Stays(Path.GetFileName(path))){if(!Link(path))Free(path);File.Delete(path);}
                if(why==null)return true;
                Fail("The update could not be finished, so nothing was changed. Close every window of the game and try again. If the game is in a OneDrive folder, move it to Downloads first.","The swap was undone: "+why);return false;
            }
            catch(Exception e) when(e is IOException || e is UnauthorizedAccessException || e is HttpRequestException){log("Could not clear "+work+": "+e.Message);return true;}
            finally{Unlock();}
        }
        const string CutShort="The last update was cut short. Close the game and open \""+Repair+"\" in its folder.";
        static bool Stays(string name)=>name==Mark || name=="lock" || name=="swap";
        // Whether the work folder is the updater's own. A link could lead to somebody else's files.
        static bool Owned(string work)=>!Link(work) && File.Exists(Path.Combine(work,Mark));
        // Folders in OneDrive carry the same flag as links, but lead nowhere else. 1 tells Windows to hide that flag from this program, for cloud folders only.
        [DllImport("ntdll")] static extern sbyte RtlSetProcessPlaceholderCompatibilityMode(sbyte mode);
        static Updater()
        {
            try{RtlSetProcessPlaceholderCompatibilityMode(1);}
            catch(Exception e) when(e is DllNotFoundException || e is EntryPointNotFoundException){} // Not Windows, or one from before such folders.
        }
        // Whether anything is there. Unlike File.Exists and Directory.Exists it does not say no when Windows refuses to tell. It throws then.
        static bool There(string path)
        {
            try{File.GetAttributes(path);return true;}
            catch(Exception e) when(e is FileNotFoundException || e is DirectoryNotFoundException){return false;}
        }
        static bool Link(string path)=>(File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0;
        // Deletes a folder. A link in it goes, but never what it leads to. files: false when there should be only empty folders in it. It throws when there is more.
        static void Remove(string path,bool files=true)
        {
            if(!Link(path))
            {
                Free(path);
                foreach(string inside in Directory.GetDirectories(path))Remove(inside,files);
                if(files)foreach(string file in Directory.GetFiles(path)){if(!Link(file))Free(file);File.Delete(file);}
            }
            else if(!files)throw new IOException(path+" is new");
            Directory.Delete(path);
        }
        // Windows refuses to delete anything marked read-only. Folders get that mark without the player's doing, for example in OneDrive, and keep it when they are moved.
        static void Free(string path)
        {
            var marks=File.GetAttributes(path);
            if((marks&FileAttributes.ReadOnly)!=0)File.SetAttributes(path,marks&~FileAttributes.ReadOnly);
        }
        // Saves the player's own files out of what the last swap put aside, before that is deleted. The script does it too and then deletes its note "rest".
        // The note is still there when the script could not tell what a folder is, and after every script up to version 49, which could miss files in OneDrive.
        // It says which folder that is, but both are checked, in case it was cut off. Throws when it cannot tell either, and then nothing more may be deleted.
        // It deletes only what it has checked itself. What came since stays, and the note too, so the next start checks that. True when there was a note.
        bool Rescue()
        {
            string note=Path.Combine(work,"rest");
            if(!There(note))return false;
            var places=new[]{Path.Combine(work,"old"),Path.Combine(work,"new")};
            foreach(string place in places)
            {
                if(!There(place))continue;
                if(Link(place))throw new IOException(place+" is a link");
                string data=Path.Combine(place,"Minnow_Data"),stamp=Path.Combine(data,StampName);
                var files=Walk(place).OrderBy(f=>f==stamp).ToList(); // The number of the version goes last, so that a check that was cut short can go on.
                var ours=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase); // Path and fingerprint of the game's files in that version. Empty when it is not known, and then everything is kept.
                if(There(data) && !Link(data) && There(stamp) && !Link(stamp) && ReadStamp(data,out int number,out _))
                    try{foreach(var item in Published(number).Files)ours[item.Path]=Text(item.Hash);}
                    catch(InvalidDataException e){log("No list of version "+number+": "+e.Message);}
                string spare=Path.Combine(folder,"Your files"); // A new folder each time, so that nothing can be in the way.
                for(int n=2;There(spare);n++)spare=Path.Combine(folder,"Your files "+n);
                foreach(string file in files)
                {
                    string inside=file.Substring(place.Length+1),to=Path.Combine(spare,inside);
                    // The name alone is not enough, because the number of the version could be damaged and name another one.
                    if(ours.TryGetValue(inside.Replace('\\','/'),out string hash) && !Link(file) && Drop(file,hash))continue;
                    Way(file);
                    Directory.CreateDirectory(Path.GetDirectoryName(to));
                    if(Directory.Exists(file))Directory.Move(file,to);else File.Move(file,to); // A link to a folder moves as it is.
                }
                Clear(place,false);
            }
            foreach(string place in places)                 // Something can come into the first one while the second one is checked.
                if(There(place) && Directory.EnumerateFileSystemEntries(place).Any())throw new IOException("Something new is in "+place);
            Free(note);File.Delete(note);
            return true;
        }
        // Throws when a folder on the way from the game's folder to a file is a link by now.
        void Way(string file)
        {
            for(string up=Path.GetDirectoryName(file);up.Length>folder.Length;up=Path.GetDirectoryName(up))if(Link(up))throw new IOException(up+" is a link");
        }
        // Deletes a file if its contents have this fingerprint, and tells whether they had. While it is open here, Windows lets nobody change, move or replace it,
        // or move a folder it is in. So what goes is what was checked.
        bool Drop(string file,string hash)
        {
            bool windows=Path.DirectorySeparatorChar=='\\'; // Only the tests run elsewhere.
            using(var held=windows?CreateFileW(file,0x80010000,1,IntPtr.Zero,3,0,IntPtr.Zero):null) // To read and delete, others may only read, an existing file.
            {
                if(windows && held.IsInvalid)throw new IOException("Windows does not open "+file+": "+Marshal.GetLastWin32Error());
                using(var from=windows?new FileStream(held,FileAccess.Read):File.OpenRead(file))
                {
                    Way(file);
                    if(Hash(from)!=hash)return false;
                    Free(file);
                    byte gone=1;
                    if(!windows)File.Delete(file);
                    else if(!SetFileInformationByHandle(held,4,ref gone,1))throw new IOException("Windows does not delete "+file+": "+Marshal.GetLastWin32Error()); // 4: whether it goes when it is closed.
                }
            }
            return true;
        }
        [DllImport("kernel32",CharSet=CharSet.Unicode,SetLastError=true)] static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFileW(string path,uint access,uint share,IntPtr security,uint how,uint flags,IntPtr template);
        [DllImport("kernel32",SetLastError=true)] static extern bool SetFileInformationByHandle(Microsoft.Win32.SafeHandles.SafeFileHandle file,int kind,ref byte value,int size);
        // The same as Remove for a folder in the work folder. If Windows keeps the folder itself although it is empty, that does no harm.
        static void Clear(string path,bool files=true)
        {
            try{Remove(path,files);}
            catch(Exception e) when((e is IOException || e is UnauthorizedAccessException) && !Link(path) && !Directory.EnumerateFileSystemEntries(path).Any()){}
        }
        // Every file in a folder, and every link to a folder without following it.
        static IEnumerable<string> Walk(string folder)
        {
            foreach(string file in Directory.GetFiles(folder))yield return file;
            foreach(string inside in Directory.GetDirectories(folder))
                if(Link(inside))yield return inside;else foreach(string file in Walk(inside))yield return file;
        }
        // Writes a file and waits until it is on the disk itself, so that it is still there after a power cut.
        static void WriteThrough(string path,string text)
        {
            using(var file=new FileStream(path,FileMode.Create,FileAccess.Write))
            {
                byte[] bytes=new System.Text.UTF8Encoding(false).GetBytes(text);
                file.Write(bytes,0,bytes.Length);file.Flush(true);
            }
        }

        /// <summary>
        /// True while the script swaps the files of the game in this folder. A game opened then must quit at once, or it would hold on to files
        /// that have to move. The script opens the game when it is done.
        /// </summary>
        public static bool Swapping(string folder)=>Held(Path.Combine(folder,Work,"swap"));
        static bool Held(string file)
        {
            if(!File.Exists(file))return false;
            try{new FileStream(file,FileMode.Open,FileAccess.ReadWrite,FileShare.None).Dispose();return false;}
            catch(IOException){return true;}
            catch(UnauthorizedAccessException){return false;} // A game that may not write here cannot be told. It must still open.
        }
        /// <summary>
        /// Goes on with a swap that a power cut stopped. True when the script is running, and then the game must quit.
        /// folder: where Minnow.exe is. game: number of the process to wait for. patience: see Install.
        /// </summary>
        public static bool Resume(string folder,int game,int patience=60)
        {
            string work=Path.Combine(folder,Work);
            if(!File.Exists(Path.Combine(work,"plan")) || !Owned(work))return false;
            // A script or a plan could have been changed since. So the script is written again, and it refuses paths that leave the folder.
            try{WriteThrough(Path.Combine(work,"swap.ps1"),Swap);Launch(work,Guid.NewGuid().ToString("N"),$"-Game {game} -Patience {patience}");return true;}
            // Another window may have been faster. Its script is at work, or done and about to open the game. Otherwise the main menu names the repair file.
            catch(Exception){return Swapping(folder) || !File.Exists(Path.Combine(work,"plan"));}
        }
        void Fail(string words,object why){log(words+" "+why);problem=words;now=Step.Failed;}
        bool Lock()
        {
            if(hold!=null)return true;
            try{hold=new FileStream(Path.Combine(work,"lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);}
            catch(IOException){return false;}
            // The script takes its own lock, "swap", while this one is still held. So there is no moment between the two when another window gets in.
            if(!Swapping(folder))return true;
            Unlock();return false;
        }
        void Unlock(){hold?.Dispose();hold=null;}
        /// <summary>Stops the work and lets another window of the game update.</summary>
        public void Dispose(){stop=true;Unlock();}

        // The published list of a version.
        UpdateList Published(int number)
        {
            byte[] file=Get(site+"download/v"+number+"/"+UpdateList.Name);
            if(file==null)throw new InvalidDataException("It is not published");
            var list=UpdateList.Open(file,key);
            if(list.Version!=number)throw new InvalidDataException("It is the list of version "+list.Version);
            return list;
        }

        // Works out which pieces to fetch, from the published list of the version this copy is. False when that list is missing or wrong.
        // Without it nobody could tell the player's own files from the game's.
        bool Compare()
        {
            UpdateList list;                                // Of the version this copy is.
            try{list=Published(version);}
            catch(InvalidDataException e)
            {
                next=null;Fail("This version cannot update itself. Download the whole game again, into a new folder.","The list of this version cannot be used: "+e.Message);
                return false;
            }
            here.Clear();
            foreach(var item in list.Files)
            {
                long at=0;
                foreach(int number in item.Pieces){var p=list.Pieces[number];here[UpdateList.Key(p.Hash)]=(item.Path,at);at+=p.Size;}
            }
            mine=new HashSet<string>(list.Files.Select(f=>f.Path),StringComparer.OrdinalIgnoreCase);
            missing=Enumerable.Range(0,next.Pieces.Count).Where(i=>!here.ContainsKey(UpdateList.Key(next.Pieces[i].Hash)))
                .OrderBy(i=>next.Pieces[i].Pack).ThenBy(i=>next.Pieces[i].At).ToList();
            Download=missing.Sum(i=>(long)next.Pieces[i].Packed);
            return true;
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
                    now=Step.Ready;
                }
                catch(OperationCanceledException){Unlock();now=Step.Found;}
                catch(UnauthorizedAccessException e){Unlock();Fail("The game may not write in its own folder. Move that folder to Downloads or another drive.",e);}
                catch(HttpRequestException e){Unlock();Fail("The download stopped. Check the internet connection.",e);}
                catch(InvalidDataException e){Unlock();Fail("The download was damaged. Try again later.",e);}
                catch(Exception e){Unlock();Fail("The update did not work: "+e.Message,e);}
            });
        }
        /// <summary>Stops a download or a build. What was fetched is kept until the game closes.</summary>
        public void Cancel(){stop=true;}
        void Count(long all){clock.Restart();Interlocked.Exchange(ref done,0);Interlocked.Exchange(ref total,all);}
        void Watch(){if(stop)throw new OperationCanceledException();}

        void Prepare()
        {
            if(!Directory.Exists(work) || !Link(work) && !Directory.EnumerateFileSystemEntries(work).Any())
            {
                Directory.CreateDirectory(work);
                File.WriteAllText(Path.Combine(work,Mark),"The game keeps its updates here and deletes them by itself. Do not put anything of yours in this folder.");
            }
            if(!Owned(work))throw new IOException("there is a folder named "+Work+" that the game did not make. Move it away.");
            if(!Lock())throw new IOException("another window of the game is updating.");
            if(There(Path.Combine(work,"plan")))throw new IOException(CutShort); // The folder "old" may hold the only copy of some files.
            try
            {
                bool saved=Rescue();
                foreach(string name in new[]{"new","old"})
                {
                    string path=Path.Combine(work,name);
                    if(!saved && Directory.Exists(path))Clear(path);
                    Directory.CreateDirectory(path);
                }
            }
            catch(Exception e) when(e is IOException || e is UnauthorizedAccessException)
            {
                log("Could not clear "+work+": "+e);
                throw new IOException("the game could not clear what the last update left. Close the game and look into the folder "+Work+" beside Minnow.exe. Take out anything of your own, delete that folder, and start the game again.");
            }
            if(!File.Exists(Path.Combine(work,"parts")))got.Clear();
            long need=next.Files.Sum(f=>f.Pieces.Sum(i=>(long)next.Pieces[i].Size))+missing.Sum(i=>(long)next.Pieces[i].Size),free=long.MaxValue;
            try{free=new DriveInfo(Path.GetPathRoot(Path.GetFullPath(folder))).AvailableFreeSpace;}
            catch(ArgumentException){}                      // A folder on the network has no drive to ask.
            if(free<need)throw new IOException($"it needs {need/1e9:0.0} GB free on this drive, and there is {free/1e9:0.0} GB.");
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
                    using(var file=new FileStream(path,FileMode.CreateNew,FileAccess.Write))
                    {
                        foreach(int number in item.Pieces)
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
                        file.Flush(true);                   // On the disk itself, or a power cut soon after the swap could leave empty files.
                    }
                }
            }
            finally{source?.Dispose();}
        }
        // What the script has to do, one step a line. All paths start at the folder of the game. For a move, the disk shows whether it is done.
        // id: ties the plan to one start of the script. file: length, hash and path of a file of the new version. The others are moves, from|to.
        // A new version can have to finish a plan that the one before it wrote. So every later Swap must still understand this format.
        // was: the same for a file of the old version, to tell whether an undo brought it back. It has a dash for a hash inside the game's data.
        // That moves as one folder, so the hash of the version number in it is enough to tell the old folder from the new one.
        // end: the last line, with the hash of all lines above it, so that no damaged plan is ever followed. aside: the old version's. in: the new version's.
        // keep: a file the player put into one of the game's folders,
        // where the new version leaves its place free. Every other file of the player's is found in "old" at the end and goes to "Your files".
        string Plan(string id)
        {
            const string Old=Work+"/old/",New=Work+"/new/";
            string Top(string path)=>path.Split('/')[0];
            var lines=new List<string>{"id "+id};
            var fresh=new HashSet<string>(next.Files.Select(f=>f.Path),StringComparer.OrdinalIgnoreCase);
            var folders=new HashSet<string>(StringComparer.OrdinalIgnoreCase); // Every folder of the new version.
            foreach(var item in next.Files)
            {
                lines.Add($"file {item.Pieces.Sum(i=>(long)next.Pieces[i].Size)} {Text(item.Hash)} {item.Path}");
                for(int end=item.Path.LastIndexOf('/');end>0;end=item.Path.LastIndexOf('/',end-1))folders.Add(item.Path.Substring(0,end));
            }
            bool Theirs(string file)=>!mine.Contains(file); // The player's own.
            bool Taken(string file)                         // The new version has something there, or a file where one of its folders would be.
            {
                if(fresh.Contains(file) || folders.Contains(file))return true;
                for(int end=file.LastIndexOf('/');end>0;end=file.LastIndexOf('/',end-1))if(fresh.Contains(file.Substring(0,end)))return true;
                return false;
            }
            var into=new HashSet<string>(fresh.Select(Top),StringComparer.OrdinalIgnoreCase); // What lies beside Minnow.exe in the new version.
            var all=into.Union(mine.Select(Top),StringComparer.OrdinalIgnoreCase).ToList(); // And in either of them.
            var keep=new List<string>();
            void Was(string file)                           // Notes a file of the old version. The player's own may still change, so they are not noted.
            {
                string path=Path.Combine(folder,file),hash="-";
                if(!File.Exists(path) || Theirs(file))return;
                if(!Top(file).EndsWith("_Data") || file.EndsWith("_Data/"+StampName))using(var from=File.OpenRead(path))hash=Hash(from);
                lines.Add($"was {new FileInfo(path).Length} {hash} {file}");
            }
            // Moves whole folders where it can, so there are few steps. The game's data comes last, because it holds the version number.
            foreach(string name in all.OrderBy(n=>n.EndsWith("_Data")).ThenBy(n=>n,StringComparer.Ordinal))
            {
                string path=Path.Combine(folder,name);
                bool single=File.Exists(path) || Directory.Exists(path) && Link(path); // A single file, or a link that is not followed.
                if(single || Directory.Exists(path))lines.Add($"aside {name}|{Old}{name}");
                if(into.Contains(name))lines.Add($"in {New}{name}|{name}");
                if(single)Was(name);
                if(single || !Directory.Exists(path))continue;
                foreach(string file in Walk(path))
                {
                    string inside=file.Substring(folder.Length).TrimStart('/','\\').Replace('\\','/');
                    Was(inside);
                    if(Theirs(inside) && !Taken(inside))keep.Add($"keep {Old}{inside}|{inside}");
                }
            }
            lines.AddRange(keep);
            string text=string.Join("\n",lines);
            return text+"\nend "+Hash(new MemoryStream(System.Text.Encoding.UTF8.GetBytes(text)))+"\n";
        }
        static string Hash(Stream bytes){using(var sha=SHA256.Create())return Text(sha.ComputeHash(bytes));}
        static string Text(byte[] hash)=>BitConverter.ToString(hash).Replace("-",""); // As the script writes it.
        static bool Same(byte[] a,byte[] b){for(int i=0;i<32;i++)if(a[i]!=b[i])return false;return true;}

        // The contents behind an address, or null when there is nothing there.
        static byte[] Get(string address)
        {
            using(var answer=Send(new HttpRequestMessage(HttpMethod.Get,address)))
            {
                if(answer.StatusCode==HttpStatusCode.NotFound)return null;
                answer.EnsureSuccessStatusCode();
                using(var clock=new Timer(_=>answer.Dispose(),null,Silence*2000,Timeout.Infinite))
                using(var stream=answer.Content.ReadAsStreamAsync().GetAwaiter().GetResult())
                {
                    var all=new MemoryStream();var bytes=new byte[1<<16];
                    for(int n;(n=stream.Read(bytes,0,bytes.Length))>0;)
                    {
                        if(all.Length+n>Largest)throw new InvalidDataException("The list is too long to be one");
                        all.Write(bytes,0,n);
                    }
                    return all.ToArray();
                }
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
        /// Starts the script that checks the new version and swaps the two once the game has closed. It ends in Leaving, and then the game must quit, or in Failed.
        /// game: number of the process to wait for. patience: how often the script tries to move a file that is in use, half a second apart.
        /// cut: only for tests. The script ends without a word before this move, like in a power cut. One more than there are is after the last. 0: never.
        /// 99: nor then, but it cannot ask Windows about OneDrive folders, as when a virus scanner forbids it.
        /// </summary>
        public Task Install(int game,int patience=60,int cut=0)
        {
            if(now!=Step.Ready)return Task.CompletedTask;
            now=Step.Starting;
            return Task.Run(()=>
            {
                string draft=Path.Combine(work,"draft"); // The plan until the script takes it on.
                try
                {
                    string id=Guid.NewGuid().ToString("N");
                    WriteThrough(Path.Combine(work,"swap.ps1"),Swap);
                    WriteThrough(Path.Combine(work,Repair),"@\"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\" -NoProfile -ExecutionPolicy Bypass -File \"%~dp0"+Work+"\\swap.ps1\" || pause & exit\r\n"); // The window stays open when the script could not go on. All on one line, because the script deletes this file.
                    WriteThrough(draft,Plan(id));
                    Launch(work,id,$"-Game {game} -Patience {patience} -Cut {cut}");
                    now=Step.Leaving;                       // This window keeps its own lock until it closes.
                }
                catch(Exception e)
                {
                    try{File.Delete(draft);}catch(Exception){} // A script that starts late finds nothing to do.
                    Unlock();Fail("The update did not start. Try again. If that does not help, download the whole game, into a new folder.",e);
                }
            });
        }
        // Starts the script and waits up to 20 seconds until it answers that it can do the plan. id: what it answers with. words: more for its command line.
        static void Launch(string work,string id,string words)
        {
            string started=Path.Combine(work,"started");    // The file with the answer.
            bool Running(){try{return File.Exists(started) && File.ReadAllText(started)==id;}catch(IOException){return false;}} // It may just be being written.
            // Its window stays open, because checking takes a while and nothing else shows that something happens.
            // Windows has this version of PowerShell built in. It must not keep a folder of the game as its own.
            var start=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"WindowsPowerShell","v1.0","powershell.exe"),
                $"-NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"{Path.Combine(work,"swap.ps1")}\" -Id {id} {words}")
                {UseShellExecute=false,WorkingDirectory=Environment.SystemDirectory};
            using(var script=Process.Start(start))
                for(int wait=0;;wait++)
                {
                    bool over=script.HasExited;             // Asked first, because it may do its work and end between the two.
                    if(Running())return;
                    if(over || wait==200)throw new IOException("The script did not start");
                    Thread.Sleep(100);
                }
        }
        // Works through the plan. It first checks that every file of the new version is there. Then the draft becomes the plan and the repair file goes beside
        // the game, and both stay until everything is in place and its contents are checked, or everything is back. Then it saves what is the player's, and both go. Each step looks at the disk to see whether it
        // is done: what lies in the game's folder is the new one once it is no longer in "new". So the script can be stopped anywhere and started again: it then goes forward from there. It holds the lock "swap" all the time.
        // It must understand the plans of every version before it, see Plan.
        const string Swap=@"param([int]$Game,[string]$Id,[int]$Patience=60,[int]$Cut)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$work=$PSScriptRoot
$repair='Repair Minnow.cmd'
$lock=$null
for($try=0;$try -lt 50 -and !$lock;$try++){try{$lock=[IO.File]::Open(""$work/swap"",'OpenOrCreate','ReadWrite','None')}catch{Start-Sleep -Milliseconds 100}}
if(!$lock){exit}
$again=[IO.File]::Exists(""$work/plan"")
$draft=if($again){""$work/plan""}else{""$work/draft""}
if(![IO.File]::Exists($draft)){exit}
$files=@();$was=@();$steps=@();$asides=@{};$ins=@{}
# A new one each time, because it gives wrong answers after a read that failed.
function Get-Hash($data){[BitConverter]::ToString((New-Object Security.Cryptography.SHA256CryptoServiceProvider).ComputeHash($data)).Replace('-','')}
$lines=[IO.File]::ReadAllLines($draft)
$text=($lines|Select-Object -First ([Math]::Max(0,$lines.Length-1))) -join ""`n""
if($lines[-1] -ne ""end $(Get-Hash ([Text.Encoding]::UTF8.GetBytes($text)))"" -or !($lines -like 'file * Minnow.exe') -or !($lines -like 'was * Minnow.exe'))
{
    Write-Host 'The plan of this update is damaged, so it cannot be finished. Download the whole game again, into a new folder.'
    exit 1
}
foreach($line in $lines[0..($lines.Length-2)])
{
    $word,$rest=$line.Split([char[]]' ',2)
    if($word -eq 'id'){if(!$again -and $rest -ne $Id){exit};continue}
    if($word -eq 'file'){$length,$hash,$path=$rest.Split([char[]]' ',3);$files+=,@([long]$length,$hash,$path);$paths=@($path)}
    elseif($word -eq 'was'){$length,$hash,$path=$rest.Split([char[]]' ',3);$was+=,@([long]$length,$hash,$path);$paths=@($path)}
    else
    {
        $paths=$rest.Split('|')
        $steps+=,@($word,$paths[0],$paths[1])
        if($word -eq 'aside'){$asides[$paths[0]]=$paths[1]}
        if($word -eq 'in'){$ins[$paths[1]]=$paths[0]}
    }
    foreach($path in $paths){if($path -match '(^|/)\.\.(/|$)|^/|[\\:]'){exit}}
}
[IO.File]::WriteAllText(""$work/started"",$Id)
Write-Host 'Updating Minnow. Do not close this window. The game opens by itself when this is done.'
if($Game)
{
    try{Wait-Process -Id $Game -Timeout 120}catch{}
    if(Get-Process -Id $Game -ErrorAction SilentlyContinue)
    {
        if(!$again){[IO.File]::WriteAllText(""$work/undone"",'The game did not close')}
        exit
    }
}
# Whether a folder is an ordinary one. Windows PowerShell also shows folders in OneDrive as reparse points, which is what 1024 stands for.
# So at the first one it asks Windows to hide that, which it does for cloud folders only. What is still one then could lead anywhere.
$asked=$false
function Test-Plain($path)
{
    if(([int][IO.File]::GetAttributes($path) -band 1024) -eq 0){return $true}
    if(!$script:asked)
    {
        $script:asked=$true
        try
        {
            if($Cut -eq 99){throw}
            Add-Type -Namespace Minnow -Name Cloud -MemberDefinition '[DllImport(""ntdll"")] public static extern sbyte RtlSetProcessPlaceholderCompatibilityMode(sbyte mode);'
            [void][Minnow.Cloud]::RtlSetProcessPlaceholderCompatibilityMode(1)
        }
        catch{}
    }
    ([int][IO.File]::GetAttributes($path) -band 1024) -eq 0
}
# Whether anything is there. [IO.File]::Exists and [IO.Directory]::Exists also say no when Windows refuses to tell. This stops then.
function Test-There($path){try{[void][IO.File]::GetAttributes($path);$true}catch [IO.FileNotFoundException],[IO.DirectoryNotFoundException]{$false}}
# Stops when a folder on the way to a path is not an ordinary one. Everything that moves or reads a file of the plan asks this first, so nothing goes through a link.
function Test-Way($path)
{
    for($end=$path.LastIndexOf('/');$end -gt 0;$end=$path.LastIndexOf('/',$end-1))
    {
        $parent=""$root/$($path.Substring(0,$end))""
        if((Test-There $parent) -and !(Test-Plain $parent)){throw ""$parent is not an ordinary folder""}
    }
}
function Test-Any($path){Test-Way $path;Test-There ""$root/$path""}
$script:moves=0
function Move-Soon($from,$to)
{
    $script:moves++
    if($script:moves -eq $Cut){exit}
    for($try=1;;$try++)
    {
        Test-Way $from;Test-Way $to # Each time, because somebody could put a link there while it waits.
        try{[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName(""$root/$to""));[IO.Directory]::Move(""$root/$from"",""$root/$to"");return}
        catch{if($try -ge $Patience){throw};Start-Sleep -Milliseconds 500}
    }
}
function Clear-Empty($path)
{
    try{if([IO.Directory]::Exists(""$root/$path"") -and (Test-Plain ""$root/$path"") -and !@(Get-Rest ""$root/$path"").Length){[IO.Directory]::Delete(""$root/$path"",$true)}}
    catch{}
}
function Test-Files($place,$list,$full)
{
    foreach($file in $list)
    {
        Test-Way ""$place$($file[2])""
        $stream=New-Object IO.FileStream (""$root/$place$($file[2])"",[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read,1048576)
        try{$same=$stream.Length -eq $file[0] -and (!$full -or $file[1] -eq '-' -or (Get-Hash $stream) -eq $file[1])}
        finally{$stream.Dispose()}
        if(!$same){throw ""$($file[2]) has changed""}
    }
}
$unsure=$false
# Every file in a folder. What is not an ordinary folder is not followed. It counts as one thing and moves as it is.
function Get-Rest($folder)
{
    if(!(Test-There $folder)){return}
    if(!(Test-Plain $folder))
    {
        # Somebody put a link in its place that leads to other files, so nothing here is left to save. If it is not a link either, the note 'rest' stays for the game.
        $script:unsure=!(Get-Item -LiteralPath $folder -Force).LinkType
        return
    }
    [IO.Directory]::GetFiles($folder)
    foreach($inside in [IO.Directory]::GetDirectories($folder)){if(Test-Plain $inside){Get-Rest $inside}else{$inside}}
}
function Save-Rest($place,$list)
{
    $names=@($list|ForEach-Object{$_[2]})
    $spare='Your files' # A new folder each time, so that nothing can be in the way.
    for($n=2;Test-Any $spare;$n++){$spare=""Your files $n""}
    foreach($path in @(Get-Rest ""$work/$place""))
    {
        $whole=([int][IO.File]::GetAttributes($path) -band 16) -or !(Test-Plain $path) # A folder or a link, even one with the name of a file of the game.
        $path=$path.Substring(""$work/$place/"".Length).Replace('\','/')
        if($whole -or $names -notcontains $path){Move-Soon ""MinnowUpdate/$place/$path"" ""$spare/$path""}
    }
}
function Stop-Here
{
    $lock.Dispose()
    [void](New-Object -ComObject WScript.Shell).Popup(""The update could not finish, because some files are in use or missing. Restart the PC, then open '$repair' in the folder of the game. If that does not help, download the whole game again, into a new folder outside OneDrive."",$Patience*10,'Minnow',48)
    exit
}
# From here on only the player's files are left to save. That is noted on the disk itself, so a script that goes on after a stop neither checks
# nor undoes anything again: some of those files have moved by then. place: the folder they are in, old after a swap and new after an undo.
function Set-Rest($place)
{
    $script:rest=$place
    $note=[IO.File]::Create(""$work/rest"")
    try{$note.Write([Text.Encoding]::ASCII.GetBytes($place),0,3);$note.Flush($true)}finally{$note.Dispose()}
}
$rest=if($again -and (Test-There ""$work/rest"")){[IO.File]::ReadAllText(""$work/rest"")}else{''}
if(@('old','new') -notcontains $rest){
try
{
    if(!$again)
    {
        Test-Files 'MinnowUpdate/new/' $files
        if(@(Get-Rest ""$work/new"").Length -ne $files.Count){throw 'There are other files in the new version'}
        # Whatever would stop a step later, or the undo, has to show before anything moves. Without a plan the game opens as it was.
        # The folder of the game itself may be a link. But if it is in OneDrive and Windows does not hide that, the folders in it can become odd at any time.
        if(!(Test-Plain $root) -and !(Get-Item -LiteralPath $root -Force).LinkType){throw ""$root is not an ordinary folder""}
        foreach($file in $was){Test-Way $file[2]}
        foreach($step in $steps){Test-Way $step[1];Test-Way $step[2]}
        if([IO.File]::Exists(""$root/$repair"")){[IO.File]::Delete(""$root/$repair"")}
        [IO.File]::Delete(""$work/rest"")
        [IO.File]::Move(""$work/$repair"",""$root/$repair"")
        [IO.File]::Move(""$work/draft"",""$work/plan"")
    }
    foreach($step in $steps)
    {
        $word,$from,$to=$step
        $there=Test-Any $from
        switch($word)
        {
            'aside'{if($there -and !(Test-Any $to) -and (!$ins[$from] -or (Test-Any $ins[$from]))){Move-Soon $from $to}}
            'in'{if($there){Move-Soon $from $to}elseif(!$again -or !(Test-Any $to)){throw ""$to is missing""}}
            'keep'{if($there -and !(Test-Any $to)){Move-Soon $from $to}}
        }
    }
    if($script:moves+1 -eq $Cut){exit}
    Test-Files '' $files $true
    [IO.File]::Delete(""$work/undone"")
    Set-Rest 'old'
}
catch
{
    $why=$_.Exception.Message
    try
    {
        [IO.File]::Delete(""$work/rest"") # In case writing it is what failed.
        if(Test-There ""$work/plan"")
        {
            for($i=$steps.Count-1;$i -ge 0;$i--)
            {
                $word,$from,$to=$steps[$i]
                if(!(Test-Any $to)){continue}
                if($word -eq 'aside'){Clear-Empty $from}
                else
                {
                    $top=if($word -eq 'in'){$to}else{$from.Split('/')[2]}
                    if((Test-Any $from) -or ($asides[$top] -and !(Test-Any $asides[$top]))){continue}
                }
                Move-Soon $to $from
            }
            Test-Files '' $was $true
        }
        [IO.File]::WriteAllText(""$work/undone"",$why)
        Set-Rest 'new'
    }
    catch{Stop-Here}
}
}
# Whatever is left over and in no list is the player's, also when it came after the plan was made.
# The game itself is whole by now. So if this fails, the plan is done all the same, and the note 'rest' has the game save those files.
try{if(Test-There ""$work/plan""){if($rest -eq 'new'){Save-Rest 'new' $files}else{Save-Rest 'old' $was}}}catch{$script:unsure=$true}
[IO.File]::Delete(""$work/plan"")
if(!$script:unsure){[IO.File]::Delete(""$work/rest"")}
[IO.File]::Delete(""$root/$repair"")
$lock.Dispose()
$start=New-Object Diagnostics.ProcessStartInfo ([IO.Path]::Combine($root,'Minnow.exe'))
$start.WorkingDirectory=$root
[void][Diagnostics.Process]::Start($start)
";
    }
}

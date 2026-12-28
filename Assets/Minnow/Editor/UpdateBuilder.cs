using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Minnow.Editor
{
    // Turns a finished release build into the files players' games update from. It publishes nothing. Guide: Docs/Updates.md.
    public static class UpdateBuilder
    {
        // The private key. Outside the project and the repository, because whoever has it can send every player a program.
        static string KeyFile
        {
            get
            {
                string home=Environment.GetFolderPath(Environment.SpecialFolder.UserProfile); // The user's own folder. Empty when Windows does not know it.
                if(!Path.IsPathRooted(home))throw new InvalidOperationException("Windows does not say where your user folder is, so there is no safe place for the key.");
                return Path.Combine(home,".minnow","update-key.xml");
            }
        }

        [MenuItem("Minnow/Updates/Make the signing key (once)")]
        public static void MakeKey()
        {
            if(File.Exists(KeyFile))throw new InvalidOperationException("There is a key already: "+KeyFile+". Games signed with it accept no other.");
            Directory.CreateDirectory(Path.GetDirectoryName(KeyFile));
            string key=UpdateList.NewKey();                  // Made first, so that a failure leaves no empty file.
            using(var file=new StreamWriter(new FileStream(KeyFile,FileMode.CreateNew)))file.Write(key); // Never over a key that is there.
            Debug.Log("Signing key made: "+KeyFile+". Keep a copy somewhere safe and never share it.");
        }
        static string PrivateKey()
        {
            if(!File.Exists(KeyFile))throw new FileNotFoundException("No signing key. Use Minnow > Updates > Make the signing key, or put your copy back.",KeyFile);
            return File.ReadAllText(KeyFile);
        }
        /// <summary>The half of the key that goes into every build, as RSA XML. Stops when there is no key.</summary>
        public static string PublicKey()=>UpdateList.PublicHalf(PrivateKey());

        /// <summary>Folder of a numbered build, inside the Unity project. Each has its own, so nothing left over from another build gets into it.</summary>
        public static string BuildFolder(int version)=>"Build/Version-"+version;
        // Unity.exe -batchmode -quit -executeMethod Minnow.Editor.UpdateBuilder.MakeFiles -nbVersion <number> -nbNotes <text file with what is new>
        [MenuItem("Minnow/Updates/Make update files from the newest numbered build")]
        public static void MakeFiles()
        {
            Directory.CreateDirectory("Build");
            string number=AllTrialsBuilder.Option("-nbVersion"); // Left out, it is the highest one there is.
            int wanted=number!=null?int.Parse(number):new DirectoryInfo("Build").GetDirectories("Version-*").Select(d=>int.TryParse(d.Name.Substring(8),out int n)?n:0).DefaultIfEmpty().Max();
            string build=BuildFolder(wanted);                // Written by AllTrialsBuilder.Release.
            if(!Updater.ReadStamp(build+"/Minnow_Data",out int version,out string key) || version!=wanted)
                throw new InvalidOperationException("There is no finished build in "+build+". Make it with -nbVersion <number>.");
            string notes=AllTrialsBuilder.Option("-nbNotes"); // A file with what is new, or null.
            if(notes!=null)notes=File.ReadAllText(notes).Trim();
            byte[] newest=Updater.Newest(Updater.Site);      // Null before the first version is published.
            var before=newest==null?null:UpdateList.Open(newest,key);
            if(before!=null && before.Version>=version)throw new InvalidOperationException($"Version {before.Version} is already published. The next number must be higher than that.");
            string folder="Build/Update/v"+version;          // Its last part is the release's tag, which the list counts on.
            if(Directory.Exists(folder))Directory.Delete(folder,true);
            var list=UpdateList.Make(build,version,notes,before,folder);
            byte[] file=list.Sign(PrivateKey());
            UpdateList.Open(file,key);                       // The build must know the key this was signed with.
            File.WriteAllBytes(Path.Combine(folder,UpdateList.Name),file);
            long size=new DirectoryInfo(folder).GetFiles().Sum(f=>f.Length); // Bytes to upload.
            Debug.Log($"Version {version} is ready in {Path.GetFullPath(folder)}, {size/1e6:0} MB, "+(before==null?"with every piece, because no version is published yet.":$"with what is new since version {before.Version}."));
        }
    }
}

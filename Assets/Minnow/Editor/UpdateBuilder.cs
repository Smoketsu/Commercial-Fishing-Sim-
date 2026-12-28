using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

namespace Minnow.Editor
{
    // Turns a finished release build into the files players' games update from. It publishes nothing. Guide: Docs/Updates.md.
    public static class UpdateBuilder
    {
        // The private key. Outside the project and the repository, because whoever has it can send every player a program.
        static string KeyFile=>Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),".minnow","update-key.xml");

        [MenuItem("Minnow/Updates/Make the signing key (once)")]
        public static void MakeKey()
        {
            if(File.Exists(KeyFile))throw new InvalidOperationException("There is a key already: "+KeyFile+". Games signed with it accept no other.");
            Directory.CreateDirectory(Path.GetDirectoryName(KeyFile));
            using(var rsa=RSA.Create()){rsa.KeySize=3072;File.WriteAllText(KeyFile,rsa.ToXmlString(true));}
            Debug.Log("Signing key made: "+KeyFile+". Keep a copy somewhere safe and never share it.");
        }
        static string PrivateKey()
        {
            if(!File.Exists(KeyFile))throw new FileNotFoundException("No signing key. Use Minnow > Updates > Make the signing key, or put your copy back.",KeyFile);
            return File.ReadAllText(KeyFile);
        }
        /// <summary>The half of the key that goes into every build, as RSA XML. Stops when there is no key.</summary>
        public static string PublicKey(){using(var rsa=RSA.Create()){rsa.FromXmlString(PrivateKey());return rsa.ToXmlString(false);}}

        // Unity.exe -batchmode -quit -executeMethod Minnow.Editor.UpdateBuilder.MakeFiles -nbNotes <text file with what is new>
        [MenuItem("Minnow/Updates/Make update files from the release build")]
        public static void MakeFiles()
        {
            const string Build="Build/Release";              // Inside the Unity project. Written by AllTrialsBuilder.Release.
            if(!Updater.ReadStamp(Build+"/Minnow_Data",out int version,out string key))
                throw new InvalidOperationException("The build in "+Build+" has no version. Make it with -nbVersion <number>.");
            string notes=AllTrialsBuilder.Option("-nbNotes"); // A file with what is new, or null.
            if(notes!=null)notes=File.ReadAllText(notes).Trim();
            byte[] newest=Updater.Newest(Updater.Site);      // Null before the first version is published.
            var before=newest==null?null:UpdateList.Open(newest,key);
            string folder="Build/Update/v"+version;          // Its last part is the release's tag, which the list counts on.
            if(Directory.Exists(folder))Directory.Delete(folder,true);
            var list=UpdateList.Make(Build,version,notes,before,folder);
            byte[] file=list.Sign(PrivateKey());
            UpdateList.Open(file,key);                       // The build must know the key this was signed with.
            File.WriteAllBytes(Path.Combine(folder,UpdateList.Name),file);
            long size=new DirectoryInfo(folder).GetFiles().Sum(f=>f.Length); // Bytes to upload.
            Debug.Log($"Version {version} is ready in {Path.GetFullPath(folder)}, {size/1e6:0} MB, "+(before==null?"with every piece, because no version is published yet.":$"with what is new since version {before.Version}."));
        }
    }
}

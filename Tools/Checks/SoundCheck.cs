using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Text.RegularExpressions;

// Every sound that the game's code names must have a file. It reads the code as text, so a sound that plays only now and then counts too.
static class SoundCheck
{
    // What takes the name of a sound as its first argument, and the folder in Resources it looks in. File: only in files whose name starts so.
    static readonly (string Call,string Folder,string File)[] players=
    {
        (@"\bSpot\(","DeckAudio","SeaTrial"),(@"\blibrary\[","DeckAudio","SeaTrial"),(@"\bBed\(","DeckAudio","SeaTrial"),(@"\bSurface\(","DeckAudio","SeaTrial.StormSound"),
        (@"\bViceSound\(","DeckAudio","SeaTrial"),(@"\bSlapSound\(","DeckAudio","SeaTrial"),(@"\bAudio\(","DeckAudio","LineStation"),(@"\bSound\(","DeckAudio","HeronStation"),
        (@"\bLoop\(","FieldAudio","SeaTrial.StormSound"),(@"\bFieldAudio\.Load\(","FieldAudio",""),(@"\bLoad\(","Engineering","SeaTrial.EngineeringView"),
        (@"\bResources\.Load<AudioClip>\(","","")
    };
    // here: this file, filled in by the compiler, so the check finds the game wherever it is started.
    public static void Run([CallerFilePath] string here="")
    {
        string game=Path.Combine(Path.GetDirectoryName(here),"..","..","Assets","Minnow");
        var files=new HashSet<string>();             // Every sound there is, such as "DeckAudio/Splash".
        foreach(string f in Directory.GetFiles(Path.Combine(game,"Resources"),"*.wav",SearchOption.AllDirectories))
            files.Add(Path.GetFileName(Path.GetDirectoryName(f))+"/"+Path.GetFileNameWithoutExtension(f));
        int named=0;                                 // Names found in the code.
        var missing=new SortedSet<string>();
        foreach(string f in Directory.GetFiles(game,"*.cs",SearchOption.AllDirectories))
        {
            if(Regex.IsMatch(f.Replace('\\','/'),"/(Tests|PlayTests|Editor)/"))continue;
            string code=File.ReadAllText(f),short_=Path.GetFileName(f);
            // name: with its folder. start: the code adds the rest of the name, so any file that begins so will do.
            void Name(string name,bool start)
            {
                named++;
                if(!(start?files.Any(x=>x.StartsWith(name)):files.Contains(name)))missing.Add(short_+" plays "+name);
            }
            foreach(var p in players)
                if(short_.StartsWith(p.File))
                    foreach(Match m in Regex.Matches(code,p.Call))
                    {
                        string first=First(code,m.Index+m.Length),folder=p.Folder; // The argument, and the folder so far.
                        foreach(Match word in Regex.Matches(first,"\"([^\"]*)\"(\\s*\\+)?"))
                        {
                            string text=word.Groups[1].Value;
                            if(text.EndsWith("/"))folder=text.TrimEnd('/'); // "DeckAudio/"+name.
                            else if(text!="")Name(text.Contains('/')?text:folder+"/"+text,word.Groups[2].Success);
                        }
                    }
            foreach(Match m in Regex.Matches(code,"\"((?:DeckAudio|FieldAudio|Engineering|BellBank)/\\w+)\""))Name(m.Groups[1].Value,false); // Handed on as a whole path.
            foreach(Match m in Regex.Matches(code,"\\bCall\\.\\w+=>\"(\\w+)\""))Name("DeckAudio/"+m.Groups[1].Value,false);             // Cues of the line kit.
            foreach(Match list in Regex.Matches(code,@"\b(?:slap|fishHit)=\{(.*?)\}"))
                foreach(Match m in Regex.Matches(list.Groups[1].Value,"\"(\\w+)\""))Name("DeckAudio/"+m.Groups[1].Value,false);
        }
        if(named<150)throw new Exception("found only "+named+" sound names, so this check no longer reads the code right");
        if(missing.Count>0)throw new Exception("no sound file: "+string.Join(", ",missing));
        Console.WriteLine($"PASS  Sounds: all {named} names in the code have a file");
    }
    // The first argument that starts at i, up to its comma or closing bracket.
    static string First(string code,int i)
    {
        int from=i,deep=0;                           // Brackets open inside it.
        for(bool quoted=false;i<code.Length;i++)
        {
            char c=code[i];
            if(c=='"' && code[i-1]!='\\')quoted=!quoted;
            if(quoted)continue;
            if("([{".IndexOf(c)>=0)deep++;
            else if(")]}".IndexOf(c)>=0 && --deep<0 || c==',' && deep==0)break;
        }
        return code.Substring(from,i-from);
    }
}

using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace Minnow
{
    /// <summary>One action of a prompt. Keys: the keys to draw as pictures, empty for plain words. Words: what they do.</summary>
    public readonly struct PromptPart
    {
        public readonly string Before;        // "Hold" or "Release" in front of the keys, or empty.
        public readonly string[] Keys;        // Written as in the game's code, such as "E", "LMB", "Shift" or "WASD".
        public readonly string Words;         // The action, such as "Open ice chest".
        public PromptPart(string before,string[] keys,string words){Before=before;Keys=keys;Words=words;}
    }

    /// <summary>
    /// Splits the game's prompt texts into keys and words, so the screen can draw every key as a picture. A text is one or more
    /// actions with four spaces or a slash between them. An action that starts with keys has two or three spaces after them.
    /// It reads the game's own key names, so a changed key is put in afterwards. Guide: Docs/Prompts.md.
    /// </summary>
    public static class PromptLine
    {
        const string Key=@"(?:LMB|RMB|MMB|WASD|Shift|Ctrl|Space|Tab|Esc|F\d{1,2}|[A-Z])"; // One key or mouse button.
        static readonly Regex gap=new Regex(@"\s+[/·]\s+|\s{4,}");                         // Between two actions.
        static readonly Regex keyed=new Regex($@"^(?:(Hold|Release) )?({Key}(?: ?\+ ?{Key})*)\s{{2,3}}(\S.*)$");
        static readonly Regex plus=new Regex(@" ?\+ ?");                                   // Between two keys pressed together.
        static readonly Regex lone=new Regex(@"(^|\s[/·]\s+|\s{4})((?:Hold |Release )?)([RFBTPN])(?=\s{2,3}\S)"); // An action on a key that E can stand in for.
        static readonly string[] none=new string[0];

        /// <summary>The actions in a text, in order. A text without keys gives one plain part.</summary>
        public static List<PromptPart> Read(string text)
        {
            var parts=new List<PromptPart>();
            foreach(string piece in gap.Split((text??"").Trim()))
            {
                if(piece.Length==0)continue;
                var m=keyed.Match(piece);
                parts.Add(m.Success?new PromptPart(m.Groups[1].Value,plus.Split(m.Groups[2].Value.Replace("WASD","W+A+S+D")),m.Groups[3].Value):new PromptPart("",none,piece));
            }
            return parts;
        }
        /// <summary>
        /// The same for the prompt in the middle of the view, which shows two actions at most. Writers put the important ones
        /// first, so the rest is left out. This only matters where two sources are joined, such as a person beside a station.
        /// The lesson at the wheel stands alone and shows all three of its actions.
        /// </summary>
        public static List<PromptPart> Middle(string text)
        {
            var parts=Read(text);
            if(text==Watch.Steering)return parts;
            int keyed=0; // Actions with keys so far.
            parts.RemoveAll(p=>p.Keys.Length>0 && ++keyed>2);
            return parts;
        }
        /// <summary>Whether the prompt in the middle of the view shows this action. key: the key before it. words: exactly what follows.</summary>
        public static bool Offers(string text,string key,string words)=>Middle(text).Exists(p=>p.Words==words && Array.IndexOf(p.Keys,key)>=0);
        /// <summary>
        /// Puts the first action on R, F, B, T, P or N on E, if nothing else in the text uses E. So one key does most of the work, and
        /// the others are only needed where two actions meet. key: the key that E then stands in for, or null when nothing changed.
        /// G, X, H and M never move, because they put things down, cut, stop, sell and cast off.
        /// </summary>
        public static string OnUse(string text,out string key)
        {
            key=null;
            if(string.IsNullOrEmpty(text) || Read(text).Exists(p=>Array.IndexOf(p.Keys,"E")>=0))return text;
            var m=lone.Match(text);                 // The action to move.
            if(!m.Success)return text;
            var at=m.Groups[3];                     // Its key.
            key=at.Value;
            return text.Substring(0,at.Index)+"E"+text.Substring(at.Index+1);
        }
        /// <summary>Whether any action in a text starts with a key. The others are drawn as they are written.</summary>
        public static bool HasKeys(List<PromptPart> parts)
        {
            foreach(var p in parts)if(p.Keys.Length>0)return true;
            return false;
        }
    }
}

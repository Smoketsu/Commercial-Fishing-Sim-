using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace Minnow
{
    /// <summary>
    /// Which key a player presses for each of the game's own keys. Keys only ever trade places, so no key can end up doing
    /// two jobs and no job can end up without a key. Keys go by the names in Unity's Key list, such as "E" or "LeftShift".
    /// Runtime/Keys.cs applies the map to the keyboard. Guide: Docs/Main-Menu.md.
    /// </summary>
    public sealed class KeyMap
    {
        // Every key a player may change, in the order shown, with its jobs. Name: the key in the game's code. Job: what it does.
        public static readonly (string Name,string Job)[] Rows={
            ("W","Walk forward, more throttle"),("S","Walk back, less throttle"),("A","Walk left, steer to port"),("D","Walk right, steer to starboard"),
            ("LeftShift","Run"),("LeftCtrl","Crouch"),("Space","Jump, break free"),("Q","Brace, hold on"),
            ("E","Use, take, climb, grab"),("R","Second job, when E is taken"),("G","Put down, rack the rod"),("F","Take the cargo tote"),
            ("X","Cut the line, emergency stop"),("Z","Longline: cut a hook"),("B","Change bait, clear the intake"),("T","Take a patch, seal a leak"),
            ("P","Bilge pump, hold the course"),("O","Call a tow"),("N","Chart table and gauges"),("I","Break menu, chart: meet the fish"),
            ("M","Tie up, cast off"),("H","Horn at the wheel, sell the catch"),("V","Crew radio, orders for the deckhand"),("L","Rock paper scissors"),("C","Outside camera"),("Tab","Trip summary"),
            ("U","Power board: use"),("Y","Power board: select"),("J","Power board: release"),("K","Power board: stop"),
        };
        // Keys that open menus or work only in practice. Nothing may trade places with them.
        static readonly Regex locked=new Regex("^(None|Escape|F\\d+|Digit[1-6]|Insert|Delete|Home|End|Backspace|LeftMeta|RightMeta|ContextMenu|OEM\\d|IMESelected)$");
        // How the game's texts write a key, when that is not its name.
        static readonly Dictionary<string,string> spelled=new Dictionary<string,string>
            {{"Shift","LeftShift"},{"SHIFT","LeftShift"},{"Ctrl","LeftCtrl"},{"TAB","Tab"}};
        // Finds keys in a text: a lone capital, or a key's word. A is also an English word, so it counts only in "A/D" and
        // "A D" and
        // "A and D", or in front of the two spaces that follow a key. The same two spaces are needed for I.
        static readonly Regex keys=new Regex(@"\b(WASD|Shift|SHIFT|Ctrl|Space|Tab|TAB|A(?=/D| D | and D|  )|I(?=  )|[B-HJ-Z])\b");

        readonly Dictionary<string,string> pressed=new Dictionary<string,string>(); // Game key to the player's key. Only the ones that moved.
        public bool Changed=>pressed.Count>0;
        public IEnumerable<KeyValuePair<string,string>> Moves=>pressed;

        /// <summary>The key the player presses for one of the game's keys.</summary>
        public string For(string game)=>pressed.TryGetValue(game,out var key)?key:game;
        /// <summary>Whether a key may be chosen.</summary>
        public static bool Allowed(string key)=>!string.IsNullOrEmpty(key) && !locked.IsMatch(key);
        /// <summary>Gives one of the game's keys a new key. Whatever that key did before moves to the old one.</summary>
        public bool Set(string game,string key)
        {
            if(!Allowed(game) || !Allowed(key))return false;
            string old=For(game);                                                       // The key being given up.
            string other=pressed.FirstOrDefault(p=>p.Value==key).Key??key;              // The game key that is on the wanted key now.
            Put(game,key);
            if(other!=game)Put(other,old);
            return true;
        }
        void Put(string game,string key){if(game==key)pressed.Remove(game);else pressed[game]=key;}
        public void Clear()=>pressed.Clear();

        /// <summary>The map as one line for the settings, such as "E=F;F=E". Empty when nothing moved.</summary>
        public string Save()=>string.Join(";",pressed.Select(p=>p.Key+"="+p.Value));
        /// <summary>Reads a saved line. A damaged one gives the standard keys. known: whether this version of Unity has a key.</summary>
        public static KeyMap Load(string line,Func<string,bool> known)
        {
            var map=new KeyMap();
            foreach(string part in (line??"").Split(new[]{';'},StringSplitOptions.RemoveEmptyEntries))
            {
                var pair=part.Split('='); // Game key, then the player's key.
                if(pair.Length!=2 || !Allowed(pair[0]) || !Allowed(pair[1]) || !known(pair[0]) || !known(pair[1]) || map.pressed.ContainsKey(pair[0]))
                    return new KeyMap();
                map.pressed[pair[0]]=pair[1];
            }
            // The keys must be the same set on both sides, or one would do two jobs.
            return new HashSet<string>(map.pressed.Values).SetEquals(map.pressed.Keys)?map:new KeyMap();
        }

        /// <summary>
        /// Rewrites the keys in a prompt to the player's own. label: how to write a key, such as "Ö" on a German keyboard.
        /// Letters are written as on the player's keyboard even when nothing moved: the key called W says Z on a French one.
        /// </summary>
        public string Say(string text,Func<string,string> label)
        {
            if(string.IsNullOrEmpty(text))return text;
            string One(string token)
            {
                string game=spelled.TryGetValue(token,out var name)?name:token; // The key's own name.
                return pressed.ContainsKey(game) || token.Length==1?label(For(game)):token;
            }
            return keys.Replace(text,m=>
            {
                if(m.Value!="WASD")return One(m.Value);
                var four=m.Value.Select(c=>One(c.ToString())).ToArray(); // The walking keys, written one by one.
                return string.Concat(four)==m.Value?m.Value:string.Join(" ",four);
            });
        }
    }
}

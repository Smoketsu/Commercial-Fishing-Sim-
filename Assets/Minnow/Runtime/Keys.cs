using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.Controls;
using UnityEngine.InputSystem.LowLevel;

namespace Minnow
{
    /// <summary>
    /// Applies the player's own keys to the whole game at once. Before Unity reads what the keyboard sent, the pressed keys are
    /// changed to the ones the game asks for, so no other code needs to know. Core/KeyMap.cs holds the rules.
    /// Works while a SeaTrial is on: the separate practice scenes print fixed keys on screen, so they keep them.
    /// </summary>
    public static class Keys
    {
        const string Pref="minnow.keys";                         // Where the map is kept on this computer.
        static KeyMap map=new KeyMap();                          // The player's keys.
        // The same map as Unity keys. from: the key the player presses. to: the key the game then sees. state: scratch space.
        static Key[] from=Array.Empty<Key>(),to=Array.Empty<Key>();
        static bool[] state=Array.Empty<bool>();
        static bool on;                                          // Listening to the keyboard.
        // Keys that are physically down, whatever the game sees. down: at the last event. now: in this one. The two swap places.
        // shortcut: one set for all keyboards. Keep one for each when somebody plays with two.
        static HashSet<Key> down=new HashSet<Key>(),now=new HashSet<Key>();
        static readonly HashSet<Key> muted=new HashSet<Key>();   // Hidden from the game until they are released.
        static string asked;                                     // The game key that Ask was called for, or null.
        static int shownAt=-10;                                  // Last frame the key page was drawn.
        static Key lent;                                         // The key that E stands in for while the prompt says so. None: E is itself.
        static int lentAt=-10;                                   // Last frame the deck's display said so.
        static Key standIn;                                      // The key that the E held now is pressing instead. None: E is itself.
        static bool used;                                        // E was down at the last event.
        /// <summary>The game key that is waiting for a new key, or null. It stops waiting when the key page is no longer shown.</summary>
        public static string Waiting=>asked!=null && Time.frameCount-shownAt<3?asked:null;
        /// <summary>A key is being chosen, or the last press is still held. Menus must not act on that press as well.</summary>
        public static bool Busy=>Waiting!=null || muted.Contains(chosen) || Time.frameCount-chosenAt<3;
        static Key chosen;                                       // The key pressed as the last choice. Muted until it is released.
        static int chosenAt=-10;                                 // Frame of the last choice.
        /// <summary>What to tell the player about the last change. Empty when there is nothing to say.</summary>
        public static string Note {get;private set;}="";
        public static bool Changed=>map.Changed;

        static bool Known(string name)=>Enum.TryParse<Key>(name,out var key) && key!=Key.None &&
            Enum.IsDefined(typeof(Key),key) && key.ToString()==name && // No numbers, and no second names for a key.
            key!=Key.LeftMeta && key!=Key.RightMeta;             // Windows keeps its own key, which goes by several names.
        public static void On()
        {
            if(on)return;
            on=true;asked=null;Note="";down.Clear();muted.Clear();lentAt=-10;standIn=Key.None;used=false;
            map=KeyMap.Load(PlayerPrefs.GetString(Pref,""),Known);
            Apply();
            if(Keyboard.current!=null)foreach(var key in Keyboard.current.allKeys)if(key!=null && key.isPressed)down.Add(key.keyCode);
            InputSystem.onEvent+=Swap;InputSystem.onDeviceChange+=Released;
        }
        public static void Off()
        {
            if(!on)return;
            on=false;asked=null;muted.Clear();
            InputSystem.onEvent-=Swap;InputSystem.onDeviceChange-=Released;
        }
        // Unity lets go of every key without an event when the window loses focus or the keyboard is unplugged.
        static void Released(InputDevice device,InputDeviceChange change)
        {
            if(device is Keyboard && change is InputDeviceChange.SoftReset or InputDeviceChange.HardReset or InputDeviceChange.Removed or InputDeviceChange.Disconnected)
                {down.Clear();muted.Clear();standIn=Key.None;used=false;}
        }
        static void Apply()
        {
            var game=new List<Key>();var player=new List<Key>(); // The two sides of every move.
            foreach(var move in map.Moves){game.Add(Enum.Parse<Key>(move.Key));player.Add(Enum.Parse<Key>(move.Value));}
            to=game.ToArray();from=player.ToArray();state=new bool[to.Length];
        }
        static void Swap(InputEventPtr sent,InputDevice device)
        {
            if(!(device is Keyboard board) || !sent.IsA<StateEvent>())return;
            now.Clear();
            foreach(var key in board.allKeys)
                if(key!=null && key.ReadValueFromEvent(sent,out float value) && value>.5f)now.Add(key.keyCode);
            muted.IntersectWith(now);                            // A released key works again.
            if(Waiting!=null)
                foreach(var key in now)if(!down.Contains(key)){Choose(board[key]);break;} // Only a key that went down since the last event.
            // Read every key first. The keys trade places, so writing one early would spoil another.
            for(int i=0;i<from.Length;i++)state[i]=now.Contains(from[i]) && !muted.Contains(from[i]);
            foreach(var key in muted)board[key].WriteValueIntoEvent(0f,sent);
            for(int i=0;i<to.Length;i++)board[to[i]].WriteValueIntoEvent(state[i]?1f:0f,sent);
            StandIn(board,sent);
            (down,now)=(now,down);
        }
        /// <summary>
        /// Says in every frame which of the game's keys the prompt on screen offers on E. game: that key, or null when it offers none,
        /// so that a prompt with a real E gets its press at once.
        /// </summary>
        public static void Lend(string game){lent=game==null?Key.None:Enum.Parse<Key>(game);lentAt=Time.frameCount;}
        // Turns E into the key it stands in for. What a press means is settled when it goes down and stays so until it is released,
        // because the prompt often changes under a held key.
        static void StandIn(Keyboard board,InputEventPtr sent)
        {
            bool use=board.eKey.ReadValueFromEvent(sent,out float value) && value>.5f; // E is down, after the player's own keys are in.
            if(!use)standIn=Key.None;
            else if(!used)standIn=Time.frameCount-lentAt<3?lent:Key.None;
            used=use;
            if(standIn==Key.None)return;
            board.eKey.WriteValueIntoEvent(0f,sent);board[standIn].WriteValueIntoEvent(1f,sent);
        }
        // key: pressed just now, so it is the new one. Escape keeps the old one. The game never sees the press itself.
        static void Choose(KeyControl key)
        {
            chosen=key.keyCode;muted.Add(chosen);chosenAt=Time.frameCount;
            string game=asked,name=key.keyCode.ToString();       // The key being changed, and the one pressed.
            if(key.keyCode==Key.Escape){asked=null;Note="";return;}
            string other=null;                                   // Whose key this was, when it was taken.
            foreach(var row in KeyMap.Rows)if(row.Name!=game && map.For(row.Name)==name)other=row.Job;
            string old=For(game);                                // How the key being given up is written.
            if(!Known(name) || !map.Set(game,name)){Note=key.displayName+" is used by the menus. Pick another key.";return;}
            asked=null;Note=other==null?"":other+" is now on "+old+".";
            muted.UnionWith(now);                                // Keys held through the change would turn into other keys.
            Keep();
        }
        static void Keep()
        {
            Apply();
            PlayerPrefs.SetString(Pref,map.Save());PlayerPrefs.Save();
        }
        /// <summary>Waits for a new key for one of the game's keys. The same key again stops waiting.</summary>
        public static void Ask(string game){asked=Waiting==game?null:game;shownAt=Time.frameCount;Note="";}
        public static void Forget()=>asked=null;
        /// <summary>The key page calls this whenever it is drawn. Without it, a key that is waiting is forgotten.</summary>
        public static void Shown(){if(Waiting==null)asked=null;shownAt=Time.frameCount;}
        public static void Reset(){map.Clear();asked=null;Note="";muted.UnionWith(down);Keep();}

        // How a key is written on this player's keyboard, such as "Ö" where an English one has a semicolon.
        static string Label(string name)
        {
            var board=Keyboard.current;
            string shown=board!=null && Enum.TryParse<Key>(name,out var key) && key!=Key.None?board[key].displayName:null;
            return string.IsNullOrEmpty(shown)?name:shown.Length==1?shown.ToUpperInvariant():shown;
        }
        /// <summary>How the key for one of the game's keys is written.</summary>
        public static string For(string game)=>Label(map.For(game));
        /// <summary>A prompt with the player's own keys in it.</summary>
        public static string Say(string text)=>map.Say(text,Label);
    }
}

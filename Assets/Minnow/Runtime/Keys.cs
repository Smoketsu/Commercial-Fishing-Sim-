using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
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
        /// <summary>The game key that is waiting for a new key, or null.</summary>
        public static string Waiting {get;private set;}
        /// <summary>A key is being chosen, or was a moment ago. Menus must not act on that press as well.</summary>
        public static bool Busy=>Waiting!=null || Time.frameCount-chosenAt<3;
        static int chosenAt=-10;                                 // Frame of the last choice.
        /// <summary>What to tell the player about the last change. Empty when there is nothing to say.</summary>
        public static string Note {get;private set;}="";
        public static bool Changed=>map.Changed;

        static bool Known(string name)=>Enum.TryParse<Key>(name,out var key) && key!=Key.None;
        public static void On()
        {
            if(on)return;
            on=true;Waiting=null;Note="";
            map=KeyMap.Load(PlayerPrefs.GetString(Pref,""),Known);
            Apply();
            InputSystem.onEvent+=Swap;
        }
        public static void Off()
        {
            if(!on)return;
            on=false;Waiting=null;
            InputSystem.onEvent-=Swap;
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
            if(Waiting!=null){Choose(board,sent);return;}
            // Read every key first. The keys trade places, so writing one early would spoil another.
            for(int i=0;i<from.Length;i++)state[i]=Down(board,from[i],sent);
            for(int i=0;i<to.Length;i++)board[to[i]].WriteValueIntoEvent(state[i]?1f:0f,sent);
        }
        static bool Down(Keyboard board,Key key,InputEventPtr sent)=>board[key].ReadValueFromEvent(sent,out float value) && value>.5f;
        // The next key pressed is the new one. Escape keeps the old one. The press itself never reaches the game.
        static void Choose(Keyboard board,InputEventPtr sent)
        {
            foreach(var key in board.allKeys)
            {
                if(key==null || !Down(board,key.keyCode,sent))continue;
                sent.handled=true;chosenAt=Time.frameCount;
                string game=Waiting,name=key.keyCode.ToString(); // The key being changed, and the one pressed.
                if(key.keyCode==Key.Escape){Waiting=null;Note="";return;}
                string other=null;                               // Whose key this was, when it was taken.
                foreach(var row in KeyMap.Rows)if(row.Name!=game && map.For(row.Name)==name)other=row.Job;
                string old=For(game);                            // How the key being given up is written.
                if(!map.Set(game,name)){Note=key.displayName+" is used by the menus. Pick another key.";return;}
                Waiting=null;Note=other==null?"":other+" is now on "+old+".";
                Keep();return;
            }
        }
        static void Keep()
        {
            Apply();
            PlayerPrefs.SetString(Pref,map.Save());PlayerPrefs.Save();
        }
        /// <summary>Waits for a new key for one of the game's keys. The same key again stops waiting.</summary>
        public static void Ask(string game){Waiting=Waiting==game?null:game;Note="";}
        public static void Forget()=>Waiting=null;
        public static void Reset(){map.Clear();Waiting=null;Note="";Keep();}

        // How a key is written on this player's keyboard, such as "Ö" where an English one has a semicolon.
        static string Label(string name)
        {
            var board=Keyboard.current;
            string shown=board!=null && Enum.TryParse<Key>(name,out var key) && key!=Key.None?board[key].displayName:null;
            return string.IsNullOrEmpty(shown)?name:shown;
        }
        /// <summary>How the key for one of the game's keys is written.</summary>
        public static string For(string game)=>Label(map.For(game));
        /// <summary>A prompt with the player's own keys in it.</summary>
        public static string Say(string text)=>map.Say(text,Label);
    }
}

using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow.Pots
{
    // Preserve edge time when one Update frame spans several physics ticks.
    public sealed class PotKeyboard : IDisposable
    {
        readonly Queue<(double time, PotKeys key, bool down)> edges = new Queue<(double,PotKeys,bool)>();
        readonly List<InputAction> actions = new List<InputAction>();
        PotKeys held;
        double origin;

        public PotKeyboard()
        {
            Bind("<Keyboard>/space",PotKeys.Brake);
            Bind("<Keyboard>/f",PotKeys.Pull);
            Bind("<Keyboard>/e",PotKeys.Latch);
        }
        void Bind(string path, PotKeys key)
        {
            var a = new InputAction(type: InputActionType.Button, binding: path);
            a.performed += ctx => edges.Enqueue((ctx.time,key,true));
            a.canceled += ctx => edges.Enqueue((ctx.time,key,false));
            actions.Add(a);
            a.Enable();
        }
        public void Begin(int tick)
        {
            edges.Clear();
            origin = Time.realtimeSinceStartupAsDouble - tick / 50.0;
            held = 0;
            var k = Keyboard.current;
            if (k != null && k.spaceKey.isPressed) held |= PotKeys.Brake;
            if (k != null && k.fKey.isPressed) held |= PotKeys.Pull;
        }
        public int Due => (int)Math.Floor((Time.realtimeSinceStartupAsDouble-origin)*50);
        public PotKeys Sample(int tick)
        {
            bool latch=false;
            while (edges.Count>0 && PotInputs.Edge(edges.Peek().time-origin)<=tick)
            {
                var e = edges.Dequeue();
                if (e.key==PotKeys.Latch) latch |= e.down;
                else if(e.down) held |= e.key;
                else held &= ~e.key;
            }
            return latch ? held|PotKeys.Latch : held;
        }
        public void Dispose() { foreach(var a in actions) a.Dispose(); }
    }
}

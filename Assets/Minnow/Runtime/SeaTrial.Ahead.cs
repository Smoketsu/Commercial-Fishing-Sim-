using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;

namespace Minnow
{
    // Does two things while the menu is up that would otherwise stop the game the first time a company opens: it loads the desk's
    // pictures and lettering, and it has the game's own code compiled. Guide: Docs/Speed.md.
    public sealed partial class SeaTrial
    {
        const float AheadSlice=.004f;           // Longest to compile in one frame, seconds. One big method can take longer.
        static readonly List<ResourceRequest> deskAhead=new List<ResourceRequest>(); // The desk's pictures and lettering. Kept, or Unity would drop them again when a scene loads.
        static bool compiled;                   // The code is done. It stays compiled until the program ends.

        void PrepareAhead()
        {
            if(deskAhead.Count==0)
            {
                // The posters of the shop are not here: they are big, and most trips never open them. A name without a picture does no harm.
                var names=new[]{"MenuTable","MenuStamp"}.Concat(PaperLook.Fonts)
                    .Concat(Enum.GetNames(typeof(RegionId)).Select(place=>"MenuCard-"+place)).Concat(Enum.GetNames(typeof(MarketFish)).Select(fish=>"MenuFish-"+fish));
                foreach(string name in names)deskAhead.Add(Resources.LoadAsync(name));
            }
#if !ENABLE_IL2CPP
            if(!compiled)StartCoroutine(CompileAhead()); // IL2CPP builds have nothing left to compile.
#endif
        }
        // On this thread, because compiling a method also sets up the static fields it uses, and some of those only work here.
        // They are set up in the menu then, so none of them may need OnGUI, a trip or a scene object.
        IEnumerator CompileAhead()
        {
            const BindingFlags own=BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.Static|BindingFlags.DeclaredOnly;
            float stop=Time.realtimeSinceStartup+AheadSlice; // When this frame's share is used up, seconds.
            var types=new[]{typeof(SeaTrial)}.Concat(typeof(SeaTrial).Assembly.GetTypes()).Concat(typeof(Deck).Assembly.GetTypes());
            foreach(var type in types)
            {
                if(type.IsInterface || type.ContainsGenericParameters)continue;
                // A static constructor that somebody wrote out works for seconds here: the noise of the coasts. Those stay on the thread that draws them.
                if(type.TypeInitializer!=null && (type.Attributes&TypeAttributes.BeforeFieldInit)==0)continue;
                foreach(var method in type.GetMethods(own).Cast<MethodBase>().Concat(type.GetConstructors(own)))
                {
                    if(method.IsAbstract || method.IsStatic && method.IsConstructor || method.ContainsGenericParameters || (method.Attributes&MethodAttributes.PinvokeImpl)!=0)continue;
                    while(net.IsListening || Time.realtimeSinceStartup>=stop) // Never during a trip.
                    {
                        yield return null;stop=Time.realtimeSinceStartup+AheadSlice;
                    }
                    try{method.MethodHandle.GetFunctionPointer();}catch(Exception){} // Then it fails, and says so, when the game really calls it.
                }
            }
            compiled=true;
            if(Debug.isDebugBuild)Debug.Log("[AHEAD] the game's code is compiled");
        }
    }
}

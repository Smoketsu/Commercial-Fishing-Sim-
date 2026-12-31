using System;

namespace Minnow
{
    /// <summary>The parts of the boat that the shop makes better. Each has two steps up from what comes with the boat.</summary>
    public enum Works : byte { Winch, Engine, Pump, Sonar }

    /// <summary>
    /// One step up for one part of the boat. The company buys it like any other gear, and it goes along to every boat she sails.
    /// Guide: Docs/Upgrades.md.
    /// </summary>
    public sealed class Upgrade
    {
        public readonly Installation Item;  // Its number in the company's orders.
        public readonly Works Part;         // The part it makes better.
        public readonly int Step;           // 1 or 2. Step 2 is sold only to a company that has step 1.
        public readonly int Price;          // Dollars, paid by the company.
        public readonly int Opens;          // Contracts to clear before the shop sells it.
        public readonly string Name,Effect; // What the shop calls it, and what it does.
        Upgrade(Installation item,Works part,int step,int price,string name,string effect)
        {Item=item;Part=part;Step=step;Price=price;Opens=step==1?1:3;Name=name;Effect=effect;}
        // The numbers in Effect are worked out in Refit below. Change both together.
        public static readonly Upgrade[] All={
            new Upgrade(Installation.Winch2,Works.Winch,1,700,"Hydraulic winch","Pulls 20% faster on nets, lines and pots"),
            new Upgrade(Installation.Winch3,Works.Winch,2,2400,"Twin-pump winch","Pulls 40% faster on nets, lines and pots"),
            new Upgrade(Installation.Engine2,Works.Engine,1,900,"Rebuilt engine","10% more speed"),
            new Upgrade(Installation.Engine3,Works.Engine,2,3000,"Turbo diesel","20% more speed"),
            new Upgrade(Installation.Pump2,Works.Pump,1,400,"Big bilge pump","Holds the water level with both seams open"),
            new Upgrade(Installation.Pump3,Works.Pump,2,1200,"Twin bilge pumps","Pumps her dry with both seams open"),
            new Upgrade(Installation.Sonar2,Works.Sonar,1,500,"Color sonar","Sees wider and deeper, names fish 20% sooner"),
            new Upgrade(Installation.Sonar3,Works.Sonar,2,1600,"Twin-beam sonar","Sees wider and deeper, names fish 40% sooner"),
        };
        /// <summary>The upgrade with this number, or null when the item is a boat or a kit.</summary>
        public static Upgrade Of(Installation item)=>Array.Find(All,u=>u.Item==item);
        /// <summary>The upgrade that must be aboard first, or null for step 1.</summary>
        public Upgrade Before=>Step==1?null:Array.Find(All,u=>u.Part==Part && u.Step==1);
    }

    /// <summary>
    /// How good the parts of a company's boat are, and what that does at sea. The host sets it on Watch as a trip begins.
    /// The default is a boat as she was built.
    /// </summary>
    public readonly struct Refit
    {
        public readonly byte Winch,Engine,Pump,Sonar; // Step of each part, 0 as built to 2.
        public Refit(int winch,int engine,int pump,int sonar){Winch=(byte)winch;Engine=(byte)engine;Pump=(byte)pump;Sonar=(byte)sonar;}
        /// <summary>owns: whether the company has an item.</summary>
        public static Refit Of(Func<Installation,bool> owns)
        {
            int Best(Works part){int best=0;foreach(var u in Upgrade.All)if(u.Part==part && u.Step>best && owns(u.Item))best=u.Step;return best;}
            return new Refit(Best(Works.Winch),Best(Works.Engine),Best(Works.Pump),Best(Works.Sonar));
        }
        public float Haul=>1+.2f*Winch;   // What every hauling speed is multiplied by.
        public float Push=>1+.18f*Engine; // What the engine's push is multiplied by. Drag grows with speed, so 18% more push is 10% more speed.
        public int Drain=>3+Pump;         // Water the bilge pump takes out in a tick, in units of Bilge. One open seam lets in 2.
        public int Sight=>2*Sonar;        // Ranks added to each of the captain's three sonar skills.
    }
}

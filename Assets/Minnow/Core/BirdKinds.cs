using System;
using static Minnow.BirdKind;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One bird at one moment.
    public readonly struct Sighting
    {
        public readonly int Id;         // The same bird has the same number all trip, on every computer.
        public readonly BirdKind Kind;  // Which bird.
        public readonly bool Rare;      // One of the trip's few rarities.
        public readonly bool Afloat;    // Sits on the water. Point.Y is then measured from the surface of the sea.
        public readonly V Point;        // Middle of the body, world metres.
        public readonly V Heading;      // Where the bill points, one metre long.
        public readonly float Bank;     // Lean to its right, radians.
        public readonly float Wing;     // Wings above level, radians. Negative on the downstroke.
        public readonly bool Perched;   // Sits on a pile or a roof, wings folded.
        public Sighting(int id,BirdKind kind,bool rare,bool afloat,V point,V heading,float bank,float wing,bool perched=false)
        {Perched=perched;Id=id;Kind=kind;Rare=rare;Afloat=afloat;Point=point;Heading=heading;Bank=bank;Wing=wing;}
    }

    // Add new ones at the end: a kind's number is also its row in the birds' color picture.
    public enum BirdKind : byte
    {
        HerringGull, BlackBackedGull, GlaucousWingedGull, Kittiwake, ArcticTern, GreatSkua, Fulmar, Gannet, ManxShearwater,
        Puffin, TuftedPuffin, HornedPuffin, Murre, Razorbill, BlackGuillemot, CrestedAuklet, KittlitzsMurrelet,
        DoubleCrestedCormorant, PelagicCormorant, Eider, StellersEider, BlackScoter, LongTailedDuck, Harlequin, EmperorGoose, BaldEagle,
        MarbledMurrelet, PigeonGuillemot,
        BlackNoddy, SootyTern, WedgeTailedShearwater, RedFootedBooby, BrownBooby, MaskedBooby, GreatFrigatebird,
        BrownPelican
    }
    // How a bird gets about. Soar: circles high up. Skim: long glides low over the waves. Line: fast, straight and low, in a string.
    public enum BirdWay : byte { Soar, Skim, Line }

    // One kind of bird: its real size and habits, and the colors of its simple shape.
    public sealed class BirdType
    {
        public readonly BirdKind Kind;   // Which bird.
        public readonly string Name;     // English name, shown to players.
        public readonly float Length;    // Bill to tail, metres.
        public readonly float Span;      // Wing tip to wing tip, metres.
        public readonly float Beat;      // Wingbeats a second.
        public readonly float Speed;     // Usual flying speed, metres a second.
        public readonly BirdWay Way;     // How it flies.
        public readonly int Afloat;      // Percent of its flocks that sit on the water instead of flying.
        public readonly bool Dives;      // Slips under water when a boat comes close. Others swim aside.
        public readonly int Least,Most;  // Birds in a flock.
        public readonly float Neck;      // Length of the neck in flight, as a part of Length.
        public readonly float Bill;      // Length of the bill, as a part of Length.
        public readonly float Depth;     // Height of the bill at its base, as a part of Length. Large in puffins.
        // 0xRRGGBB for each BirdShape.Paint, in its order: back, belly, head, face, wing, wing tip, under the wing, bill.
        public readonly int[] Colors;

        BirdType(BirdKind kind,string name,float length,float span,float beat,float speed,BirdWay way,int afloat,bool dives,int least,int most,
            float neck,float bill,float depth,params int[] colors)
        {
            Kind=kind;Name=name;Length=length;Span=span;Beat=beat;Speed=speed;Way=way;Afloat=afloat;Dives=dives;Least=least;Most=most;
            Neck=neck;Bill=bill;Depth=depth;Colors=colors;
        }
        public static BirdType Of(BirdKind kind)=>All[(int)kind];
        // In the order of BirdKind. Sizes are the middle of the range field guides give for adults.
        public static readonly BirdType[] All={
            new BirdType(HerringGull,"Herring gull",.60f,1.40f,2.8f,11,BirdWay.Soar,25,false,1,4,.10f,.09f,.035f,0xaab4bc,0xf0f0ec,0xf2f2ee,0xf2f2ee,0xaab4bc,0x1b1d1f,0xe6e8e8,0xe0b13a),
            new BirdType(BlackBackedGull,"Great black-backed gull",.71f,1.58f,2.4f,11,BirdWay.Soar,25,false,1,2,.10f,.10f,.045f,0x2b2e31,0xf0f0ec,0xf2f2ee,0xf2f2ee,0x2b2e31,0x17191b,0xc9cccd,0xe0b13a),
            new BirdType(GlaucousWingedGull,"Glaucous-winged gull",.62f,1.38f,2.7f,11,BirdWay.Soar,25,false,1,4,.10f,.10f,.04f,0xaeb7bd,0xf0f0ec,0xf2f2ee,0xf2f2ee,0xaeb7bd,0x9ca6ad,0xe6e8e8,0xe0b13a),
            new BirdType(Kittiwake,"Black-legged kittiwake",.40f,.98f,3.4f,12,BirdWay.Soar,15,false,2,6,.09f,.08f,.03f,0x99a4ad,0xf3f3f0,0xf5f5f2,0xf5f5f2,0xa3adb5,0x141618,0xeceeee,0xd9c04a),
            new BirdType(ArcticTern,"Arctic tern",.35f,.79f,3.2f,10,BirdWay.Soar,0,false,2,6,.08f,.11f,.022f,0xb3bcc2,0xe2e6e8,0x18191b,0xf1f1ee,0xb9c1c7,0x8c959c,0xeceeee,0xb3262a),
            new BirdType(GreatSkua,"Great skua",.56f,1.34f,2.8f,13,BirdWay.Soar,20,false,1,1,.09f,.08f,.04f,0x57473a,0x6b5848,0x4a3c31,0x5a4a3d,0x503f33,0x2b231d,0x5f4f42,0x26241f),
            new BirdType(Fulmar,"Northern fulmar",.47f,1.07f,4.2f,13,BirdWay.Skim,20,false,1,5,.08f,.08f,.05f,0x9aa2a6,0xeeeeea,0xf0f0ec,0xf0f0ec,0x949ca1,0x7b8388,0xe4e6e6,0xb7b27a),
            new BirdType(Gannet,"Northern gannet",.93f,1.75f,2.9f,15,BirdWay.Skim,5,false,1,5,.18f,.11f,.04f,0xf4f4f0,0xf4f4f0,0xe6cf94,0xe6cf94,0xf4f4f0,0x17181a,0xf0f0ee,0xa9b7c2),
            new BirdType(ManxShearwater,"Manx shearwater",.34f,.82f,4.5f,13,BirdWay.Skim,10,false,1,1,.08f,.10f,.025f,0x1e1f21,0xf0f0ec,0x1e1f21,0xdcdcd8,0x1e1f21,0x141517,0xe8e8e4,0x2a2b2d),
            new BirdType(Puffin,"Atlantic puffin",.28f,.55f,7,17,BirdWay.Line,55,true,3,9,.05f,.13f,.15f,0x17181b,0xf0f0ec,0x17181b,0xdcdcd8,0x17181b,0x17181b,0x7d8083,0xe0622a),
            new BirdType(TuftedPuffin,"Tufted puffin",.38f,.64f,6.5f,17,BirdWay.Line,55,true,2,6,.05f,.12f,.14f,0x17181a,0x1c1d1f,0x17181a,0xf0eedf,0x17181a,0x17181a,0x33363a,0xe2662c),
            new BirdType(HornedPuffin,"Horned puffin",.38f,.58f,6.7f,17,BirdWay.Line,55,true,2,6,.05f,.12f,.14f,0x17181a,0xf0f0ec,0x17181a,0xf3f3ef,0x17181a,0x17181a,0x77797c,0xe8b53a),
            new BirdType(Murre,"Common murre",.42f,.68f,7,18,BirdWay.Line,55,true,3,9,.09f,.12f,.035f,0x2d2723,0xf0f0ec,0x2a2420,0x2a2420,0x2d2723,0x231e1b,0xc4c4c0,0x18191a),
            new BirdType(Razorbill,"Razorbill",.40f,.66f,7,17,BirdWay.Line,55,true,2,6,.07f,.09f,.075f,0x131416,0xf0f0ec,0x131416,0x131416,0x131416,0x131416,0xcfcfcb,0x0f1011),
            new BirdType(BlackGuillemot,"Black guillemot",.33f,.55f,7.5f,15,BirdWay.Line,70,true,1,4,.07f,.10f,.03f,0x141517,0x161719,0x141517,0x141517,0xe9e9e5,0x141517,0xe9e9e5,0x17181a),
            new BirdType(CrestedAuklet,"Crested auklet",.24f,.44f,8.5f,16,BirdWay.Line,50,true,8,14,.05f,.08f,.06f,0x2a2b2e,0x5a5c60,0x26272a,0x3a3b3e,0x2a2b2e,0x222326,0x55575b,0xb5642e),
            new BirdType(KittlitzsMurrelet,"Kittlitz's murrelet",.24f,.43f,8.5f,18,BirdWay.Line,80,true,1,2,.05f,.06f,.03f,0x8d7d66,0xd9d2c2,0x8d7d66,0xcdc3b0,0x7c6e5a,0x4d463c,0x9a917f,0x26241f),
            new BirdType(DoubleCrestedCormorant,"Double-crested cormorant",.80f,1.20f,4.6f,16,BirdWay.Line,35,true,1,5,.24f,.09f,.025f,0x1c1f20,0x1a1c1d,0x1c1f20,0x2a2622,0x23282a,0x17191a,0x232627,0xc98a35),
            new BirdType(PelagicCormorant,"Pelagic cormorant",.68f,.99f,4.9f,16,BirdWay.Line,35,true,1,5,.23f,.08f,.018f,0x10201c,0x0f1a18,0x14182a,0x14182a,0x12241f,0x0d1514,0x1a2322,0x1c1a19),
            new BirdType(Eider,"Common eider",.61f,.98f,5,17,BirdWay.Line,80,true,5,12,.12f,.12f,.055f,0xf0efe8,0x131415,0xeeeee8,0xc4d8bd,0xeeeee8,0x17181a,0xdedfdc,0x9aa27f),
            new BirdType(StellersEider,"Steller's eider",.45f,.73f,6,18,BirdWay.Line,80,true,2,4,.09f,.09f,.045f,0x1c2030,0xb9713e,0xeeeee8,0xeeeee8,0xe8e8e2,0x1c1e24,0xe6e6e2,0x6c7a86),
            new BirdType(BlackScoter,"Black scoter",.48f,.72f,6.5f,18,BirdWay.Line,85,true,6,14,.10f,.09f,.055f,0x111213,0x131415,0x111213,0x111213,0x151617,0x111213,0x4c4e50,0xe8a02c),
            new BirdType(LongTailedDuck,"Long-tailed duck",.50f,.72f,6.5f,19,BirdWay.Line,80,true,4,10,.09f,.07f,.045f,0x3a2f29,0xf0f0ec,0xf2f2ee,0x9d9389,0x2b2420,0x1f1a17,0x3f3833,0xd98f94),
            new BirdType(Harlequin,"Harlequin duck",.42f,.66f,6.8f,17,BirdWay.Line,80,true,2,8,.09f,.06f,.04f,0x3e5468,0x7c4230,0x35495c,0xeeeee8,0x3a4a5a,0x23292f,0x4b4540,0x8b98a3),
            new BirdType(EmperorGoose,"Emperor goose",.68f,1.19f,4.2f,17,BirdWay.Line,75,false,4,10,.17f,.06f,.045f,0x76828b,0x7d8890,0xf0f0ec,0xf0f0ec,0x76828b,0x33373b,0x858f96,0xd99aa0),
            new BirdType(BaldEagle,"Bald eagle",.85f,2.05f,2.3f,11,BirdWay.Soar,0,false,1,1,.10f,.08f,.06f,0x38291e,0x38291e,0xf2f1ea,0xf2f1ea,0x3b2b20,0x261b14,0x35271d,0xe8bb35),
            new BirdType(MarbledMurrelet,"Marbled murrelet",.25f,.41f,8.5f,20,BirdWay.Line,80,true,2,6,.05f,.07f,.03f,0x4a3b2f,0x8a7764,0x43362b,0x5a4a3c,0x40332a,0x2e251f,0x5d5045,0x1f1c1a),
            new BirdType(PigeonGuillemot,"Pigeon guillemot",.33f,.58f,7.5f,15,BirdWay.Line,70,true,1,5,.07f,.10f,.03f,0x141517,0x161719,0x141517,0x141517,0xe9e9e5,0x141517,0x4a4c4f,0x17181a),
            new BirdType(BlackNoddy,"Black noddy (noio)",.37f,.70f,4.4f,11,BirdWay.Skim,10,false,3,9,.09f,.12f,.022f,0x2b2a2b,0x2d2c2d,0xc9ccce,0x3a393a,0x2a292a,0x1c1b1c,0x3f3e3f,0x141414),
            new BirdType(SootyTern,"Sooty tern",.40f,.86f,3.2f,11,BirdWay.Soar,0,false,3,9,.08f,.11f,.024f,0x1d1e20,0xf2f2ee,0x1b1c1e,0xf2f2ee,0x1f2022,0x151617,0xdcdedd,0x141414),
            new BirdType(WedgeTailedShearwater,"Wedge-tailed shearwater",.43f,1.00f,3.6f,12,BirdWay.Skim,15,false,2,7,.08f,.10f,.026f,0x5a4d42,0xdad5cb,0x54483e,0x6a5d51,0x4b4037,0x2c2621,0xcfcabf,0x6a6f74),
            new BirdType(RedFootedBooby,"Red-footed booby",.72f,1.42f,3.0f,14,BirdWay.Skim,5,false,1,5,.16f,.12f,.04f,0xf2f1ea,0xf2f1ea,0xeadfb8,0xeadfb8,0xf0efe8,0x1a1a1b,0xe9e8e2,0x8fb4cf),
            new BirdType(BrownBooby,"Brown booby",.73f,1.45f,3.0f,14,BirdWay.Skim,5,false,1,3,.16f,.12f,.04f,0x46382e,0xf0efe9,0x43362c,0x43362c,0x46382e,0x2a221c,0xc9c5bc,0xd8cf9a),
            new BirdType(MaskedBooby,"Masked booby",.83f,1.60f,2.9f,14,BirdWay.Skim,5,false,1,2,.16f,.11f,.04f,0xf4f3ee,0xf4f3ee,0xf4f3ee,0x1d1d1f,0xf2f1ec,0x18181a,0xeeede8,0xd9bf52),
            new BirdType(GreatFrigatebird,"Great frigatebird",.93f,2.15f,1.6f,10,BirdWay.Soar,0,false,1,3,.08f,.12f,.022f,0x17191a,0x1a1b1c,0x15181a,0x15181a,0x1b1a19,0x121213,0x1e1f20,0x6f7478),
            new BirdType(BrownPelican,"Brown pelican",1.26f,2.10f,2.0f,10,BirdWay.Soar,100,false,6,6,.12f,.27f,.045f,0x6e6a66,0x4a3f38,0xf0e9d2,0xe9d9a4,0x77736e,0x232122,0x6f6b68,0xb88f58), // In no region's roll: BirdLife puts them near every berth.
        };
    }

    // Which birds live in a region, taken from records of the real place the region stands for. Sources are in Docs/Birds.md.
    public sealed class BirdRoll
    {
        public readonly BirdKind[] Common; // Seen all day. A kind listed twice is twice as likely.
        public readonly BirdKind[] Colony; // Breeds on the sea stacks here, and flies round them. Empty where there are none, or in winter.
        public readonly BirdKind[] Feeders;// Dives over schools of fish here.
        public readonly BirdKind Rare;     // Real, but few people see it here.
        public int Tries=2;                // Flocks each square of sea has room for, at most 4, or 2 where there are colonies. Squares near land lose some.
        public BirdKind[] Harbor=none;     // Kinds that circle near the berth all trip, one big flock for each entry.
        BirdRoll(BirdKind rare,BirdKind[] feeders,BirdKind[] colony,params BirdKind[] common){Rare=rare;Feeders=feeders;Colony=colony;Common=common;}
        public V[] Perches=nowhere;        // Places near the berth where one of the harbor's kinds can sit, metres east, up and north of it. Some are taken each trip.
        public V[] Rafts=nowhere;          // Open water where a few of them float, measured the same way.
        public V? Pod;                     // Open water where the pelicans float, measured the same way. Null where BirdLife finds deep water for them itself.
        static readonly V[] nowhere=Array.Empty<V>();
        static readonly BirdKind[] none=Array.Empty<BirdKind>();
        // Seward's places. BirdsPerched checks them against the scenery of SoundingArt.
        static readonly V[] sewardPerches={
            // Tops of tarred piles that hold the floats.
            new V(-.47f,4.16f,47.88f),new V(25.49f,4.41f,-47.31f),new V(30.28f,4.24f,51.51f),new V(-34,4.42f,50.43f),new V(-30.48f,4.22f,63.37f),new V(44.95f,4.69f,-56.43f),
            new V(-51.11f,4.12f,52.01f),new V(25.53f,4.69f,-74.74f),new V(-63.61f,4.3f,51.81f),new V(72.16f,4.65f,-43.26f),new V(-47.92f,4.8f,81.41f),new V(44.99f,4.27f,-83.85f),
            // Along the ridges of three roofs on the shore.
            new V(38.24f,9.09f,51.88f),new V(39.63f,9.09f,51.97f),new V(40.72f,9.09f,52.04f),new V(43.66f,9.09f,52.23f),new V(44.75f,9.09f,52.3f),new V(45.84f,9.09f,52.37f),
            new V(49.09f,9.09f,52.58f),new V(51.26f,9.09f,52.72f),new V(-84.44f,7.26f,53.41f),new V(-83.23f,7.26f,53.43f),new V(-80.66f,7.26f,53.46f),new V(-79.21f,7.26f,53.48f),
            new V(-28.85f,8.91f,98.64f),new V(-27.8f,8.91f,98.73f),new V(-26.54f,8.91f,98.83f)};
        static readonly V[] sewardRafts={new V(-4,0,-52),new V(-40,0,-40),new V(48,0,-28)}; // Off the way out, and too far away for a berthed boat to scare.
        // In the order of RegionId.
        static readonly BirdRoll[] all={
            // Gull Inlet: Penobscot Bay, Maine, in summer.
            new BirdRoll(Puffin,new[]{HerringGull,ArcticTern,HerringGull},none,
                HerringGull,HerringGull,Eider,Eider,DoubleCrestedCormorant,BlackGuillemot,BlackBackedGull,ArcticTern),
            // Bell Bank: Siglufjordur, north Iceland, in summer.
            new BirdRoll(GreatSkua,new[]{Kittiwake,ArcticTern},none,
                ArcticTern,ArcticTern,Eider,Eider,Fulmar,Fulmar,Kittiwake,HerringGull,BlackBackedGull),
            // Needle Sound: the Westman Islands, south Iceland, in summer.
            new BirdRoll(ManxShearwater,new[]{Gannet,Kittiwake},new[]{Puffin,Gannet,Murre,Fulmar,Kittiwake,Puffin},
                Puffin,Puffin,Puffin,Gannet,Fulmar,Murre,Razorbill,Kittiwake),
            // Ice Strait: Shelikof Strait and Kodiak, Alaska, in winter.
            new BirdRoll(TuftedPuffin,new[]{GlaucousWingedGull},none,
                BlackScoter,LongTailedDuck,Murre,GlaucousWingedGull,GlaucousWingedGull,Harlequin,EmperorGoose,PelagicCormorant,CrestedAuklet,BaldEagle),
            // The White Shelf: Unalaska, Alaska, in winter.
            new BirdRoll(StellersEider,new[]{GlaucousWingedGull,Fulmar},none,
                BlackScoter,BlackScoter,PelagicCormorant,PigeonGuillemot,EmperorGoose,Harlequin,GlaucousWingedGull,Murre,Fulmar,BaldEagle),
            // The Sounding: Seward, Alaska, in summer.
            new BirdRoll(KittlitzsMurrelet,new[]{Kittiwake,GlaucousWingedGull},none,
                GlaucousWingedGull,GlaucousWingedGull,GlaucousWingedGull,GlaucousWingedGull,GlaucousWingedGull,GlaucousWingedGull,Kittiwake,Kittiwake,Kittiwake,
                MarbledMurrelet,MarbledMurrelet,MarbledMurrelet,PigeonGuillemot,PigeonGuillemot,
                Murre,TuftedPuffin,HornedPuffin,PelagicCormorant,ArcticTern,BaldEagle){Tries=4,Harbor=new[]{GlaucousWingedGull,Kittiwake,GlaucousWingedGull}, // The bay is narrow, so many flocks find no room.
                Perches=sewardPerches,Rafts=sewardRafts,Pod=new V(48,0,8)},
            // Noio Bay: Kaneohe Bay and Moku Manu, Oahu, Hawaii, in summer.
            // Every three of its feeders in a row, as over one school, have two big dark kinds, so that a crew sees the flock from afar.
            new BirdRoll(MaskedBooby,new[]{BrownBooby,BlackNoddy,GreatFrigatebird,BrownBooby,SootyTern,GreatFrigatebird},none,
                SootyTern,SootyTern,SootyTern,BlackNoddy,BlackNoddy,WedgeTailedShearwater,WedgeTailedShearwater,RedFootedBooby,RedFootedBooby,BrownBooby,GreatFrigatebird),
        };
        public static BirdRoll Of(RegionId region)=>all[(int)region];
    }
}

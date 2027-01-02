using UnityEngine;

namespace Minnow
{
    /// <summary>
    /// Someone who works ashore, drawn with the crew models. The harbor's own motion says where hips, feet and hands go.
    /// An unseen stand takes that pose and the figure on it bends to match, as it does for the crew aboard. Cosmetic only.
    /// </summary>
    public sealed class DockHand
    {
        // Farthest a figure is drawn from the camera, metres. Beyond it, or closer on Low graphics, the harbor's simple shapes stand in.
        // shortcut: figures are only hidden, never simplified. Merge their skinned pieces if five of them near at once cost too much.
        const float Near=45,NearLow=20;
        const float Sleeve=.56f;                                 // Length of a stand's arm, shoulder to glove, metres.
        // Who they are: items from Wardrobe.json, in the order of its slots: body, outfit, skin, eyes, nose, mouth, beard, hair, dye, hat.
        public static readonly string[]
            Pusher={"Fisherman","oilskins","Sunburnt","sleepy","spud","grump","beard","fringe","Grey","beanie"},
            Signaller={"Beanpole","raincoat","Brown","wonky","hook","grin","handlebar","none","Black","souwester"},
            Sorter={"Nugget","oilskins","Olive","worried","bulb","grump","walrus","fringe","Brown","beanie"},
            Sol={"Fisherman","oilskins","Tan","sleepy","bulb","grin","beard","fringe","Brown","beanie"},
            Mac={"Beanpole","oilskins","Brown","fierce","droop","grump","walrus","fringe","Black","beanie"},
            // The keepers of Lantern Row, see LanternRow.Staff.
            Barkeep={"Fisherman","holiday","Sunburnt","sleepy","spud","grump","walrus","none","Grey","none"},
            Croupier={"Beanpole","lifevest","Olive","wide","hook","beam","handlebar","fringe","Black","captain"},
            Pearl={"Nugget","raincoat","Peach","wide","button","beam","none","shaggy","White","duck"};

        public struct Pose
        {
            public Vector3 Hip;public Quaternion Body;           // Hips in the world, and the lean and turn of the back.
            public float StandingHip;                            // Height of the hips above the ground when standing straight, metres.
            public Quaternion Feet;                              // Which way the boots point.
            public Vector3 LeftFoot,RightFoot,LeftHand,RightHand; // Ankles and palms in the world.
            public bool LeftHolds,RightHolds;                    // That hand goes to its point. Otherwise the arm hangs.
            public Vector3 Line;                                 // Way a rope runs through both fists, unit, or zero when they hold no rope.
            public float Look;                                   // How far the face looks down against the back, degrees.
        }

        readonly Transform stand;
        readonly CrewFigure figure;
        readonly Transform[] boots=new Transform[2],arms=new Transform[2]; // The stand's parts, left then right.

        DockHand(Transform parent,CrewCloset closet,int[] worn)
        {
            stand=CrewCreator.Stand(parent);
            foreach(Transform part in stand)
            {
                if(part.name=="Boot")boots[boots[0] ? 1:0]=part;else arms[arms[0] ? 1:0]=part; // Left ones come first.
            }
            figure=CrewFigure.Dress(stand,closet,worn);
        }
        // Item numbers for look, one a slot. A name the wardrobe no longer has gives the first item.
        static int[] Worn(CrewWardrobe clothes,string[] look)
        {
            var worn=new int[clothes.Slots.Length];
            for(int i=0;i<worn.Length && i<look.Length;i++)worn[i]=Mathf.Max(0,System.Array.IndexOf(clothes.Slots[i].Items,look[i]));
            return worn;
        }
        /// <summary>One new worker, or null when this build has no crew models. parent: goes away with it. look: see the lists above.</summary>
        public static DockHand Hire(Transform parent,CrewCloset closet,string[] look)=>
            closet && closet.wardrobe ? new DockHand(parent,closet,Worn(closet.Clothes,look)):null;
        /// <summary>One of the women outside Madam Pearl's, or null when this build has no models of them. closet: theirs. who: 0 to 2, as in LanternRow.Ladies.</summary>
        public static DockHand Lady(Transform parent,CrewCloset closet,int who)=>
            closet && closet.wardrobe ? new DockHand(parent,closet,closet.Clothes.Looks[who].Worn):null;
        /// <summary>True when a figure at distance metres from the camera should be drawn. low: Low graphics.
        /// shown: it is drawn now, and stays for 2 m more so that it does not flicker at the edge.</summary>
        public static bool Close(float distance,bool low,bool shown)=>distance<(low?NearLow:Near)+(shown?2:0);
        public void Show(bool on){if(stand.gameObject.activeSelf!=on)stand.gameObject.SetActive(on);}
        public void Take(in Pose p)
        {
            // The hips are the hinge: the stand turns about them, and the feet stay where they are.
            stand.SetPositionAndRotation(p.Hip-p.Body*new Vector3(0,p.StandingHip,0),p.Body);
            Plant(boots[0],p.LeftFoot,p.Feet);Plant(boots[1],p.RightFoot,p.Feet);
            Reach(arms[0],p.LeftHand,p.LeftHolds);Reach(arms[1],p.RightHand,p.RightHolds);
            if(p.Line!=Vector3.zero)                             // Fists over the rope from the outside, forefingers toward where it comes from.
            {
                var right=Vector3.Cross(Vector3.up,p.Line);
                figure.Grasp(0,p.LeftHand,right*.35f-Vector3.up,p.Line);
                figure.Grasp(1,p.RightHand,right*-.35f-Vector3.up,p.Line);
            }
            figure.Feel(new Sailor{Pitch=p.Look},false);
            // Hands that work keep the eyes on the work. Otherwise they shift their weight and look around a little.
            bool idle=!p.LeftHolds || !p.RightHolds;
            figure.Move(new CrewMotion.State{Sway=idle ? .8f:.4f,Glance=idle ? .5f:0});
        }
        /// <summary>Stands still with hanging arms and looks around a little. feet: world. way: where they face.</summary>
        public void Wait(Vector3 feet,Quaternion way)
        {
            Take(new Pose{Hip=feet+Vector3.up*InletMotionSet.Hip,Body=way,StandingHip=InletMotionSet.Hip,Feet=way,
                LeftFoot=feet+way*InletMotionSet.Boot(-1).U(),RightFoot=feet+way*InletMotionSet.Boot(1).U()});
        }
        /// <summary>A woman outside Madam Pearl's: hands on her hips, and every few seconds a grand gesture. feet: world. way: where she faces.
        /// who: 0 waves with both arms, 1 salutes, 2 pats her tower of hair. clock: seconds, different for each of them.</summary>
        public void Charm(Vector3 feet,Quaternion way,int who,float clock)
        {
            float since=Mathf.Repeat(clock,6+who);               // Seconds since the gesture began. It takes 3.6.
            float up=Mathf.SmoothStep(0,1,Mathf.Min(since,3.6f-since)/.4f); // How far the hands are in it, 0 to 1.
            float beat=Mathf.Sin(clock*8);                       // Of the waving and the patting, -1 to 1.
            Take(new Pose{Hip=feet+way*new Vector3(.025f*Mathf.Sin(clock*1.9f),InletMotionSet.Hip-(who==0 ? .03f*up*Mathf.Abs(beat):0),0), // The first one bounces.
                Body=way,StandingHip=InletMotionSet.Hip,Feet=way,
                LeftFoot=feet+way*InletMotionSet.Boot(-1).U(),RightFoot=feet+way*InletMotionSet.Boot(1).U()});
            // Open hands. side: 0 left, 1 right. palm, fingers, thumb: where the middle of the palm goes in the gesture, and the ways the fingers and the
            // thumb point, for a right hand, from her feet: outwards, up and ahead, metres. share: how much of the gesture this hand makes.
            void Hand(int side,Vector3 palm,Vector3 fingers,Vector3 thumb,float share)
            {
                var mirror=new Vector3(side*2-1,1,1);              // Turns outwards into her right or left.
                Vector3 Way(Vector3 hip,Vector3 then)=>way*Vector3.Scale(Vector3.Lerp(hip,then,share),mirror); // From the hand on her hip to the gesture.
                figure.Press(side,feet+Way(new Vector3(.155f,.98f,.03f),palm),Way(new Vector3(-.45f,-.35f,.8f),fingers),Way(new Vector3(0,.9f,.4f),thumb));
            }
            Vector3 wave=new Vector3(.36f+.12f*beat,1.68f,.12f),tip=new Vector3(.45f*beat,1,0);
            Hand(0,wave,tip,Vector3.left,who==0 ? up:0);
            if(who==0)Hand(1,wave,tip,Vector3.left,up);
            if(who==1)Hand(1,new Vector3(.24f,1.56f,.13f),new Vector3(-.8f,.4f,.1f),new Vector3(0,-.6f,-.8f),up);
            if(who==2)Hand(1,new Vector3(.13f+.02f*beat,1.72f,.03f),new Vector3(-.5f,.8f,0),Vector3.back,up);
            if(up>0)figure.Smile();
        }
        static void Plant(Transform boot,Vector3 at,Quaternion turn)=>boot.SetPositionAndRotation(at,turn);
        // As ShipView.Reach. An arm of any length but 1 counts as holding something.
        static void Reach(Transform arm,Vector3 point,bool holds)
        {
            var way=arm.parent.InverseTransformPoint(point)-arm.localPosition; // From the shoulder, in the stand's frame.
            arm.localRotation=holds?Quaternion.FromToRotation(Vector3.down,way):Quaternion.identity;
            arm.localScale=holds?new Vector3(1,Mathf.Clamp(way.magnitude/Sleeve,.55f,1.4f),1):Vector3.one;
        }
    }
}

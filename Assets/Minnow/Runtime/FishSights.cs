using System.Collections.Generic;
using UnityEngine;

namespace Minnow
{
    /// <summary>The fish drawn in this frame, so that a player can read one by looking at it. Guide: Docs/Fish-Size.md.</summary>
    public sealed class FishSights
    {
        const float Reach=3;                    // Farthest a fish can be read, metres from the eye.
        const float Near=.05f,Thick=.14f;       // How far beside a fish the look may pass: metres, and a share of its length more.
        struct Sight
        {
            public Vector3 Nose,Tail;           // Its two ends in the world.
            public MarketFish Kind;
            public FishMark Mark;               // Its size and freshness.
        }
        readonly List<Sight> seen=new List<Sight>();
        readonly List<FishMark> held=new List<FishMark>(); // Fish in this player's own hands,
        MarketFish heldKind;                               // and their kind.
        /// <summary>Call before the first fish of a frame is drawn.</summary>
        public void Clear(){seen.Clear();held.Clear();}
        /// <summary>A fish that was just drawn. nose, tail: its ends in the world. mine: this player holds it.</summary>
        public void Add(Vector3 nose,Vector3 tail,MarketFish kind,FishMark mark,bool mine=false)
        {
            if(mine){heldKind=kind;held.Add(mark);}
            else seen.Add(new Sight{Nose=nose,Tail=tail,Kind=kind,Mark=mark});
        }
        /// <summary>
        /// Name, length and freshness of the fish that the camera eye looks at, or for those in this player's hands when it looks at none. Null without either.
        /// at: where the words go. grade: 0 fresh, 1 starting to spoil, 2 spoiled, see FishMark. aimed: it is one they look at.
        /// </summary>
        // shortcut: it does not test what stands between the eye and the fish, so one just behind a box can be read. Cast a ray when that bothers anybody.
        public string Read(Transform eye,out Vector3 at,out int grade,out bool aimed)
        {
            int best=-1;float least=1;          // The fish nearest to the look, and how near: 1 is the limit.
            for(int i=0;i<seen.Count;i++)
            {
                var s=seen[i];
                float miss=FishMark.Miss(eye.position.N(),eye.forward.N(),s.Nose.N(),s.Tail.N(),Reach);
                if(miss<0)continue;
                miss/=Near+Thick*(s.Nose-s.Tail).magnitude;
                if(miss<least){least=miss;best=i;}
            }
            aimed=best>=0;grade=0;
            if(aimed)
            {
                var s=seen[best];
                at=(s.Nose+s.Tail)*.5f+Vector3.up*(.05f+.12f*(s.Nose-s.Tail).magnitude);
                grade=s.Mark.Grade;return s.Mark.Label(s.Kind);
            }
            at=eye.TransformPoint(new Vector3(0,-.05f,.7f)); // Above the hands.
            foreach(var m in held)grade=Mathf.Max(grade,m.Grade);
            return held.Count==0?null:FishMark.Label(heldKind,held);
        }
    }
}

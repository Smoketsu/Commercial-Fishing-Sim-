using System.Collections.Generic;
using UnityEngine;

namespace Minnow
{
    // Bends one detailed work glove. The model is a left hand, with its origin at the wrist, fingers along +Z and the back of
    // the hand along +Y. A right hand is the same model with its X scale set to -1, so one set of angles suits both.
    // Bone names come from Tools/Astra/rig_glove.py. Their own axes don't matter here, only how they point at rest.
    public sealed class GloveHand
    {
        const int Hand=0,Cuff=1,Thumb=2,Finger=4;                // First index of each part in the lists below. Fingers take three each.
        static readonly string[] Names={"Hand","Cuff","Thumb1","Thumb2","Index1","Index2","Index3","Middle1","Middle2","Middle3",
            "Ring1","Ring2","Ring3","Little1","Little2","Little3"};
        // Where the end of the thumb points on the unbent model: from its last joint to its tip in rig_glove.py's JOINTS.
        static readonly Vector3 ThumbTip=new Vector3(-.0101f,-.0096f,.0459f);
        readonly Transform root;                                 // The whole glove, at the wrist.
        readonly Transform[] bones=new Transform[Names.Length];
        readonly Quaternion[] rest=new Quaternion[Names.Length]; // How each bone lies on the unbent model, seen from root.
        readonly Vector3[] ways=new Vector3[4];                  // Where each finger points on the unbent model.

        // glove: a copy of the WorkGlove model that has not been bent yet. right: make it a right hand.
        public GloveHand(Transform glove,bool right)
        {
            root=glove;
            var found=new Dictionary<string,Transform>();        // Every part of the model by name.
            foreach(var part in glove.GetComponentsInChildren<Transform>(true))found[part.name]=part;
            for(int i=0;i<Names.Length;i++)
            {
                if(!found.TryGetValue(Names[i],out bones[i]))throw new System.InvalidOperationException("WorkGlove has no bone "+Names[i]);
                rest[i]=Quaternion.identity;
                for(var at=bones[i];at!=glove;at=at.parent)rest[i]=at.localRotation*rest[i];
            }
            for(int j=0;j<4;j++)
                ways[j]=glove.InverseTransformVector(bones[Finger+3*j+2].position-bones[Finger+3*j].position).normalized;
            foreach(var skin in glove.GetComponentsInChildren<SkinnedMeshRenderer>(true))skin.updateWhenOffscreen=true; // Bent fingers leave the resting bounds.
            if(right){var size=glove.localScale;size.x=-size.x;glove.localScale=size;}
        }
        public void Show(bool on){if(root.gameObject.activeSelf!=on)root.gameObject.SetActive(on);}

        // Puts the glove at hand and closes it. turn: how it lies. arm: from the wrist toward the elbow. All in the parent's frame.
        public void Bend(SeaMotion.Palm hand,Quaternion turn,Vector3 arm,bool scissors)
        {
            root.localPosition=hand.Wrist.U();root.localRotation=turn;
            Bend(hand.Curl,scissors,Quaternion.Inverse(turn)*arm);
        }
        // Closes the hand round something. All places and directions are in the world. centre: middle of what is held.
        // forward: from the wrist to the knuckles. thumb: the way along the held bar to the thumb's side, made square to forward.
        // depth: how far the wrist's middle line passes from centre, metres. curl: 0 open to 1 fist. Returns the wrist.
        public Vector3 Grasp(Vector3 centre,Vector3 forward,Vector3 thumb,float depth,float curl,Vector3 elbow)
        {
            forward=forward.normalized;
            var up=Vector3.Cross(forward,root.localScale.x<0 ? -thumb:thumb).normalized; // Out of the back of the hand.
            var turn=Quaternion.LookRotation(forward,up);
            var wrist=centre-forward*.07f+up*depth;              // Held in the palm, just behind the knuckles.
            root.SetPositionAndRotation(wrist,turn);
            Bend(curl,false,Quaternion.Inverse(turn)*(elbow-wrist));
            return wrist;
        }
        // Closes the hand. curl: 0 open to 1 fist, the same measure as SeaMotion.Palm. scissors: index and middle finger stay out.
        // arm: from the wrist toward the elbow, in the glove's own frame. The cuff follows it.
        // The angles are those of the drawn hands in Oilskins.Arm, so grips made for them still fit.
        public void Bend(float curl,bool scissors,Vector3 arm)
        {
            if(root.localScale.x<0)arm.x=-arm.x;                 // Into the frame of the left hand that the model is.
            Turn(Cuff,rest[Hand],Quaternion.FromToRotation(Vector3.back,arm)*rest[Cuff]);
            for(int j=0;j<4;j++)
            {
                bool blade=scissors && j<2;                      // This finger is held out.
                float close=scissors ? blade ? 0:1:curl;
                float bend=Mathf.Clamp01(close+(j-1.5f)*.075f*Mathf.Sin(Mathf.PI*close));
                var way=new Vector3((1.5f-j)*(blade ? .22f:.081f)*(1-close),0,1).normalized; // The finger seen from above, fanned out when open.
                var hinge=Vector3.Cross(way,Vector3.down);       // Turning about it brings the finger into the palm.
                var lay=Quaternion.FromToRotation(ways[j],way);
                var above=rest[Hand];                            // Bone that carries this one, as it lies now.
                for(int k=0;k<3;k++)
                {
                    int i=Finger+3*j+k;
                    var now=Quaternion.AngleAxis((.025f+bend*(.49f+.85f*k))*Mathf.Rad2Deg,hinge)*lay*rest[i];
                    Turn(i,above,now);
                    above=now;
                }
            }
            float grip=scissors ? 1:curl;
            var tip=new Vector3(.22f-1.18f*grip,-.21f-.73f*grip,1); // The thumb's end folds across the palm.
            Turn(Thumb+1,rest[Thumb],Quaternion.FromToRotation(ThumbTip,tip)*rest[Thumb+1]);
        }
        // i: bone. above: how its parent lies. now: how it should lie. Both seen from root.
        void Turn(int i,Quaternion above,Quaternion now)=>bones[i].localRotation=Quaternion.Inverse(above)*now;
    }
}

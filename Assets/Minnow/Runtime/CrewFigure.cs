using UnityEngine;
using Palm=Minnow.SeaMotion.Palm;

namespace Minnow
{
    // What a face shows. Cosmetic only.
    public enum Mood : byte { Calm, Grin, Glance, Alarm, Strain, Sheepish }

    /// <summary>
    /// The modelled fisherman. The box crew member stays underneath, unseen, and keeps taking every pose the game
    /// gives it. After each frame's posing this reads the boxes and bends real joints to match, so nothing that
    /// moves the crew has to know about the skeleton. Tools/Crew makes the model.
    /// </summary>
    [DefaultExecutionOrder(10000)]                               // After every LateUpdate that poses the boxes.
    public sealed class CrewFigure : MonoBehaviour
    {
        public SkinnedMeshRenderer skin,ice,grips;               // The body, its icicles and its handling cuffs.
        public Texture2D clean,frost;                            // Paint without and with frost.
        public Transform[] boots=new Transform[2],shoulders=new Transform[2]; // Boxes to follow, left then right.

        const float Stand=1.78f;                                 // Height the box crew is drawn at, metres.
        static readonly string[] Sides={".L",".R"};
        static readonly string[] Digits={"index","middle","ring","pinky"};
        static readonly Vector3 BootRest=new Vector3(.125f,.135f,.035f); // Where a standing box boot is, right side.

        sealed class Limb
        {
            public Transform Upper,Lower,End;                    // Arm, forearm, hand or thigh, shin, foot.
            public float UpperLength,LowerLength;                // Metres in the model's own size.
            public Vector3 Rest;                                 // Where End is in the rest pose.
        }
        readonly Limb[] arms=new Limb[2],legs=new Limb[2];
        readonly Transform[,,] fingers=new Transform[2,4,3];     // Side, finger, joint.
        readonly Transform[,] thumbs=new Transform[2,3];
        readonly Transform[] brows=new Transform[2],lips=new Transform[2],eyes=new Transform[2],upper=new Transform[2],lower=new Transform[2];
        readonly Vector3[] along=new Vector3[2],palm=new Vector3[2]; // Rest direction of each hand, and out of its palm.
        Transform[] bones;
        Vector3[] places;Quaternion[] turns;                     // Rest pose of every bone, against its parent.
        Transform hips,spine,chest,head,jaw;
        MaterialPropertyBlock block;
        Color[] dyes;                                            // Dry colour of each body material.

        float tall=1,crouch,pitch,wet,shownWet=-1,blinkAt;       // Size, 0 to 1 squat, look down in degrees, 0 to 1 soaked.
        float[] grip=new float[2];                               // 0 is a resting hand, 1 a closed one.
        bool stroke;                                             // Hands are given by the swim or ladder motion this frame.
        readonly Palm[] strokes=new Palm[2];
        Vector3 strokeEye;Quaternion strokeBasis;                // Frame those hands are in.
        Mood mood;
        Face face=Faces[0];

        struct Face
        {
            public Vector2 Brow,Tilt,Lid,Gaze,Lip;               // Brow rise and lip rise in metres, left then right. Rest in degrees.
            public float Jaw;                                    // How far the mouth opens, degrees.
            public Face(Vector2 brow,Vector2 tilt,Vector2 lid,Vector2 gaze,float jaw,Vector2 lip)
            {Brow=brow;Tilt=tilt;Lid=lid;Gaze=gaze;Jaw=jaw;Lip=lip;}
            public static Face Mix(Face a,Face b,float t)=>new Face(Vector2.Lerp(a.Brow,b.Brow,t),Vector2.Lerp(a.Tilt,b.Tilt,t),
                Vector2.Lerp(a.Lid,b.Lid,t),Vector2.Lerp(a.Gaze,b.Gaze,t),Mathf.Lerp(a.Jaw,b.Jaw,t),Vector2.Lerp(a.Lip,b.Lip,t));
        }
        // Same numbers as FACES in Tools/Crew/look.py, in the order of Mood. Lids: 0 is wide open. Tilt: + is angry.
        static readonly Face[] Faces=
        {
            new Face(default,default,new Vector2(14,4),default,0,default),
            new Face(new Vector2(.012f,.003f),new Vector2(6,14),new Vector2(14,12),default,19,new Vector2(.026f,.024f)),
            new Face(new Vector2(.016f,-.004f),new Vector2(-4,16),new Vector2(24,12),new Vector2(32,0),9,new Vector2(.026f,.002f)),
            new Face(new Vector2(.014f,.014f),new Vector2(-16,-16),default,default,26,new Vector2(-.006f,-.006f)),
            new Face(new Vector2(-.008f,-.008f),new Vector2(24,24),new Vector2(34,28),new Vector2(0,-5),6,new Vector2(-.01f,-.01f)),
            new Face(new Vector2(.016f,.016f),new Vector2(-20,-20),new Vector2(16,4),new Vector2(20,-14),3,new Vector2(.012f,.01f)),
        };

        void Awake()
        {
            bones=transform.GetComponentsInChildren<Transform>(true);
            places=new Vector3[bones.Length];turns=new Quaternion[bones.Length];
            for(int i=0;i<bones.Length;i++){places[i]=bones[i].localPosition;turns[i]=bones[i].localRotation;}
            hips=Bone("hips");spine=Bone("spine");chest=Bone("chest");head=Bone("head");jaw=Bone("jaw");
            for(int s=0;s<2;s++)
            {
                arms[s]=Make("arm","forearm","hand",s);legs[s]=Make("thigh","shin","foot",s);
                for(int f=0;f<4;f++)for(int j=0;j<3;j++)fingers[s,f,j]=Bone(Digits[f]+(j+1)+Sides[s]);
                for(int j=0;j<3;j++)thumbs[s,j]=Bone("thumb"+(j+1)+Sides[s]);
                brows[s]=Bone("brow"+Sides[s]);lips[s]=Bone("lip"+Sides[s]);eyes[s]=Bone("eye"+Sides[s]);
                upper[s]=Bone("lidU"+Sides[s]);lower[s]=Bone("lidD"+Sides[s]);
                // The middle finger continues the forearm. Index to pinky runs across the hand.
                along[s]=(Local(fingers[s,1,0])-Local(arms[s].End)).normalized;
                var across=Local(fingers[s,0,0])-Local(fingers[s,3,0]);
                palm[s]=Vector3.Cross(along[s],across).normalized*(s==0 ? 1:-1);
                if(palm[s].x*(s==0 ? 1:-1)<0)palm[s]=-palm[s];   // Resting palms face the thighs.
            }
            block=new MaterialPropertyBlock();
            var paints=skin.sharedMaterials;
            dyes=new Color[paints.Length];
            for(int i=0;i<paints.Length;i++)dyes[i]=paints[i].GetColor("_BaseColor");
            blinkAt=2+transform.parent.GetSiblingIndex()*.7f;    // The crew do not blink together.
        }
        Transform Bone(string name)
        {
            foreach(var b in bones)if(b.name==name)return b;
            throw new MissingReferenceException("Crew model has no bone "+name);
        }
        Vector3 Local(Transform b)=>transform.InverseTransformPoint(b.position);
        Limb Make(string a,string b,string c,int side)
        {
            var l=new Limb{Upper=Bone(a+Sides[side]),Lower=Bone(b+Sides[side]),End=Bone(c+Sides[side])};
            l.Rest=Local(l.End);
            l.UpperLength=Vector3.Distance(Local(l.Upper),Local(l.Lower));
            l.LowerLength=Vector3.Distance(Local(l.Lower),l.Rest);
            return l;
        }

        // s: this crew member as displayed. busy: hands are on a rod, a fish or the tote.
        public void Feel(Sailor s,bool busy)
        {
            pitch=s.Pitch;
            if(grips.gameObject.activeSelf!=(s.Gloves!=0))grips.gameObject.SetActive(s.Gloves!=0);
            bool falling=s.Mode==Mode.Down || s.Mode==Mode.Stagger || s.Mode==Mode.Held || (s.Mode==Mode.Air && s.Thrown!=0);
            if(falling)mood=Mood.Alarm;
            else if(s.ShoveCooldown>19)mood=Mood.Grin;
            else if(s.Holding || s.Braced!=0 || s.Mode==Mode.Swim || s.Mode==Mode.Climbing)mood=Mood.Strain;
            else if(mood==Mood.Alarm || mood==Mood.Sheepish && face.Jaw>3.5f)mood=Mood.Sheepish; // Back on their feet.
            else if(busy)mood=Mood.Strain;
            // Now and then a look to the side, at a different moment for each of them.
            else mood=Mathf.Repeat(Time.time+blinkAt*5,17)<1.4f ? Mood.Glance:Mood.Calm;
        }
        // eye, basis: frame of the palms. hands: the pair the swim or ladder motion just worked out. Lasts one frame.
        public void Stroke(Vector3 eye,Quaternion basis,Oilskins hands)
        {
            stroke=true;strokeEye=eye;strokeBasis=basis;strokes[0]=hands.Left;strokes[1]=hands.Right;
        }
        // amount: 0 dry, 1 just out of the water.
        public void Wet(float amount)=>wet=amount;
        // White paint and icicles for freezing spray.
        public void Freeze(bool on)
        {
            ice.gameObject.SetActive(on);
            block.SetTexture("_BaseColorMap",on ? frost:clean);
            shownWet=-1;
        }

        void LateUpdate()
        {
            float height=transform.parent.localScale.y;          // The boxes squash to crouch. A skeleton bends instead.
            bool squat=height<.8f;
            if(!squat)tall=height;
            crouch=Mathf.MoveTowards(crouch,squat ? 1:0,Time.deltaTime*6);
            transform.localScale=new Vector3(tall,tall/height,tall);
            for(int i=1;i<bones.Length;i++){bones[i].localPosition=places[i];bones[i].localRotation=turns[i];}

            hips.position+=transform.TransformVector(new Vector3(0,-.40f*crouch-.012f,-.05f*crouch));
            float breath=Mathf.Sin(Time.time*1.7f+blinkAt);
            Turn(spine,Vector3.right,24*crouch);
            Turn(chest,Vector3.right,14*crouch+.6f*breath);
            Turn(head,Vector3.right,Mathf.Clamp(pitch,-40,45)*.7f-30*crouch);
            for(int side=0;side<2;side++){Leg(side);Arm(side);}
            Expression();
            Paint();
            stroke=false;
        }

        // axis: in the model's own frame, x right and z forward. angle: degrees.
        void Turn(Transform bone,Vector3 axis,float angle)
            =>bone.rotation=Quaternion.AngleAxis(angle,transform.TransformDirection(axis))*bone.rotation;
        // Points bone so that its child tip lands on the line to target. Both in the model's own frame.
        void Aim(Transform bone,Transform tip,Vector3 target)
        {
            var now=tip.position-bone.position;
            var want=transform.TransformPoint(target)-bone.position;
            bone.rotation=Quaternion.FromToRotation(now,want)*bone.rotation;
        }
        // Returns where the limb ended, which is nearer than target when that is out of reach.
        Vector3 Reach(Limb l,Vector3 target,Vector3 bend,float extra=0)
        {
            var end=target.N();
            var joint=CrewLimb.Joint(Local(l.Upper).N(),ref end,l.UpperLength,l.LowerLength+extra,bend.N());
            Aim(l.Upper,l.Lower,joint.U());
            Aim(l.Lower,l.End,end.U());
            return end.U();
        }

        void Leg(int side)
        {
            float sign=side==0 ? -1:1;
            var boot=boots[side];                                // Its walk, swim and ladder steps are in its place and tilt.
            var rest=new Vector3(BootRest.x*sign,BootRest.y,BootRest.z);
            Reach(legs[side],legs[side].Rest+(boot.localPosition-rest)/tall,new Vector3(sign*.25f,0,1));
            var foot=legs[side].End;
            // The shin tilted the foot. Put it back to the deck's angle, then add the boot's own.
            foot.rotation=transform.rotation*boot.localRotation*RestTurn(foot);
        }
        // Rotation of a bone in the rest pose, in the model's own frame.
        Quaternion RestTurn(Transform bone)
        {
            var turn=Quaternion.identity;
            for(var b=bone;b!=transform;b=b.parent)turn=turns[System.Array.IndexOf(bones,b)]*turn;
            return turn;
        }

        void Arm(int side)
        {
            float sign=side==0 ? -1:1;
            var limb=arms[side];
            var box=shoulders[side];
            Vector3 way,face;                                    // Along the fingers and out of the palm, in the model's own frame.
            float curl;
            if(stroke)
            {
                var hand=strokes[side];
                var wrist=transform.InverseTransformPoint(strokeEye+strokeBasis*hand.Wrist.U());
                Reach(limb,wrist,new Vector3(sign*.7f,-.3f,-.5f));
                way=transform.InverseTransformDirection(strokeBasis*hand.Forward.U());
                face=-transform.InverseTransformDirection(strokeBasis*hand.Up.U());
                curl=hand.Curl;grip[side]=curl;
            }
            else
            {
                // The box sleeve is .56 m long and ends in its glove. Raised past a walking swing, it is holding something.
                float raised=Mathf.InverseLerp(26,52,Quaternion.Angle(box.localRotation,Quaternion.identity));
                grip[side]=Mathf.MoveTowards(grip[side],raised,Time.deltaTime*7);
                curl=grip[side];
                var glove=transform.InverseTransformPoint(box.TransformPoint(0,-.56f,0));
                glove+=new Vector3(sign*.045f,0,.03f)*(1-raised);  // Resting hands clear the wide coat.
                const float Middle=.09f;                         // Wrist to the middle of the palm.
                Reach(limb,glove,new Vector3(sign*.75f,-.45f*raised,-.6f),Middle);
                way=(Local(limb.End)-Local(limb.Lower)).normalized;
                face=Vector3.Slerp(new Vector3(-sign,0,.1f),new Vector3(-sign*.45f,-.9f,0),raised);
            }
            face=Vector3.ProjectOnPlane(face,way).normalized;
            limb.End.rotation=transform.rotation*Quaternion.LookRotation(way,face)*
                Quaternion.Inverse(Quaternion.LookRotation(along[side],palm[side]))*RestTurn(limb.End);

            var hinge=Vector3.Cross(way,face);
            for(int f=0;f<4;f++)for(int j=0;j<3;j++)
                Turn(fingers[side,f,j],hinge,Mathf.Lerp(14+3*f,66,curl)*(j==2 ? .7f:1));
            var thumb=Vector3.Cross(Vector3.Cross(face,way)*(Vector3.Dot(Vector3.Cross(face,way),Local(thumbs[side,0])-Local(fingers[side,3,0]))<0 ? -1:1),face);
            Turn(thumbs[side,0],thumb,Mathf.Lerp(8,50,curl));
        }

        void Expression()
        {
            face=Face.Mix(face,Faces[(int)mood],1-Mathf.Exp(-Time.deltaTime*11));
            float shut=0;                                        // 1 with the eyes closed.
            if(Time.time>blinkAt)
            {
                shut=1-Mathf.Abs(Time.time-blinkAt-.08f)/.08f;
                if(shut<0){shut=0;blinkAt=Time.time+2.3f+Mathf.Repeat(blinkAt*7.31f,3.4f);}
            }
            var axis=transform.InverseTransformDirection(head.rotation*Quaternion.Inverse(RestTurn(head))*Vector3.right);
            var ahead=transform.InverseTransformDirection(head.rotation*Quaternion.Inverse(RestTurn(head))*Vector3.forward);
            var up=Vector3.Cross(ahead,axis);
            var lift=transform.TransformVector(up);
            Turn(jaw,axis,face.Jaw);
            for(int side=0;side<2;side++)
            {
                float sign=side==0 ? -1:1;
                Turn(brows[side],ahead,sign*face.Tilt[side]);
                brows[side].position+=lift*face.Brow[side];
                lips[side].position+=lift*face.Lip[side];
                Turn(eyes[side],up,-face.Gaze.x);
                Turn(eyes[side],axis,-face.Gaze.y);
                Turn(upper[side],axis,Mathf.Lerp(face.Lid.x,52,shut)-52);
                Turn(lower[side],axis,44-Mathf.Lerp(face.Lid.y,44,shut));
            }
        }

        // Water darkens the cloth and makes it shine.
        void Paint()
        {
            if(Mathf.Abs(wet-shownWet)<.01f)return;
            shownWet=wet;
            for(int i=0;i<dyes.Length;i++)
            {
                var dye=dyes[i]*Mathf.Lerp(1,.56f,wet);dye.a=1;
                block.SetColor("_BaseColor",dye);
                block.SetFloat("_SmoothnessRemapMin",.62f*wet);
                skin.SetPropertyBlock(block,i);
            }
        }
    }
}

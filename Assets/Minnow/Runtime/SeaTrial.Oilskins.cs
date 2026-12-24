using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly Oilskins oilskins=new Oilskins();              // This player's own arms.
        readonly Oilskins suitRig=new Oilskins();               // Arms of the rest of the crew, one after another.
        readonly GloveHand[] ownGloves=new GloveHand[2];        // Detailed gloves on the own arms, left then right. Null when the scene has none.
        readonly Vector3[] sleeveVertices=new Vector3[2048];
        Mesh localArms;
        MeshRenderer armRenderer;
        Material[] armPaint;
        bool rigBuilt;
        readonly Mesh[] suits=new Mesh[6];
        readonly MeshRenderer[] suitRenderers=new MeshRenderer[6];
        readonly bool[] suitBuilt=new bool[6];

        void PrepareArms(Material basePaint)
        {
            var child=new GameObject("Local movement sleeves");
            child.transform.SetParent(transform,false);
            localArms=new Mesh{name="Empty hands and immersion suit"};
            localArms.MarkDynamic();
            child.AddComponent<MeshFilter>().sharedMesh=localArms;
            armRenderer=child.AddComponent<MeshRenderer>();
            armRenderer.enabled=false;
            armRenderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            armRenderer.receiveShadows=false;
            Color[] colours={new Color(.94f,.60f,.105f),new Color(.84f,.89f,.82f),
                new Color(.086f,.124f,.14f),new Color(.91f,.30f,.084f),new Color(.48f,.123f,.052f)};
            armPaint=new Material[colours.Length];
            for(int i=0;i<armPaint.Length;i++)
            {
                var paint=armPaint[i]=new Material(basePaint);
                paint.SetColor("_BaseColor",colours[i]);
                paint.SetFloat("_Smoothness",i<3 ? .4f:.61f);
            }
            armRenderer.sharedMaterials=armPaint;
            for(int side=0;side<2;side++)
            {
                var glove=view.AddGear("WorkGlove",child.transform,Vector3.zero);
                if(!glove)break;
                foreach(var part in glove.GetComponentsInChildren<Renderer>(true))part.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                ownGloves[side]=new GloveHand(glove,side==1);
                ownGloves[side].Show(false);
            }
            oilskins.Gloved=ownGloves[1]!=null;
            for(int i=0;i<suits.Length;i++)
            {
                var go=new GameObject("Water recovery sleeves");
                go.transform.SetParent(transform,false);
                var mesh=suits[i]=new Mesh{name="Wet crew "+i};
                mesh.MarkDynamic();
                go.AddComponent<MeshFilter>().sharedMesh=mesh;
                var renderer=suitRenderers[i]=go.AddComponent<MeshRenderer>();
                renderer.enabled=false;
                var paints=(Material[])armPaint.Clone();
                paints[0]=view.sailors[i].Find("Parka").GetComponent<Renderer>().sharedMaterial;
                renderer.sharedMaterials=paints;
            }
        }

        void DisposeArms()
        {
            for(int i=0;i<suits.Length;i++)
            {
                if(suits[i]) Destroy(suits[i]);
                if(suitRenderers[i]) Destroy(suitRenderers[i].gameObject);
            }
            if(localArms) Destroy(localArms);
            if(armRenderer) Destroy(armRenderer.gameObject);
            if(armPaint!=null) foreach(var paint in armPaint) if(paint) Destroy(paint);
        }

        float winchReach;
        void WinchHands(Vector3 eye)
        {
            // Face the station with the torso. A head turn must not drag the gloves.
            Vector3 centre=(netRigView.RailGrip+netRigView.ThrottleGrip)*.5f;
            Vector3 forward=Vector3.ProjectOnPlane(centre-eye,view.hull.up);
            if(forward.sqrMagnitude<.001f)forward=-view.hull.right;
            Quaternion body=Quaternion.LookRotation(forward,view.hull.up);
            armRenderer.transform.SetPositionAndRotation(eye,body);
            var inv=Quaternion.Inverse(body);
            var bar=(inv*(netRigView.RailGrip-eye)).N();
            var knob=(inv*(netRigView.ThrottleGrip-eye)).N();
            var axis=(inv*netRigView.LeverAxis).N();
            var bow=(inv*view.hull.forward).N();
            oilskins.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                var hand=WinchMotion.Grip(side,bar,knob,axis,bow,winchReach);
                var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                oilskins.Arm(side,shoulder,elbow,hand);
            }
            oilskins.FinishPair();
            ShowOwnArms();
        }

        void EmptyHands(Sailor s)
        {
            bool clear=presenceActive && ownSlot>=0 && !exterior && !s.Holding &&
                s.Partner==0 && s.Patch==0 && s.Braced==0 && s.Thrown==0 &&
                display.Box.Owner!=Me && display.Line.User!=Me && !display.Fishing.Busy(Me) &&
                display.Fishing.Hold.Carrier!=Me && !view.fish.hands.gameObject.activeInHierarchy &&
                s.Hands<HandPose.Crate;
            armRenderer.enabled=clear && (s.Afoot || s.Mode==Mode.Air ||
                s.Mode==Mode.Swim || s.Mode==Mode.Climbing);
            bool operating=armRenderer.enabled && s.Mode==Mode.Deck && AtNetControl &&
                netRigView!=null && NetGear.Reach(s,false);
            winchReach=operating ? Mathf.MoveTowards(winchReach,1,Time.deltaTime*4.5f):0;
            if(!armRenderer.enabled) return;
            if(operating){WinchHands(eyes.transform.position);return;}
            if(KitHands(eyes.transform.position) || LineHands(eyes.transform.position))return;

            var b=bodies[ownSlot];
            var eye=eyes.transform.position;
            var frame=display.Hull;
            var rotation=s.Local ? frame.Rotation.U():Quaternion.identity;
            if(s.Mode!=Mode.Climbing) rotation*=Quaternion.Euler(0,yaw,0);
            if(CanHand(s,eye,rotation)) return;
            armRenderer.transform.SetPositionAndRotation(eye,rotation);
            SeaMotion.Pair(oilskins,s.Mode,b.phase,b.weight,b.air,
                SeaMotion.Compression(Time.time-b.landing,b.impact)*26,b.swim,b.effort,
                b.surface-eye.y,frame.Local(eye.N()),SeaMotion.PullPhase(s.Progress));
            ShowOwnArms();
        }

        // All visible pairs can share one CPU rig. Mesh.SetVertices copies the
        // result before the next actor overwrites the scratch vertices.
        void CrewSleeves(int i,bool active)
        {
            var renderer=suitRenderers[i];
            if(!renderer || renderer.enabled==active || view.Figure(i)) return; // The modelled crew keep their own sleeves on.
            renderer.enabled=active;
            for(int k=i*2;k<i*2+2;k++) sleeves[k].gameObject.SetActive(!active);
        }

        // Draws this player's own arms as just worked out in oilskins. armRenderer's transform is their frame.
        void ShowOwnArms()
        {
            UploadSleeves(oilskins,localArms,ref rigBuilt);
            if(!oilskins.Gloved)return;
            for(int side=0;side<2;side++)
            {
                var hand=side==0 ? oilskins.Left:oilskins.Right;
                var turn=Quaternion.LookRotation(hand.Forward.U(),hand.Up.U()); // The glove in the frame of the arms.
                ownGloves[side].Bend(hand,turn,oilskins.Back[side].U(),oilskins.Blades[side]);
            }
        }
        // The gloves are separate models, so they are shown and hidden after everything that decides about the arms.
        void ShowOwnGloves()
        {
            if(oilskins.Gloved)foreach(var glove in ownGloves)glove.Show(armRenderer.enabled);
        }
        // rig: the arms just worked out. target: mesh to fill. built: whether it has its triangles yet.
        void UploadSleeves(Oilskins rig,Mesh target,ref bool built)
        {
            for(int j=0;j<rig.Used;j++) sleeveVertices[j]=rig.Points[j].U();
            target.SetVertices(sleeveVertices,0,rig.Used);
            if(!built)
            {
                target.subMeshCount=armPaint.Length;
                for(int j=0;j<armPaint.Length;j++)
                    target.SetTriangles(rig.Triangles[j],0,rig.Count[j],j,false);
                built=true;
            }
            target.RecalculateNormals();
            target.RecalculateBounds();
        }
    }
}

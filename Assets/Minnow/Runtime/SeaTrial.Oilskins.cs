using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly Oilskins oilskins=new Oilskins();
        readonly Vector3[] sleeveVertices=new Vector3[2048];
        Mesh localArms;
        MeshRenderer armRenderer;
        Material[] armPaint;
        bool rigBuilt;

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
        }

        void DisposeArms()
        {
            if(localArms) Destroy(localArms);
            if(armPaint!=null) foreach(var paint in armPaint) if(paint) Destroy(paint);
        }

        void EmptyHands(Sailor s)
        {
            bool clear=presenceActive && ownSlot>=0 && !exterior && !s.Holding &&
                s.Partner==0 && s.Patch==0 && s.Braced==0 && s.Thrown==0 &&
                display.Box.Owner!=Me && display.Line.User!=Me && !display.Fishing.Busy(Me) &&
                display.Fishing.Hold.Carrier!=Me && !view.fish.hands.gameObject.activeSelf;
            armRenderer.enabled=clear && (s.Mode==Mode.Deck || s.Mode==Mode.Air ||
                s.Mode==Mode.Swim || s.Mode==Mode.Climbing);
            if(!armRenderer.enabled) return;

            var b=bodies[ownSlot];
            var eye=eyes.transform.position;
            var frame=display.Hull;
            var rotation=s.Local ? frame.Rotation.U():Quaternion.identity;
            if(s.Mode!=Mode.Climbing) rotation*=Quaternion.Euler(0,yaw,0);
            armRenderer.transform.SetPositionAndRotation(eye,rotation);
            SeaMotion.Pair(oilskins,s.Mode,b.phase,b.weight,b.air,
                SeaMotion.Compression(Time.time-b.landing,b.impact)*26,b.swim,b.effort,
                b.surface-eye.y,frame.Local(eye.N()),s.Progress);
            for(int j=0;j<oilskins.Used;j++) sleeveVertices[j]=oilskins.Points[j].U();
            localArms.SetVertices(sleeveVertices,0,oilskins.Used);
            if(!rigBuilt)
            {
                localArms.subMeshCount=armPaint.Length;
                for(int j=0;j<armPaint.Length;j++)
                    localArms.SetTriangles(oilskins.Triangles[j],0,oilskins.Count[j],j,false);
                rigBuilt=true;
            }
            localArms.RecalculateNormals();
            localArms.RecalculateBounds();
        }
    }
}

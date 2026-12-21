using UnityEngine;
namespace Minnow.Marine
{
    public sealed class MarineRig:MonoBehaviour
    {
        public StockKind Species;
        public bool Atlantic;
        public Transform[] Bones;
        public Transform Mouth,Midbody,Tail,ForeSupport,AftSupport;
        public float Effort=.75f,Steer,Phase;
        public void LateUpdate(){
            bool ray=Species==StockKind.Halibut;
            float hz=Regional.Hertz(Species,Atlantic);
            Phase+=Time.deltaTime*hz*6.283185f*(.6f+.55f*Effort);
            // Local rotations accumulate from the collar to the fork.
            for(int j=0;j<8;j++){
                float amplitude=.35f+.19f*j+.12f*j*j;
                float a=Effort*amplitude*Mathf.Sin(Phase-j*.78f)+Steer*3;
                if(Species==StockKind.Cod||ray)
                    a=BottomSwim.Bend(Species,j,Phase,Effort)+(ray?0:Steer*j*.48f);
                Bones[j].localRotation=ray?Quaternion.Euler(0,Steer*j*.3f,a):Quaternion.Euler(0,a,0);
            }
            float breath=(1+Mathf.Sin(Phase*.46f))*(ray?.23f+.46f*Mathf.Min(1,Effort):Mathf.Min(1,Effort*2));
            Bones[8].localRotation=Quaternion.Euler(0,0,breath*1.8f);
            for(int side=0;side<2;side++){
                float sign=side==0?-1:1;
                Bones[9+side].localRotation=Quaternion.Euler(0,sign*breath*2.5f,0);
                float fan=sign*(6+6*Mathf.Cos(Phase*.46f))*Effort;
                if(ray||Species==StockKind.Cod)fan*=.46f;
                if(ray&&side==1)fan*=.08f;
                Bones[11+side].localRotation=ray?Quaternion.Euler(0,0,fan):Quaternion.Euler(0,fan,0);
            }
            Bones[13].localRotation=Quaternion.Euler(6*Mathf.Sin(Phase*.55f),0,6*Effort);
        }
    }
}

using NUnit.Framework;
using UnityEngine;

namespace Minnow
{
    public sealed class DialMatrixTests
    {
        // Exercise the actual Unity adapter as well as the portable dial math.
        // A nonzero origin also catches rotation about the wrong parent space.
        [TestCase(.6352941f)]
        [TestCase(1f)]
        [TestCase(1.2705882f)]
        [TestCase(2.5411764f)]
        public void NeedleFollowsFace(float scale)
        {
            var parent=Matrix4x4.Scale(Vector3.one*scale);
            parent.m03=23;parent.m13=41;
            for(int i=0;i<=100;i++)
            {
                float u=i*.01f;
                var dial=new FightDial.Layout(850*16f/9,850,u);
                var needle=SeaTrial.DialNeedleMatrix(parent,dial);
                float angle=FightDial.Angle(u)*Mathf.Deg2Rad;
                var radial=new Vector3(Mathf.Cos(angle),Mathf.Sin(angle),0);
                var pivot=new Vector3(dial.X,dial.Y,0)+new Vector3(1,1,0)*(FightDial.Scale*FightDial.Pivot);
                var band=pivot+radial*(FightDial.Scale*(FightDial.Outer+FightDial.Inner(u))*.5f);
                var cross=needle.MultiplyPoint3x4(new Vector3(33,14,0));
                Assert.That(Vector3.Distance(cross,parent.MultiplyPoint3x4(band)),Is.LessThan(.01f));
                var axis=needle.MultiplyVector(Vector3.right).normalized;
                Assert.That(Vector3.Dot(axis,radial),Is.GreaterThan(.99999f));
            }
        }
    }
}

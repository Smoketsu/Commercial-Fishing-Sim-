using NUnit.Framework;
namespace Minnow
{
    public sealed class FoundationTests
    {
        static System.Collections.IEnumerable Cases()
        {
            for(int i=0;i<Scenarios.All.Length;i++)
                yield return new TestCaseData(i).SetName(Scenarios.All[i].Method.Name);
        }
        [TestCaseSource(nameof(Cases))]
        public void Simulation(int index) => Scenarios.All[index]();
    }
}

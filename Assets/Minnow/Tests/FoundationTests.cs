using NUnit.Framework;
namespace Minnow
{
    public sealed class FoundationTests
    {
        [TestCaseSource(typeof(Scenarios),nameof(Scenarios.All))]
        public void Simulation(System.Action scenario) => scenario();
    }
}

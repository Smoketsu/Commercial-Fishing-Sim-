namespace Minnow
{
    public static partial class Scenarios
    {
        // Which graphics level a computer starts with, and that each level asks for no more than the next.
        static void GraphicsLevels()
        {
            foreach(string card in new[]{"Intel(R) UHD Graphics 770","Intel(R) Iris(R) Xe Graphics","Intel(R) Arc(TM) 140V GPU (16GB)",
                "AMD Radeon(TM) Graphics","AMD Radeon 780M Graphics","Microsoft Basic Render Driver"})
                Check(GraphicsChoice.Suggest(card,16000)==GraphicsLevel.Low,"built in: "+card);
            Check(GraphicsChoice.Suggest(null,0)==GraphicsLevel.Low,"unknown card");
            Check(GraphicsChoice.Suggest("NVIDIA GeForce GTX 1050",2048)==GraphicsLevel.Low,"small card");
            Check(GraphicsChoice.Suggest("NVIDIA GeForce RTX 2060",6000)==GraphicsLevel.Medium,"middle card");
            foreach(string card in new[]{"NVIDIA GeForce RTX 3060","AMD Radeon RX 6700 XT","Intel(R) Arc(TM) A770 Graphics"})
                Check(GraphicsChoice.Suggest(card,12000)==GraphicsLevel.High,"strong card: "+card);
            var low=GraphicsChoice.Of(GraphicsLevel.Low);var middle=GraphicsChoice.Of(GraphicsLevel.Medium);var high=GraphicsChoice.Of(GraphicsLevel.High);
            Check(low.Scale<middle.Scale && middle.Scale<high.Scale && high.Scale==100,"picture size");
            Check(low.Scale>=50,"below half size the upscaler smears"); // Also the project's lowest size, TrialBuilder.EnableWater.
            Check(low.ShadowLayers<middle.ShadowLayers && low.ShadowReach<middle.ShadowReach && middle.ShadowReach<high.ShadowReach,"shadows");
            Check(low.Halved==1 && middle.Halved==0 && high.Halved==0,"only Low has smaller pictures on its models");
            Check(!low.Polish && middle.Polish && high.Polish,"only Low goes without the finish");
        }
    }
}

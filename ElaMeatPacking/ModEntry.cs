using Railroader.Modding;

namespace ElaMeatPacking
{
    public sealed class ModEntry : IModEntryPoint
    {
        internal static IModLogger Log;

        public void OnModLoad(IModContext context)
        {
            Log = context.Log;
            HarmonyResolver.Install(context.ModDirectory);
            CustomProps.Load(context.ModDirectory);
            CustomProps.Patch(context.ModIdentifier);
        }

        public void OnModUnload()
        {
            PlantLiveController.Shutdown();
            CustomProps.Unpatch();
            CustomProps.Unload();
            Log = null;
        }
    }
}

using System;
using HarmonyLib;
using Track;

namespace ElaMeatPacking
{
    // The plant's west switch splits the main-line segment oojnpx (248.2 m) in two: oojnpx keeps the
    // west 180 m, and jamesplotts/elameatpacking/oojnpx-east the rest. A scene marker (the game's
    // "Station Sign" Ma7t) sits 245.2 m along oojnpx from its A end, past the shortened segment, so
    // the game ignored it. Before it's enabled, move any such marker to the same spot on the east half.
    [HarmonyPatch(typeof(TrackMarker), "OnEnable")]
    internal static class MarkerFix
    {
        private const string Split = "oojnpx";
        private const string East = "jamesplotts/elameatpacking/oojnpx-east";   // a = west switch, b = st5r1e
        private const float BaseLength = 248.2f;

        private static void Prefix(TrackMarker __instance)
        {
            try
            {
                SerializableLocation loc = Traverse.Create(__instance).Field("_location").GetValue<SerializableLocation>();
                if (loc.segmentId != Split || loc.end != TrackSegment.End.A)
                    return;
                Graph graph = Graph.Shared;
                TrackSegment west = graph?.GetSegment(Split);
                TrackSegment east = graph?.GetSegment(East);
                if (west == null || east == null || loc.distance <= west.GetLength())
                    return;
                float fromB = Math.Max(0f, BaseLength - loc.distance);
                __instance.Location = new Location(east, Math.Min(fromB, east.GetLength()), TrackSegment.End.B);
                ModEntry.Log?.Info($"ElaMeatPacking: moved track marker {__instance.id} onto {East}, {fromB:0.0} m from its east end.");
            }
            catch (Exception e)
            {
                ModEntry.Log?.Warning("ElaMeatPacking: couldn't move a track marker: " + e.Message);
            }
        }
    }
}

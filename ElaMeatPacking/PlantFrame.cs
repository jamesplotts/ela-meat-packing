using UnityEngine;

namespace ElaMeatPacking
{
    /// <summary>
    /// Exact Ela Meat Packing Co. local (s, d, worldY) coordinate frame matching tools/design.py.
    ///   s = meters WNW along Ela passing siding Sl8e from Nkbia
    ///   d = meters NNE perpendicular to Sl8e toward Tuckasegee River
    /// </summary>
    internal static class PlantFrame
    {
        public static readonly Vector3 A_POS = new Vector3(9455.495f, 547.0f, 7452.663f);
        public const float UX = -0.93646892f;
        public const float UZ =  0.35075057f;
        public const float NX =  0.35075057f;
        public const float NZ =  0.93646892f;
        public const float PAD_Y = 546.08f;

        /// <summary>Game-space origin of ElaMeatPacking_LiveRoot (s=0, d=0, y=PAD_Y).</summary>
        public static readonly Vector3 OriginGame = new Vector3(A_POS.x, PAD_Y, A_POS.z);

        /// <summary>Converts (s, d, worldY) to local position under ElaMeatPacking_LiveRoot.</summary>
        public static Vector3 SdToLocal(float s, float d, float worldY = PAD_Y)
        {
            return new Vector3(
                s * UX + d * NX,
                worldY - PAD_Y,
                s * UZ + d * NZ
            );
        }

        /// <summary>Converts (s, d, worldY) to absolute Railroader game coordinates.</summary>
        public static Vector3 SdToGame(float s, float d, float worldY = PAD_Y)
        {
            return new Vector3(
                A_POS.x + s * UX + d * NX,
                worldY,
                A_POS.z + s * UZ + d * NZ
            );
        }

        /// <summary>Converts absolute Railroader game position to (s, d).</summary>
        public static Vector2 GameToSd(Vector3 gamePos)
        {
            float rx = gamePos.x - A_POS.x;
            float rz = gamePos.z - A_POS.z;
            return new Vector2(rx * UX + rz * UZ, rx * NX + rz * NZ);
        }

        /// <summary>Converts a 2D direction (ds, dd) in plant space to a unit world XZ vector.</summary>
        public static Vector3 SdDirToWorld(float ds, float dd)
        {
            Vector3 v = new Vector3(ds * UX + dd * NX, 0f, ds * UZ + dd * NZ);
            float m = v.magnitude;
            return m > 1e-5f ? v / m : new Vector3(UX, 0f, UZ);
        }

        /// <summary>Builds a Unity rotation facing direction (ds, dd) with optional nose-down pitch (deg).</summary>
        public static Quaternion SdLookRotation(float ds, float dd, float pitchDeg = 0f)
        {
            Quaternion yaw = Quaternion.LookRotation(SdDirToWorld(ds, dd), Vector3.up);
            return Mathf.Abs(pitchDeg) > 0.01f ? yaw * Quaternion.Euler(pitchDeg, 0f, 0f) : yaw;
        }

        /// <summary>
        /// Exact road surface world Y along el-crossing-road, sy-wye-way, and plant-road.
        /// </summary>
        public static float RoadY(float s, float d)
        {
            // North leg on el-crossing-road before T-junction
            if (s < 32f && d > 27f)
            {
                float t = Mathf.InverseLerp(27f, 70f, d);
                return Mathf.Lerp(546.92f, 546.36f, t);
            }
            // sy-wye-way & plant-road elevation profile (matches Data/Map.json exact spline points)
            if (s <= 96.71f)  return 546.836f;
            if (s <= 125.16f) return Mathf.Lerp(546.836f, 546.500f, (s - 96.71f)  / (125.16f - 96.71f));
            if (s <= 146.50f) return Mathf.Lerp(546.500f, 546.090f, (s - 125.16f) / (146.50f - 125.16f));
            if (s <= 154.70f) return Mathf.Lerp(546.090f, 546.050f, (s - 146.50f) / (154.70f - 146.50f));
            if (s <= 162.51f) return Mathf.Lerp(546.050f, 546.070f, (s - 154.70f) / (162.51f - 154.70f));
            if (s <= 205.00f) return Mathf.Lerp(546.070f, PAD_Y,    (s - 162.51f) / (205.00f - 162.51f));
            return PAD_Y;
        }
    }
}

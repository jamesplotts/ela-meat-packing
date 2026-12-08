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

        /// <summary>
        /// Northward shift (meters toward Tuckasegee River) applied to the entire plant pad,
        /// tracks, buildings, stockyards, herd, workers, and lights in v0.3.0.
        /// Plant-local (s, d) coordinates remain unchanged; SdToLocal/SdToGame add D_SHIFT
        /// and GameToSd subtracts D_SHIFT automatically.
        /// </summary>
        public const float D_SHIFT = 18.0f;

        /// <summary>Game-space origin of ElaMeatPacking_LiveRoot (s=0, world_d=0, y=PAD_Y).</summary>
        public static readonly Vector3 OriginGame = new Vector3(A_POS.x, PAD_Y, A_POS.z);

        /// <summary>Converts plant-local (s, d, worldY) to local position under ElaMeatPacking_LiveRoot.</summary>
        public static Vector3 SdToLocal(float s, float d, float worldY = PAD_Y)
        {
            float dw = d + D_SHIFT;
            return new Vector3(
                s * UX + dw * NX,
                worldY - PAD_Y,
                s * UZ + dw * NZ
            );
        }

        /// <summary>Converts plant-local (s, d, worldY) to absolute Railroader game coordinates.</summary>
        public static Vector3 SdToGame(float s, float d, float worldY = PAD_Y)
        {
            float dw = d + D_SHIFT;
            return new Vector3(
                A_POS.x + s * UX + dw * NX,
                worldY,
                A_POS.z + s * UZ + dw * NZ
            );
        }

        /// <summary>Converts absolute Railroader game position to plant-local (s, d).</summary>
        public static Vector2 GameToSd(Vector3 gamePos)
        {
            float rx = gamePos.x - A_POS.x;
            float rz = gamePos.z - A_POS.z;
            return new Vector2(rx * UX + rz * UZ, (rx * NX + rz * NZ) - D_SHIFT);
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
        /// Exact road surface world Y along unmodified el-crossing-road, unmodified sy-wye-way,
        /// and the plant-road driveway (taking plant-local s, d where world_d = d + D_SHIFT).
        /// </summary>
        public static float RoadY(float s, float d)
        {
            float worldD = d + D_SHIFT;
            // North leg on el-crossing-road before T-junction
            if (s < 32f && worldD > 27f)
            {
                float t = Mathf.InverseLerp(27f, 70f, worldD);
                return Mathf.Lerp(546.92f, 546.36f, t);
            }
            // Unmodified sy-wye-way (n at s=96.71 -> natural slope to junction a at s=175.0)
            // then plant-road curving smoothly north onto flat PAD_Y at s=238.0
            if (s <= 96.71f)  return 546.836f;
            if (s <= 175.00f) return Mathf.Lerp(546.836f, 546.349f, (s - 96.71f)  / (175.00f - 96.71f));
            if (s <= 208.00f) return Mathf.Lerp(546.349f, 546.200f, (s - 175.00f) / (208.00f - 175.00f));
            if (s <= 238.00f) return Mathf.Lerp(546.200f, PAD_Y,    (s - 208.00f) / (238.00f - 208.00f));
            return PAD_Y;
        }
    }
}

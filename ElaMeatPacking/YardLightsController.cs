using System;
using System.Collections.Generic;
using Effects;
using Game;
using UnityEngine;
using UnityEngine.Rendering;

namespace ElaMeatPacking
{
    /// <summary>
    /// Spawns 10 vintage 1940s-50s timber gooseneck overhead yard light poles around
    /// Ela Meat Packing Co. plus 16 downward-pointing spotlights &amp; glowing tungsten bulbs
    /// tucked under the overhead light fixtures along the Union Ice Co. elevated reefer
    /// icing platform (Track MP-1). All lights switch ON at dusk and OFF at dawn using
    /// Railroader's native ClockDriver.ScheduleByLightLevel (same directional-light
    /// thresholds as vanilla NightLightController).
    /// </summary>
    internal sealed class YardLightsController
    {
        private sealed class ManagedLight
        {
            public Light Spot;
            public Light Glow;        // small point light at the bulb, so the lamp itself reads as lit
            public float GlowPeak;
            public Material BulbMat;
            public float PeakIntensity;
            public float LightLevelOffset; // small per-lamp/bank stagger around 0.70 / 0.80
            public bool IsOn;
            public float Level; // 0..1 smooth tungsten warm-up
        }

        private readonly List<ManagedLight> _lights = new List<ManagedLight>();
        private readonly List<IDisposable> _clockHandles = new List<IDisposable>();
        private bool _subscribedToClockDriver;
        private bool _driverDark;
        private float _pollTimer;

        /// <summary>
        /// True when Railroader's ClockDriver considers it dusk/dark AND it is not midday daytime
        /// (used to decide whether crew avatars carry lit handheld lanterns).
        /// </summary>
        public bool IsNight { get; private set; }

        private readonly struct PoleSpec
        {
            public readonly string Name;
            public readonly float S, D;
            public readonly float AimDs, AimDd; // direction gooseneck arm reaches in (s, d)
            public readonly float Range;
            public readonly float PeakIntensity;

            public PoleSpec(string name, float s, float d, float aimDs, float aimDd, float range = 30f, float peakIntensity = 4.5f)
            {
                Name = name; S = s; D = d; AimDs = aimDs; AimDd = aimDd;
                Range = range; PeakIntensity = peakIntensity;
            }
        }

        private static readonly PoleSpec[] Specs = new[]
        {
            // 1. Truck Scale & Plant Office entrance
            new PoleSpec("YardLight_ScaleOffice",   260.0f,  29.8f,  0.0f, -1.0f, 28f, 4.6f),
            // 2. Front Yard & Reefer Icing Platform east
            new PoleSpec("YardLight_IcingEast",     292.0f,  40.5f,  0.0f,  1.0f, 30f, 4.4f),
            // 3. Meat Dock & Butcher Plant rail face
            new PoleSpec("YardLight_MeatDock",      313.5f,  44.5f,  0.0f,  1.0f, 30f, 4.6f),
            // 4. Cold Storage & Shipping rail face
            new PoleSpec("YardLight_ColdStorage",   368.0f,  44.5f,  0.0f,  1.0f, 30f, 4.4f),
            // 5. Hide & Supply Dock / Courtyard
            new PoleSpec("YardLight_HideSupply",    276.0f,  67.2f,  0.0f,  1.0f, 30f, 4.4f),
            // 6. Main Stockyard East Pens & Alley
            new PoleSpec("YardLight_MainEast",      315.2f,  88.0f,  1.0f,  0.2f, 32f, 4.6f),
            // 7. Main Stockyard North Railcar Chutes (centered between Chutes 1 & 2, clear of all chutes)
            new PoleSpec("YardLight_MainChuteN",    332.35f, 104.8f,  0.0f, -1.0f, 32f, 4.8f),
            // 8. Main / West Stockyard Center Alley Junction
            new PoleSpec("YardLight_CenterAlley",   360.0f,  91.6f,  0.4f, -0.9f, 32f, 4.6f),
            // 9. West L-Pen North Railcar Chutes (centered between Chutes 4 & 5, clear of all chutes)
            new PoleSpec("YardLight_WestChuteN",    371.05f, 104.8f,  0.0f, -1.0f, 32f, 4.8f),
            // 10. West Semi-Trailer Unloading Chute & Gravel Apron
            new PoleSpec("YardLight_WestSemiChute", 394.5f,  93.4f,  0.6f, -0.8f, 34f, 5.0f),
        };

        // 16 overhead gooseneck lamp shades on union_ice_company_platforms/3D_Object_4
        // (exact centers in PlantFrame coordinates: d = 51.94 m, shade bottom at PAD_Y + 6.30 m)
        private const float IcingPlatformD = 51.94f;
        private const float IcingBulbY = PlantFrame.PAD_Y + 6.31f;
        private const float IcingSpotY = PlantFrame.PAD_Y + 6.24f;
        private static readonly float[] IcingFixtureS = new[]
        {
            226.88f, 231.83f, 236.77f, 241.71f,
            246.67f, 251.62f, 256.57f, 261.53f,
            266.47f, 271.42f, 276.37f, 281.31f,
            286.28f, 291.21f, 296.17f, 301.12f,
        };

        public YardLightsController(Transform parent, Material template, int layer)
        {
            ObjMesh poleObj = CustomProps.GetOrLoadMesh("yard-light-pole");
            if (poleObj != null)
            {
                for (int i = 0; i < Specs.Length; i++)
                {
                    PoleSpec sp = Specs[i];
                    var go = new GameObject(sp.Name);
                    go.layer = layer;
                    go.transform.SetParent(parent, false);
                    go.transform.localPosition = PlantFrame.SdToLocal(sp.S, sp.D, PlantFrame.PAD_Y);
                    go.transform.localRotation = PlantFrame.SdLookRotation(sp.AimDs, sp.AimDd);

                    Material bulbMat = CustomProps.CreateEmissiveMaterial("lamp_yard", new Color(0.92f, 0.88f, 0.78f), Color.black, template);
                    var mats = new Material[poleObj.Materials.Count];
                    for (int m = 0; m < mats.Length; m++)
                    {
                        string mn = poleObj.Materials[m];
                        mats[m] = (mn == "lamp_yard") ? bulbMat : CustomProps.GetMaterial(mn, template);
                    }

                    go.AddComponent<MeshFilter>().sharedMesh = poleObj.Mesh;
                    go.AddComponent<MeshRenderer>().sharedMaterials = mats;

                    // Overhead warm tungsten Spot light tucked under the porcelain-enamel RLM shade (0, 7.02, 1.35)
                    var lightGo = new GameObject("Spot");
                    lightGo.layer = layer;
                    lightGo.transform.SetParent(go.transform, false);
                    lightGo.transform.localPosition = new Vector3(0f, 7.02f, 1.35f);
                    // Aim downward and slightly outward into the yard/pen
                    lightGo.transform.localRotation = Quaternion.Euler(78f, 0f, 0f);

                    var spot = lightGo.AddComponent<Light>();
                    spot.type = LightType.Spot;
                    spot.color = new Color(1.0f, 0.84f, 0.54f); // warm 1940s-50s incandescent tungsten!
                    spot.range = sp.Range;
                    spot.spotAngle = 114f;
                    spot.intensity = 0f;
                    spot.shadows = LightShadows.None;
                    spot.enabled = false;

                    // A small warm point light right at the bulb: lights the inside of the shade and the
                    // top of the pole, so each lamp shows as a light source from across the yard at night.
                    var glowGo = new GameObject("Glow");
                    glowGo.layer = layer;
                    glowGo.transform.SetParent(go.transform, false);
                    glowGo.transform.localPosition = new Vector3(0f, 6.98f, 1.35f);
                    var glow = glowGo.AddComponent<Light>();
                    glow.type = LightType.Point;
                    glow.color = new Color(1.0f, 0.82f, 0.52f);
                    glow.range = 3.5f;
                    glow.intensity = 0f;
                    glow.shadows = LightShadows.None;
                    glow.enabled = false;

                    // Stagger dusk/dawn thresholds slightly so yard lamps click on naturally one by one!
                    float offset = (((i * 37) % 10) - 4.5f) * 0.004f; // -0.018 .. +0.018
                    _lights.Add(new ManagedLight
                    {
                        Spot = spot,
                        Glow = glow,
                        GlowPeak = 1.6f,
                        BulbMat = bulbMat,
                        PeakIntensity = sp.PeakIntensity,
                        LightLevelOffset = offset,
                        IsOn = false,
                        Level = 0f,
                    });
                }
            }

            // 16 downward spotlights + emissive bulbs mounted directly inside the icing platform light fixtures
            for (int i = 0; i < IcingFixtureS.Length; i++)
            {
                float s = IcingFixtureS[i];
                var fixtureGo = new GameObject("IcingPlatformLight_" + (i + 1).ToString("D2"));
                fixtureGo.layer = layer;
                fixtureGo.transform.SetParent(parent, false);
                fixtureGo.transform.localPosition = PlantFrame.SdToLocal(s, IcingPlatformD, IcingSpotY);
                fixtureGo.transform.localRotation = Quaternion.identity;

                // Glowing warm bulb tucked right inside the underside of the conical shade
                Material bulbMat = CustomProps.CreateEmissiveMaterial("lamp_icing_" + i, new Color(0.95f, 0.90f, 0.80f), Color.black, template);
                var bulb = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                bulb.name = "Bulb";
                bulb.layer = layer;
                var col = bulb.GetComponent<Collider>();
                if (col != null) UnityEngine.Object.Destroy(col);
                bulb.transform.SetParent(fixtureGo.transform, false);
                bulb.transform.localPosition = new Vector3(0f, IcingBulbY - IcingSpotY, 0f);
                bulb.transform.localScale = new Vector3(0.14f, 0.10f, 0.14f);
                var mr = bulb.GetComponent<MeshRenderer>();
                if (mr != null)
                {
                    mr.sharedMaterial = bulbMat;
                    mr.shadowCastingMode = ShadowCastingMode.Off;
                    mr.receiveShadows = false;
                }

                // Downward spotlight illuminating the icing walkway directly below, reefer roofs, & Track MP-1
                var spotGo = new GameObject("Spot");
                spotGo.layer = layer;
                spotGo.transform.SetParent(fixtureGo.transform, false);
                spotGo.transform.localPosition = Vector3.zero;
                spotGo.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);

                var spot = spotGo.AddComponent<Light>();
                spot.type = LightType.Spot;
                spot.color = new Color(1.0f, 0.85f, 0.56f);
                spot.range = 12.0f;
                spot.spotAngle = 92f;
                spot.innerSpotAngle = 44f;
                spot.intensity = 0f;
                spot.shadows = LightShadows.None;
                spot.enabled = false;

                // Platform fixtures share circuits in 4-fixture banks so they click on neatly around dusk
                float bankOffset = ((i / 4) - 1.5f) * 0.005f;
                _lights.Add(new ManagedLight
                {
                    Spot = spot,
                    BulbMat = bulbMat,
                    PeakIntensity = 3.2f,
                    LightLevelOffset = bankOffset,
                    IsOn = false,
                    Level = 0f,
                });
            }

            // Subscribe to Railroader's native ClockDriver (or fall back until it is available)
            TrySubscribeClockDriver(snapImmediate: true);
        }

        public void Update(float dt, bool withinVisibilityRange)
        {
            if (!_subscribedToClockDriver)
            {
                TrySubscribeClockDriver(snapImmediate: false);
            }

            _pollTimer -= dt;
            if (_pollTimer <= 0f)
            {
                _pollTimer = 0.5f;
                RefreshIsNightAndFallback();
            }

            for (int i = 0; i < _lights.Count; i++)
            {
                ManagedLight l = _lights[i];
                float target = (l.IsOn && withinVisibilityRange) ? 1f : 0f;
                if (Mathf.Abs(l.Level - target) > 0.001f)
                {
                    l.Level = Mathf.MoveTowards(l.Level, target, dt * 0.85f);
                    ApplyLight(l);
                }
            }
        }

        private void TrySubscribeClockDriver(bool snapImmediate)
        {
            ClockDriver drv = ClockDriver.Instance;
            if (drv == null)
            {
                RefreshIsNightAndFallback(snapImmediate);
                return;
            }

            _subscribedToClockDriver = true;

            // Master dusk/dawn signal matching Railroader's own NightLightController (0.7 on / 0.8 off)
            _clockHandles.Add(drv.ScheduleByLightLevel(0.70f, 0.80f, 0.0005f, on =>
            {
                _driverDark = on;
                RefreshIsNightAndFallback();
            }));

            for (int i = 0; i < _lights.Count; i++)
            {
                ManagedLight lightItem = _lights[i];
                float onBelow = 0.70f + lightItem.LightLevelOffset;
                float offAbove = 0.80f + lightItem.LightLevelOffset;
                _clockHandles.Add(drv.ScheduleByLightLevel(onBelow, offAbove, 0.0005f, on =>
                {
                    lightItem.IsOn = on;
                }));
                if (snapImmediate)
                {
                    lightItem.Level = lightItem.IsOn ? 1f : 0f;
                    ApplyLight(lightItem);
                }
            }

            RefreshIsNightAndFallback();
        }

        private void RefreshIsNightAndFallback(bool snapImmediate = false)
        {
            float hour = 12f;
            try
            {
                // GameDateTime.Hours is already fractional hours in 0..24 (Minutes is Hours * 60f!)
                hour = TimeWeather.Now.Hours;
            }
            catch
            {
                // Ignore if TimeWeather isn't ready yet
            }

            bool isDaytimeHours = hour >= 6.75f && hour < 18.0f;
            bool clockNight = hour >= 19.25f || hour < 5.75f;

            if (_subscribedToClockDriver)
            {
                // Workers only carry lanterns when it is actually dark AND outside daytime hours!
                IsNight = _driverDark && !isDaytimeHours;
            }
            else
            {
                IsNight = clockNight;
                for (int i = 0; i < _lights.Count; i++)
                {
                    ManagedLight l = _lights[i];
                    l.IsOn = clockNight;
                    if (snapImmediate)
                    {
                        l.Level = l.IsOn ? 1f : 0f;
                        ApplyLight(l);
                    }
                }
            }
        }

        private static void ApplyLight(ManagedLight l)
        {
            bool lit = l.Level > 0.01f;
            if (l.Spot != null)
            {
                l.Spot.enabled = lit;
                l.Spot.intensity = l.Level * l.PeakIntensity;
            }
            if (l.Glow != null)
            {
                l.Glow.enabled = lit;
                l.Glow.intensity = l.Level * l.GlowPeak;
            }
            if (l.BulbMat != null && l.BulbMat.HasProperty("_EmissionColor"))
            {
                l.BulbMat.SetColor("_EmissionColor", lit
                    ? new Color(5.5f, 4.4f, 2.4f) * l.Level
                    : Color.black);
            }
        }

        public void Dispose()
        {
            for (int i = 0; i < _clockHandles.Count; i++)
            {
                _clockHandles[i]?.Dispose();
            }
            _clockHandles.Clear();
            _subscribedToClockDriver = false;

            for (int i = 0; i < _lights.Count; i++)
            {
                if (_lights[i].BulbMat != null)
                    UnityEngine.Object.Destroy(_lights[i].BulbMat);
            }
            _lights.Clear();
        }
    }
}

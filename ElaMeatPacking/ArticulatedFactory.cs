using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Helpers;
using Model.Definition.Data;
using UnityEngine;
using Object = UnityEngine.Object;

namespace ElaMeatPacking
{
    internal sealed class CowRig
    {
        public GameObject Root;
        public Transform Visual;     // Used for real sculpted RTM Cow prefab
        public Transform Body;       // Fallback procedural rig
        public Transform Head;
        public Transform Tail;
        public Transform LegFL, LegFR, LegRL, LegRR;

        public void SetPose(float walkPhase, float speedNorm, float headPitchDeg, float headYawDeg, float tailPhase)
        {
            if (Visual != null)
            {
                // Real sculpted RTM cow: smooth walking stride bob, shoulder roll sway, and grazing/drinking forward pitch!
                float sp = Mathf.Clamp01(speedNorm);
                float bob = Mathf.Abs(Mathf.Sin(walkPhase)) * 0.032f * sp;
                float roll = Mathf.Sin(walkPhase) * 3.2f * sp;
                float grazePitch = Mathf.Clamp(headPitchDeg * 0.36f, -3f, 13f);
                float walkPitch = Mathf.Sin(walkPhase * 2f) * 1.4f * sp;
                float lookYaw = Mathf.Clamp(headYawDeg * 0.25f, -5f, 5f);
                Visual.localPosition = new Vector3(0f, bob, 0f);
                Visual.localRotation = Quaternion.Euler(grazePitch + walkPitch, lookYaw, roll);
                return;
            }

            float stride = Mathf.Clamp01(speedNorm) * 26f;
            float fl = Mathf.Sin(walkPhase) * stride;
            float rr = Mathf.Sin(walkPhase + 0.35f) * stride;
            float fr = Mathf.Sin(walkPhase + Mathf.PI) * stride;
            float rl = Mathf.Sin(walkPhase + Mathf.PI + 0.35f) * stride;

            LegFL.localRotation = Quaternion.Euler(fl, 0f, 0f);
            LegFR.localRotation = Quaternion.Euler(fr, 0f, 0f);
            LegRL.localRotation = Quaternion.Euler(rl, 0f, 0f);
            LegRR.localRotation = Quaternion.Euler(rr, 0f, 0f);

            float bob2 = Mathf.Abs(Mathf.Sin(walkPhase)) * 0.028f * Mathf.Clamp01(speedNorm);
            float sway2 = Mathf.Sin(walkPhase) * 1.8f * Mathf.Clamp01(speedNorm);
            Body.localPosition = new Vector3(0f, bob2, 0f);
            Body.localRotation = Quaternion.Euler(0f, 0f, sway2);

            float walkNod = Mathf.Sin(walkPhase * 2f) * 3.5f * Mathf.Clamp01(speedNorm);
            Head.localRotation = Quaternion.Euler(headPitchDeg + walkNod, headYawDeg, 0f);

            float swish = Mathf.Sin(tailPhase) * 14f + Mathf.Sin(tailPhase * 2.3f) * 5f;
            Tail.localRotation = Quaternion.Euler(6f, 0f, swish);
        }
    }

    internal sealed class PersonRig
    {
        public GameObject Root;
        public Transform Torso;
        public Transform Head;
        public Transform ArmL, ArmR;
        public Transform LegL, LegR;

        public void SetPose(float walkPhase, float speedNorm, float headYawDeg, float waveAmount = 0f)
        {
            float stride = Mathf.Clamp01(speedNorm) * 28f;
            float s = Mathf.Sin(walkPhase);
            LegL.localRotation = Quaternion.Euler( s * stride, 0f, 0f);
            LegR.localRotation = Quaternion.Euler(-s * stride, 0f, 0f);

            float armSwing = Mathf.Clamp01(speedNorm) * 22f;
            ArmL.localRotation = Quaternion.Euler(-s * armSwing, 0f, 4f);

            if (waveAmount > 0.01f)
            {
                // Cowboy herding wave / gesture with right arm!
                float wave = -55f + Mathf.Sin(walkPhase * 2.2f) * 22f;
                ArmR.localRotation = Quaternion.Euler(Mathf.Lerp(s * armSwing, wave, waveAmount), 0f, Mathf.Lerp(-4f, -18f, waveAmount));
            }
            else
            {
                ArmR.localRotation = Quaternion.Euler(s * armSwing, 0f, -4f);
            }

            float bob = Mathf.Abs(s) * 0.032f * Mathf.Clamp01(speedNorm);
            Torso.localPosition = new Vector3(0f, 0.90f + bob, 0f);
            Torso.localRotation = Quaternion.Euler(speedNorm * 3.0f, 0f, -s * 2.0f * speedNorm);
            Head.localRotation = Quaternion.Euler(0f, headYawDeg, 0f);
        }
    }

    internal sealed class SemiRig
    {
        public GameObject Root;
        public Transform TractorRoot;
        public Transform SteerFL, SteerFR;
        public Transform WheelFL, WheelFR, WheelRL, WheelRR;

        public Transform TrailerRoot;
        public Transform TrailerBody;
        public Transform[] TrailerWheels;
        public Transform GateL, GateR;
        public CowRig[] CargoCows;

        public Material HeadlightMat;
        public Material AmberMat;
        public Material TailBrakeMat;
        public Material ReverseMat;
        public Light HeadlightSpot;
        public Light HeadGlowL;      // small point lights at each headlight lens, so the lamps read as lit
        public Light HeadGlowR;
        public Light ReverseSpotL;
        public Light ReverseSpotR;
        public Light BrakePointL;
        public Light BrakePointR;

        public void SetLights(bool headlightsOn, bool braking, bool reversing)
        {
            if (HeadlightSpot != null) HeadlightSpot.enabled = headlightsOn;
            if (HeadGlowL != null) HeadGlowL.enabled = headlightsOn;
            if (HeadGlowR != null) HeadGlowR.enabled = headlightsOn;
            if (ReverseSpotL != null) ReverseSpotL.enabled = reversing;
            if (ReverseSpotR != null) ReverseSpotR.enabled = reversing;
            float brkInt = braking ? 1.8f : 0.45f;
            if (BrakePointL != null)
            {
                BrakePointL.enabled = headlightsOn || braking;
                BrakePointL.intensity = brkInt;
            }
            if (BrakePointR != null)
            {
                BrakePointR.enabled = headlightsOn || braking;
                BrakePointR.intensity = brkInt;
            }

            if (HeadlightMat != null && HeadlightMat.HasProperty("_EmissionColor"))
                HeadlightMat.SetColor("_EmissionColor", headlightsOn ? new Color(3.6f, 3.2f, 2.3f) : Color.black);
            if (AmberMat != null && AmberMat.HasProperty("_EmissionColor"))
                AmberMat.SetColor("_EmissionColor", headlightsOn ? new Color(2.4f, 1.25f, 0.10f) : Color.black);
            if (TailBrakeMat != null && TailBrakeMat.HasProperty("_EmissionColor"))
                TailBrakeMat.SetColor("_EmissionColor", braking
                    ? new Color(4.2f, 0.14f, 0.08f)
                    : (headlightsOn ? new Color(1.0f, 0.06f, 0.03f) : Color.black));
            if (ReverseMat != null && ReverseMat.HasProperty("_EmissionColor"))
                ReverseMat.SetColor("_EmissionColor", reversing ? new Color(5.0f, 4.9f, 4.5f) : Color.black);
        }

        public void DisposeMaterials()
        {
            if (HeadlightMat != null) Object.Destroy(HeadlightMat);
            if (AmberMat != null) Object.Destroy(AmberMat);
            if (TailBrakeMat != null) Object.Destroy(TailBrakeMat);
            if (ReverseMat != null) Object.Destroy(ReverseMat);
        }

        public void SetGateOpen(float open01)
        {
            float t = Mathf.Clamp01(open01);
            // Smooth S-curve swing 0 deg (latched shut) -> 255 deg (folded flat along outer side walls)
            float e = t * t * (3f - 2f * t);
            float ang = e * 255f;
            GateL.localRotation = Quaternion.Euler(0f,  ang, 0f);
            GateR.localRotation = Quaternion.Euler(0f, -ang, 0f);
        }

        public void SetWheelAngles(float tractorWheelDeg, float steerDeg, float trailerWheelDeg)
        {
            SteerFL.localRotation = Quaternion.Euler(0f, steerDeg, 0f);
            SteerFR.localRotation = Quaternion.Euler(0f, steerDeg, 0f);
            Quaternion tq = Quaternion.Euler(tractorWheelDeg, 0f, 0f);
            WheelFL.localRotation = tq;
            WheelFR.localRotation = tq;
            WheelRL.localRotation = tq;
            WheelRR.localRotation = tq;

            Quaternion trq = Quaternion.Euler(trailerWheelDeg, 0f, 0f);
            for (int i = 0; i < TrailerWheels.Length; i++)
                TrailerWheels[i].localRotation = trq;
        }
    }

    internal static class ArticulatedFactory
    {
        private static IDisposable _rtmCowRef;
        private static GameObject _rtmCowPrefab;
        private static readonly int BaseColorId = Shader.PropertyToID("_BaseColor");
        private static readonly int ColorId = Shader.PropertyToID("_Color");

        public static async Task EnsureRtmCowLoadedAsync()
        {
            if (_rtmCowPrefab != null) return;
            try
            {
                PropManager pm = PropManager.Shared;
                if (pm == null) return;
                const string cowId = "rtm.mow.rex-animal-pack/animal-cow";
                if (!pm.TryGetPropDefinition(cowId, null, out PropDefinition def) || def == null)
                    return;

                var loaded = await pm.LoadProp(def.ModelIdentifier, cowId);
                if (loaded != null && loaded.Asset != null)
                {
                    _rtmCowRef = loaded;
                    _rtmCowPrefab = loaded.Asset;
                    ModEntry.Log?.Info("ElaMeatPacking: loaded high-detail RTM sculpted cow prefab for live herd.");
                }
            }
            catch (Exception ex)
            {
                ModEntry.Log?.Warning("ElaMeatPacking: could not load RTM cow prefab, using fallback cow: " + ex.Message);
            }
        }

        public static void ReleaseSharedAssets()
        {
            _rtmCowPrefab = null;
            try { _rtmCowRef?.Dispose(); } catch { }
            _rtmCowRef = null;
        }

        private static GameObject AddPart(string name, string objName, Transform parent, Vector3 localPos, Material template, int layer,
            Dictionary<string, string> matOverrides = null, Dictionary<string, Material> directMaterials = null)
        {
            var go = new GameObject(name);
            go.layer = layer;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = Quaternion.identity;
            go.transform.localScale = Vector3.one;

            ObjMesh obj = CustomProps.GetOrLoadMesh(objName);
            if (obj == null)
                return go;

            go.AddComponent<MeshFilter>().sharedMesh = obj.Mesh;
            var mats = new Material[obj.Materials.Count];
            for (int i = 0; i < mats.Length; i++)
            {
                string mName = obj.Materials[i];
                if (directMaterials != null && directMaterials.TryGetValue(mName, out Material directMat))
                {
                    mats[i] = directMat;
                    continue;
                }
                if (matOverrides != null && matOverrides.TryGetValue(mName, out string rep))
                    mName = rep;
                mats[i] = CustomProps.GetMaterial(mName, template);
            }
            var mr = go.AddComponent<MeshRenderer>();
            mr.sharedMaterials = mats;
            return go;
        }

        public static CowRig BuildCow(Transform parent, int breed, float scale, Material template, int layer, string name = "Cow")
        {
            if (_rtmCowPrefab != null)
            {
                var rootRtm = new GameObject(name);
                rootRtm.layer = layer;
                rootRtm.transform.SetParent(parent, false);
                // Match the 1.6x realistic cow scale (with subtle herd variation via `scale` ~0.92..1.07)
                rootRtm.transform.localScale = Vector3.one * (1.6f * scale);

                GameObject visual = Object.Instantiate(_rtmCowPrefab, rootRtm.transform);
                visual.name = "SculptedCow";
                visual.transform.localPosition = Vector3.zero;
                visual.transform.localRotation = Quaternion.identity;
                // Disable static MeshColliders on moving cows for zero physics overhead
                foreach (Collider c in visual.GetComponentsInChildren<Collider>(true))
                    c.enabled = false;
                // Subtle natural coat color variation across the herd (Holstein original, Hereford warm brown tint, dark Angus tint)
                Color tint = breed == 0 ? Color.white
                           : (breed == 1 ? new Color(0.82f, 0.62f, 0.48f, 1f)
                                         : new Color(0.45f, 0.42f, 0.40f, 1f));
                var mpb = new MaterialPropertyBlock();
                foreach (Renderer r in visual.GetComponentsInChildren<Renderer>(true))
                {
                    r.gameObject.layer = layer;
                    if (tint != Color.white)
                    {
                        r.GetPropertyBlock(mpb);
                        mpb.SetColor(BaseColorId, tint);
                        mpb.SetColor(ColorId, tint);
                        r.SetPropertyBlock(mpb);
                    }
                }
                return new CowRig
                {
                    Root = rootRtm,
                    Visual = visual.transform,
                };
            }

            Dictionary<string, string> ov = null;
            if (breed == 1)
                ov = new Dictionary<string, string> { ["cow_hereford"] = "cow_angus", ["cow_white"] = "cow_angus" };
            else if (breed == 2)
                ov = new Dictionary<string, string> { ["cow_hereford"] = "cow_holstein" };

            var root = new GameObject(name);
            root.layer = layer;
            root.transform.SetParent(parent, false);
            root.transform.localScale = Vector3.one * scale;

            var body = AddPart("Body", "cow-body", root.transform, Vector3.zero, template, layer, ov).transform;
            var head = AddPart("Head", "cow-head", body, new Vector3(0f, 1.12f, 0.56f), template, layer, ov).transform;
            var tail = AddPart("Tail", "cow-tail", body, new Vector3(0f, 1.18f, -0.78f), template, layer, ov).transform;
            var fl = AddPart("LegFL", "cow-leg", root.transform, new Vector3(-0.22f, 0.82f,  0.42f), template, layer, ov).transform;
            var fr = AddPart("LegFR", "cow-leg", root.transform, new Vector3( 0.22f, 0.82f,  0.42f), template, layer, ov).transform;
            var rl = AddPart("LegRL", "cow-leg", root.transform, new Vector3(-0.23f, 0.82f, -0.52f), template, layer, ov).transform;
            var rr = AddPart("LegRR", "cow-leg", root.transform, new Vector3( 0.23f, 0.82f, -0.52f), template, layer, ov).transform;

            return new CowRig
            {
                Root = root,
                Body = body,
                Head = head,
                Tail = tail,
                LegFL = fl,
                LegFR = fr,
                LegRL = rl,
                LegRR = rr,
            };
        }

        public static PersonRig BuildPerson(Transform parent, bool isCowboy, string shirtMat, Material template, int layer, string name = "Person")
        {
            var ov = new Dictionary<string, string> { ["shirt_plaid"] = shirtMat };
            var root = new GameObject(name);
            root.layer = layer;
            root.transform.SetParent(parent, false);

            var torso = AddPart("Torso", "person-torso", root.transform, new Vector3(0f, 0.90f, 0f), template, layer, ov).transform;
            var head = AddPart("Head", isCowboy ? "person-head-cowboy" : "person-head-worker", torso, new Vector3(0f, 0.56f, 0f), template, layer, ov).transform;
            var armL = AddPart("ArmL", "person-arm", torso, new Vector3(-0.24f, 0.51f, 0f), template, layer, ov).transform;
            var armR = AddPart("ArmR", "person-arm", torso, new Vector3( 0.24f, 0.51f, 0f), template, layer, ov).transform;
            var legL = AddPart("LegL", "person-leg", root.transform, new Vector3(-0.10f, 0.90f, 0f), template, layer, ov).transform;
            var legR = AddPart("LegR", "person-leg", root.transform, new Vector3( 0.10f, 0.90f, 0f), template, layer, ov).transform;

            return new PersonRig
            {
                Root = root,
                Torso = torso,
                Head = head,
                ArmL = armL,
                ArmR = armR,
                LegL = legL,
                LegR = legR,
            };
        }

        public static SemiRig BuildSemiRig(Transform parent, Material template, int layer)
        {
            var root = new GameObject("AnimatedSemiRig");
            root.layer = layer;
            root.transform.SetParent(parent, false);

            // Dedicated dynamic emissive lamp materials for this animated semi rig
            Material headlightMat = CustomProps.CreateEmissiveMaterial("lamp_headlight", new Color(0.98f, 0.96f, 0.86f), new Color(3.6f, 3.2f, 2.3f), template);
            Material amberMat     = CustomProps.CreateEmissiveMaterial("lamp_amber",     new Color(0.95f, 0.62f, 0.08f), new Color(2.4f, 1.25f, 0.10f), template);
            Material tailBrakeMat = CustomProps.CreateEmissiveMaterial("lamp_red",       new Color(0.88f, 0.08f, 0.06f), new Color(1.0f, 0.06f, 0.03f), template);
            Material reverseMat   = CustomProps.CreateEmissiveMaterial("lamp_reverse",   new Color(0.85f, 0.86f, 0.84f), Color.black, template);
            var lampMats = new Dictionary<string, Material>
            {
                ["lamp_headlight"] = headlightMat,
                ["lamp_amber"]     = amberMat,
                ["lamp_red"]       = tailBrakeMat,
                ["lamp_reverse"]   = reverseMat,
            };

            // 1. Tractor (origin = fifth wheel & rear drive axle on ground)
            var tractor = AddPart("SemiTractor", "semi-tractor-anim", root.transform, Vector3.zero, template, layer, null, lampMats).transform;

            // Real forward Spot Headlight beam
            var hlGo = new GameObject("HeadlightSpot");
            hlGo.layer = layer;
            hlGo.transform.SetParent(tractor, false);
            hlGo.transform.localPosition = new Vector3(0f, 1.28f, 4.26f);
            hlGo.transform.localRotation = Quaternion.Euler(8f, 0f, 0f);
            var hlSpot = hlGo.AddComponent<Light>();
            hlSpot.type = LightType.Spot;
            hlSpot.color = new Color(1.0f, 0.92f, 0.72f);
            hlSpot.range = 38f;
            hlSpot.spotAngle = 64f;
            hlSpot.intensity = 3.2f;
            hlSpot.shadows = LightShadows.None;

            // A small warm glow just in front of each headlight lens (lenses at x = ±0.855, y ≈ 1.24, z ≈ 4.2)
            Light MakeHeadGlow(string name, float x)
            {
                var g = new GameObject(name);
                g.layer = layer;
                g.transform.SetParent(tractor, false);
                g.transform.localPosition = new Vector3(x, 1.24f, 4.34f);
                var l = g.AddComponent<Light>();
                l.type = LightType.Point;
                l.color = new Color(1.0f, 0.90f, 0.70f);
                l.range = 2.2f;
                l.intensity = 1.4f;
                l.shadows = LightShadows.None;
                l.enabled = false;
                return l;
            }
            Light headGlowL = MakeHeadGlow("HeadGlowL", -0.855f);
            Light headGlowR = MakeHeadGlow("HeadGlowR", +0.855f);

            var steerFL = new GameObject("SteerFL"); steerFL.layer = layer; steerFL.transform.SetParent(tractor, false); steerFL.transform.localPosition = new Vector3(-0.96f, 0.50f, 3.45f);
            var steerFR = new GameObject("SteerFR"); steerFR.layer = layer; steerFR.transform.SetParent(tractor, false); steerFR.transform.localPosition = new Vector3( 0.96f, 0.50f, 3.45f);
            var wFL = AddPart("WheelFL", "semi-wheel-single", steerFL.transform, Vector3.zero, template, layer).transform;
            var wFR = AddPart("WheelFR", "semi-wheel-single", steerFR.transform, Vector3.zero, template, layer).transform;
            var wRL = AddPart("WheelRL", "semi-wheel-dual", tractor, new Vector3(-0.89f, 0.50f, 0.0f), template, layer).transform;
            var wRR = AddPart("WheelRR", "semi-wheel-dual", tractor, new Vector3( 0.89f, 0.50f, 0.0f), template, layer).transform;

            // 2. Trailer (TrailerRoot pivoted at kingpin; TrailerBody offset Z = -3.60 so kingpin aligns with TrailerRoot origin!)
            var trailerRoot = new GameObject("CattleTrailerRoot");
            trailerRoot.layer = layer;
            trailerRoot.transform.SetParent(root.transform, false);

            var trailerBody = AddPart("CattleTrailerBody", "cattle-trailer-anim", trailerRoot.transform, new Vector3(0f, 0f, -3.60f), template, layer, null, lampMats).transform;

            // Twin rear white Reverse Spot floodlights mounted at the exact reverse-light lenses (X = ±0.74)
            Light MakeReverseSpot(string name, float x)
            {
                var go = new GameObject(name);
                go.layer = layer;
                go.transform.SetParent(trailerBody, false);
                go.transform.localPosition = new Vector3(x, 1.19f, -4.66f);
                go.transform.localRotation = Quaternion.Euler(14f, 180f, 0f);
                var sp = go.AddComponent<Light>();
                sp.type = LightType.Spot;
                sp.color = new Color(1.0f, 0.98f, 0.92f);
                sp.range = 18f;
                sp.spotAngle = 76f;
                sp.intensity = 2.6f;
                sp.shadows = LightShadows.None;
                sp.enabled = false;
                return sp;
            }
            Light revSpotL = MakeReverseSpot("ReverseSpotL", -0.74f);
            Light revSpotR = MakeReverseSpot("ReverseSpotR", +0.74f);

            // Twin rear red Tail / Brake Point lights mounted at the exact left & right taillight housings (X = ±0.98)
            Light MakeBrakePoint(string name, float x)
            {
                var go = new GameObject(name);
                go.layer = layer;
                go.transform.SetParent(trailerBody, false);
                go.transform.localPosition = new Vector3(x, 1.19f, -4.68f);
                var pt = go.AddComponent<Light>();
                pt.type = LightType.Point;
                pt.color = new Color(1.0f, 0.12f, 0.07f);
                pt.range = 3.8f;
                pt.intensity = 0.45f;
                pt.shadows = LightShadows.None;
                return pt;
            }
            Light brkPtL = MakeBrakePoint("BrakePointL", -0.98f);
            Light brkPtR = MakeBrakePoint("BrakePointR", +0.98f);
            var trWheels = new Transform[4];
            trWheels[0] = AddPart("TrWheelFL", "semi-wheel-dual", trailerBody, new Vector3(-0.895f, 0.50f, -2.25f), template, layer).transform;
            trWheels[1] = AddPart("TrWheelFR", "semi-wheel-dual", trailerBody, new Vector3( 0.895f, 0.50f, -2.25f), template, layer).transform;
            trWheels[2] = AddPart("TrWheelRL", "semi-wheel-dual", trailerBody, new Vector3(-0.895f, 0.50f, -3.50f), template, layer).transform;
            trWheels[3] = AddPart("TrWheelRR", "semi-wheel-dual", trailerBody, new Vector3( 0.895f, 0.50f, -3.50f), template, layer).transform;

            // Hinged rear gates pivoted at outer hinge pins (X = ±1.15, Z = -4.575)
            var gateL = AddPart("GateL", "cattle-trailer-gate-l", trailerBody, new Vector3(-1.15f, 0f, -4.575f), template, layer).transform;
            var gateR = AddPart("GateR", "cattle-trailer-gate-r", trailerBody, new Vector3( 1.15f, 0f, -4.575f), template, layer).transform;

            // 5 cattle standing inside the slatted trailer box (visible through the wooden slats on arrival!)
            var cargoCows = new CowRig[5];
            Vector3[] cargoSlots = new[]
            {
                new Vector3(-0.42f, 1.22f, -2.60f),
                new Vector3( 0.42f, 1.22f, -1.60f),
                new Vector3(-0.42f, 1.22f, -0.20f),
                new Vector3( 0.42f, 1.22f,  1.20f),
                new Vector3(-0.35f, 1.22f,  2.55f),
            };
            for (int i = 0; i < cargoCows.Length; i++)
            {
                var cow = BuildCow(trailerBody, i % 3, 0.94f, template, layer, "CargoCow_" + i);
                cow.Root.transform.localPosition = cargoSlots[i];
                // Face rear (-Z) ready to walk out the back gates!
                cow.Root.transform.localRotation = Quaternion.Euler(0f, 180f + (i % 2 == 0 ? -8f : 8f), 0f);
                cow.SetPose(0f, 0f, 2f, 0f, i * 1.1f);
                cargoCows[i] = cow;
            }

            var rig = new SemiRig
            {
                Root = root,
                TractorRoot = tractor,
                SteerFL = steerFL.transform,
                SteerFR = steerFR.transform,
                WheelFL = wFL,
                WheelFR = wFR,
                WheelRL = wRL,
                WheelRR = wRR,
                TrailerRoot = trailerRoot.transform,
                TrailerBody = trailerBody,
                TrailerWheels = trWheels,
                GateL = gateL,
                GateR = gateR,
                CargoCows = cargoCows,
                HeadlightMat = headlightMat,
                AmberMat = amberMat,
                TailBrakeMat = tailBrakeMat,
                ReverseMat = reverseMat,
                HeadlightSpot = hlSpot,
                HeadGlowL = headGlowL,
                HeadGlowR = headGlowR,
                ReverseSpotL = revSpotL,
                ReverseSpotR = revSpotR,
                BrakePointL = brkPtL,
                BrakePointR = brkPtR,
            };
            rig.SetGateOpen(0f);
            rig.SetLights(true, false, false);
            return rig;
        }
    }
}

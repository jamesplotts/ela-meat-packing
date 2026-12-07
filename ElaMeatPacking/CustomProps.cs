using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using Helpers;
using UnityEngine;
using Object = UnityEngine.Object;

namespace ElaMeatPacking
{
    internal static class CustomProps
    {
        public static readonly Dictionary<string, string> Models = new Dictionary<string, string>
        {
            ["jamesplotts/cattle-semi-trailer"] = "cattle-semi-trailer",
            ["jamesplotts/cattle-semi-trailer-open"] = "cattle-semi-trailer-open",
            ["jamesplotts/semi-tractor"] = "semi-tractor",
            ["jamesplotts/stockyard-l-pen"] = "stockyard-l-pen",
            ["jamesplotts/stockyard-main-pen"] = "stockyard-main-pen",
        };

        private readonly struct MaterialSpec
        {
            public readonly Color Colour;
            public readonly string TexPrefix;
            public readonly float Smoothness;
            public readonly float Metallic;
            public readonly float BumpScale;

            public MaterialSpec(Color colour, string texPrefix, float smoothness, float metallic, float bumpScale)
            {
                Colour = colour;
                TexPrefix = texPrefix;
                Smoothness = smoothness;
                Metallic = metallic;
                BumpScale = bumpScale;
            }
        }

        private static readonly Dictionary<string, MaterialSpec> Specs = new Dictionary<string, MaterialSpec>
        {
            ["timber"]       = new MaterialSpec(Color.white, "timber",       0.06f, 0.00f, 0.95f),
            ["trailer_wood"] = new MaterialSpec(Color.white, "trailer_wood", 0.10f, 0.00f, 0.85f),
            ["wood_floor"]   = new MaterialSpec(Color.white, "wood_floor",   0.06f, 0.00f, 0.95f),
            ["roof_steel"]   = new MaterialSpec(Color.white, "roof_steel",   0.26f, 0.40f, 0.70f),
            ["frame_iron"]     = new MaterialSpec(Color.white, "frame_iron",   0.18f, 0.30f, 0.80f),
            ["rubber"]         = new MaterialSpec(Color.white, "rubber",       0.08f, 0.00f, 0.90f),
            ["cab_paint"]      = new MaterialSpec(Color.white, "cab_paint",    0.32f, 0.15f, 0.55f),
            ["cab_glass"]      = new MaterialSpec(new Color(0.16f, 0.24f, 0.30f), null, 0.88f, 0.10f, 0.0f),
            ["lamp_red"]       = new MaterialSpec(new Color(0.82f, 0.08f, 0.06f), null, 0.65f, 0.05f, 0.0f),
            ["lamp_amber"]     = new MaterialSpec(new Color(0.92f, 0.58f, 0.05f), null, 0.65f, 0.05f, 0.0f),
            ["lamp_headlight"] = new MaterialSpec(new Color(0.96f, 0.94f, 0.80f), null, 0.80f, 0.05f, 0.0f),
            ["lamp_reverse"]   = new MaterialSpec(new Color(0.75f, 0.76f, 0.74f), null, 0.78f, 0.05f, 0.0f),
            ["lamp_yard"]      = new MaterialSpec(new Color(0.92f, 0.88f, 0.78f), null, 0.82f, 0.05f, 0.0f),
            ["water_trough"]   = new MaterialSpec(new Color(0.16f, 0.28f, 0.36f), null, 0.78f, 0.05f, 0.0f),
            // Articulated cattle materials
            ["cow_hereford"]   = new MaterialSpec(Color.white, "cow_hereford", 0.14f, 0.00f, 0.75f),
            ["cow_angus"]      = new MaterialSpec(Color.white, "cow_angus",    0.18f, 0.00f, 0.75f),
            ["cow_holstein"]   = new MaterialSpec(Color.white, "cow_holstein", 0.14f, 0.00f, 0.75f),
            ["cow_white"]      = new MaterialSpec(new Color(0.90f, 0.88f, 0.84f), null, 0.12f, 0.00f, 0.0f),
            ["cow_muzzle"]     = new MaterialSpec(new Color(0.76f, 0.56f, 0.52f), null, 0.22f, 0.00f, 0.0f),
            ["cow_horn"]       = new MaterialSpec(new Color(0.84f, 0.78f, 0.66f), null, 0.28f, 0.00f, 0.0f),
            ["cow_hoof"]       = new MaterialSpec(new Color(0.12f, 0.11f, 0.10f), null, 0.25f, 0.00f, 0.0f),
            ["cow_eye"]        = new MaterialSpec(new Color(0.06f, 0.05f, 0.05f), null, 0.85f, 0.00f, 0.0f),
            // Cowboy & plant worker materials
            ["denim"]          = new MaterialSpec(Color.white, "denim",        0.10f, 0.00f, 0.65f),
            ["shirt_plaid"]    = new MaterialSpec(Color.white, "shirt_plaid",  0.10f, 0.00f, 0.55f),
            ["shirt_blue"]     = new MaterialSpec(Color.white, "shirt_blue",   0.10f, 0.00f, 0.55f),
            ["shirt_tan"]      = new MaterialSpec(new Color(0.72f, 0.64f, 0.50f), "shirt_blue", 0.10f, 0.00f, 0.55f),
            ["hat_felt"]       = new MaterialSpec(Color.white, "hat_felt",     0.08f, 0.00f, 0.70f),
            ["hat_felt_dark"]  = new MaterialSpec(new Color(0.42f, 0.34f, 0.28f), "hat_felt", 0.08f, 0.00f, 0.70f),
            ["leather"]        = new MaterialSpec(new Color(0.30f, 0.19f, 0.12f), null, 0.28f, 0.00f, 0.0f),
            ["skin"]           = new MaterialSpec(new Color(0.84f, 0.66f, 0.54f), null, 0.16f, 0.00f, 0.0f),
            ["hair"]           = new MaterialSpec(new Color(0.24f, 0.17f, 0.12f), null, 0.12f, 0.00f, 0.0f),
        };

        private static readonly AccessTools.FieldRef<PropInstance, GameObject> ModelField =
            AccessTools.FieldRefAccess<PropInstance, GameObject>("_model");

        private static readonly MethodInfo LoadImage = Type.GetType("UnityEngine.ImageConversion, UnityEngine.ImageConversionModule")
            ?.GetMethod("LoadImage", new[] { typeof(Texture2D), typeof(byte[]), typeof(bool) });

        private static Harmony _harmony;
        private static string _modelsDir;
        private static string _texturesDir;
        private static readonly Dictionary<string, ObjMesh> Meshes = new Dictionary<string, ObjMesh>();
        private static readonly Dictionary<string, Texture2D> Textures = new Dictionary<string, Texture2D>();
        private static readonly Dictionary<string, Material> Materials = new Dictionary<string, Material>();

        public static void Load(string modDirectory)
        {
            _modelsDir = Path.Combine(modDirectory, "Models");
            _texturesDir = Path.Combine(modDirectory, "Textures");
        }

        public static void Patch(string id)
        {
            _harmony = new Harmony(id);
            try
            {
                _harmony.PatchAll(typeof(CustomProps).Assembly);
                ModEntry.Log?.Info("ElaMeatPacking: patched PropInstance.DidLoadModel for custom cattle trailer & L-pen props.");
            }
            catch (Exception ex)
            {
                _harmony.UnpatchAll(id);
                _harmony = null;
                ModEntry.Log?.Error("ElaMeatPacking: patching failed: " + ex);
            }
        }

        public static void Unpatch()
        {
            _harmony?.UnpatchAll(_harmony.Id);
            _harmony = null;
        }

        public static void Unload()
        {
            foreach (Material m in Materials.Values)
                if (m != null) Object.Destroy(m);
            Materials.Clear();

            foreach (Texture2D t in Textures.Values)
                if (t != null) Object.Destroy(t);
            Textures.Clear();

            foreach (ObjMesh m in Meshes.Values)
                if (m?.Mesh != null) Object.Destroy(m.Mesh);
            Meshes.Clear();
        }

        private static Texture2D GetTexture(string file, bool linear)
        {
            if (string.IsNullOrEmpty(_texturesDir) || string.IsNullOrEmpty(file))
                return null;
            if (Textures.TryGetValue(file, out Texture2D cached))
                return cached;
            string path = Path.Combine(_texturesDir, file);
            if (!File.Exists(path) || LoadImage == null)
            {
                Textures[file] = null;
                return null;
            }
            var tex = new Texture2D(2, 2, TextureFormat.RGBA32, true, linear)
            {
                name = "ElaMeatPacking " + file,
                wrapMode = TextureWrapMode.Repeat,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8,
            };
            if (!(bool)LoadImage.Invoke(null, new object[] { tex, File.ReadAllBytes(path), false }))
            {
                Object.Destroy(tex);
                Textures[file] = null;
                return null;
            }
            tex.Apply(true, true);
            Textures[file] = tex;
            return tex;
        }

        internal static ObjMesh GetOrLoadMesh(string modelName)
        {
            if (Meshes.TryGetValue(modelName, out ObjMesh obj))
                return obj;
            string objPath = Path.Combine(_modelsDir, modelName + ".obj");
            if (!File.Exists(objPath))
            {
                ModEntry.Log?.Error("ElaMeatPacking: missing model " + objPath);
                return null;
            }
            obj = ObjMesh.Read(objPath, "ElaMeatPacking " + modelName);
            Meshes[modelName] = obj;
            ModEntry.Log?.Info($"ElaMeatPacking: loaded {modelName}.obj ({obj.Mesh.vertexCount} verts)");
            return obj;
        }

        internal static Material CreateEmissiveMaterial(string baseMatName, Color baseColor, Color emissionColor, Material template)
        {
            Material m = new Material(GetMaterial(baseMatName, template)) { name = "ElaMeatPacking_Emissive_" + baseMatName };
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", baseColor);
            if (m.HasProperty("_Color")) m.SetColor("_Color", baseColor);
            m.EnableKeyword("_EMISSION");
            if (m.HasProperty("_EmissionColor")) m.SetColor("_EmissionColor", emissionColor);
            return m;
        }

        internal static Material GetMaterial(string matName, Material template)
        {
            if (Materials.TryGetValue(matName, out Material cached) && cached != null)
                return cached;

            var m = new Material(template) { name = "ElaMeatPacking " + matName };
            m.DisableKeyword("_PAINTMAP_ENABLE");
            m.DisableKeyword("_METALLICSPECGLOSSMAP");
            m.DisableKeyword("_SPECGLOSSMAP");
            foreach (int id in m.GetTexturePropertyNameIDs())
                m.SetTexture(id, null);

            MaterialSpec spec = Specs.TryGetValue(matName, out var s)
                ? s
                : new MaterialSpec(Color.gray, null, 0.1f, 0.0f, 0.0f);

            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", spec.Colour);
            if (m.HasProperty("_Color")) m.SetColor("_Color", spec.Colour);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", spec.Smoothness);
            if (m.HasProperty("_Glossiness")) m.SetFloat("_Glossiness", spec.Smoothness);
            if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", spec.Metallic);

            if (!string.IsNullOrEmpty(spec.TexPrefix))
            {
                Texture2D baseTex = GetTexture(spec.TexPrefix + "_base.png", linear: false);
                if (baseTex != null)
                {
                    if (m.HasProperty("_BaseMap")) m.SetTexture("_BaseMap", baseTex);
                    if (m.HasProperty("_MainTex")) m.SetTexture("_MainTex", baseTex);
                }
                Texture2D normalTex = GetTexture(spec.TexPrefix + "_normal.png", linear: true);
                if (normalTex != null && m.HasProperty("_BumpMap"))
                {
                    m.SetTexture("_BumpMap", normalTex);
                    m.EnableKeyword("_NORMALMAP");
                    if (m.HasProperty("_BumpScale")) m.SetFloat("_BumpScale", spec.BumpScale);
                }
            }
            else
            {
                m.DisableKeyword("_NORMALMAP");
            }

            Materials[matName] = m;
            return m;
        }

        public static void ReplaceModel(PropInstance instance)
        {
            if (instance == null || string.IsNullOrEmpty(instance.identifier)
                || !Models.TryGetValue(instance.identifier, out string modelName))
                return;

            GameObject model = ModelField(instance);
            if (model == null)
                return;

            ObjMesh obj = GetOrLoadMesh(modelName);
            if (obj == null)
                return;

            Renderer[] donorRenderers = model.GetComponentsInChildren<Renderer>(includeInactive: true);
            Renderer templateRenderer = donorRenderers.FirstOrDefault(r => r.sharedMaterial != null);
            Material template = templateRenderer?.sharedMaterial;
            if (template == null)
            {
                ModEntry.Log?.Error("ElaMeatPacking: no template material found on donor prop for " + instance.identifier);
                return;
            }
            int layer = templateRenderer.gameObject.layer;

            // Start the live plant animations (cattle herd, railcar unloading, cowboys/workers, semi rig)
            PlantLiveController.EnsureStarted(template, layer);

            foreach (Renderer r in donorRenderers)
            {
                r.enabled = false;
                r.forceRenderingOff = true;
            }
            foreach (Collider c in model.GetComponentsInChildren<Collider>(includeInactive: true))
                c.enabled = false;

            var go = new GameObject("ElaMeatPacking_" + modelName);
            go.layer = layer;
            go.transform.SetParent(model.transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = obj.Mesh;

            var mats = new Material[obj.Materials.Count];
            for (int i = 0; i < mats.Length; i++)
                mats[i] = GetMaterial(obj.Materials[i], template);

            var mr = go.AddComponent<MeshRenderer>();
            mr.sharedMaterials = mats;

            var mc = go.AddComponent<MeshCollider>();
            mc.sharedMesh = obj.Mesh;
        }
    }

    [HarmonyPatch(typeof(PropInstance), "DidLoadModel")]
    internal static class PropInstanceDidLoadModelPatch
    {
        private static void Prefix(PropInstance __instance)
        {
            try
            {
                CustomProps.ReplaceModel(__instance);
            }
            catch (Exception ex)
            {
                ModEntry.Log?.Error("ElaMeatPacking: failed replacing prop model " + __instance?.identifier + ": " + ex);
            }
        }
    }
}

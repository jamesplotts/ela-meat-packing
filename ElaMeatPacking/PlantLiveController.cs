using System;
using Helpers;
using Model.Ops;
using UnityEngine;

namespace ElaMeatPacking
{
    /// <summary>
    /// Root MonoBehaviour driving Ela Meat Packing Co.'s live articulated cattle herd,
    /// railcar & semi unloading animations, stockyard cowboys & plant workers, and the
    /// full arrival -> split scale weigh -> back-in -> unload -> departure semi truck cycle.
    /// Registered with WorldTransformer for drift-free floating-origin support and
    /// distance-culled when the player is > 550 m away from Ela.
    /// </summary>
    internal sealed class PlantLiveController : MonoBehaviour
    {
        private static PlantLiveController _instance;

        private HerdController _herd;
        private SemiTruckController _semi;
        private WorkerController _workers;
        private YardLightsController _lights;
        private StockyardGateController _gates;
        private bool _registeredWithWorldTransformer;
        private bool _initialized;
        private bool _destroyed;
        private float _menuCheckTimer;

        public static void EnsureStarted(Material template, int layer)
        {
            if (_instance != null)
                return;
            if (template == null)
                return;

            var go = new GameObject("ElaMeatPacking_LiveRoot");
            go.layer = layer;
            // Start in pure Game coordinates; WorldTransformer.AddObjectToMove() immediately adds _currentOffset!
            go.transform.position = PlantFrame.OriginGame;
            go.transform.rotation = Quaternion.identity;
            go.transform.localScale = Vector3.one;

            var ctrl = go.AddComponent<PlantLiveController>();
            ctrl.InitializeAsync(template, layer);
            _instance = ctrl;
            ModEntry.Log?.Info("ElaMeatPacking: initializing live cattle herd, Railroader crew avatars, yard lights, and animated semi truck.");
        }

        public static void Shutdown()
        {
            if (_instance != null)
            {
                Destroy(_instance.gameObject);
                _instance = null;
            }
            ArticulatedFactory.ReleaseSharedAssets();
        }

        private async void InitializeAsync(Material template, int layer)
        {
            if (WorldTransformer.TryGetShared(out WorldTransformer wt) && wt != null)
            {
                // AddObjectToMove expects Game coordinates and immediately shifts by _currentOffset once!
                transform.position = PlantFrame.OriginGame;
                wt.AddObjectToMove(transform);
                _registeredWithWorldTransformer = true;
            }
            else
            {
                transform.position = WorldTransformer.GameToWorld(PlantFrame.OriginGame);
            }

            // Load the real sculpted RTM cow prefab before spawning the herd & semi-trailer cargo cows!
            await ArticulatedFactory.EnsureRtmCowLoadedAsync();
            if (_destroyed || this == null) return;

            _herd = new HerdController(transform, template, layer);
            _semi = new SemiTruckController(transform, template, layer);
            _workers = new WorkerController(transform, template, layer, _herd.HasStockInYards);
            _lights = new YardLightsController(transform, template, layer);
            _gates = new StockyardGateController(transform, template, layer);
            _initialized = true;
        }

        private void OnDestroy()
        {
            _destroyed = true;
            _semi?.Dispose();
            _workers?.Dispose();
            _lights?.Dispose();
            if (_registeredWithWorldTransformer && WorldTransformer.TryGetShared(out WorldTransformer wt) && wt != null)
            {
                wt.RemoveObjectToMove(transform);
            }
            _registeredWithWorldTransformer = false;
            if (_instance == this)
                _instance = null;
        }

        private void Update()
        {
            if (!_initialized) return;

            // Clean up automatically if the player leaves the map back to main menu
            _menuCheckTimer += Time.unscaledDeltaTime;
            if (_menuCheckTimer >= 2.0f)
            {
                _menuCheckTimer = 0f;
                if (OpsController.Shared == null)
                {
                    Destroy(gameObject);
                    return;
                }
            }

            float dt = Mathf.Min(Time.deltaTime, 0.1f);
            if (dt <= 0f) return;

            // Guarantee root transform stays locked to exact WorldTransformer position (immune to load-order MoveWorld shifts)
            Vector3 expectedWorldOrigin = WorldTransformer.GameToWorld(PlantFrame.OriginGame);
            if ((transform.position - expectedWorldOrigin).sqrMagnitude > 0.0001f)
            {
                transform.position = expectedWorldOrigin;
            }

            // Distance culling: zero per-frame animation cost when player is away from Ela!
            bool nearEla = true;
            bool lightsVisible = true;
            Camera cam = Camera.main;
            if (cam != null)
            {
                Vector3 plantWorld = transform.TransformPoint(PlantFrame.SdToLocal(300f, 65f));
                float sqrDist = (cam.transform.position - plantWorld).sqrMagnitude;
                nearEla = sqrDist <= 550f * 550f;
                lightsVisible = sqrDist <= 700f * 700f;
            }

            try
            {
                _lights?.Update(dt, lightsVisible);
                if (!nearEla) return;
                _herd?.Update(dt);
                _semi?.Update(dt, _herd, _lights != null && _lights.IsNight);
                _workers?.Update(dt, _herd, _semi, _lights != null && _lights.IsNight);
                _gates?.Update(dt, _herd, _workers);
            }
            catch (Exception ex)
            {
                ModEntry.Log?.Error("ElaMeatPacking: live animation error: " + ex);
            }
        }
    }
}

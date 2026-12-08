using System;
using System.Collections.Generic;
using Model;
using Model.Ops;
using Track;
using UnityEngine;

namespace ElaMeatPacking
{
    internal sealed class HerdController
    {
        public readonly struct PenRect
        {
            public readonly float SMin, SMax, DMin, DMax;
            public readonly float GateS, GateD;  // Exact hinged alley gate opening for this pen!
            public readonly bool HasTrough;
            public readonly float TroughS, TroughD;

            public PenRect(float sMin, float sMax, float dMin, float dMax, float gateS, float gateD,
                bool hasTrough = false, float ts = 0f, float td = 0f)
            {
                SMin = sMin; SMax = sMax; DMin = dMin; DMax = dMax;
                GateS = gateS; GateD = gateD;
                HasTrough = hasTrough; TroughS = ts; TroughD = td;
            }
        }

        // 12 fenced sub-pens inside stockyard-main (8 pens) and stockyard-west (4 pens),
        // inset cleanly from all 6 ft fence posts, water troughs, and the south fence (d=82.0 m,
        // 2.83 m clear north of Butcher Plant wall at d=79.17 m)! Every pen opens directly onto
        // the central alley (d=89.8 m) through its own hinged swinging gate at (GateS, GateD).
        public static readonly PenRect[] Pens = new[]
        {
            // Main Stockyard South Pens (fence d = 82.0..88.2, safe inner d = 83.6..87.0)
            new PenRect(319.4f, 326.2f, 83.6f, 86.9f, 322.80f, 88.20f, true, 322.8f, 82.85f),
            new PenRect(329.4f, 336.0f, 83.6f, 86.9f, 332.80f, 88.20f, true, 332.8f, 82.85f),
            new PenRect(341.6f, 348.2f, 83.2f, 86.9f, 344.80f, 88.20f, false),
            new PenRect(351.4f, 358.2f, 83.6f, 86.9f, 354.80f, 88.20f, true, 354.8f, 82.85f),
            // Main Stockyard North Pens (fence d = 91.4..101.2 south of North Unloading Alley, safe inner d = 92.8..98.6)
            new PenRect(319.4f, 326.2f, 92.8f,  98.6f, 322.80f, 91.40f, true, 322.8f, 100.0f),
            new PenRect(329.4f, 336.0f, 92.8f,  99.4f, 332.80f, 91.40f, false),
            new PenRect(341.6f, 348.2f, 92.8f,  98.6f, 344.80f, 91.40f, true, 344.8f, 100.0f),
            new PenRect(351.4f, 358.2f, 92.8f,  98.6f, 354.80f, 91.40f, true, 354.8f, 100.0f),
            // West L-Pen South Pens (fence d = 82.0..88.2, safe inner d = 83.6..86.9)
            new PenRect(362.0f, 372.4f, 83.6f,  86.9f, 367.00f, 88.20f, true, 367.2f,  82.85f),
            new PenRect(375.6f, 386.0f, 83.6f,  86.9f, 381.00f, 88.20f, true, 380.8f,  82.85f),
            // West L-Pen North Pens (fence d = 91.4..101.2 south of North Unloading Alley, safe inner d = 92.8..98.6)
            new PenRect(362.0f, 371.0f, 92.8f,  98.6f, 367.00f, 91.40f, true, 366.8f, 100.0f),
            new PenRect(377.0f, 386.0f, 92.8f,  98.6f, 381.00f, 91.40f, true, 381.2f, 100.0f),
        };

        // 5 North Railcar Chutes on exact 12.90 m 1-car centers feeding the North Unloading Alley (d = 101.2..103.8)
        public static readonly float[] NorthChuteS = new[] { 325.90f, 338.80f, 351.70f, 364.60f, 377.50f };

        /// <summary>Returns the pen index (0..11) containing (s, d), or -1 if in open alleys / outside.</summary>
        public static int FindPenIndex(float s, float d)
        {
            // Open central alley (d = 88.2..91.4), North Unloading Alley (d = 101.2..103.8), and transverse chute alleys return -1
            if (d >= 88.0f && d <= 91.6f) return -1;
            if (d >= 101.0f) return -1;
            if (Mathf.Abs(s - 338.80f) <= 1.35f) return -1;
            if (d > 91.4f && Mathf.Abs(s - 374.00f) <= 1.35f) return -1;

            for (int i = 0; i < Pens.Length; i++)
            {
                PenRect pr = Pens[i];
                if (s >= pr.SMin - 1.6f && s <= pr.SMax + 1.6f && d >= pr.DMin - 1.6f && d <= pr.DMax + 1.6f)
                    return i;
            }
            return -1;
        }

        private enum CowMode { Idle, Graze, Drink, Walk, ChutePath, ButcherExit }

        private struct ChuteWp
        {
            public float S, D, Y;
            public ChuteWp(float s, float d, float y) { S = s; D = d; Y = y; }
        }

        private sealed class CowAgent
        {
            public CowRig Rig;
            public int PenIndex;
            public CowMode Mode;
            public float S, D, Y;
            public float HdgRad;       // heading in (s, d) plane: (cos, sin)
            public float TargetS, TargetD;
            public float StateTimer;
            public float WalkPhase;
            public float TailPhase;
            public float HeadPitch;
            public float HeadYaw;
            public float Speed;
            public List<ChuteWp> Path;
            public int PathIndex;
            public float MinStayTimer; // ensures semi-delivered cows mill in pens before processing
        }

        private readonly Transform _parent;
        private readonly Material _template;
        private readonly int _layer;
        private readonly System.Random _rng = new System.Random(1952);
        private readonly List<CowAgent> _cows = new List<CowAgent>();

        // Railcar unloading & live industry storage tracker (per-chute for all 5 north chutes!)
        private float _opsPollTimer;
        private readonly Dictionary<string, float> _prevCarLoad = new Dictionary<string, float>();
        private readonly float[] _chuteActiveTimer = new float[5];
        private readonly float[] _chuteSpawnCooldown = new float[5];
        private int _nextUnloadPenCursor;
        private float _livestockLbs;
        private float _butcherDispatchTimer;
        private bool _hasReadInitialOps;
        private int _lastLoggedTier = -1;
        private bool _lastLoggedStock;

        public bool IsRailcarUnloadingMain => _chuteActiveTimer[0] > 0f || _chuteActiveTimer[1] > 0f || _chuteActiveTimer[2] > 0f;
        public bool IsRailcarUnloadingWest => _chuteActiveTimer[3] > 0f || _chuteActiveTimer[4] > 0f;
        public int ContractTier { get; private set; }
        public bool HasStockInYards => _cows.Count > 0 || _livestockLbs > 100f || IsRailcarUnloadingMain || IsRailcarUnloadingWest;

        public HerdController(Transform parent, Material template, int layer)
        {
            _parent = parent;
            _template = template;
            _layer = layer;
            // Poll live industry livestock storage immediately so empty yards start empty!
            PollIndustryStorage();
            SyncInitialHerdToStorage();
        }

        private float RandRange(float lo, float hi) => lo + (float)_rng.NextDouble() * (hi - lo);

        private int TargetPenCowCount()
        {
            if (_livestockLbs <= 100f) return 0;
            // Scale cleanly from 4 cows (low stock) up to 24 cows (full 240,000 lb yard; ~12 cows at 50k lb across all 12 pens!)
            return Mathf.Clamp(Mathf.CeilToInt(_livestockLbs / 6000f) + 3, 4, 24);
        }

        private void SyncInitialHerdToStorage()
        {
            int want = TargetPenCowCount();
            if (want <= 0) return;

            for (int i = 0; i < want; i++)
            {
                int p = i % Pens.Length;
                PenRect pr = Pens[p];
                int breed = (i + p) % 3;
                float scale = RandRange(0.92f, 1.07f);
                var rig = ArticulatedFactory.BuildCow(_parent, breed, scale, _template, _layer, $"LiveCow_{i + 1:D2}");
                float s = RandRange(pr.SMin + 0.5f, pr.SMax - 0.5f);
                float d = RandRange(pr.DMin + 0.5f, pr.DMax - 0.5f);
                float hdg = RandRange(0f, Mathf.PI * 2f);

                var agent = new CowAgent
                {
                    Rig = rig,
                    PenIndex = p,
                    Mode = (i % 2 == 0) ? CowMode.Graze : CowMode.Walk,
                    S = s,
                    D = d,
                    Y = PlantFrame.PAD_Y,
                    HdgRad = hdg,
                    TargetS = RandRange(pr.SMin, pr.SMax),
                    TargetD = RandRange(pr.DMin, pr.DMax),
                    StateTimer = RandRange(2f, 9f),
                    WalkPhase = RandRange(0f, 6.28f),
                    TailPhase = RandRange(0f, 6.28f),
                };
                ApplyTransform(agent, 0f);
                _cows.Add(agent);
            }
        }

        /// <summary>
        /// Spawns a cow walking out the rear doorway of the backed-in semi-trailer down the West Chute,
        /// strictly through the West Chute-Bottom Gate, along the Central Alley, and through its assigned Pen Gate!
        /// </summary>
        public void SpawnSemiUnloadingCow(int breed)
        {
            int targetPen = 8 + (_nextUnloadPenCursor++ % 4); // West L-Pen sub-pens 8..11
            PenRect pr = Pens[targetPen];
            float endS = RandRange(pr.SMin + 0.8f, pr.SMax - 0.8f);
            float endD = RandRange(pr.DMin + 0.5f, pr.DMax - 0.5f);
            float insideGateD = pr.GateD > 89.8f ? pr.DMin + 0.4f : pr.DMax - 0.4f;

            var path = new List<ChuteWp>
            {
                new ChuteWp(394.60f,  89.80f, PlantFrame.PAD_Y + 1.22f), // rear of semi-trailer
                new ChuteWp(392.56f,  89.80f, PlantFrame.PAD_Y + 1.22f), // flat chute deck
                new ChuteWp(387.76f,  89.80f, PlantFrame.PAD_Y + 0.05f), // through West Chute-Bottom Gate!
                new ChuteWp(pr.GateS, 89.80f, PlantFrame.PAD_Y),         // down center alley to pen gate
                new ChuteWp(pr.GateS, pr.GateD, PlantFrame.PAD_Y),       // strictly through swinging pen gate!
                new ChuteWp(pr.GateS, insideGateD, PlantFrame.PAD_Y),    // clear of gate inside pen
                new ChuteWp(endS,     endD,   PlantFrame.PAD_Y),
            };
            SpawnChuteCow(breed, targetPen, path, minStaySeconds: 40f);
        }

        private void SpawnRailcarUnloadingCow(int chuteIdx)
        {
            float chuteS = NorthChuteS[Mathf.Clamp(chuteIdx, 0, NorthChuteS.Length - 1)];
            bool isMainSide = chuteIdx <= 2;
            float driveAlleyS = isMainSide ? 338.80f : 374.00f;
            int targetPen = isMainSide
                ? (_nextUnloadPenCursor++ % 8)       // Main stockyard pens 0..7
                : (8 + (_nextUnloadPenCursor++ % 4));// West L-Pen pens 8..11

            PenRect pr = Pens[targetPen];
            float endS = RandRange(pr.SMin + 0.8f, pr.SMax - 0.8f);
            float endD = RandRange(pr.DMin + 0.5f, pr.DMax - 0.5f);
            float insideGateD = pr.GateD > 89.8f ? pr.DMin + 0.4f : pr.DMax - 0.4f;

            var path = new List<ChuteWp>
            {
                new ChuteWp(chuteS,       110.50f, PlantFrame.PAD_Y + 1.15f), // stock car side doorway!
                new ChuteWp(chuteS,       108.60f, PlantFrame.PAD_Y + 1.15f), // flat north chute landing
                new ChuteWp(chuteS,       103.80f, PlantFrame.PAD_Y + 0.05f), // through North Chute-Bottom Gate!
                new ChuteWp(chuteS,       102.50f, PlantFrame.PAD_Y),         // into continuous North Unloading Alley!
            };
            if (Mathf.Abs(chuteS - driveAlleyS) > 0.5f)
            {
                path.Add(new ChuteWp(driveAlleyS, 102.50f, PlantFrame.PAD_Y)); // walk along North Unloading Alley to drive alley
            }
            path.Add(new ChuteWp(driveAlleyS, 100.80f, PlantFrame.PAD_Y));     // enter transverse north drive alley
            path.Add(new ChuteWp(driveAlleyS,  91.40f, PlantFrame.PAD_Y));
            path.Add(new ChuteWp(driveAlleyS,  89.80f, PlantFrame.PAD_Y));     // into central alley
            path.Add(new ChuteWp(pr.GateS,     89.80f, PlantFrame.PAD_Y));     // along central alley to pen gate
            path.Add(new ChuteWp(pr.GateS,     pr.GateD, PlantFrame.PAD_Y));   // strictly through swinging pen gate!
            path.Add(new ChuteWp(pr.GateS,     insideGateD, PlantFrame.PAD_Y));
            path.Add(new ChuteWp(endS,         endD,   PlantFrame.PAD_Y));
            SpawnChuteCow(_rng.Next(0, 3), targetPen, path);
        }

        private void SpawnChuteCow(int breed, int targetPen, List<ChuteWp> path, float minStaySeconds = 12f)
        {
            // Keep max herd capped at 30 so performance stays effortless over long sessions
            if (_cows.Count >= 30)
            {
                for (int i = 0; i < _cows.Count; i++)
                {
                    if (_cows[i].Mode != CowMode.ChutePath && _cows[i].Mode != CowMode.ButcherExit)
                    {
                        if (_cows[i].Rig?.Root != null)
                            UnityEngine.Object.Destroy(_cows[i].Rig.Root);
                        _cows.RemoveAt(i);
                        break;
                    }
                }
            }

            float scale = RandRange(0.93f, 1.05f);
            var rig = ArticulatedFactory.BuildCow(_parent, breed, scale, _template, _layer, "UnloadingCow");
            ChuteWp p0 = path[0];
            ChuteWp p1 = path[1];
            var agent = new CowAgent
            {
                Rig = rig,
                PenIndex = targetPen,
                Mode = CowMode.ChutePath,
                S = p0.S,
                D = p0.D,
                Y = p0.Y,
                HdgRad = Mathf.Atan2(p1.D - p0.D, p1.S - p0.S),
                Path = path,
                PathIndex = 1,
                MinStayTimer = minStaySeconds,
                WalkPhase = RandRange(0f, 6.28f),
                TailPhase = RandRange(0f, 6.28f),
            };
            ApplyTransform(agent, 0f);
            _cows.Add(agent);
        }

        /// <summary>Returns a live cow's position & heading inside the given pen (for herding cowboys).</summary>
        public bool TryGetCowInPen(int penIndex, out float s, out float d, out float hdgRad)
        {
            for (int i = 0; i < _cows.Count; i++)
            {
                CowAgent c = _cows[i];
                if (c.PenIndex == penIndex && c.Mode != CowMode.ChutePath)
                {
                    s = c.S; d = c.D; hdgRad = c.HdgRad;
                    return true;
                }
            }
            PenRect pr = Pens[Mathf.Clamp(penIndex, 0, Pens.Length - 1)];
            s = (pr.SMin + pr.SMax) * 0.5f;
            d = (pr.DMin + pr.DMax) * 0.5f;
            hdgRad = 0f;
            return false;
        }

        public void CollectGatePassages(List<StockyardGateController.ActorSegment> outSegs)
        {
            const float lookaheadDist = 2.6f;
            for (int i = 0; i < _cows.Count; i++)
            {
                CowAgent c = _cows[i];
                // Only cows actively walking a chute/butcher path cross gates (penned cattle stay inside their fences)
                if ((c.Mode != CowMode.ChutePath && c.Mode != CowMode.ButcherExit) || c.Path == null)
                    continue;

                Vector2 cur = new Vector2(c.S, c.D);
                outSegs.Add(new StockyardGateController.ActorSegment(cur, cur));

                float rem = lookaheadDist;
                Vector2 prev = cur;
                for (int w = c.PathIndex; w < c.Path.Count && rem > 0.01f; w++)
                {
                    Vector2 nxt = new Vector2(c.Path[w].S, c.Path[w].D);
                    float segLen = Vector2.Distance(prev, nxt);
                    if (segLen < 1e-4f) continue;
                    if (segLen <= rem)
                    {
                        outSegs.Add(new StockyardGateController.ActorSegment(prev, nxt));
                        rem -= segLen;
                        prev = nxt;
                    }
                    else
                    {
                        Vector2 clipped = Vector2.Lerp(prev, nxt, rem / segLen);
                        outSegs.Add(new StockyardGateController.ActorSegment(prev, clipped));
                        break;
                    }
                }
            }
        }

        public void Update(float dt)
        {
            PollRailcarUnloading(dt);
            SyncHerdPopulation(dt);

            for (int i = _cows.Count - 1; i >= 0; i--)
            {
                if (UpdateCow(_cows[i], i, dt))
                {
                    if (_cows[i].Rig?.Root != null)
                        UnityEngine.Object.Destroy(_cows[i].Rig.Root);
                    _cows.RemoveAt(i);
                }
            }
        }

        private void PollIndustryStorage()
        {
            try
            {
                OpsController ops = OpsController.Shared;
                if (ops == null) return;
                if (ops.TryGetIndustryComponent("ela-meat-packing.cattle", out IndustryComponent comp)
                    && comp is IndustryUnloader unloader && unloader.Industry != null)
                {
                    ContractTier = unloader.Industry.Contract?.Tier ?? 0;
                    if (unloader.load != null && unloader.Industry.Storage != null)
                    {
                        _livestockLbs = unloader.Industry.Storage.QuantityInStorage(unloader.load, null);
                    }
                    _hasReadInitialOps = true;
                    if (ContractTier != _lastLoggedTier || HasStockInYards != _lastLoggedStock)
                    {
                        _lastLoggedTier = ContractTier;
                        _lastLoggedStock = HasStockInYards;
                        ModEntry.Log?.Info($"ElaMeatPacking: Ops state Tier={ContractTier}, livestock={_livestockLbs:F0} lb, activeCows={_cows.Count}, hasStock={HasStockInYards}");
                    }
                }
            }
            catch
            {
                // Non-fatal while industry initializes
            }
        }

        private void SyncHerdPopulation(float dt)
        {
            if (!_hasReadInitialOps) return;

            int want = TargetPenCowCount();
            int settledCount = 0;
            for (int i = 0; i < _cows.Count; i++)
            {
                if (_cows[i].Mode != CowMode.ButcherExit)
                    settledCount++;
            }

            // If storage jumped up (e.g. save loaded or fast-forward) and we aren't actively unloading, top up pens gradually
            if (settledCount < want && !IsRailcarUnloadingMain && !IsRailcarUnloadingWest)
            {
                _butcherDispatchTimer -= dt;
                if (_butcherDispatchTimer <= 0f)
                {
                    _butcherDispatchTimer = 2.0f;
                    int p = _nextUnloadPenCursor++ % Pens.Length;
                    PenRect pr = Pens[p];
                    var rig = ArticulatedFactory.BuildCow(_parent, _rng.Next(0, 3), RandRange(0.92f, 1.07f), _template, _layer, "LiveCow");
                    var agent = new CowAgent
                    {
                        Rig = rig,
                        PenIndex = p,
                        Mode = CowMode.Walk,
                        S = RandRange(pr.SMin + 0.5f, pr.SMax - 0.5f),
                        D = RandRange(pr.DMin + 0.5f, pr.DMax - 0.5f),
                        Y = PlantFrame.PAD_Y,
                        HdgRad = RandRange(0f, Mathf.PI * 2f),
                        TargetS = RandRange(pr.SMin, pr.SMax),
                        TargetD = RandRange(pr.DMin, pr.DMax),
                        StateTimer = RandRange(3f, 8f),
                        WalkPhase = RandRange(0f, 6.28f),
                        TailPhase = RandRange(0f, 6.28f),
                    };
                    ApplyTransform(agent, 0f);
                    _cows.Add(agent);
                }
            }
            // If plant processed cattle and herd exceeds storage, send a cow cleanly down the South Butcher Chute into the plant!
            else if (settledCount > want)
            {
                _butcherDispatchTimer -= dt;
                if (_butcherDispatchTimer <= 0f)
                {
                    _butcherDispatchTimer = 3.2f;
                    for (int i = 0; i < _cows.Count; i++)
                    {
                        CowAgent c = _cows[i];
                        if (c.Mode != CowMode.ChutePath && c.Mode != CowMode.ButcherExit && c.MinStayTimer <= 0f)
                        {
                            PenRect cpr = Pens[c.PenIndex];
                            float insideD = cpr.GateD > 89.8f ? cpr.DMin + 0.4f : cpr.DMax - 0.4f;
                            c.Mode = CowMode.ButcherExit;
                            c.Path = new List<ChuteWp>
                            {
                                new ChuteWp(cpr.GateS, insideD,   PlantFrame.PAD_Y),         // approach own pen gate
                                new ChuteWp(cpr.GateS, cpr.GateD, PlantFrame.PAD_Y),         // strictly through pen gate!
                                new ChuteWp(cpr.GateS, 89.80f,    PlantFrame.PAD_Y),         // out into central alley
                                new ChuteWp(338.80f,   89.80f,    PlantFrame.PAD_Y),         // along central alley to south chute
                                new ChuteWp(338.80f,   82.00f,    PlantFrame.PAD_Y + 0.05f), // through South Butcher Chute-Bottom Gate!
                                new ChuteWp(338.80f,   79.10f,    PlantFrame.PAD_Y + 0.68f), // up short chute into Butcher Plant wall!
                            };
                            c.PathIndex = 0;
                            break;
                        }
                    }
                }
            }
        }

        private void PollRailcarUnloading(float dt)
        {
            for (int c = 0; c < _chuteActiveTimer.Length; c++)
            {
                if (_chuteActiveTimer[c] > 0f) _chuteActiveTimer[c] -= dt;
                if (_chuteSpawnCooldown[c] > 0f) _chuteSpawnCooldown[c] -= dt;
            }

            _opsPollTimer -= dt;
            if (_opsPollTimer <= 0f)
            {
                _opsPollTimer = 1.0f;
                PollIndustryStorage();
                CheckStockCarsOnTrack();
            }

            for (int c = 0; c < _chuteActiveTimer.Length; c++)
            {
                if (_chuteActiveTimer[c] > 0f && _chuteSpawnCooldown[c] <= 0f)
                {
                    SpawnRailcarUnloadingCow(c);
                    _chuteSpawnCooldown[c] = RandRange(2.6f, 4.0f);
                }
            }
        }

        private void CheckStockCarsOnTrack()
        {
            try
            {
                TrainController tc = TrainController.Shared;
                if (tc == null || tc.Graph == null) return;

                foreach (Car car in tc.Cars)
                {
                    if (car == null || car.IsInBardo) continue;
                    Vector3 gpos = car.GetCenterPosition(tc.Graph);
                    Vector2 sd = PlantFrame.GameToSd(gpos);

                    // MP-2 Stockyard track runs along d = 112.0 m, s = 310..402 m
                    if (sd.x < 308f || sd.x > 406f || Mathf.Abs(sd.y - 112.0f) > 3.5f)
                        continue;

                    float frac = car.LoadFraction;
                    bool stopped = car.IsStopped(0.5f);
                    bool unloading = false;
                    if (_prevCarLoad.TryGetValue(car.id, out float prev))
                    {
                        if (stopped && frac < prev - 1e-6f)
                        {
                            unloading = true;
                            _prevCarLoad[car.id] = frac;
                        }
                        else if (frac > prev + 1e-6f || !stopped)
                        {
                            _prevCarLoad[car.id] = frac;
                        }
                    }
                    else
                    {
                        _prevCarLoad[car.id] = frac;
                    }

                    if (unloading)
                    {
                        // Route cattle down whichever of the 5 north railcar chutes aligns closest with this car's doorway!
                        int bestIdx = 0;
                        float bestDist = float.MaxValue;
                        for (int c = 0; c < NorthChuteS.Length; c++)
                        {
                            float dChute = Mathf.Abs(sd.x - NorthChuteS[c]);
                            if (dChute < bestDist)
                            {
                                bestDist = dChute;
                                bestIdx = c;
                            }
                        }
                        _chuteActiveTimer[bestIdx] = 8.0f;
                    }
                }
            }
            catch
            {
                // Non-fatal: cars or graph may still be loading
            }
        }

        private bool UpdateCow(CowAgent c, int selfIdx, float dt)
        {
            c.TailPhase += dt * 1.9f;
            if (c.MinStayTimer > 0f && c.Mode != CowMode.ChutePath)
                c.MinStayTimer -= dt;
            float pitchDeg = 0f;

            if (c.Mode == CowMode.ChutePath || c.Mode == CowMode.ButcherExit)
            {
                ChuteWp tgt = c.Path[c.PathIndex];
                float ds = tgt.S - c.S;
                float dd = tgt.D - c.D;
                float dy = tgt.Y - c.Y;
                float horiz = Mathf.Sqrt(ds * ds + dd * dd);
                float walkSpeed = 1.35f;

                if (horiz < 0.25f)
                {
                    c.S = tgt.S; c.D = tgt.D; c.Y = tgt.Y;
                    c.PathIndex++;
                    if (c.PathIndex >= c.Path.Count)
                    {
                        if (c.Mode == CowMode.ButcherExit)
                            return true; // entered the Butcher Plant!
                        c.Mode = CowMode.Idle;
                        c.StateTimer = RandRange(2f, 5f);
                        c.Y = PlantFrame.PAD_Y;
                    }
                }
                else
                {
                    float step = Mathf.Min(horiz, walkSpeed * dt);
                    float ratio = step / horiz;
                    c.S += ds * ratio;
                    c.D += dd * ratio;
                    c.Y += dy * ratio;

                    float desiredHdg = Mathf.Atan2(dd, ds);
                    c.HdgRad = MoveAngleRad(c.HdgRad, desiredHdg, 2.8f * dt);
                    pitchDeg = -Mathf.Atan2(dy, horiz) * Mathf.Rad2Deg;
                    c.Speed = walkSpeed;
                    c.WalkPhase += dt * walkSpeed * 4.2f;
                }
                c.HeadPitch = Mathf.Lerp(c.HeadPitch, 6f, dt * 3f);
                c.HeadYaw = Mathf.Lerp(c.HeadYaw, 0f, dt * 3f);
                ApplyTransform(c, pitchDeg);
                return false;
            }

            PenRect pr = Pens[c.PenIndex];
            c.StateTimer -= dt;
            float targetHeadPitch = 0f;
            float targetHeadYaw = 0f;

            if (c.Mode == CowMode.Walk)
            {
                float ds = c.TargetS - c.S;
                float dd = c.TargetD - c.D;
                float dist = Mathf.Sqrt(ds * ds + dd * dd);

                // Gentle separation from nearby pen-mates so cows don't clip through each other
                float sepS = 0f, sepD = 0f;
                for (int j = 0; j < _cows.Count; j++)
                {
                    if (j == selfIdx) continue;
                    CowAgent o = _cows[j];
                    if (o.PenIndex != c.PenIndex || o.Mode == CowMode.ChutePath) continue;
                    float rs = c.S - o.S, rd = c.D - o.D;
                    float d2 = rs * rs + rd * rd;
                    if (d2 < 3.6f && d2 > 0.001f)
                    {
                        float inv = (1.9f - Mathf.Sqrt(d2)) / Mathf.Sqrt(d2);
                        sepS += rs * inv * 0.9f;
                        sepD += rd * inv * 0.9f;
                    }
                }

                if (dist < 0.45f || c.StateTimer <= 0f)
                {
                    PickNextPenState(c, pr);
                }
                else
                {
                    float dirS = ds / dist + sepS;
                    float dirD = dd / dist + sepD;
                    float desiredHdg = Mathf.Atan2(dirD, dirS);
                    c.HdgRad = MoveAngleRad(c.HdgRad, desiredHdg, 1.4f * dt);

                    float angErr = Mathf.Abs(DeltaAngleRad(c.HdgRad, desiredHdg));
                    float spd = Mathf.Lerp(0.85f, 0.25f, Mathf.Clamp01(angErr / 1.2f));
                    c.Speed = Mathf.Lerp(c.Speed, spd, dt * 3f);

                    c.S = Mathf.Clamp(c.S + Mathf.Cos(c.HdgRad) * c.Speed * dt, pr.SMin, pr.SMax);
                    c.D = Mathf.Clamp(c.D + Mathf.Sin(c.HdgRad) * c.Speed * dt, pr.DMin, pr.DMax);
                    c.WalkPhase += dt * c.Speed * 4.4f;
                    targetHeadPitch = 4f;
                }
            }
            else if (c.Mode == CowMode.Graze)
            {
                c.Speed = Mathf.Lerp(c.Speed, 0f, dt * 4f);
                targetHeadPitch = 34f + Mathf.Sin(c.TailPhase * 1.6f) * 3.5f;
                targetHeadYaw = Mathf.Sin(c.TailPhase * 0.6f) * 8f;
                if (c.StateTimer <= 0f) PickNextPenState(c, pr);
            }
            else if (c.Mode == CowMode.Drink)
            {
                c.Speed = Mathf.Lerp(c.Speed, 0f, dt * 4f);
                float desiredHdg = Mathf.Atan2(pr.TroughD - c.D, pr.TroughS - c.S);
                c.HdgRad = MoveAngleRad(c.HdgRad, desiredHdg, 1.2f * dt);
                targetHeadPitch = 28f + Mathf.Sin(c.TailPhase * 1.2f) * 2.5f;
                if (c.StateTimer <= 0f) PickNextPenState(c, pr);
            }
            else // Idle standing & looking around
            {
                c.Speed = Mathf.Lerp(c.Speed, 0f, dt * 4f);
                targetHeadPitch = 2f;
                targetHeadYaw = Mathf.Sin(c.TailPhase * 0.45f) * 18f;
                if (c.StateTimer <= 0f) PickNextPenState(c, pr);
            }

            c.HeadPitch = Mathf.Lerp(c.HeadPitch, targetHeadPitch, dt * 2.2f);
            c.HeadYaw = Mathf.Lerp(c.HeadYaw, targetHeadYaw, dt * 2.2f);
            ApplyTransform(c, 0f);
            return false;
        }

        private void PickNextPenState(CowAgent c, PenRect pr)
        {
            double r = _rng.NextDouble();
            if (r < 0.48)
            {
                c.Mode = CowMode.Walk;
                if (pr.HasTrough && _rng.NextDouble() < 0.25)
                {
                    c.TargetS = Mathf.Clamp(pr.TroughS + RandRange(-1.4f, 1.4f), pr.SMin, pr.SMax);
                    c.TargetD = pr.TroughD > 90f ? pr.DMax - 0.1f : pr.DMin + 0.1f;
                }
                else
                {
                    c.TargetS = RandRange(pr.SMin, pr.SMax);
                    c.TargetD = RandRange(pr.DMin, pr.DMax);
                }
                c.StateTimer = RandRange(7f, 16f);
            }
            else if (r < 0.80)
            {
                // If right beside water trough, drink; otherwise graze
                bool nearTrough = pr.HasTrough &&
                    Mathf.Abs(c.S - pr.TroughS) < 2.2f &&
                    Mathf.Abs(c.D - pr.TroughD) < 1.8f;
                c.Mode = nearTrough ? CowMode.Drink : CowMode.Graze;
                c.StateTimer = RandRange(4f, 10f);
            }
            else
            {
                c.Mode = CowMode.Idle;
                c.StateTimer = RandRange(3f, 7f);
            }
        }

        private static void ApplyTransform(CowAgent c, float pitchDeg)
        {
            c.Rig.Root.transform.localPosition = PlantFrame.SdToLocal(c.S, c.D, c.Y);
            c.Rig.Root.transform.localRotation = PlantFrame.SdLookRotation(Mathf.Cos(c.HdgRad), Mathf.Sin(c.HdgRad), pitchDeg);
            c.Rig.SetPose(c.WalkPhase, c.Speed / 1.0f, c.HeadPitch, c.HeadYaw, c.TailPhase);
        }

        private static float DeltaAngleRad(float a, float b)
        {
            float d = (b - a) % (Mathf.PI * 2f);
            if (d > Mathf.PI) d -= Mathf.PI * 2f;
            if (d < -Mathf.PI) d += Mathf.PI * 2f;
            return d;
        }

        private static float MoveAngleRad(float a, float b, float maxDelta)
        {
            float d = DeltaAngleRad(a, b);
            if (Mathf.Abs(d) <= maxDelta) return b;
            return a + Mathf.Sign(d) * maxDelta;
        }
    }
}

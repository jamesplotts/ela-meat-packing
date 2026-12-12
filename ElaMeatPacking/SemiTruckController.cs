using System;
using System.Collections.Generic;
using UnityEngine;

namespace ElaMeatPacking
{
    internal sealed class SemiTruckController
    {
        private const float L_HITCH = 6.475f;  // Kingpin (+3.60) to trailer tandem midpoint (-2.875)
        private const float TIRE_R  = 0.50f;

        private enum Phase
        {
            Cooldown,
            InboundDrive,
            ScaleWaitIn1,
            ScaleWaitIn2,
            PauseBeforeReverse,
            BackToDoorStop,
            OpeningGates,
            BackFinalDock,
            Unloading,
            PullForwardClear,
            ClosingGates,
            OutboundDrive,
            ScaleWaitOut1,
            ScaleWaitOut2,
        }

        private struct Sample
        {
            public float S, D, Arc, HdgRad;
        }

        private readonly SemiRig _rig;
        private readonly List<Sample> _inPath;
        private readonly List<Sample> _outPath;
        private readonly float _inArcCrossing;
        private readonly float _inArcScale1;
        private readonly float _inArcScale2;
        private readonly float _outArcScale1;
        private readonly float _outArcScale2;
        private readonly float _outArcCrossing;

        private Phase _phase;
        private float _timer;
        private float _arc;
        private float _speed;
        private float _curS, _curD;
        private float _tractHdg;
        private float _trailHdg;
        private float _steerDeg;
        private float _tractWheelDeg;
        private float _trailWheelDeg;
        private float _gateOpen01;
        private bool _didScale1, _didScale2;
        private int _unloadedCount;
        private float _unloadNextTimer;
        private float _crossingHoldTimer;
        private bool _isDecelerating;

        public void Dispose() => _rig?.DisposeMaterials();

        public bool IsAtWestChute =>
            _phase == Phase.BackToDoorStop || _phase == Phase.OpeningGates ||
            _phase == Phase.BackFinalDock  || _phase == Phase.Unloading ||
            _phase == Phase.PullForwardClear || _phase == Phase.ClosingGates;

        public bool IsNearScale
        {
            get
            {
                if (_phase == Phase.Cooldown) return false;
                return _curS >= 238f && _curS <= 280f && _curD < 32f;
            }
        }

        /// <summary>
        /// True from when the arriving semi approaches the plant entrance (s >= 195) all the way
        /// through weighing, unloading, and outbound tare-weighing until it leaves the plant (s < 232).
        /// </summary>
        public bool IsInPlant
        {
            get
            {
                if (_phase == Phase.Cooldown) return false;
                if (_phase == Phase.InboundDrive) return _curS >= 195f;
                if (_phase == Phase.OutboundDrive) return _curS >= 232f;
                return true; // Scale waits, backing, gates, unloading, pull-out
            }
        }

        public Vector2 CurrentSd => new Vector2(_curS, _curD);

        public SemiTruckController(Transform parent, Material template, int layer)
        {
            _rig = ArticulatedFactory.BuildSemiRig(parent, template, layer);

            // Verified inbound swept path (kingpin coordinates in plant-local (s, d) space,
            // where world_d = d + PlantFrame.D_SHIFT). Public roads (el-crossing-road & sy-wye-way)
            // subtract D_SHIFT so the rig stays dead-center on the unmodified base road, then curves
            // smoothly north onto the shifted plant-road over the Truck Scale and around the west end.
            const float DS = PlantFrame.D_SHIFT;
            _inPath = BuildSmoothPath(new[]
            {
                new Vector2(40.0f,  68.0f - DS),
                new Vector2(25.0f,  42.0f - DS),
                new Vector2(19.0f,  29.0f - DS),
                new Vector2(24.0f,  23.2f - DS),
                new Vector2(45.0f,  23.0f - DS),
                new Vector2(96.7f,  23.28f - DS),
                new Vector2(154.7f, 23.67f - DS),
                new Vector2(175.0f, 23.80f - DS), // leaves unmodified sy-wye-way onto plant-road
                new Vector2(208.0f, 34.50f - DS), // sweeps smoothly north clear of east tracks
                new Vector2(238.0f, 24.70f),      // straightens dead-on before scale
                new Vector2(258.28f, 25.00f),     // Scale stop 1 (tractor axles centered on scale)
                new Vector2(266.48f, 25.00f),     // Scale stop 2 (trailer tandems centered on scale)
                new Vector2(305.0f, 25.50f),
                new Vector2(365.0f, 26.00f),
                new Vector2(395.0f, 27.50f),
                new Vector2(412.0f, 35.00f),
                new Vector2(418.0f, 50.00f),      // crosses west Track 1 (wt1-ext at plant d=48.62)
                new Vector2(414.0f, 65.00f),
                new Vector2(405.0f, 73.00f),
                new Vector2(403.5f, 82.00f),
                new Vector2(410.5f, 88.80f),
                new Vector2(419.0f, 89.80f),
                new Vector2(429.0f, 89.80f),      // Straightened dead-on along d=89.80 ready to back!
            });

            // Verified outbound swept path starting from post-door-close position (405.80, 89.80)
            _outPath = BuildSmoothPath(new[]
            {
                new Vector2(405.80f, 89.80f),
                new Vector2(414.0f,  89.80f),
                new Vector2(425.0f,  86.00f),
                new Vector2(430.0f,  74.00f),
                new Vector2(426.5f,  55.00f),     // crosses west Track 1 (wt1-ext at plant d=48.62)
                new Vector2(417.0f,  36.00f),
                new Vector2(400.0f,  27.80f),
                new Vector2(365.0f,  26.00f),
                new Vector2(305.0f,  25.50f),
                new Vector2(261.72f, 25.00f),     // Outbound scale stop 1 (tractor axles empty)
                new Vector2(253.52f, 25.00f),     // Outbound scale stop 2 (trailer tandems empty)
                new Vector2(238.0f,  24.70f),
                new Vector2(208.0f,  34.50f - DS),
                new Vector2(175.0f,  23.80f - DS),
                new Vector2(154.7f,  23.67f - DS),
                new Vector2(96.7f,   23.28f - DS),
                new Vector2(45.0f,   23.00f - DS),
                new Vector2(24.0f,   23.20f - DS),
                new Vector2(19.0f,   29.00f - DS),
                new Vector2(25.0f,   42.0f - DS),
                new Vector2(40.0f,   68.0f - DS),
            });

            _inArcScale1    = FindArcAtS(_inPath, 258.28f, minArc: 100f);
            _inArcScale2    = FindArcAtS(_inPath, 266.48f, minArc: _inArcScale1);
            // West Track 1 grade crossing (plant d = 48.62): stop cleanly ~10 m before rails on both legs!
            _inArcCrossing  = FindArcAtD(_inPath, 38.0f, minArc: _inArcScale2 + 120f);
            _outArcCrossing = FindArcAtD(_outPath, 59.0f, minArc: 25f);
            _outArcScale1   = FindArcAtS(_outPath, 261.72f, minArc: 150f);
            _outArcScale2   = FindArcAtS(_outPath, 253.52f, minArc: _outArcScale1);

            // Start the first delivery quickly (after just 4 seconds) so the player sees it right away!
            _phase = Phase.Cooldown;
            _timer = 4.0f;
            _rig.Root.SetActive(false);
        }

        private void BeginInboundDelivery()
        {
            _phase = Phase.InboundDrive;
            _arc = 0f;
            _speed = 4.0f;
            _didScale1 = false;
            _didScale2 = false;
            _gateOpen01 = 0f;
            _rig.SetGateOpen(0f);

            Sample s0 = _inPath[0];
            _curS = s0.S;
            _curD = s0.D;
            _tractHdg = s0.HdgRad;
            _trailHdg = s0.HdgRad;
            _steerDeg = 0f;

            // Load 5 visible cows inside the slatted trailer!
            for (int i = 0; i < _rig.CargoCows.Length; i++)
                _rig.CargoCows[i].Root.SetActive(true);

            _rig.Root.SetActive(true);
            ApplyRigTransform();
        }

        public void Update(float dt, HerdController herd, bool night)
        {
            _night = night;
            _isDecelerating = false;
            if (_crossingHoldTimer > 0f)
                _crossingHoldTimer -= dt;

            // Animate subtle head/tail idle on visible cargo cows inside the trailer
            if (_rig.Root.activeSelf)
            {
                float t = Time.time;
                for (int i = 0; i < _rig.CargoCows.Length; i++)
                {
                    if (_rig.CargoCows[i].Root.activeSelf)
                        _rig.CargoCows[i].SetPose(0f, 0f, 3f + Mathf.Sin(t * 1.1f + i) * 3f, Mathf.Sin(t * 0.7f + i * 2f) * 8f, t * 1.6f + i);
                }
            }

            switch (_phase)
            {
                case Phase.Cooldown:
                    // Only run cattle truck deliveries when the plant has an active contract (Tier 1+) or stock!
                    if (herd.ContractTier < 1 && !herd.HasStockInYards)
                        break;
                    _timer -= dt;
                    if (_timer <= 0f)
                        BeginInboundDelivery();
                    break;

                case Phase.InboundDrive:
                    UpdateInboundDrive(dt);
                    break;

                case Phase.ScaleWaitIn1:
                    _speed = 0f;
                    _steerDeg = Mathf.Lerp(_steerDeg, 0f, dt * 5f);
                    _timer -= dt;
                    if (_timer <= 0f)
                    {
                        _didScale1 = true;
                        _phase = Phase.InboundDrive;
                    }
                    ApplyRigTransform();
                    break;

                case Phase.ScaleWaitIn2:
                    _speed = 0f;
                    _steerDeg = Mathf.Lerp(_steerDeg, 0f, dt * 5f);
                    _timer -= dt;
                    if (_timer <= 0f)
                    {
                        _didScale2 = true;
                        _phase = Phase.InboundDrive;
                    }
                    ApplyRigTransform();
                    break;

                case Phase.PauseBeforeReverse:
                    _speed = 0f;
                    _steerDeg = Mathf.Lerp(_steerDeg, 0f, dt * 5f);
                    _timer -= dt;
                    if (_timer <= 0f)
                        _phase = Phase.BackToDoorStop;
                    ApplyRigTransform();
                    break;

                case Phase.BackToDoorStop:
                    UpdateReverse(dt, targetS: 405.80f, maxSpeed: 2.0f, nextPhase: Phase.OpeningGates);
                    break;

                case Phase.OpeningGates:
                    _speed = 0f;
                    _gateOpen01 = Mathf.MoveTowards(_gateOpen01, 1f, dt / 2.2f);
                    _rig.SetGateOpen(_gateOpen01);
                    if (_gateOpen01 >= 1f)
                        _phase = Phase.BackFinalDock;
                    ApplyRigTransform();
                    break;

                case Phase.BackFinalDock:
                    UpdateReverse(dt, targetS: 402.20f, maxSpeed: 1.05f, nextPhase: Phase.Unloading);
                    if (_phase == Phase.Unloading)
                    {
                        _unloadedCount = 0;
                        _unloadNextTimer = 1.2f;
                    }
                    break;

                case Phase.Unloading:
                    _speed = 0f;
                    _unloadNextTimer -= dt;
                    if (_unloadNextTimer <= 0f)
                    {
                        if (_unloadedCount < _rig.CargoCows.Length)
                        {
                            // Hide this cargo cow inside the trailer and walk it out the back down the chute!
                            _rig.CargoCows[_unloadedCount].Root.SetActive(false);
                            herd.SpawnSemiUnloadingCow(_unloadedCount % 3);
                            _unloadedCount++;
                            _unloadNextTimer = (_unloadedCount < _rig.CargoCows.Length) ? 2.8f : 4.5f;
                        }
                        else
                        {
                            _phase = Phase.PullForwardClear;
                        }
                    }
                    ApplyRigTransform();
                    break;

                case Phase.PullForwardClear:
                    UpdatePullForward(dt, targetS: 405.80f, maxSpeed: 1.4f, nextPhase: Phase.ClosingGates);
                    break;

                case Phase.ClosingGates:
                    _speed = 0f;
                    _gateOpen01 = Mathf.MoveTowards(_gateOpen01, 0f, dt / 2.2f);
                    _rig.SetGateOpen(_gateOpen01);
                    if (_gateOpen01 <= 0f)
                    {
                        _phase = Phase.OutboundDrive;
                        _arc = 0f;
                        _didScale1 = false;
                        _didScale2 = false;
                    }
                    ApplyRigTransform();
                    break;

                case Phase.OutboundDrive:
                    UpdateOutboundDrive(dt);
                    break;

                case Phase.ScaleWaitOut1:
                    _speed = 0f;
                    _steerDeg = Mathf.Lerp(_steerDeg, 0f, dt * 5f);
                    _timer -= dt;
                    if (_timer <= 0f)
                    {
                        _didScale1 = true;
                        _phase = Phase.OutboundDrive;
                    }
                    ApplyRigTransform();
                    break;

                case Phase.ScaleWaitOut2:
                    _speed = 0f;
                    _steerDeg = Mathf.Lerp(_steerDeg, 0f, dt * 5f);
                    _timer -= dt;
                    if (_timer <= 0f)
                    {
                        _didScale2 = true;
                        _phase = Phase.OutboundDrive;
                    }
                    ApplyRigTransform();
                    break;
            }
        }

        private void UpdateInboundDrive(float dt)
        {
            float endArc = _inPath[_inPath.Count - 1].Arc;
            float targetStopArc = endArc;
            Phase stopPhase = Phase.PauseBeforeReverse;
            float stopHold = 1.6f;

            // Check upcoming mandatory stops in order along inbound route
            if (!_didScale1)
            {
                targetStopArc = _inArcScale1;
                stopPhase = Phase.ScaleWaitIn1;
                stopHold = 4.5f;
            }
            else if (!_didScale2)
            {
                targetStopArc = _inArcScale2;
                stopPhase = Phase.ScaleWaitIn2;
                stopHold = 4.5f;
            }

            // Train safety stop before lead-tan grade crossing!
            bool waitCrossing = _arc < _inArcCrossing + 1.0f && IsCrossingOccupied();
            if (waitCrossing && _inArcCrossing < targetStopArc)
            {
                targetStopArc = _inArcCrossing;
            }

            float distLeft = targetStopArc - _arc;
            // Realistic speed limits: slower through tight turns & creeping between scale stops
            float cruiseSpd = 6.2f;
            if (_didScale1 && !_didScale2) cruiseSpd = 1.8f;      // slow creep between tractor & trailer weigh!
            else if (_curS > 385f || _curS < 35f) cruiseSpd = 3.2f; // slow in west turnaround & T-junction
            else if (Mathf.Abs(_curS - 260f) < 28f) cruiseSpd = 3.0f;

            float desiredSpd = Mathf.Min(cruiseSpd, Mathf.Sqrt(Mathf.Max(0f, distLeft) * 2.2f));
            if (distLeft < 0.08f)
            {
                if (waitCrossing)
                {
                    _speed = 0f;
                    ApplyRigTransform();
                    return;
                }
                _arc = targetStopArc;
                _speed = 0f;
                _phase = stopPhase;
                _timer = stopHold;
                SampleAt(_inPath, _arc, out _curS, out _curD, out _tractHdg, out _);
                ApplyRigTransform();
                return;
            }

            _isDecelerating = desiredSpd < _speed - 0.15f;
            _speed = Mathf.MoveTowards(_speed, Mathf.Max(0.4f, desiredSpd), (desiredSpd > _speed ? 2.2f : 3.6f) * dt);
            AdvanceForward(_inPath, _speed * dt);
        }

        private void UpdateOutboundDrive(float dt)
        {
            float endArc = _outPath[_outPath.Count - 1].Arc;
            float targetStopArc = endArc;
            Phase stopPhase = Phase.Cooldown;
            float stopHold = 45.0f;

            if (!_didScale1)
            {
                targetStopArc = _outArcScale1;
                stopPhase = Phase.ScaleWaitOut1;
                stopHold = 4.5f;
            }
            else if (!_didScale2)
            {
                targetStopArc = _outArcScale2;
                stopPhase = Phase.ScaleWaitOut2;
                stopHold = 4.5f;
            }

            bool waitCrossing = _arc < _outArcCrossing + 1.0f && IsCrossingOccupied();
            if (waitCrossing && _outArcCrossing < targetStopArc)
                targetStopArc = _outArcCrossing;

            float distLeft = targetStopArc - _arc;
            float cruiseSpd = 6.8f;
            if (_didScale1 && !_didScale2) cruiseSpd = 1.8f;
            else if (_curS > 385f || _curS < 35f) cruiseSpd = 3.2f;
            else if (Mathf.Abs(_curS - 260f) < 28f) cruiseSpd = 3.0f;

            float desiredSpd = Mathf.Min(cruiseSpd, Mathf.Sqrt(Mathf.Max(0f, distLeft) * 2.2f));
            if (distLeft < 0.08f)
            {
                if (waitCrossing)
                {
                    _speed = 0f;
                    ApplyRigTransform();
                    return;
                }
                _arc = targetStopArc;
                _speed = 0f;
                _phase = stopPhase;
                _timer = stopHold;
                if (stopPhase == Phase.Cooldown)
                {
                    _rig.Root.SetActive(false);
                    return;
                }
                SampleAt(_outPath, _arc, out _curS, out _curD, out _tractHdg, out _);
                ApplyRigTransform();
                return;
            }

            _isDecelerating = desiredSpd < _speed - 0.15f;
            _speed = Mathf.MoveTowards(_speed, Mathf.Max(0.4f, desiredSpd), (desiredSpd > _speed ? 2.4f : 3.6f) * dt);
            AdvanceForward(_outPath, _speed * dt);
        }

        private void AdvanceForward(List<Sample> path, float ds)
        {
            if (ds <= 1e-5f) { ApplyRigTransform(); return; }
            float prevHdg = _tractHdg;
            _arc = Mathf.Min(_arc + ds, path[path.Count - 1].Arc);
            SampleAt(path, _arc, out _curS, out _curD, out _tractHdg, out float curv);

            // Exact kinematic tractor-trailer hitch integration!
            float diff = DeltaAngleRad(_trailHdg, _tractHdg);
            _trailHdg += (ds / L_HITCH) * Mathf.Sin(diff);

            // Front wheel steering angle & tire spin (+dHdg in (s,d) = West->North = clockwise/right = +Y Unity)
            float dHdg = DeltaAngleRad(prevHdg, _tractHdg);
            float targetSteer = Mathf.Clamp((dHdg / Mathf.Max(ds, 0.01f)) * 115f, -32f, 32f);
            _steerDeg = Mathf.Lerp(_steerDeg, targetSteer, 0.25f);
            float wheelDelta = (ds / TIRE_R) * Mathf.Rad2Deg;
            _tractWheelDeg = (_tractWheelDeg + wheelDelta) % 360f;
            _trailWheelDeg = (_trailWheelDeg + wheelDelta * Mathf.Cos(diff)) % 360f;

            ApplyRigTransform();
        }

        private void UpdateReverse(float dt, float targetS, float maxSpeed, Phase nextPhase)
        {
            float distLeft = _curS - targetS;
            if (distLeft <= 0.02f)
            {
                _curS = targetS;
                _curD = 89.80f;
                _tractHdg = 0f;
                _trailHdg = 0f;
                _speed = 0f;
                _steerDeg = 0f;
                _phase = nextPhase;
                ApplyRigTransform();
                return;
            }

            float desired = Mathf.Min(maxSpeed, Mathf.Sqrt(distLeft * 1.4f));
            _speed = Mathf.MoveTowards(_speed, Mathf.Max(0.35f, desired), 1.8f * dt);
            float step = Mathf.Min(distLeft, _speed * dt);
            _curS -= step;
            _curD = Mathf.Lerp(_curD, 89.80f, dt * 2.5f);

            // Driver gently counter-steers final few degrees straight as trailer backs cleanly into chute!
            float trailErr = DeltaAngleRad(0f, _trailHdg);
            _trailHdg = MoveAngleRad(_trailHdg, 0f, 0.16f * step);
            _tractHdg = MoveAngleRad(_tractHdg, 0f, 0.25f * step);
            _steerDeg = Mathf.Lerp(_steerDeg, Mathf.Clamp(trailErr * 60f, -15f, 15f), dt * 4f);

            // Wheels spin BACKWARD while reversing!
            float wheelDelta = -(step / TIRE_R) * Mathf.Rad2Deg;
            _tractWheelDeg = (_tractWheelDeg + wheelDelta) % 360f;
            _trailWheelDeg = (_trailWheelDeg + wheelDelta) % 360f;
            ApplyRigTransform();
        }

        private void UpdatePullForward(float dt, float targetS, float maxSpeed, Phase nextPhase)
        {
            float distLeft = targetS - _curS;
            if (distLeft <= 0.02f)
            {
                _curS = targetS;
                _speed = 0f;
                _phase = nextPhase;
                ApplyRigTransform();
                return;
            }
            float desired = Mathf.Min(maxSpeed, Mathf.Sqrt(distLeft * 1.6f));
            _speed = Mathf.MoveTowards(_speed, Mathf.Max(0.35f, desired), 2.0f * dt);
            float step = Mathf.Min(distLeft, _speed * dt);
            _curS += step;
            float wheelDelta = (step / TIRE_R) * Mathf.Rad2Deg;
            _tractWheelDeg = (_tractWheelDeg + wheelDelta) % 360f;
            _trailWheelDeg = (_trailWheelDeg + wheelDelta) % 360f;
            ApplyRigTransform();
        }

        private void ApplyRigTransform()
        {
            float yKing = PlantFrame.RoadY(_curS, _curD);

            // Tractor pitch from front steer axle (+3.45 m) vs rear drive axle (0 m)
            float tcs = Mathf.Cos(_tractHdg), tsn = Mathf.Sin(_tractHdg);
            float yFront = PlantFrame.RoadY(_curS + 3.45f * tcs, _curD + 3.45f * tsn);
            float tractPitch = -Mathf.Atan2(yFront - yKing, 3.45f) * Mathf.Rad2Deg;

            // Trailer pitch from kingpin (0 m) vs tandem rear axles (-6.475 m)
            float rcs = Mathf.Cos(_trailHdg), rsn = Mathf.Sin(_trailHdg);
            float yRear = PlantFrame.RoadY(_curS - L_HITCH * rcs, _curD - L_HITCH * rsn);
            float trailPitch = -Mathf.Atan2(yKing - yRear, L_HITCH) * Mathf.Rad2Deg;

            Vector3 localPos = PlantFrame.SdToLocal(_curS, _curD, yKing);
            _rig.TractorRoot.localPosition = localPos;
            _rig.TractorRoot.localRotation = PlantFrame.SdLookRotation(tcs, tsn, tractPitch);

            _rig.TrailerRoot.localPosition = localPos;
            _rig.TrailerRoot.localRotation = PlantFrame.SdLookRotation(rcs, rsn, trailPitch);

            _rig.SetWheelAngles(_tractWheelDeg, _steerDeg, _trailWheelDeg);

            bool active = _phase != Phase.Cooldown;
            bool reversing = _phase == Phase.PauseBeforeReverse
                          || _phase == Phase.BackToDoorStop
                          || _phase == Phase.OpeningGates
                          || _phase == Phase.BackFinalDock;
            bool braking = _speed < 0.15f || _isDecelerating;
            _rig.SetLights(active && _night, braking, reversing);
        }

        private bool _night;   // dusk to dawn: headlights and running lights on

        private bool IsCrossingOccupied()
        {
            try
            {
                TrainController tc = TrainController.Shared;
                if (tc == null || tc.Graph == null) return _crossingHoldTimer > 0f;
                // Check west Track 1 grade crossing (wt1-ext at plant-local s ≈ 420.0, d = 48.62):
                //  - Ignore cars on Track 2/4 (d >= 112), Track 3 (d = 72), or the mainline!
                //  - Only cars actually on Track 1 (|d - 48.62| <= 5.0 m) can block this crossing:
                //    * Stopped or moving within 24 m of crossing center
                //    * Moving (> 0.3 m/s) within 44 m along Track 1 / wt1-ext / wt1-curve
                foreach (Model.Car car in tc.Cars)
                {
                    if (car == null || car.IsInBardo) continue;
                    Vector2 sd = PlantFrame.GameToSd(car.GetCenterPosition(tc.Graph));
                    if (Mathf.Abs(sd.y - 48.62f) > 5.0f) continue;
                    float ds = sd.x - 420.0f;
                    float dd = sd.y - 48.62f;
                    float d2 = ds * ds + dd * dd;
                    if (d2 < 24.0f * 24.0f || (d2 < 44.0f * 44.0f && Mathf.Abs(car.velocity) > 0.3f))
                    {
                        _crossingHoldTimer = 1.5f; // wait a natural beat after last car clears
                        return true;
                    }
                }
                return _crossingHoldTimer > 0f;
            }
            catch
            {
                return false;
            }
        }

        private static List<Sample> BuildSmoothPath(Vector2[] pts)
        {
            var raw = new List<Vector2>();
            int n = pts.Length;
            for (int i = 0; i < n - 1; i++)
            {
                Vector2 p0 = pts[Mathf.Max(0, i - 1)];
                Vector2 p1 = pts[i];
                Vector2 p2 = pts[i + 1];
                Vector2 p3 = pts[Mathf.Min(n - 1, i + 2)];
                float len = Vector2.Distance(p1, p2);
                int steps = Mathf.Max(4, Mathf.CeilToInt(len / 0.5f));
                for (int k = 0; k < steps; k++)
                {
                    float t = (float)k / steps;
                    float t2 = t * t, t3 = t2 * t;
                    Vector2 p = 0.5f * (
                        (2f * p1) +
                        (-p0 + p2) * t +
                        (2f * p0 - 5f * p1 + 4f * p2 - p3) * t2 +
                        (-p0 + 3f * p1 - 3f * p2 + p3) * t3
                    );
                    raw.Add(p);
                }
            }
            raw.Add(pts[n - 1]);

            var outList = new List<Sample>(raw.Count);
            float arc = 0f;
            for (int i = 0; i < raw.Count; i++)
            {
                if (i > 0) arc += Vector2.Distance(raw[i - 1], raw[i]);
                Vector2 a = raw[Mathf.Max(0, i - 1)];
                Vector2 b = raw[Mathf.Min(raw.Count - 1, i + 1)];
                float hdg = Mathf.Atan2(b.y - a.y, b.x - a.x);
                outList.Add(new Sample { S = raw[i].x, D = raw[i].y, Arc = arc, HdgRad = hdg });
            }
            return outList;
        }

        private static float FindArcAtS(List<Sample> path, float targetS, float minArc)
        {
            float bestArc = minArc;
            float bestErr = float.MaxValue;
            for (int i = 0; i < path.Count; i++)
            {
                if (path[i].Arc < minArc) continue;
                float err = Mathf.Abs(path[i].S - targetS);
                if (err < bestErr)
                {
                    bestErr = err;
                    bestArc = path[i].Arc;
                    if (err < 0.25f) break;
                }
            }
            return bestArc;
        }

        private static float FindArcAtD(List<Sample> path, float targetD, float minArc)
        {
            float bestArc = minArc;
            float bestErr = float.MaxValue;
            for (int i = 0; i < path.Count; i++)
            {
                if (path[i].Arc < minArc) continue;
                float err = Mathf.Abs(path[i].D - targetD);
                if (err < bestErr)
                {
                    bestErr = err;
                    bestArc = path[i].Arc;
                    if (err < 0.25f) break;
                }
            }
            return bestArc;
        }

        private static void SampleAt(List<Sample> path, float arc, out float s, out float d, out float hdg, out float curv)
        {
            if (arc <= 0f)
            {
                s = path[0].S; d = path[0].D; hdg = path[0].HdgRad; curv = 0f; return;
            }
            int last = path.Count - 1;
            if (arc >= path[last].Arc)
            {
                s = path[last].S; d = path[last].D; hdg = path[last].HdgRad; curv = 0f; return;
            }
            // Binary search
            int lo = 0, hi = last;
            while (lo + 1 < hi)
            {
                int mid = (lo + hi) >> 1;
                if (path[mid].Arc <= arc) lo = mid; else hi = mid;
            }
            Sample a = path[lo], b = path[hi];
            float span = Mathf.Max(b.Arc - a.Arc, 1e-5f);
            float t = (arc - a.Arc) / span;
            s = Mathf.Lerp(a.S, b.S, t);
            d = Mathf.Lerp(a.D, b.D, t);
            float dh = DeltaAngleRad(a.HdgRad, b.HdgRad);
            hdg = a.HdgRad + dh * t;
            curv = dh / span;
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

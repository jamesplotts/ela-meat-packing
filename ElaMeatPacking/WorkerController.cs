using System;
using System.Collections.Generic;
using Avatar;
using Game;
using Helpers;
using UnityEngine;

namespace ElaMeatPacking
{
    /// <summary>
    /// Drives Ela Meat Packing Co.'s stockyard cowboys and plant workers using
    /// Railroader's built-in sculpted &amp; motion-captured AvatarManager character figures
    /// (with Thompson/Kromer hats, red bandanas, work gloves, glasses, head look-at IK,
    /// and handheld lanterns automatically lit at dusk/night).
    /// </summary>
    internal sealed class WorkerController
    {
        private enum Role
        {
            MainAlleyCowboy,    // Patrols Main Stockyard alley & herds railcar unloading at Main Chute
            WestChuteCowboy,    // Patrols West L-Pen alley & herds semi-trailer / West Chute unloading
            PenRiderMain,       // Walks inside Main Stockyard south pen behind cattle!
            PenRiderWest,       // Walks inside West L-Pen north pen behind cattle!
            ScaleClerk,         // Walks out of Plant Office to Truck Scale whenever semi weighs!
            FrontYardWorker,    // Walks between Office, Utility Shed, Ice House & Cold Storage
            CourtyardWorker,    // Walks between Boiler House, Smokestack & Supply courtyard
        }

        private sealed class PersonAgent
        {
            public AvatarPrefab Avatar; // Real Railroader sculpted character
            public PersonRig Fallback;  // Fallback only if AvatarManager unavailable
            public Role Role;
            public float S, D;
            public float HdgRad;
            public float TargetS, TargetD;
            public float DestS, DestD;        // High-level destination (for gate-routed stockyard hands)
            public List<Vector2> Route = new List<Vector2>();
            public int RouteIdx;
            public float PauseTimer;
            public float WalkPhase;
            public float Speed;
            public float HeadYaw;
            public Vector2[] PatrolPoints;
            public int PatrolIdx;
            public int HerdPenIdx;
            public bool LanternOn;
            public bool IsHidden;
        }

        private readonly List<PersonAgent> _people = new List<PersonAgent>();
        private readonly System.Random _rng = new System.Random(1955);

        // Socializing huddle spots in the central stockyard alley when there is no stock in the yards!
        private static readonly Vector2[] SocialSpots = new[]
        {
            new Vector2(358.2f, 89.3f), // Cowboy 0 (west-south side of circle)
            new Vector2(359.4f, 90.7f), // Cowboy 1 (north side of circle)
            new Vector2(361.0f, 90.1f), // Cowboy 2 (east side of circle)
            new Vector2(360.1f, 88.9f), // Cowboy 3 (south side of circle)
        };
        private static readonly Vector2 SocialCenter = new Vector2(359.7f, 89.75f);

        public WorkerController(Transform parent, Material template, int layer, bool startWithStock = true)
        {
            // 1. Main Stockyard Alley & Railcar Chute Cowboy (Sculpted Stetson cowboy hat + red bandana + gloves)
            Vector2 p0 = startWithStock ? new Vector2(336.0f, 89.8f) : SocialSpots[0];
            AddPerson(parent, template, layer, Role.MainAlleyCowboy, isCowboy: true, darkHat: false,
                gender: Gender.Male, skinTone: 1, hat: "", bandana: "red", gloves: "fireman", glasses: "",
                "Cowboy_MainAlley", p0.x, p0.y,
                new[] { new Vector2(322f, 89.8f), new Vector2(338.8f, 89.8f), new Vector2(354f, 89.8f), new Vector2(338.8f, 95.5f) });

            // 2. West L-Pen & Semi-Trailer Chute Cowboy (Dark brown Stetson cowboy hat + red bandana + gloves)
            Vector2 p1 = startWithStock ? new Vector2(376.0f, 89.8f) : SocialSpots[1];
            AddPerson(parent, template, layer, Role.WestChuteCowboy, isCowboy: true, darkHat: true,
                gender: Gender.Male, skinTone: 0, hat: "", bandana: "red", gloves: "fireman", glasses: "",
                "Cowboy_WestChute", p1.x, p1.y,
                new[] { new Vector2(364f, 89.8f), new Vector2(374.0f, 89.8f), new Vector2(385.5f, 89.8f), new Vector2(374.0f, 95.5f) });

            // 3. Pen Rider walking behind cattle inside Main Stockyard South Pen 2 (d = 83.2..86.9, well clear of Butcher Plant!)
            Vector2 p2 = startWithStock ? new Vector2(344.8f, 85.2f) : SocialSpots[2];
            AddPerson(parent, template, layer, Role.PenRiderMain, isCowboy: true, darkHat: false,
                gender: Gender.Male, skinTone: 0, hat: "", bandana: "red", gloves: "fireman", glasses: "",
                "Cowboy_PenMain", p2.x, p2.y,
                new[] { new Vector2(342.4f, 84.0f), new Vector2(347.4f, 84.0f), new Vector2(347.4f, 86.5f), new Vector2(342.4f, 86.5f) },
                herdPenIdx: 2);

            // 4. Pen Rider walking behind cattle inside West L-Pen North Pen 11 (Dark brown Stetson + gloves)
            Vector2 p3 = startWithStock ? new Vector2(381.0f, 95.5f) : SocialSpots[3];
            AddPerson(parent, template, layer, Role.PenRiderWest, isCowboy: true, darkHat: true,
                gender: Gender.Male, skinTone: 1, hat: "", bandana: "", gloves: "fireman", glasses: "",
                "Cowboy_PenWest", p3.x, p3.y,
                new[] { new Vector2(378.0f, 94.0f), new Vector2(384.5f, 94.0f), new Vector2(384.5f, 98.0f), new Vector2(378.0f, 98.0f) },
                herdPenIdx: 11);

            // 5. Plant Scale Clerk / Weighmaster (stays inside Plant Office until semi arrives, stays outside until semi leaves!)
            AddPerson(parent, template, layer, Role.ScaleClerk, isCowboy: false, darkHat: false,
                gender: Gender.Male, skinTone: 0, hat: "", bandana: "", gloves: "", glasses: "specs",
                "Worker_ScaleClerk", 260.0f, 34.2f, null);

            // 6. Front Yard / Reefer Dock Plant Worker (bare-headed + work gloves)
            AddPerson(parent, template, layer, Role.FrontYardWorker, isCowboy: false, darkHat: false,
                gender: Gender.Male, skinTone: 1, hat: "", bandana: "", gloves: "fireman", glasses: "",
                "Worker_FrontYard", 295.0f, 43.2f,
                new[]
                {
                    new Vector2(266.0f, 41.5f),
                    new Vector2(288.0f, 43.5f),
                    new Vector2(315.0f, 43.8f),
                    new Vector2(342.0f, 43.8f),
                    new Vector2(370.0f, 43.5f),
                    new Vector2(340.0f, 42.0f),
                    new Vector2(292.0f, 41.5f),
                });

            // 7. Courtyard / Boiler & Supply Plant Worker (bare-headed + red bandana + work gloves)
            AddPerson(parent, template, layer, Role.CourtyardWorker, isCowboy: false, darkHat: false,
                gender: Gender.Female, skinTone: 0, hat: "", bandana: "red", gloves: "fireman", glasses: "",
                "Worker_Courtyard", 296.0f, 58.0f,
                new[]
                {
                    new Vector2(280.0f, 57.5f),
                    new Vector2(296.0f, 57.5f),
                    new Vector2(311.5f, 58.0f),
                    new Vector2(311.5f, 67.5f),
                    new Vector2(296.5f, 67.5f),
                    new Vector2(280.0f, 67.5f),
                });
        }

        private void AddPerson(Transform parent, Material template, int layer, Role role, bool isCowboy, bool darkHat,
            Gender gender, int skinTone, string hat, string bandana, string gloves, string glasses,
            string name, float s, float d, Vector2[] patrol, int herdPenIdx = -1)
        {
            AvatarPrefab avatar = TrySpawnGameAvatar(gender, skinTone, hat, bandana, gloves, glasses, name, isCowboy, darkHat, template, layer);
            PersonRig fallback = null;
            if (avatar == null)
                fallback = ArticulatedFactory.BuildPerson(parent, isCowboy, isCowboy ? "shirt_plaid" : "shirt_blue", template, layer, name);

            var p = new PersonAgent
            {
                Avatar = avatar,
                Fallback = fallback,
                Role = role,
                S = s,
                D = d,
                TargetS = s,
                TargetD = d,
                PatrolPoints = patrol,
                HerdPenIdx = herdPenIdx,
                PauseTimer = (float)_rng.NextDouble() * 3f,
                WalkPhase = (float)_rng.NextDouble() * 6.28f,
            };
            if (patrol != null && patrol.Length > 0)
            {
                p.TargetS = patrol[0].x;
                p.TargetD = patrol[0].y;
                p.DestS = p.TargetS;
                p.DestD = p.TargetD;
            }
            ApplyTransform(p, s + 2f, d, isNight: false);
            if (role == Role.ScaleClerk)
                SetHidden(p, true);
            _people.Add(p);
        }

        public void CollectGatePassages(List<StockyardGateController.ActorSegment> outSegs)
        {
            const float lookaheadDist = 2.4f;
            for (int i = 0; i < _people.Count; i++)
            {
                PersonAgent p = _people[i];
                if (p.IsHidden) continue;
                bool isStockyardHand = p.Role == Role.MainAlleyCowboy || p.Role == Role.WestChuteCowboy
                                    || p.Role == Role.PenRiderMain    || p.Role == Role.PenRiderWest;
                if (!isStockyardHand) continue;

                Vector2 cur = new Vector2(p.S, p.D);
                outSegs.Add(new StockyardGateController.ActorSegment(cur, cur));

                if (p.Route == null || p.Route.Count == 0 || p.Speed < 0.05f)
                    continue;

                float rem = lookaheadDist;
                Vector2 prev = cur;
                for (int r = p.RouteIdx; r < p.Route.Count && rem > 0.01f; r++)
                {
                    Vector2 nxt = p.Route[r];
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

        private static AvatarPrefab TrySpawnGameAvatar(Gender gender, int skinTone, string hat, string bandana, string gloves, string glasses,
            string id, bool attachStetson, bool darkHat, Material template, int layer)
        {
            try
            {
                AvatarManager mgr = AvatarManager.Instance;
                if (mgr == null) return null;

                var desc = new AvatarDescriptor(gender, skinTone, new Dictionary<string, KeyValue.Runtime.Value>())
                    .SettingAccessory("hat", hat)
                    .SettingAccessory("bandana", bandana)
                    .SettingAccessory("gloves", gloves)
                    .SettingAccessory("glasses", glasses);

                AvatarPrefab ap = mgr.AddAvatar(desc, showMapIcon: false, playerId: new PlayerId("emp_" + id), playerName: "");
                if (ap == null) return null;

                // Disable multiplayer player hover tooltip, colliders & rigidbody interpolation so direct movement is smooth!
                if (ap.Pickable != null) ap.Pickable.enabled = false;
                if (ap.MapIcon != null) ap.MapIcon.gameObject.SetActive(false);
                if (ap.Rigidbody != null)
                {
                    ap.Rigidbody.isKinematic = true;
                    ap.Rigidbody.interpolation = RigidbodyInterpolation.None;
                }
                foreach (Collider c in ap.GetComponentsInChildren<Collider>(true))
                    c.enabled = false;

                ap.SetAvatarVisible(true);
                if (ap.Animator != null)
                    ap.Animator.SetPose(AvatarPose.Stand);
                UnityEngine.Animator ua = (ap.Customization?.AvatarGameObject ?? ap.gameObject).GetComponentInChildren<UnityEngine.Animator>(true);
                if (ua != null)
                {
                    ua.applyRootMotion = false;
                    ua.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                }
                if (ap.lantern != null)
                    ap.lantern.SetActive(false);

                if (attachStetson)
                    AttachCowboyHat(ap, darkHat, template, layer);

                return ap;
            }
            catch (Exception ex)
            {
                ModEntry.Log?.Warning("ElaMeatPacking: AvatarManager spawn failed for " + id + ": " + ex.Message);
                return null;
            }
        }

        private static void AttachCowboyHat(AvatarPrefab ap, bool darkHat, Material template, int layer)
        {
            ObjMesh hatObj = CustomProps.GetOrLoadMesh("cowboy-hat");
            if (hatObj == null) return;

            Transform headBone = null;
            GameObject avGo = ap.Customization?.AvatarGameObject ?? ap.gameObject;
            UnityEngine.Animator unityAnim = avGo.GetComponentInChildren<UnityEngine.Animator>(true);
            if (unityAnim != null && unityAnim.isHuman)
                headBone = unityAnim.GetBoneTransform(HumanBodyBones.Head);

            // Also locate the disabled Kromer/Thompson cap transform (if any) to read exact avatar brow height!
            Transform refCap = null;
            foreach (Transform t in avGo.GetComponentsInChildren<Transform>(true))
            {
                string n = t.name.ToLowerInvariant();
                if (n.Contains("kromer") || n.Contains("thompson"))
                {
                    refCap = t;
                    if (headBone == null) headBone = t.parent;
                    break;
                }
            }
            if (headBone == null) return;

            // Compute exact brow-line position in world space while avatar is in neutral pose
            Vector3 hatWorldPos;
            if (refCap != null)
            {
                bool wasActive = refCap.gameObject.activeSelf;
                refCap.gameObject.SetActive(true);
                Renderer r = refCap.GetComponentInChildren<Renderer>(true);
                if (r != null)
                {
                    Bounds b = r.bounds;
                    // Bottom of railroad cap sits right at the brow; shift back 2.2 cm to cancel front visor
                    hatWorldPos = new Vector3(b.center.x, b.min.y + 0.015f, b.center.z) - ap.transform.forward * 0.022f;
                }
                else
                {
                    hatWorldPos = headBone.position + ap.transform.up * 0.135f;
                }
                refCap.gameObject.SetActive(wasActive);
            }
            else
            {
                hatWorldPos = headBone.position + ap.transform.up * 0.135f + ap.transform.forward * 0.008f;
            }

            var hatGo = new GameObject("StetsonCowboyHat");
            hatGo.layer = avGo.layer;
            // Position upright in world space facing avatar forward, THEN parent to headBone preserving world pose!
            hatGo.transform.SetPositionAndRotation(hatWorldPos, ap.transform.rotation);
            hatGo.transform.SetParent(headBone, worldPositionStays: true);

            hatGo.AddComponent<MeshFilter>().sharedMesh = hatObj.Mesh;
            var mats = new Material[hatObj.Materials.Count];
            for (int i = 0; i < mats.Length; i++)
            {
                string mn = hatObj.Materials[i];
                if (darkHat && mn == "hat_felt") mn = "hat_felt_dark";
                mats[i] = CustomProps.GetMaterial(mn, template);
            }
            hatGo.AddComponent<MeshRenderer>().sharedMaterials = mats;
        }

        public void Update(float dt, HerdController herd, SemiTruckController semi, bool isNight)
        {
            for (int i = 0; i < _people.Count; i++)
            {
                UpdatePerson(_people[i], dt, herd, semi, isNight);
            }
        }

        private void UpdatePerson(PersonAgent p, float dt, HerdController herd, SemiTruckController semi, bool isNight)
        {
            bool forceFace = false;
            float faceS = p.S + Mathf.Cos(p.HdgRad) * 4f;
            float faceD = p.D + Mathf.Sin(p.HdgRad) * 4f;

            bool isStockyardHand = p.Role == Role.MainAlleyCowboy || p.Role == Role.WestChuteCowboy
                                || p.Role == Role.PenRiderMain    || p.Role == Role.PenRiderWest;

            float wantS = p.DestS;
            float wantD = p.DestD;
            bool overrideDest = false;

            // When there's NO stock in the yards (and no semi at the west chute),
            // all 4 stockyard cowboys gather together in the central alley socializing!
            if (isStockyardHand && !herd.HasStockInYards && !semi.IsAtWestChute)
            {
                int slot = p.Role == Role.MainAlleyCowboy ? 0
                         : p.Role == Role.WestChuteCowboy ? 1
                         : p.Role == Role.PenRiderMain    ? 2 : 3;
                Vector2 spot = SocialSpots[slot];
                // Take turns casually pacing a couple steps along the alley to stretch legs & glance around,
                // then strolling back into the socializing circle so the group feels alive, not frozen!
                int cycle = (int)(Time.time / 11.0f);
                bool myTurnToStroll = (cycle % 4) == slot && ((Time.time % 11.0f) < 5.5f);
                if (myTurnToStroll)
                {
                    float offsetS = (slot % 2 == 0) ? -2.8f : 2.8f;
                    wantS = SocialCenter.x + offsetS;
                    wantD = 89.8f;
                }
                else
                {
                    wantS = spot.x;
                    wantD = spot.y;
                    forceFace = true;
                }
                p.PauseTimer = 0f;
                overrideDest = true;

                int talkIdx = ((int)(Time.time * 0.24f) + slot * 2) % 4;
                if (talkIdx == slot) talkIdx = (talkIdx + 1) % 4;
                Vector2 buddy = SocialSpots[talkIdx];
                faceS = Mathf.Lerp(SocialCenter.x, buddy.x, 0.45f);
                faceD = Mathf.Lerp(SocialCenter.y, buddy.y, 0.45f);
            }
            // Role-specific dynamic work objectives when stock IS present or unloading!
            else if (p.Role == Role.MainAlleyCowboy && herd.IsRailcarUnloadingMain)
            {
                wantS = 338.8f;
                wantD = 102.5f;
                p.PauseTimer = 0f;
                overrideDest = true;
                forceFace = true;
                faceS = 338.8f; faceD = 109.0f;
            }
            else if (p.Role == Role.WestChuteCowboy && (semi.IsAtWestChute || herd.IsRailcarUnloadingWest))
            {
                if (semi.IsAtWestChute)
                {
                    wantS = 385.6f;
                    wantD = 89.4f;
                    faceS = 394.0f; faceD = 89.8f;
                }
                else
                {
                    wantS = 374.0f;
                    wantD = 102.5f;
                    faceS = 374.0f; faceD = 109.0f;
                }
                p.PauseTimer = 0f;
                overrideDest = true;
                forceFace = true;
            }
            else if (p.Role == Role.ScaleClerk)
            {
                if (semi.IsInPlant)
                {
                    // Semi is on plant grounds: step out of the Plant Office and stay outside at the scale until it leaves!
                    SetHidden(p, false);
                    wantS = 260.0f;
                    wantD = semi.IsNearScale ? 27.9f : 29.2f; // steps right up to scale when weighing, stands outside watching otherwise
                    p.PauseTimer = 0f;
                    overrideDest = true;
                    forceFace = true;
                    Vector2 truckSd = semi.CurrentSd;
                    faceS = truckSd.x;
                    faceD = truckSd.y;
                }
                else
                {
                    // No semi at the plant: walk back into the Plant Office and stay indoors!
                    wantS = 260.0f;
                    wantD = 34.2f;
                    p.PauseTimer = 0f;
                    overrideDest = true;
                    if (p.D >= 33.0f)
                    {
                        SetHidden(p, true);
                        p.S = 260.0f;
                        p.D = 34.2f;
                        p.Speed = 0f;
                        return;
                    }
                }
            }
            else if (p.Role == Role.PenRiderMain || p.Role == Role.PenRiderWest)
            {
                // Follow ~2.2 m behind a cow inside our pen, staying strictly inside fence bounds!
                if (herd.TryGetCowInPen(p.HerdPenIdx, out float cs, out float cd, out float chdg))
                {
                    HerdController.PenRect pr = HerdController.Pens[p.HerdPenIdx];
                    wantS = Mathf.Clamp(cs - Mathf.Cos(chdg) * 2.2f, pr.SMin + 0.3f, pr.SMax - 0.3f);
                    wantD = Mathf.Clamp(cd - Mathf.Sin(chdg) * 2.2f, pr.DMin + 0.3f, pr.DMax - 0.3f);
                    overrideDest = true;
                    forceFace = true;
                    faceS = cs; faceD = cd;
                }
            }

            // Route stockyard hands strictly through open alleys and hinged pen gates (NEVER through fences!)
            if (overrideDest)
            {
                bool destChanged = Mathf.Abs(wantS - p.DestS) > 0.6f || Mathf.Abs(wantD - p.DestD) > 0.6f
                                || p.Route.Count == 0;
                if (destChanged)
                {
                    p.DestS = wantS;
                    p.DestD = wantD;
                    if (isStockyardHand)
                        BuildStockyardRoute(p, wantS, wantD);
                    else
                    {
                        p.Route.Clear();
                        p.Route.Add(new Vector2(wantS, wantD));
                        p.RouteIdx = 0;
                    }
                }
            }
            else if (p.Route.Count == 0 && p.PatrolPoints != null && p.PatrolPoints.Length > 0)
            {
                Vector2 wp = p.PatrolPoints[p.PatrolIdx];
                p.DestS = wp.x; p.DestD = wp.y;
                if (isStockyardHand) BuildStockyardRoute(p, wp.x, wp.y);
                else { p.Route.Add(wp); p.RouteIdx = 0; }
            }

            if (p.Route.Count > 0 && p.RouteIdx < p.Route.Count)
            {
                p.TargetS = p.Route[p.RouteIdx].x;
                p.TargetD = p.Route[p.RouteIdx].y;
            }
            else
            {
                p.TargetS = p.DestS;
                p.TargetD = p.DestD;
            }

            float ds = p.TargetS - p.S;
            float dd = p.TargetD - p.D;
            float dist = Mathf.Sqrt(ds * ds + dd * dd);

            if (p.PauseTimer > 0f && !forceFace)
            {
                p.PauseTimer -= dt;
                p.Speed = Mathf.Lerp(p.Speed, 0f, dt * 5f);
                p.HeadYaw = Mathf.Sin(Time.time * 0.7f + p.S) * 18f;
            }
            else if (dist > 0.30f)
            {
                float walkSpd = (p.Role == Role.ScaleClerk && semi.IsNearScale) ? 1.55f : 1.25f;
                float desiredHdg = Mathf.Atan2(dd, ds);
                p.HdgRad = MoveAngle(p.HdgRad, desiredHdg, 4.5f * dt);
                p.Speed = Mathf.Lerp(p.Speed, walkSpd, dt * 4f);
                float step = Mathf.Min(dist, p.Speed * dt);
                p.S += (ds / dist) * step;
                p.D += (dd / dist) * step;
                p.WalkPhase += dt * p.Speed * 4.8f;
                p.HeadYaw = Mathf.Lerp(p.HeadYaw, 0f, dt * 3f);
                if (!forceFace)
                {
                    faceS = p.S + Mathf.Cos(p.HdgRad) * 6f;
                    faceD = p.D + Mathf.Sin(p.HdgRad) * 6f;
                }
            }
            else
            {
                // Reached current waypoint: advance to next waypoint in gate route, or finish!
                if (p.RouteIdx + 1 < p.Route.Count)
                {
                    p.RouteIdx++;
                }
                else
                {
                    p.Speed = Mathf.Lerp(p.Speed, 0f, dt * 5f);
                    if (forceFace)
                    {
                        float fHdg = Mathf.Atan2(faceD - p.D, faceS - p.S);
                        p.HdgRad = MoveAngle(p.HdgRad, fHdg, 3.2f * dt);
                    }
                    else if (p.PatrolPoints != null && p.PatrolPoints.Length > 0)
                    {
                        p.PatrolIdx = (p.PatrolIdx + 1) % p.PatrolPoints.Length;
                        Vector2 nxt = p.PatrolPoints[p.PatrolIdx];
                        p.DestS = nxt.x; p.DestD = nxt.y;
                        if (isStockyardHand) BuildStockyardRoute(p, nxt.x, nxt.y);
                        else { p.Route.Clear(); p.Route.Add(nxt); p.RouteIdx = 0; }
                        p.PauseTimer = 2.5f + (float)_rng.NextDouble() * 4.5f;
                    }
                }
            }

            ApplyTransform(p, faceS, faceD, isNight);
        }

        /// <summary>
        /// Builds a fence-free waypoint route inside the stockyards:
        /// exits any starting pen strictly through its hinged alley gate, travels along
        /// the open central/chute alleys, and enters any target pen strictly through its gate!
        /// </summary>
        private static void BuildStockyardRoute(PersonAgent p, float toS, float toD)
        {
            p.Route.Clear();
            p.RouteIdx = 0;

            int fromPen = HerdController.FindPenIndex(p.S, p.D);
            int toPen   = HerdController.FindPenIndex(toS, toD);

            // Same pen OR both already inside the open central alley OR both in the North Unloading Alley -> direct straight line!
            bool fromAlley  = fromPen < 0 && p.D >= 88.3f && p.D <= 91.3f;
            bool toAlley    = toPen   < 0 && toD >= 88.3f && toD <= 91.3f;
            bool fromNAlley = fromPen < 0 && p.D >= 101.2f;
            bool toNAlley   = toPen   < 0 && toD >= 101.2f;
            if ((fromPen >= 0 && fromPen == toPen) || (fromAlley && toAlley) || (fromNAlley && toNAlley))
            {
                p.Route.Add(new Vector2(toS, toD));
                return;
            }

            // 1. Exit starting pen strictly through its hinged alley gate (or back down a chute alley)
            if (fromPen >= 0)
            {
                HerdController.PenRect fpr = HerdController.Pens[fromPen];
                float inD = fpr.GateD > 89.8f ? fpr.DMin + 0.35f : fpr.DMax - 0.35f;
                p.Route.Add(new Vector2(fpr.GateS, inD));
                p.Route.Add(new Vector2(fpr.GateS, fpr.GateD));
                p.Route.Add(new Vector2(fpr.GateS, 89.80f));
            }
            else if (fromNAlley)
            {
                // Walk along the North Unloading Alley to the nearest transverse drive alley, then down to central alley!
                float chuteS = (p.S < 356.0f) ? 338.80f : 374.00f;
                p.Route.Add(new Vector2(chuteS, 102.50f));
                p.Route.Add(new Vector2(chuteS, 89.80f));
            }
            else if (p.D > 91.3f || p.D < 88.3f)
            {
                // Currently inside a north/south transverse chute alley -> walk straight back to central alley!
                float chuteS = (p.S < 356.0f) ? 338.80f : 374.00f;
                p.Route.Add(new Vector2(chuteS, 89.80f));
            }

            // 2. Travel along open central alley to target gate or chute alley, then enter strictly through gate!
            if (toPen >= 0)
            {
                HerdController.PenRect tpr = HerdController.Pens[toPen];
                float inD = tpr.GateD > 89.8f ? tpr.DMin + 0.35f : tpr.DMax - 0.35f;
                p.Route.Add(new Vector2(tpr.GateS, 89.80f));
                p.Route.Add(new Vector2(tpr.GateS, tpr.GateD));
                p.Route.Add(new Vector2(tpr.GateS, inD));
            }
            else if (toNAlley)
            {
                float chuteS = (toS < 356.0f) ? 338.80f : 374.00f;
                p.Route.Add(new Vector2(chuteS, 89.80f));
                p.Route.Add(new Vector2(chuteS, 102.50f));
            }
            else if (toD > 91.3f || toD < 88.3f)
            {
                float chuteS = (toS < 356.0f) ? 338.80f : 374.00f;
                p.Route.Add(new Vector2(chuteS, 89.80f));
            }

            p.Route.Add(new Vector2(toS, toD));
        }

        private static void SetHidden(PersonAgent p, bool hidden)
        {
            if (p.IsHidden == hidden) return;
            p.IsHidden = hidden;
            if (p.Avatar != null)
            {
                p.Avatar.SetAvatarVisible(!hidden);
                if (hidden && p.Avatar.lantern != null)
                {
                    p.LanternOn = false;
                    p.Avatar.lantern.SetActive(false);
                }
            }
            if (p.Fallback?.Root != null)
                p.Fallback.Root.SetActive(!hidden);
        }

        private static void ApplyTransform(PersonAgent p, float lookS, float lookD, bool isNight)
        {
            Quaternion rot = PlantFrame.SdLookRotation(Mathf.Cos(p.HdgRad), Mathf.Sin(p.HdgRad));

            if (p.Avatar != null)
            {
                Vector3 worldPos = WorldTransformer.GameToWorld(PlantFrame.SdToGame(p.S, p.D, PlantFrame.PAD_Y));
                if (p.Avatar.Rigidbody != null)
                {
                    p.Avatar.Rigidbody.position = worldPos;
                    p.Avatar.Rigidbody.rotation = rot;
                }
                p.Avatar.transform.SetPositionAndRotation(worldPos, rot);

                if (p.Avatar.Animator != null)
                {
                    Vector3 lookWorld = WorldTransformer.GameToWorld(PlantFrame.SdToGame(lookS, lookD, PlantFrame.PAD_Y + 1.45f));
                    p.Avatar.Animator.SetVelocity(new Vector3(0f, 0f, p.Speed), lookWorld);
                }

                if (p.Avatar.lantern != null && (p.LanternOn != isNight || p.Avatar.lantern.activeSelf != isNight))
                {
                    p.LanternOn = isNight;
                    p.Avatar.lantern.SetActive(isNight);
                }
                return;
            }

            if (p.Fallback != null)
            {
                p.Fallback.Root.transform.localPosition = PlantFrame.SdToLocal(p.S, p.D, PlantFrame.PAD_Y);
                p.Fallback.Root.transform.localRotation = rot;
                p.Fallback.SetPose(p.WalkPhase, p.Speed / 1.3f, p.HeadYaw, 0f);
            }
        }

        public void Dispose()
        {
            AvatarManager mgr = AvatarManager.Instance;
            for (int i = 0; i < _people.Count; i++)
            {
                AvatarPrefab ap = _people[i].Avatar;
                if (ap != null)
                {
                    if (mgr != null) mgr.RemoveAvatar(ap);
                    else UnityEngine.Object.Destroy(ap.gameObject);
                }
            }
            _people.Clear();
        }

        private static float MoveAngle(float a, float b, float maxDelta)
        {
            float d = (b - a) % (Mathf.PI * 2f);
            if (d > Mathf.PI) d -= Mathf.PI * 2f;
            if (d < -Mathf.PI) d += Mathf.PI * 2f;
            if (Mathf.Abs(d) <= maxDelta) return b;
            return a + Mathf.Sign(d) * maxDelta;
        }
    }
}

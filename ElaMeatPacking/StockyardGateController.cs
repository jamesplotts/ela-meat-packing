using System.Collections.Generic;
using UnityEngine;

namespace ElaMeatPacking
{
    /// <summary>
    /// Spawns and animates all 19 hinged 6 ft timber gates across both stockyards:
    ///   - 12 Alley-to-Pen gates (one opening onto the central alley for each of the 12 pens)
    ///   - 7 Chute-Bottom gates (5 north railcar chutes, South Butcher Chute, and West Semi Chute)
    /// Each gate opens ONLY when a cow or cowboy's active path actually passes through its doorway
    /// (ignoring actors merely walking past along the alley or grazing beside the fence), and
    /// smoothly swings closed and latches behind them once clear.
    /// </summary>
    internal sealed class StockyardGateController
    {
        public readonly struct ActorSegment
        {
            public readonly Vector2 A;
            public readonly Vector2 B;

            public ActorSegment(Vector2 a, Vector2 b)
            {
                A = a;
                B = b;
            }
        }

        private sealed class GateInstance
        {
            public Transform Pivot;
            public Quaternion ClosedRot;
            public float CenterS, CenterD;
            public float DirS, DirD;     // unit vector along closed gate (hinge -> latch)
            public float NormS, NormD;   // unit vector perpendicular to closed gate
            public float HalfWidth;
            public float SwingSign;
            public float MaxAngleDeg;
            public float CurrentAngle;
            public float HoldOpenTimer;
        }

        private readonly List<GateInstance> _gates = new List<GateInstance>();
        private readonly List<ActorSegment> _segments = new List<ActorSegment>(96);

        public StockyardGateController(Transform parent, Material template, int layer)
        {
            // --- A. 12 ALLEY-TO-PEN GATES (2.60 m wide, along d = 88.20 south & d = 91.40 north) ---
            float[] mainGateSs = new[] { 322.80f, 332.80f, 344.80f, 354.80f };
            float[] westGateSs = new[] { 367.00f, 381.00f };

            foreach (float gs in mainGateSs)
            {
                AddGate(parent, template, layer, "stockyard-gate-26", $"Gate_MainS_{gs:F0}",
                    hingeS: gs - 1.30f, hingeD: 88.20f, centerS: gs, centerD: 88.20f,
                    dirS: 1f, dirD: 0f, swingSign: -1f, maxAngleDeg: 95f); // swings South into pen
                AddGate(parent, template, layer, "stockyard-gate-26", $"Gate_MainN_{gs:F0}",
                    hingeS: gs - 1.30f, hingeD: 91.40f, centerS: gs, centerD: 91.40f,
                    dirS: 1f, dirD: 0f, swingSign: +1f, maxAngleDeg: 95f); // swings North into pen
            }

            foreach (float gs in westGateSs)
            {
                AddGate(parent, template, layer, "stockyard-gate-26", $"Gate_WestS_{gs:F0}",
                    hingeS: gs - 1.30f, hingeD: 88.20f, centerS: gs, centerD: 88.20f,
                    dirS: 1f, dirD: 0f, swingSign: -1f, maxAngleDeg: 95f); // swings South into pen
                AddGate(parent, template, layer, "stockyard-gate-26", $"Gate_WestN_{gs:F0}",
                    hingeS: gs - 1.30f, hingeD: 91.40f, centerS: gs, centerD: 91.40f,
                    dirS: 1f, dirD: 0f, swingSign: +1f, maxAngleDeg: 95f); // swings North into pen
            }

            // --- B. 7 CHUTE-BOTTOM GATES (2.30 m wide, at the foot of every single cattle chute!) ---
            // 1..5. Five North Railcar Chute bottom gates on exact 12.90 m 1-car centers (d = 103.80)
            //       opening into the continuous North Unloading Alley (d = 101.20..103.80)!
            float[] northChuteSs = new[] { 325.90f, 338.80f, 351.70f, 364.60f, 377.50f };
            for (int c = 0; c < northChuteSs.Length; c++)
            {
                float cs = northChuteSs[c];
                AddGate(parent, template, layer, "stockyard-gate-23", $"Gate_Chute_North_{c + 1}",
                    hingeS: cs - 1.15f, hingeD: 103.80f, centerS: cs, centerD: 103.80f,
                    dirS: 1f, dirD: 0f, swingSign: -1f, maxAngleDeg: 90f);
            }

            // 6. Main South Butcher Chute bottom gate (d = 82.00, s = 338.80) - swings North flat along alley wall
            AddGate(parent, template, layer, "stockyard-gate-23", "Gate_Chute_MainS",
                hingeS: 338.80f - 1.15f, hingeD: 82.00f, centerS: 338.80f, centerD: 82.00f,
                dirS: 1f, dirD: 0f, swingSign: +1f, maxAngleDeg: 90f);

            // 7. West Semi-Trailer Chute bottom gate (s = 387.76, d = 89.80) - swings East flat along south alley wall
            AddGate(parent, template, layer, "stockyard-gate-23", "Gate_Chute_WestSemi",
                hingeS: 387.76f, hingeD: 89.80f - 1.15f, centerS: 387.76f, centerD: 89.80f,
                dirS: 0f, dirD: 1f, swingSign: +1f, maxAngleDeg: 90f);
        }

        private void AddGate(Transform parent, Material template, int layer, string objName, string name,
            float hingeS, float hingeD, float centerS, float centerD,
            float dirS, float dirD, float swingSign, float maxAngleDeg)
        {
            ObjMesh mesh = CustomProps.GetOrLoadMesh(objName);
            if (mesh == null) return;

            var go = new GameObject(name);
            go.layer = layer;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = PlantFrame.SdToLocal(hingeS, hingeD, PlantFrame.PAD_Y);
            Quaternion closedRot = PlantFrame.SdLookRotation(dirS, dirD);
            go.transform.localRotation = closedRot;

            go.AddComponent<MeshFilter>().sharedMesh = mesh.Mesh;
            var mats = new Material[mesh.Materials.Count];
            for (int i = 0; i < mats.Length; i++)
                mats[i] = CustomProps.GetMaterial(mesh.Materials[i], template);
            go.AddComponent<MeshRenderer>().sharedMaterials = mats;

            float halfWidth = Mathf.Sqrt((centerS - hingeS) * (centerS - hingeS) + (centerD - hingeD) * (centerD - hingeD));
            float dirLen = Mathf.Sqrt(dirS * dirS + dirD * dirD);
            float uDirS = dirLen > 1e-4f ? dirS / dirLen : 1f;
            float uDirD = dirLen > 1e-4f ? dirD / dirLen : 0f;

            _gates.Add(new GateInstance
            {
                Pivot = go.transform,
                ClosedRot = closedRot,
                CenterS = centerS,
                CenterD = centerD,
                DirS = uDirS,
                DirD = uDirD,
                NormS = -uDirD,
                NormD = uDirS,
                HalfWidth = halfWidth,
                SwingSign = swingSign,
                MaxAngleDeg = maxAngleDeg,
                CurrentAngle = 0f,
                HoldOpenTimer = 0f,
            });
        }

        public void Update(float dt, HerdController herd, WorkerController workers)
        {
            _segments.Clear();
            herd?.CollectGatePassages(_segments);
            workers?.CollectGatePassages(_segments);

            for (int i = 0; i < _gates.Count; i++)
            {
                GateInstance g = _gates[i];
                bool passingThrough = false;
                for (int s = 0; s < _segments.Count; s++)
                {
                    if (IsSegmentPassingThroughGate(g, _segments[s].A, _segments[s].B))
                    {
                        passingThrough = true;
                        break;
                    }
                }

                if (passingThrough)
                    g.HoldOpenTimer = 0.45f;
                else if (g.HoldOpenTimer > 0f)
                    g.HoldOpenTimer -= dt;

                float targetAngle = (g.HoldOpenTimer > 0f) ? (g.SwingSign * g.MaxAngleDeg) : 0f;
                if (Mathf.Abs(g.CurrentAngle - targetAngle) > 0.05f)
                {
                    float speed = (Mathf.Abs(targetAngle) > Mathf.Abs(g.CurrentAngle)) ? 135f : 90f;
                    g.CurrentAngle = Mathf.MoveTowards(g.CurrentAngle, targetAngle, speed * dt);
                    g.Pivot.localRotation = g.ClosedRot * Quaternion.Euler(0f, g.CurrentAngle, 0f);
                }
            }
        }

        private static bool IsSegmentPassingThroughGate(GateInstance g, Vector2 a, Vector2 b)
        {
            float relAS = a.x - g.CenterS;
            float relAD = a.y - g.CenterD;
            float alongA = relAS * g.DirS + relAD * g.DirD;
            float perpA  = relAS * g.NormS + relAD * g.NormD;

            // 1. Actor is currently right inside the doorway threshold (central alley is 1.60m away, north alley 1.30m away)
            if (Mathf.Abs(perpA) <= 0.90f && Mathf.Abs(alongA) <= g.HalfWidth)
                return true;

            // Point-only segment (stationary actor outside doorway)
            if ((b - a).sqrMagnitude < 1e-5f)
                return false;

            float relBS = b.x - g.CenterS;
            float relBD = b.y - g.CenterD;
            float alongB = relBS * g.DirS + relBD * g.DirD;
            float perpB  = relBS * g.NormS + relBD * g.NormD;

            // 2a. Upcoming path segment crosses the gate plane (perpA and perpB on opposite sides, or one lands on 0)
            if (perpA * perpB <= 0f)
            {
                float denom = perpA - perpB;
                float t = Mathf.Abs(denom) > 1e-5f ? Mathf.Clamp01(perpA / denom) : 0.5f;
                float alongHit = Mathf.Lerp(alongA, alongB, t);
                if (Mathf.Abs(alongHit) <= g.HalfWidth)
                    return true;
            }

            // 2b. Upcoming path segment approaches right up to the gate threshold (e.g. waypoint on the gate line)
            if (Mathf.Abs(perpB) <= 0.25f && Mathf.Abs(perpB) < Mathf.Abs(perpA) - 0.05f
                && Mathf.Abs(alongB) <= g.HalfWidth)
            {
                return true;
            }

            return false;
        }
    }
}

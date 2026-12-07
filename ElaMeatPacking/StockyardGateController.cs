using System.Collections.Generic;
using UnityEngine;

namespace ElaMeatPacking
{
    /// <summary>
    /// Spawns and animates all 16 hinged 6 ft timber gates across both stockyards:
    ///   - 12 Alley-to-Pen gates (one opening onto the central alley for each of the 12 pens)
    ///   - 4 Chute-Bottom gates (foot of Main North, Main South Butcher, West North, and West Semi chutes)
    /// Each gate smoothly swings open whenever any cow or cowboy approaches/passes through it,
    /// and swings closed and latches behind them once clear.
    /// </summary>
    internal sealed class StockyardGateController
    {
        private sealed class GateInstance
        {
            public Transform Pivot;
            public Quaternion ClosedRot;
            public float CenterS, CenterD;
            public float SwingSign;
            public float MaxAngleDeg;
            public float CurrentAngle;
            public float HoldOpenTimer;
        }

        private readonly List<GateInstance> _gates = new List<GateInstance>();
        private readonly List<Vector2> _actorPositions = new List<Vector2>(48);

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

            _gates.Add(new GateInstance
            {
                Pivot = go.transform,
                ClosedRot = closedRot,
                CenterS = centerS,
                CenterD = centerD,
                SwingSign = swingSign,
                MaxAngleDeg = maxAngleDeg,
                CurrentAngle = 0f,
                HoldOpenTimer = 0f,
            });
        }

        public void Update(float dt, HerdController herd, WorkerController workers)
        {
            _actorPositions.Clear();
            herd?.CollectActorPositions(_actorPositions);
            workers?.CollectActorPositions(_actorPositions);

            const float triggerDistSq = 2.45f * 2.45f;

            for (int i = 0; i < _gates.Count; i++)
            {
                GateInstance g = _gates[i];
                bool someoneNear = false;
                for (int a = 0; a < _actorPositions.Count; a++)
                {
                    Vector2 ap = _actorPositions[a];
                    float ds = ap.x - g.CenterS;
                    float dd = ap.y - g.CenterD;
                    if (ds * ds + dd * dd <= triggerDistSq)
                    {
                        someoneNear = true;
                        break;
                    }
                }

                if (someoneNear)
                    g.HoldOpenTimer = 0.75f;
                else if (g.HoldOpenTimer > 0f)
                    g.HoldOpenTimer -= dt;

                float targetAngle = (g.HoldOpenTimer > 0f) ? (g.SwingSign * g.MaxAngleDeg) : 0f;
                if (Mathf.Abs(g.CurrentAngle - targetAngle) > 0.05f)
                {
                    float speed = (Mathf.Abs(targetAngle) > Mathf.Abs(g.CurrentAngle)) ? 130f : 85f;
                    g.CurrentAngle = Mathf.MoveTowards(g.CurrentAngle, targetAngle, speed * dt);
                    g.Pivot.localRotation = g.ClosedRot * Quaternion.Euler(0f, g.CurrentAngle, 0f);
                }
            }
        }
    }
}

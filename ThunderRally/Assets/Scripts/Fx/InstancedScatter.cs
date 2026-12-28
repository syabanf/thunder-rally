using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace TR
{
    /// Draws thousands of trees and rocks with GPU instancing, picking a detail level per plant by distance.
    public class InstancedScatter : MonoBehaviour
    {
        [Serializable] public class Lod { public Mesh mesh; public Material[] materials; public float distance; public bool shadows; }
        [Serializable] public class Kind { public string name; public Lod[] lods; public Matrix4x4[] matrices; }

        public Kind[] kinds;

        const int Batch = 400;
        const float Cell = 64f;

        class Group { public Kind kind; public Bounds bounds; public List<Matrix4x4> items = new(); public List<Vector3> positions = new(); }
        readonly List<Group> groups = new();
        readonly Dictionary<Lod, List<Matrix4x4>> buckets = new();
        readonly Matrix4x4[] buffer = new Matrix4x4[Batch];
        readonly Plane[] planes = new Plane[6];

        void Awake()
        {
            foreach (Kind k in kinds)
            {
                var cells = new Dictionary<Vector2Int, Group>();
                foreach (Matrix4x4 m in k.matrices)
                {
                    Vector3 p = m.GetPosition();
                    var c = new Vector2Int(Mathf.FloorToInt(p.x / Cell), Mathf.FloorToInt(p.z / Cell));
                    if (!cells.TryGetValue(c, out Group g))
                    {
                        g = new Group { kind = k, bounds = new Bounds(p + Vector3.up * 6, Vector3.one * 18) };
                        cells[c] = g;
                        groups.Add(g);
                    }
                    g.bounds.Encapsulate(new Bounds(p + Vector3.up * 6, Vector3.one * 18));
                    g.items.Add(m);
                    g.positions.Add(p);
                }
                foreach (Lod l in k.lods) buckets[l] = new List<Matrix4x4>(256);
            }
        }

        void LateUpdate()
        {
            Camera cam = Camera.main;
            if (!cam) return;
            Vector3 eye = cam.transform.position;
            GeometryUtility.CalculateFrustumPlanes(cam, planes);
            foreach (var b in buckets.Values) b.Clear();

            foreach (Group g in groups)
            {
                bool visible = GeometryUtility.TestPlanesAABB(planes, g.bounds);
                if (!visible && g.bounds.SqrDistance(eye) > 55f * 55f) continue;   // near groups still cast shadows into view
                Lod[] lods = g.kind.lods;
                for (int i = 0; i < g.items.Count; i++)
                {
                    float d = (g.positions[i] - eye).magnitude;
                    for (int l = 0; l < lods.Length; l++)
                    {
                        if (d > lods[l].distance) continue;
                        if (visible || lods[l].shadows) buckets[lods[l]].Add(g.items[i]);
                        break;
                    }
                }
            }

            foreach (var (lod, list) in buckets)
            {
                for (int start = 0; start < list.Count; start += Batch)
                {
                    int n = Mathf.Min(Batch, list.Count - start);
                    list.CopyTo(start, buffer, 0, n);
                    for (int s = 0; s < lod.materials.Length; s++)
                    {
                        var rp = new RenderParams(lod.materials[s])
                        {
                            shadowCastingMode = lod.shadows ? ShadowCastingMode.On : ShadowCastingMode.Off,
                            receiveShadows = true,
                            worldBounds = new Bounds(eye, Vector3.one * 4000f)
                        };
                        Graphics.RenderMeshInstanced(rp, lod.mesh, s, buffer, n);
                    }
                }
            }
        }
    }
}

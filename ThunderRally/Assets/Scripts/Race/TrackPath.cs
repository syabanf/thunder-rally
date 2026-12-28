using System;
using UnityEngine;

namespace TR
{
    [Serializable] public class PropData { public string kind; public float[] pos, fwd, up; public float scale; public int variant; }
    [Serializable] public class BoostData { public int i; public float o; }
    [Serializable]
    public class TrackData
    {
        public string name;
        public float step, width, left, right;
        public int count, lamps;   // lamps: samples between street lamps, 0 for none
        public float[] pos, rightv, upv, line, curv;
        public BoostData[] boosts;
        public int[] items;
        public PropData[] props;
    }

    public struct TrackSample { public Vector3 pos, fwd, right, up; public float line, curvature; }

    /// The centre line exported from Blender: lap distance, side offset and racing line for any point.
    public class TrackPath : MonoBehaviour
    {
        public TextAsset data;

        public TrackData Data { get; private set; }
        public int Count { get; private set; }
        public float Length { get; private set; }
        public float HalfWidth => Data.width * .5f;
        public Vector3[] Points { get; private set; }

        Vector3[] right, up;
        float[] line, lineCurvature;

        public static Vector3 V(float[] a, int i) => new(a[i * 3], a[i * 3 + 1], a[i * 3 + 2]);
        int Wrap(int i) => (i % Count + Count) % Count;

        void Awake() => Load();

        public void Load()
        {
            if (Data != null) return;
            Data = JsonUtility.FromJson<TrackData>(data.text);
            Count = Data.count;
            Length = Count * Data.step;
            line = Data.line;
            Points = new Vector3[Count];
            right = new Vector3[Count];
            up = new Vector3[Count];
            for (int i = 0; i < Count; i++) { Points[i] = V(Data.pos, i); right[i] = V(Data.rightv, i); up[i] = V(Data.upv, i); }

            lineCurvature = new float[Count];
            for (int i = 0; i < Count; i++)
            {
                Vector3 a = LinePoint(i - 3), b = LinePoint(i), c = LinePoint(i + 3);
                float angle = Vector3.SignedAngle(Flat(b - a), Flat(c - b), Vector3.up) * Mathf.Deg2Rad;
                lineCurvature[i] = angle / Vector3.Distance(a, c) * 2f;
            }
        }

        static Vector3 Flat(Vector3 v) => new(v.x, 0, v.z);
        Vector3 LinePoint(int i) { i = Wrap(i); return Points[i] + right[i] * line[i]; }

        public TrackSample Sample(float distance)
        {
            float f = Mathf.Repeat(distance, Length) / Data.step;
            int a = Wrap((int)f), b = Wrap(a + 1);
            f -= (int)f;
            return new TrackSample
            {
                pos = Vector3.Lerp(Points[a], Points[b], f),
                fwd = (Points[b] - Points[a]).normalized,
                right = Vector3.Slerp(right[a], right[b], f),
                up = Vector3.Slerp(up[a], up[b], f),
                line = Mathf.Lerp(line[a], line[b], f),
                curvature = Mathf.Lerp(lineCurvature[a], lineCurvature[b], f)
            };
        }

        /// Projects a world point onto the lap. Pass the previous index back in to keep the search local; -1 searches everywhere.
        public float Project(Vector3 p, ref int index, out float lateral, out float height)
        {
            int from = index < 0 ? 0 : index - 8, to = index < 0 ? Count : index + 24;
            float best = float.MaxValue;
            for (int k = from; k < to; k++)
            {
                int i = Wrap(k);
                float d = (Points[i] - p).sqrMagnitude;
                if (d < best) { best = d; index = i; }
            }
            Vector3 next = Points[Wrap(index + 1)] - Points[Wrap(index - 1)];
            float along = Vector3.Dot(p - Points[index], next.normalized);
            TrackSample s = Sample(index * Data.step + along);
            Vector3 rel = p - s.pos;
            lateral = Vector3.Dot(rel, s.right);
            height = Vector3.Dot(rel, s.up);
            return Mathf.Repeat(index * Data.step + along, Length);
        }
    }
}

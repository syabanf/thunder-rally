using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace TR
{
    public class Minimap : VisualElement
    {
        readonly Vector3[] points;
        readonly Vector2 min, size;
        IReadOnlyList<Racer> racers;

        /// points: the centre line in world space.
        public Minimap(Vector3[] points)
        {
            this.points = points;
            pickingMode = PickingMode.Ignore;
            AddToClassList("minimap");
            min = new Vector2(float.MaxValue, float.MaxValue);
            Vector2 max = -min;
            foreach (Vector3 p in points)
            {
                min = Vector2.Min(min, new Vector2(p.x, p.z));
                max = Vector2.Max(max, new Vector2(p.x, p.z));
            }
            size = max - min;
            generateVisualContent += Draw;
        }

        public void Refresh(IReadOnlyList<Racer> field) { racers = field; MarkDirtyRepaint(); }

        Vector2 Map(Vector3 p)
        {
            const float pad = 14;
            float w = resolvedStyle.width - pad * 2, h = resolvedStyle.height - pad * 2;
            float k = Mathf.Min(w / size.x, h / size.y);
            float x = (p.x - min.x) * k + (w - size.x * k) * .5f, y = (p.z - min.y) * k + (h - size.y * k) * .5f;
            return new Vector2(pad + x, pad + h - y);
        }

        void Draw(MeshGenerationContext ctx)
        {
            var p = ctx.painter2D;
            p.lineJoin = LineJoin.Round;
            foreach (var (width, color) in new[] { (11f, new Color(.03f, .04f, .06f, .75f)), (5f, new Color(1, 1, 1, .85f)) })
            {
                p.lineWidth = width;
                p.strokeColor = color;
                p.BeginPath();
                p.MoveTo(Map(points[0]));
                for (int i = 4; i < points.Length; i += 4) p.LineTo(Map(points[i]));
                p.ClosePath();
                p.Stroke();
            }
            if (racers == null) return;
            for (int pass = 0; pass < 2; pass++)
                foreach (Racer r in racers)
                {
                    if (r.isPlayer != (pass == 1)) continue;
                    p.fillColor = r.isPlayer ? new Color(1f, .7f, 0f) : new Color(.9f, .2f, .16f);
                    p.strokeColor = new Color(.03f, .04f, .06f);
                    p.lineWidth = 2;
                    p.BeginPath();
                    p.Arc(Map(r.car.transform.position), r.isPlayer ? 7.5f : 5f, Angle.Degrees(0), Angle.Degrees(360));
                    p.Fill();
                    p.Stroke();
                }
        }
    }
}

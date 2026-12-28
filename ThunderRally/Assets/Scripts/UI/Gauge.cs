using UnityEngine;
using UnityEngine.UIElements;

namespace TR
{
    /// Rev counter arc with the nitro tank wrapped inside it.
    public class Gauge : VisualElement
    {
        const float From = 135f, Sweep = 235f;
        float rpm, nitro;
        bool hot;

        public Gauge()
        {
            pickingMode = PickingMode.Ignore;
            AddToClassList("gauge");
            generateVisualContent += Draw;
        }

        public void Set(float rpm01, float nitro01, bool active)
        {
            rpm = rpm01; nitro = nitro01; hot = active;
            MarkDirtyRepaint();
        }

        void Draw(MeshGenerationContext ctx)
        {
            var p = ctx.painter2D;
            float w = resolvedStyle.width, r = w * .5f - 14;
            var c = new Vector2(w * .5f, w * .5f);

            p.lineCap = LineCap.Butt;
            Arc(p, c, r, 0, 1, 16, new Color(.03f, .04f, .06f, .72f));
            const int ticks = 32;
            for (int i = 0; i < ticks; i++)
            {
                float t = i / (float)ticks;
                bool lit = t < rpm;
                Color off = new(1, 1, 1, .1f), on = t > .84f ? new Color(1f, .22f, .16f) : t > .6f ? new Color(1f, .7f, 0f) : Color.white;
                Arc(p, c, r, t + .004f, t + 1f / ticks - .008f, 12, lit ? on : off);
            }
            Arc(p, c, r - 22, 0, 1, 11, new Color(.03f, .04f, .06f, .72f));
            if (nitro > .005f) Arc(p, c, r - 22, 0, nitro, 7, hot ? new Color(.75f, 1f, 1f) : new Color(.13f, .85f, 1f));
        }

        static void Arc(Painter2D p, Vector2 c, float r, float a, float b, float width, Color color)
        {
            p.strokeColor = color;
            p.lineWidth = width;
            p.BeginPath();
            p.Arc(c, r, Angle.Degrees(From + Sweep * a), Angle.Degrees(From + Sweep * b));
            p.Stroke();
        }
    }
}

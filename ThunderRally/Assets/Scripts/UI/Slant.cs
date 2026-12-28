using UnityEngine;
using UnityEngine.UIElements;

namespace TR
{
    /// A panel with slanted sides. USS sets --fill, --stroke and --skew.
    public class Slant : VisualElement
    {
        static readonly CustomStyleProperty<Color> Fill = new("--fill"), Stroke = new("--stroke");
        static readonly CustomStyleProperty<float> Skew = new("--skew");
        Color fill, stroke;
        float skew = 14;

        public Slant(string classes = null)
        {
            Ui.AddClasses(this, classes);
            generateVisualContent += Draw;
            RegisterCallback<CustomStyleResolvedEvent>(e =>
            {
                fill = e.customStyle.TryGetValue(Fill, out Color f) ? f : Color.clear;
                stroke = e.customStyle.TryGetValue(Stroke, out Color s) ? s : Color.clear;
                skew = e.customStyle.TryGetValue(Skew, out float k) ? k : 14;
                MarkDirtyRepaint();
            });
        }

        public Color FillOverride { set { fill = value; MarkDirtyRepaint(); } }

        void Draw(MeshGenerationContext ctx)
        {
            float w = resolvedStyle.width, h = resolvedStyle.height;
            var p = ctx.painter2D;
            p.BeginPath();
            p.MoveTo(new Vector2(skew, 0));
            p.LineTo(new Vector2(w, 0));
            p.LineTo(new Vector2(w - skew, h));
            p.LineTo(new Vector2(0, h));
            p.ClosePath();
            if (fill.a > 0) { p.fillColor = fill; p.Fill(); }
            if (stroke.a > 0) { p.strokeColor = stroke; p.lineWidth = 2; p.Stroke(); }
        }
    }
}

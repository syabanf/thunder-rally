using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace TR.EditorTools
{
    /// Creates every material and effect texture the scenes use.
    public static class Art
    {
        public const string Mats = "Assets/Art/Materials/";
        public static readonly string[] Sets = { "Themes", "Places", "Beyond" };       // folders written by make_themes.py, make_places.py and make_beyond.py

        public static T Load<T>(string path) where T : UnityEngine.Object
        {
            T a = AssetDatabase.LoadAssetAtPath<T>(path);
            return a ? a : throw new FileNotFoundException(path);
        }

        public static Texture2D Tex(string path) => Load<Texture2D>("Assets/Art/" + path);

        public static Material Mat(string name, string shader, Action<Material> setup)
        {
            Directory.CreateDirectory(Mats);
            string path = Mats + name + ".mat";
            Shader s = Shader.Find(shader);
            if (!s) throw new Exception("Missing shader " + shader);
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!m) { m = new Material(s); AssetDatabase.CreateAsset(m, path); }
            m.shader = s;
            setup(m);
            if (shader.Contains("Lit") || shader.Contains("Particles")) BaseShaderGUI.SetMaterialKeywords(m, shader.EndsWith("Lit") && !shader.Contains("Unlit") ? UnityEditor.Rendering.Universal.ShaderGUI.LitGUI.SetMaterialKeywords : null);
            EditorUtility.SetDirty(m);
            return m;
        }

        public static Material Lit(string name, Color color, float metallic, float smoothness, Action<Material> more = null) =>
            Mat(name, "TR/Lit", m =>
            {
                m.SetColor("_BaseColor", color);
                m.SetFloat("_Metallic", metallic);
                m.SetFloat("_Smoothness", smoothness);
                more?.Invoke(m);
            });

        public static void Clip(Material m, bool doubleSided)
        {
            m.SetFloat("_AlphaClip", 1);
            m.SetFloat("_Cutoff", .4f);
            m.SetFloat("_Cull", doubleSided ? 0 : 2);
        }

        public static void Transparent(Material m, bool additive = false)
        {
            m.SetFloat("_Surface", 1);
            m.SetFloat("_Blend", additive ? 2 : 0);
            m.SetFloat("_ZWrite", 0);
        }

        public static void Emit(Material m, Color c, Texture t = null)
        {
            m.EnableKeyword("_EMISSION");
            m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeDirectEmission;
            m.SetColor("_EmissionColor", c);
            if (t) m.SetTexture("_EmissionMap", t);
        }

        public static Texture2D MakeTexture(string name, int size, Func<float, float, Color> pixel)
        {
            Directory.CreateDirectory("Assets/Art/Fx");
            string path = $"Assets/Art/Fx/{name}.png";
            if (!File.Exists(path))
            {
                var t = new Texture2D(size, size, TextureFormat.RGBA32, false);
                for (int y = 0; y < size; y++)
                    for (int x = 0; x < size; x++) t.SetPixel(x, y, pixel((x + .5f) / size * 2 - 1, (y + .5f) / size * 2 - 1));
                File.WriteAllBytes(path, t.EncodeToPNG());
                AssetDatabase.ImportAsset(path);
            }
            return Load<Texture2D>(path);
        }

        /// Noise that repeats at the edges of the picture. x and y run from -1 to 1.
        static float Tiled(float x, float y, int cells, int octaves)
        {
            float sum = 0, weight = .5f;
            for (int o = 0; o < octaves; o++, cells *= 2, weight *= .5f)
            {
                float u = (x + 1) / 2 * cells, v = (y + 1) / 2 * cells;
                int i = (int)u, j = (int)v;
                float fx = Mathf.SmoothStep(0, 1, u - i), fy = Mathf.SmoothStep(0, 1, v - j);
                float At(int a, int b) { double h = Math.Sin(a % cells * 127.1 + b % cells * 311.7 + o * 74.7) * 43758.5453; return (float)(h - Math.Floor(h)); }
                sum += weight * Mathf.Lerp(Mathf.Lerp(At(i, j), At(i + 1, j), fx), Mathf.Lerp(At(i, j + 1), At(i + 1, j + 1), fx), fy);
            }
            return sum / (1 - weight * 2);
        }

        /// Pattern that the sun shines through: the gaps between clouds, or a roof of leaves with open sky here and there.
        public static Texture2D SunCookie(bool leaves)
        {
            if (!leaves)
                return MakeTexture("clouds", 512, (x, y) =>
                {
                    float light = Mathf.Lerp(1, .3f, Mathf.SmoothStep(0, 1, (Tiled(x, y, 5, 5) - .47f) * 5));
                    return new Color(light, light, light, 1);
                });
            var random = new System.Random(4);
            float Next(float a, float b) => Mathf.Lerp(a, b, (float)random.NextDouble());
            Vector3[] crowns = Enumerable.Range(0, 34).Select(_ => new Vector3(Next(-1, 1), Next(-1, 1), Next(.09f, .19f))).ToArray();
            return MakeTexture("canopy", 1024, (x, y) =>
            {
                float under = 0, ragged = (Tiled(x, y, 40, 3) - .5f) * .09f;
                foreach (Vector3 c in crowns)
                {
                    float dx = Mathf.Repeat(x - c.x + 1, 2) - 1, dy = Mathf.Repeat(y - c.y + 1, 2) - 1;
                    under = Mathf.Max(under, Mathf.SmoothStep(0, 1, (c.z + ragged - Mathf.Sqrt(dx * dx + dy * dy)) * 26));
                }
                float light = Mathf.Lerp(1, .16f + .84f * Mathf.SmoothStep(0, 1, (Tiled(x, y, 90, 2) - .56f) * 6), under);
                return new Color(light, light, light, 1);
            });
        }

        /// Seamless 3D noise for the clouds. R: puffs that run together, G: small round cells that eat into their edges.
        public static Texture3D CloudNoise()
        {
            const string path = "Assets/Art/Fx/CloudNoise.asset";
            const int size = 64;
            var t = AssetDatabase.LoadAssetAtPath<Texture3D>(path);
            if (t) return t;
            var random = new System.Random(11);
            float[] Cells(int n)       // 1 at scattered points, 0 far from them
            {
                Vector3[] spots = Enumerable.Range(0, n * n * n).Select(_ => new Vector3((float)random.NextDouble(), (float)random.NextDouble(), (float)random.NextDouble())).ToArray();
                return Grid((x, y, z) =>
                {
                    var p = new Vector3(x, y, z) * n;
                    int cx = (int)p.x, cy = (int)p.y, cz = (int)p.z;
                    float near = 9;
                    for (int k = -1; k <= 1; k++)
                        for (int j = -1; j <= 1; j++)
                            for (int i = -1; i <= 1; i++)
                                near = Mathf.Min(near, (new Vector3(cx + i, cy + j, cz + k) + spots[(cx + i + n) % n + n * ((cy + j + n) % n + n * ((cz + k + n) % n))] - p).sqrMagnitude);
                    return 1 - Mathf.Min(1, Mathf.Sqrt(near));
                });
            }
            float[] Smooth(int n)
            {
                float[] v = Enumerable.Range(0, n * n * n).Select(_ => (float)random.NextDouble()).ToArray();
                float At(int x, int y, int z) => v[x % n + n * (y % n + n * (z % n))];
                return Grid((x, y, z) =>
                {
                    x *= n; y *= n; z *= n;
                    int i = (int)x, j = (int)y, k = (int)z;
                    float a = Mathf.SmoothStep(0, 1, x - i), b = Mathf.SmoothStep(0, 1, y - j), c = Mathf.SmoothStep(0, 1, z - k);
                    float Plane(int h) => Mathf.Lerp(Mathf.Lerp(At(i, j, h), At(i + 1, j, h), a), Mathf.Lerp(At(i, j + 1, h), At(i + 1, j + 1, h), a), b);
                    return Mathf.Lerp(Plane(k), Plane(k + 1), c);
                });
            }
            float[] Grid(Func<float, float, float, float> value)
            {
                var all = new float[size * size * size];
                for (int i = 0; i < all.Length; i++) all[i] = value((i % size + .5f) / size, (i / size % size + .5f) / size, (i / size / size + .5f) / size);
                return all;
            }
            float[] Even(float[] v)     // stretched to fill 0 to 1
            {
                float[] sorted = v.OrderBy(x => x).ToArray();
                float low = sorted[v.Length / 100], high = sorted[v.Length * 99 / 100];
                return v.Select(x => Mathf.InverseLerp(low, high, x)).ToArray();
            }
            float[] s1 = Smooth(4), s2 = Smooth(8), s3 = Smooth(16), c1 = Cells(4), c2 = Cells(8), c3 = Cells(16);
            float[] puffs = Even(s1.Select((s, i) => s * .5f + s2[i] * .25f + s3[i] * .1f + c1[i] * .55f + c2[i] * .25f).ToArray());
            float[] edges = Even(c1.Select((c, i) => c * .5f + c2[i] * .35f + c3[i] * .25f).ToArray());
            t = new Texture3D(size, size, size, UnityEngine.Experimental.Rendering.GraphicsFormat.R8G8_UNorm, UnityEngine.Experimental.Rendering.TextureCreationFlags.None) { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Bilinear };
            t.SetPixelData(puffs.SelectMany((p, i) => new[] { (byte)(p * 255), (byte)(edges[i] * 255) }).ToArray(), 0);
            t.Apply(false, true);
            AssetDatabase.CreateAsset(t, path);
            return t;
        }

        /// Relief and gloss of a scanned surface for a plain Lit material. URP reads metal from R and smoothness from A.
        static void Scanned(Material m, string surface, bool metal = false)
        {
            string Find(string map) => Directory.GetFiles("Assets/Art/Surfaces", $"{surface}_{map}_*k.jpg").Single();
            string path = $"Assets/Art/Surfaces/{surface}_{(metal ? "metal" : "plain")}_metallicRoughness.png";
            if (!File.Exists(path))
            {
                var rough = new Texture2D(2, 2);
                rough.LoadImage(File.ReadAllBytes(Find("Rough")));
                const int size = 512;
                var packed = new Texture2D(size, size, TextureFormat.RGBA32, false);
                float r = metal ? 1 : 0;
                for (int y = 0; y < size; y++)
                    for (int x = 0; x < size; x++) packed.SetPixel(x, y, new Color(r, r, r, 1 - rough.GetPixelBilinear((x + .5f) / size, (y + .5f) / size).r));
                File.WriteAllBytes(path, packed.EncodeToPNG());
                AssetDatabase.ImportAsset(path);
            }
            m.SetTexture("_BumpMap", Load<Texture2D>(Find("nor_gl")));
            m.SetTexture("_MetallicGlossMap", Load<Texture2D>(path));
        }

        static Material Particle(string name, Texture tex, Color color, bool additive) =>
            Mat(name, "Universal Render Pipeline/Particles/Unlit", m =>
            {
                m.SetTexture("_BaseMap", tex);
                m.SetColor("_BaseColor", color);
                Transparent(m, additive);
            });

        public static void Effects(GameCatalog cat)
        {
            Texture2D dot = MakeTexture("dot", 128, (x, y) => new Color(1, 1, 1, Mathf.Pow(Mathf.Clamp01(1 - Mathf.Sqrt(x * x + y * y)), 1.8f)));
            Texture2D puff = MakeTexture("puff", 256, (x, y) =>
            {
                float r = Mathf.Sqrt(x * x + y * y), n = 0, a = .5f, f = 2.2f;
                for (int o = 0; o < 5; o++) { n += a * Mathf.PerlinNoise(x * f + 11.3f * o + 40, y * f + 7.1f * o + 40); a *= .5f; f *= 2.05f; }
                float edge = Mathf.Clamp01(1.15f - r - (n - .48f) * 1.5f);
                float shade = Mathf.Lerp(.72f, 1f, Mathf.Clamp01(n * .9f + y * .22f + .2f));
                return new Color(shade, shade, shade, Mathf.SmoothStep(0, 1, edge) * Mathf.Clamp01((1 - r) * 3));
            });
            Texture2D stain = MakeTexture("stain", 256, (x, y) =>
            {
                float angle = Mathf.Atan2(y, x), r = Mathf.Sqrt(x * x + y * y);
                float edge = .68f + .16f * Mathf.PerlinNoise(Mathf.Cos(angle) * 1.8f + 5, Mathf.Sin(angle) * 1.8f + 5) + .08f * Mathf.Sin(angle * 5 + 1);
                return new Color(1, 1, 1, Mathf.Clamp01((edge - r) * 14));
            });
            Texture2D leaf = MakeTexture("leaf", 128, (x, y) =>
            {
                y += .15f;
                float angle = Mathf.Atan2(x, y), r = Mathf.Sqrt(x * x + y * y);        // five pointed lobes, the largest on top, and a stalk
                float lobe = Mathf.Pow(Mathf.Abs(Mathf.Cos(angle * 2.5f)), .7f), reach = Mathf.Lerp(.95f, .55f, Mathf.Abs(angle) / Mathf.PI);
                float blade = reach * (.38f + .62f * lobe) + .035f * Mathf.Sin(angle * 31) - r;
                float stalk = y < 0 ? .035f - Mathf.Abs(x) : -1;
                float vein = 1 - .3f * Mathf.Clamp01(1 - r * Mathf.Abs(Mathf.Sin(angle * 2.5f)) * 14) * Mathf.Clamp01(lobe * 2);
                return new Color(vein, vein, vein, Mathf.Clamp01(Mathf.Max(blade, stalk) * 30));
            });
            Texture2D feather = MakeTexture("feather", 128, (x, y) =>
            {
                x -= .16f * y * y - .06f;                                             // the quill bends, the vane is widest in the middle
                float side = Mathf.Abs(x), wide = .3f * Mathf.Pow(Mathf.Clamp01((y + .62f) * .9f), .5f) * Mathf.Pow(Mathf.Clamp01((.95f - y) * .8f), .6f);
                float barbs = .82f + .18f * Mathf.Sin((y - side * 1.4f) * 70), split = .03f * Mathf.PerlinNoise(y * 14 + 3, x > 0 ? 2 : 9);
                float quill = Mathf.Abs(y) < .93f ? .016f - side : -1;
                return new Color(barbs, barbs, barbs, Mathf.Clamp01(Mathf.Max(wide - split - side, quill) * 40));
            });
            Texture2D seat = MakeTexture("contact", 128, (x, y) => new Color(0, 0, 0, Mathf.SmoothStep(0, 1, (1 - Mathf.Abs(x)) * 1.5f) * Mathf.SmoothStep(0, 1, (1 - Mathf.Abs(y)) * 2)));
            cat.leaf = Particle("Leaf", leaf, Color.white, false);
            cat.feather = Particle("Feather", feather, Color.white, false);
            cat.contact = Particle("Contact", seat, new Color(0, 0, 0, .55f), false);
            cat.smoke = Particle("Smoke", puff, Color.white, false);
            cat.additive = Particle("Additive", dot, new Color(1.6f, 1.6f, 1.6f, 1), true);
            cat.skid = Particle("Skid", Texture2D.whiteTexture, Color.white, false);
            cat.boostPad = Particle("BoostPad", Tex("Track/Textures/boostpad.png"), new Color(2.4f, 2.4f, 2.4f, 1), false);
            cat.oil = Lit("Oil", new Color(.012f, .01f, .018f, .94f), .1f, .97f, m => { m.SetTexture("_BaseMap", stain); Transparent(m); });
            cat.shield = Mat("Shield", "TR/Energy", m =>
            {
                m.SetColor("_BaseColor", new Color(.35f, 1.5f, 2.6f, 1));
                m.SetFloat("_Rim", 2.2f); m.SetFloat("_Fill", .05f); m.SetFloat("_Noise", .55f);
            });
            cat.twister = Mat("Twister", "TR/Energy", m =>
            {
                m.SetColor("_BaseColor", new Color(.62f, .68f, .78f, .55f));
                m.SetFloat("_Rim", 1.2f); m.SetFloat("_Fill", .42f); m.SetFloat("_Noise", .9f);
                m.SetVector("_Scroll", new Vector4(2.6f, .5f)); m.SetVector("_Tiling", new Vector4(5, 14));
                m.SetFloat("_Dst", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            });
        }

        /// Track and prop materials, keyed by the slot names used in Blender.
        public static Material Track(string slot, TrackLook look)
        {
            Texture2D T(string n) => Tex("Track/Textures/" + n + ".png");
            Texture2D S(string n) => Tex("Surfaces/" + n + ".jpg");
            void Rock(Material m, string ground, float slopeStart, float slopeEnd)
            {
                m.SetTexture("_BaseMap", S(ground + "_Diffuse_2k")); m.SetTexture("_NormalMap", S(ground + "_nor_gl_2k")); m.SetTexture("_RoughMap", S(ground + "_Rough_2k"));
                m.SetTexture("_RockMap", S(look.cliff + "_Diffuse_2k")); m.SetTexture("_RockNormal", S(look.cliff + "_nor_gl_2k")); m.SetTexture("_RockRough", S(look.cliff + "_Rough_2k"));
                bool paved = ground == look.verge;
                m.SetColor("_TintA", paved ? Color.white : look.grassA); m.SetColor("_TintB", paved ? Color.white : look.grassB); m.SetColor("_RockTint", look.rock);
                m.SetFloat("_SlopeStart", slopeStart); m.SetFloat("_SlopeEnd", slopeEnd); m.SetFloat("_Snow", look.snow ? 1 : 0);
                m.SetColor("_Glow", look.glow); m.SetFloat("_GlowEdge", look.glowEdge);
            }
            bool hot = look is { burnt: true };
            string burnt = hot ? "Burnt_" : "";      // materials are shared by all circuits, so a tinted one needs its own name
            var scorched = new Color(.46f, .38f, .38f);
            switch (slot)
            {
                case "Road":
                case "Apron":
                    return Mat($"{slot}_{look.id}", "TR/Road", m =>
                    {
                        m.SetTexture("_BaseMap", S(look.surface + "_Diffuse_2k")); m.SetTexture("_NormalMap", S(look.surface + "_nor_gl_2k")); m.SetTexture("_RoughMap", S(look.surface + "_Rough_2k"));
                        m.SetColor("_Tint", slot == "Road" ? look.road : look.road * 1.25f);
                        m.SetFloat("_HalfWidth", look.halfWidth); m.SetFloat("_LapLength", look.lapLength);
                        m.SetFloat("_Markings", slot == "Road" ? look.markings : 0); m.SetFloat("_Dashes", look.dashes ? 1 : 0);
                        m.SetFloat("_Gloss", look.gloss); m.SetFloat("_Variation", look.pattern ? 0 : .75f); m.SetFloat("_Across", look.boards ? 1 : 0); m.SetFloat("_Tile", look.boards ? 5 : 3);
                        m.SetColor("_LampColor", look.lamp); m.SetFloat("_LampStep", look.lampStep); m.SetFloat("_LampSide", look.lampSide);
                        m.SetFloat("_Wet", look.puddles); m.SetFloat("_Snow", look.snow ? 1 : 0); m.SetColor("_Ember", look.ember);
                    });
                case "Terrain": return Mat($"{slot}_{look.id}", "TR/Terrain", m => Rock(m, look.ground, .78f, .62f));
                case "Verge": return Mat($"{slot}_{look.id}", "TR/Terrain", m => Rock(m, look.verge ?? look.ground, look.snow ? 0 : .78f, look.snow ? -.5f : .62f));     // ploughed snow banks never show rock
                case "Cliff": return Mat($"{slot}_{look.id}", "TR/Terrain", m => Rock(m, look.ground, 2, 1.9f));     // rock at every angle
                case "Water": return Mat($"{slot}_{look.id}", "TR/Water", m => m.SetColor("_Color", look.water));
                case "Ice": return Mat($"{slot}_{look.id}", "TR/Water", m => { m.SetColor("_Color", look.water); m.SetFloat("_Ice", 1); });
                case "Clouds": return Mat($"{slot}_{look.id}", "TR/Sea", m => { m.SetColor("_Color", look.water); m.SetColor("_Shade", look.waterShade); });
                case "Lava": return Mat(slot, "TR/Sea", m => { m.SetColor("_Color", new Color(.045f, .03f, .028f)); m.SetFloat("_Lava", 1); m.renderQueue = 2010; });
                case "Flame": return Mat(slot, "TR/Flame", m => m.enableInstancing = true);
                case "SoulGlass": return Lit(slot, Color.white, 0, .5f, m => { Emit(m, new Color(.35f, 1f, .92f) * 5f); m.enableInstancing = true; });
                case "Marble": return Lit(slot, new Color(1.12f, 1.1f, 1.06f), 0, .9f, m =>
                {
                    Scanned(m, "marble_01");
                    m.SetTexture("_BaseMap", S("marble_01_Diffuse_2k"));
                    m.enableInstancing = true;
                });
                case "Gold": return Lit(slot, new Color(1f, .68f, .24f), 1, 1.1f, m => { Scanned(m, "marble_01", true); m.SetFloat("_BumpScale", .5f); m.enableInstancing = true; });
                case "Iron": return Lit(slot, new Color(.12f, .11f, .11f), 1, 1, m => { Scanned(m, "concrete_wall_001", true); m.enableInstancing = true; });
                case "Obsidian": return Lit(slot, new Color(.035f, .03f, .035f), 0, 1.6f, m => Scanned(m, "dark_rock_02"));
                case "Bone": return Lit(slot, new Color(.74f, .66f, .5f), 0, .3f);
                case "Horn": return Lit(slot, new Color(.1f, .075f, .055f), 0, .45f);
                case "KerbBlack": return Lit(slot, Color.white, 0, .3f, m => m.SetTexture("_BaseMap", T("kerb_black")));
                case "Cable": return Lit(slot, new Color(.02f, .02f, .02f), 0, .3f);
                case "TrunkWhite" when look.blossom: return Track("JacarandaTreeTrunk", look);      // street trees are painted white at the foot, these are not
                case "TrunkWhite": return Lit(slot, new Color(.82f, .82f, .78f), 0, .1f, m => m.enableInstancing = true);
                case "PaintOrange": return Lit(slot, new Color(1f, .25f, .02f), 0, .4f, m => m.enableInstancing = true);
                case "RoadSign": return Lit(slot, Color.white, 0, .5f, m => { m.SetTexture("_BaseMap", T("roadsign")); Emit(m, Color.white * .12f, T("roadsign")); });
                case "Timber": return Lit(slot, new Color(1.5f, 1.35f, 1.2f), 0, .8f, m => { Scanned(m, "weathered_planks"); m.SetTexture("_BaseMap", S("weathered_planks_Diffuse_2k")); m.SetFloat("_Cull", 0); });
                case "WindowWarm" or "WindowCool" or "Glass002" when look.day:      // glass by day, with a lamp on behind a few panes
                    return Lit($"{slot}_Day", new Color(.10f, .15f, .2f), .55f, .93f, m => Emit(m, slot == "WindowWarm" ? new Color(.16f, .09f, .04f) : Color.black));
                case "WindowWarm": return Lit(slot, Color.black, 0, .5f, m => Emit(m, new Color(1f, .72f, .38f) * 1.5f));
                case "WindowCool": return Lit(slot, Color.black, 0, .5f, m => Emit(m, new Color(.62f, .82f, 1f) * 1.2f));
                case "PaintRed": return Lit(slot, new Color(.34f, .07f, .05f), 0, .25f);
                case "PaintCream": return Lit(slot, new Color(.8f, .72f, .55f), 0, .25f, m => m.enableInstancing = true);
                case "LampGlass": return Lit(slot, Color.white, 0, .5f, m => Emit(m, new Color(1f, .8f, .5f) * 6f));
                case "Kerb": return Lit(slot, Color.white, 0, .35f, m => m.SetTexture("_BaseMap", T("kerb")));
                case "Fence": return Lit(slot, new Color(.5f, .53f, .57f), 0, .15f, m => { m.SetTexture("_BaseMap", T("fence")); Transparent(m); m.SetFloat("_Cull", 0); });
                case "Rail": return Lit(slot, new Color(.62f, .64f, .67f), .85f, .55f, m => m.SetFloat("_Cull", 0));
                case "Concrete": return Lit(slot, Color.white, 0, .8f, m => { Scanned(m, "concrete_wall_001"); m.SetTexture("_BaseMap", S("concrete_wall_001_Diffuse_1k")); });
                case "Palette": return Lit(slot, Color.white, .05f, .38f, m => m.SetTexture("_BaseMap", T("palette")));
                case "Banner": return Lit(slot, Color.white, 0, .3f, m => m.SetTexture("_BaseMap", T("banner")));
                case "RampTop": return Lit(slot, Color.white, .1f, .4f, m => { m.SetTexture("_BaseMap", T("ramp")); Emit(m, Color.white * .5f, T("ramp")); });
                case "Lamp": return Lit(slot, Color.white, 0, .5f, m => Emit(m, new Color(1f, .93f, .8f) * 5f));
                case "Screen": return Lit(slot, Color.black, 0, .7f, m => Emit(m, Color.white * 1.7f, T("banner")));
                case "GlassDark": return Lit(slot, new Color(.02f, .03f, .04f), .3f, .94f);
                case "RockScan" when look.snow: return Snowy(slot, Tex("Track/Props/RockScan_baseColor.png"), Tex("Track/Props/RockScan_normal.png"), false, .8f);
                case "RockScan": return Lit(burnt + slot, hot ? scorched : new Color(1.25f, 1.2f, 1.12f), 0, .2f, m =>
                {
                    m.SetTexture("_BaseMap", Tex("Track/Props/RockScan_baseColor.png")); m.SetTexture("_BumpMap", Tex("Track/Props/RockScan_normal.png"));
                    m.enableInstancing = true;
                });
                case "ItemGlow": return Lit(slot, new Color(1f, .62f, .05f), .2f, .8f, m => Emit(m, new Color(1.9f, .85f, .08f)));
            }
            if (slot.StartsWith("Board")) return Lit(slot, Color.white, 0, .45f, m => { m.SetTexture("_BaseMap", T("board_" + slot[5])); Emit(m, Color.white * .22f, T("board_" + slot[5])); });
            if (slot.EndsWith("_Mat"))
            {
                bool bark = slot.StartsWith("Bark");
                return Lit(slot, bark ? Color.white : new Color(1.1f, 1.12f, .95f), 0, bark ? .15f : .22f, m =>
                {
                    m.SetTexture("_BaseMap", Tex($"Track/Props/{slot}_baseColor.png"));
                    m.SetTexture("_BumpMap", Tex($"Track/Props/{slot}_normal.png"));
                    if (!bark) Clip(m, true);
                    m.enableInstancing = true;
                });
            }
            if (look is { blossom: true } && slot.StartsWith("Jacaranda") && slot.EndsWith("_cut")) slot = "Blossom_" + slot;     // the same leaves recoloured with ffmpeg
            Texture2D Theme(string map) => (from folder in Sets from e in new[] { "png", "jpg" } select AssetDatabase.LoadAssetAtPath<Texture2D>($"Assets/Art/Track/{folder}/{slot}_{map}.{e}")).FirstOrDefault(t => t);
            Texture2D color = Theme("baseColor");
            if (!color) throw new Exception("No material rule for " + slot);
            Texture2D normal = Theme("normal");
            bool leaves = slot.EndsWith("_cut");
            if (look.snow) return Snowy(slot, color, normal, leaves, slot.Contains("Boulder") ? .8f : 0);
            Color tint = slot.StartsWith("Oak") || slot.StartsWith("Branch") ? new Color(.62f, .92f, .4f) : slot.StartsWith("JacarandaTreeLeaves") ? new Color(1.5f, 1.7f, 1.1f) : Color.white;    // the oak scan is grey
            if (slot.Contains("Boulder") && hot) { slot = burnt + slot; tint = scorched; }
            if (slot.StartsWith("Angel") || slot.StartsWith("Engel")) tint = new Color(2.5f, 2.4f, 2.25f);      // weathered stone, cleaned
            bool gilt = slot.StartsWith("Gilded");
            Texture2D gloss = gilt || slot.StartsWith("Lavarock") ? null : Theme("metallicRoughness");
            return Lit(slot, tint, gilt ? .85f : 0, gloss ? .9f : gilt ? .7f : leaves ? .04f : .25f, m =>
            {
                m.SetTexture("_BaseMap", color);
                m.SetTexture("_BumpMap", normal);
                m.SetTexture("_MetallicGlossMap", gloss);
                if (leaves) { Clip(m, true); m.SetFloat("_SpecularHighlights", 0); m.SetFloat("_EnvironmentReflections", 0); }
                if (slot.EndsWith("_soft")) Transparent(m);
                if (slot.EndsWith("_glow")) Emit(m, Color.white * 1.5f, Theme("emission"));
                if (slot.StartsWith("Demon")) Emit(m, Color.white * 1.8f, color);       // lava under a nearly black skin
                m.enableInstancing = true;
            });
        }

        static Material Snowy(string slot, Texture2D color, Texture2D normal, bool leaves, float grey = 0) =>
            Mat("Snowy_" + slot, "TR/Snowy", m =>
            {
                m.SetTexture("_BaseMap", color);
                m.SetTexture("_BumpMap", normal);
                m.SetFloat("_Cutoff", slot.EndsWith("NCard_cut") ? .6f : leaves ? .4f : 0);
                m.SetFloat("_Cull", leaves ? 0 : 2);
                m.SetFloat("_Cover", slot.EndsWith("NCard_cut") ? .8f : leaves ? .5f : .62f);
                m.SetFloat("_Grey", grey);
                m.enableInstancing = true;
            });

        /// Swaps imported material slots for project materials by name.
        public static Material[] Remap(Renderer r, Func<string, Material> rule) => r.sharedMaterials.Select(m => rule(m.name)).ToArray();
    }

    /// Per-circuit art direction.
    public class TrackLook
    {
        public string id, sky, surface = "asphalt_pit_lane", ground = "leafy_grass", cliff = "marble_cliff_06", verge;
        public Color road, grassA, grassB, rock, sun, fog, ambientSky, ambientMid, ambientGround, water, waterShade, glow = Color.black, ember = Color.black, lamp = Color.black, skyTint = new(.5f, .5f, .5f);
        public Vector2 toSun;            // compass direction of the sun painted into the sky
        public float halfWidth, lapLength, lampStep, lampSide, sunIntensity, fogDensity, skyExposure, sunPitch, markings = 1, gloss = .35f, reflections = 1.15f;
        public float puddles, rays = .5f, exposure = .2f, contrast = 12, saturation = 26, mirrorHeight, cloudSize = 420;
        public float glowEdge = 1e5f;    // glow: light of the lava on the ground, only where world x is below glowEdge. ember: hot cracks in the road
        public Vector3 mirrorArea;       // centre x and z, reach; reach 0 reflects everywhere
        public Color grade = Color.white, shadows = Color.white, highlights = Color.white;     // colour grading: over everything, in the dark parts, in the bright parts
        public float warmth;             // white balance, below 0 is colder
        public float airHeight = 420, airBlue = .6f, glare = .022f;      // metres until the air is thin, how much more blue light it scatters than red, strength of the glow round the sun
        public float cover = .45f, cloudBase = 900, cloudDepth = 800, cloudSun = .62f, cloudSky = .8f;     // volumetric clouds; cover 0 leaves them out
        public Color cloudBelow = new(.55f, .56f, .6f);
        public Weather weather;
        public Color haze, dust = new(.45f, .38f, .26f, .32f), spray;       // see TrackDefinition
        public bool day, snow, burnt, blossom, mirror, leafShade, dashes, pattern, boards;   // pattern: paving that must not blend with itself. boards: laid across the road
    }
}

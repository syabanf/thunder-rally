using System.Linq;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace TR.EditorTools
{
    /// The circuits: text for the menu, light and colour, and where the menu photo is taken.
    public class TrackSpec
    {
        public string id, title, scene, tagline, blurb;
        public TrackLook look;
        public float photoAt = .3f, photoSide = 10, photoHigh = 11;   // part of the lap, metres right of the line, metres up

        public static readonly TrackSpec[] All =
        {
            new()
            {
                id = "bowl", title = "Thunder Bowl", scene = "ThunderBowl", tagline = "Banked superspeedway", photoAt = .93f, photoSide = -7, photoHigh = 9,
                blurb = "Wide, steep and flat out. Sit in the slipstream, then pull out past the grandstands.",
                look = new TrackLook
                {
                    cover = .42f, shadows = new Color(.96f, .99f, 1.06f), highlights = new Color(1.03f, 1.01f, .97f),
                    id = "bowl", sky = "autumn_field", toSun = new Vector2(.705f, -.517f), skyExposure = 1.3f, sunPitch = 34, sunIntensity = 2.7f, sun = new Color(1f, .93f, .83f), dashes = false,
                    road = new Color(1.2f, 1.24f, 1.34f), grassA = new Color(.5f, .95f, .38f), grassB = new Color(.88f, 1.02f, .48f), rock = new Color(.8f, .74f, .68f),
                    fog = new Color(.58f, .78f, .98f), fogDensity = .00085f,
                    weather = Weather.Confetti, rays = .3f, reflections = .75f,
                    ambientSky = new Color(.7f, .82f, 1.02f), ambientMid = new Color(.66f, .7f, .74f), ambientGround = new Color(.27f, .28f, .23f)
                }
            },
            new()
            {
                id = "ridge", title = "Pine Ridge", scene = "PineRidge", tagline = "Mountain road course",
                blurb = "Fast forest sweepers, a tunnel of pines and a drop back to the valley at first light.",
                look = new TrackLook
                {
                    cover = .5f, cloudBase = 700, cloudBelow = new Color(.62f, .5f, .5f), airBlue = .4f, warmth = 6, shadows = new Color(.95f, .98f, 1.08f), highlights = new Color(1.06f, 1f, .92f),
                    id = "ridge", sky = "spruit_sunrise", toSun = new Vector2(.804f, -.578f), skyExposure = 1.2f, sunPitch = 24, sunIntensity = 3f, sun = new Color(1f, .82f, .62f), dashes = true,
                    road = new Color(1.1f, 1.14f, 1.27f), grassA = new Color(.4f, .85f, .42f), grassB = new Color(.86f, .95f, .46f), rock = new Color(1.25f, 1.2f, 1.2f),
                    fog = new Color(.95f, .76f, .66f), fogDensity = .0014f,
                    weather = Weather.Pollen, haze = new Color(1f, .9f, .78f, .07f), leafShade = true, cloudSize = 150, rays = .28f, reflections = .5f,
                    ambientSky = new Color(.74f, .82f, 1.05f), ambientMid = new Color(.78f, .74f, .78f), ambientGround = new Color(.28f, .27f, .24f)
                }
            },
            new()
            {
                id = "lantern", title = "Lantern Hill", scene = "LanternHill", tagline = "Maple's mountain town", photoAt = .045f, photoSide = -3, photoHigh = 7,
                blurb = "Cobbled lanes past lit shopfronts, then up through red maples and four great gates.",
                look = new TrackLook
                {
                    cover = .5f, cloudBelow = new Color(.45f, .3f, .4f), airBlue = .3f, cloudSun = .4f, shadows = new Color(.96f, .95f, 1.08f), highlights = new Color(1.05f, .99f, .97f),
                    id = "lantern", sky = "qwantani_dusk_2_puresky", toSun = new Vector2(.776f, -.63f), skyExposure = .95f, sunPitch = 22, sunIntensity = 1.9f, sun = new Color(1f, .62f, .5f),
                    surface = "cobblestone_floor_03", pattern = true, markings = .55f, gloss = .5f, ground = "forest_leaves_03", lamp = new Color(2.6f, 1.6f, .75f),
                    road = new Color(.95f, .92f, 1f), grassA = new Color(1.5f, .85f, .55f), grassB = new Color(1.1f, 1f, .7f), rock = new Color(.8f, .74f, .82f),
                    fog = new Color(.55f, .4f, .52f), fogDensity = .0021f, reflections = .8f,
                    weather = Weather.Leaves, dust = new Color(.42f, .25f, .17f, .3f), leafShade = true, cloudSize = 150, rays = .35f,
                    ambientSky = new Color(.72f, .66f, .98f), ambientMid = new Color(.86f, .62f, .66f), ambientGround = new Color(.46f, .34f, .33f)
                }
            },
            new()
            {
                id = "clover", title = "Clover Run", scene = "CloverRun", tagline = "Juniper Quick's farm", photoAt = .37f, photoSide = 1.5f, photoHigh = 5,
                blurb = "Five jumps on packed dirt between barns, windmills and carrots taller than your kart.",
                look = new TrackLook
                {
                    cover = .4f, shadows = new Color(.97f, 1f, 1.04f), highlights = new Color(1.03f, 1.02f, .95f),
                    id = "clover", sky = "kloofendal_48d_partly_cloudy_puresky", toSun = new Vector2(.827f, -.563f), skyExposure = 1.35f, sunPitch = 44, sunIntensity = 2.7f, sun = new Color(1f, .95f, .86f),
                    surface = "dirt_floor", markings = .5f, gloss = .15f,
                    road = new Color(.92f, .88f, .82f), grassA = new Color(.5f, .92f, .4f), grassB = new Color(.82f, .98f, .5f), rock = new Color(.9f, .85f, .78f),
                    fog = new Color(.6f, .76f, .95f), fogDensity = .0009f,
                    weather = Weather.Seeds, dust = new Color(.6f, .45f, .29f, .3f), spray = new Color(.86f, .72f, .54f, .42f), rays = .4f, reflections = .8f,
                    ambientSky = new Color(.68f, .8f, 1f), ambientMid = new Color(.68f, .72f, .7f), ambientGround = new Color(.3f, .3f, .2f)
                }
            },
            new()
            {
                id = "canyon", title = "Redhorn Canyon", scene = "RedhornCanyon", tagline = "Brannoch's desert", photoAt = .20f, photoSide = 7, photoHigh = 9,
                blurb = "The longest lap in the game. Hold top speed through stone arches and red mesas.",
                look = new TrackLook
                {
                    cover = .36f, airBlue = .8f, shadows = new Color(.92f, 1f, 1.1f), highlights = new Color(1.06f, 1f, .91f),
                    id = "canyon", sky = "kloofendal_43d_clear_puresky", toSun = new Vector2(.807f, -.59f), skyExposure = 1.3f, sunPitch = 38, sunIntensity = 3f, sun = new Color(1f, .9f, .74f), dashes = true,
                    ground = "dirt_floor", cliff = "cliff_side",
                    road = new Color(1.22f, 1.16f, 1.12f), grassA = new Color(.95f, .68f, .54f), grassB = new Color(1.04f, .84f, .68f), rock = new Color(1.35f, 1.02f, .9f),
                    fog = new Color(.92f, .72f, .58f), fogDensity = .0008f,
                    weather = Weather.Sand, haze = new Color(.88f, .64f, .45f, .08f), dust = new Color(.78f, .5f, .32f, .36f), spray = new Color(.92f, .72f, .54f, .2f), rays = .3f, reflections = .75f,
                    ambientSky = new Color(.66f, .74f, .95f), ambientMid = new Color(.8f, .66f, .56f), ambientGround = new Color(.42f, .27f, .19f)
                }
            },
            new()
            {
                id = "precinct", title = "Midnight Precinct", scene = "MidnightPrecinct", tagline = "Inspector Figg's beat", photoAt = .02f, photoSide = -3, photoHigh = 6,
                blurb = "Wet streets, tight blocks and patrol cars on the corners. Brake late under the lamps.",
                look = new TrackLook
                {
                    cover = .66f, cloudSun = .14f, cloudSky = .12f, cloudBelow = new Color(.34f, .25f, .22f), glare = .006f, warmth = -3, shadows = new Color(.95f, .99f, 1.07f), highlights = new Color(1.05f, 1f, .94f),
                    id = "precinct", sky = "qwantani_night_puresky", toSun = new Vector2(.934f, -.356f), skyExposure = .45f, skyTint = new Color(.34f, .44f, .72f), sunPitch = 48, sunIntensity = 1.3f, sun = new Color(.62f, .74f, 1f), dashes = true,
                    gloss = .95f, ground = "concrete_pavement", lamp = new Color(5f, 3.8f, 2.4f),
                    road = new Color(.85f, .9f, 1.05f), grassA = new Color(.72f, .74f, .82f), grassB = new Color(.6f, .62f, .7f), rock = new Color(.5f, .5f, .55f),
                    fog = new Color(.11f, .12f, .2f), fogDensity = .0026f, reflections = .9f,
                    weather = Weather.Rain, haze = new Color(.36f, .4f, .52f, .06f), dust = new Color(.34f, .37f, .44f, .22f), spray = new Color(.52f, .57f, .68f, .24f), cloudSize = 0, puddles = 1, mirror = true, rays = 0,
                    ambientSky = new Color(.5f, .56f, .85f), ambientMid = new Color(.62f, .54f, .58f), ambientGround = new Color(.36f, .3f, .27f)
                }
            },
            new()
            {
                id = "bayou", title = "Gator Bayou", scene = "GatorBayou", tagline = "Captain Bayou's swamp", photoAt = .245f, photoSide = 1.5f, photoHigh = 5,
                blurb = "A boardwalk through flooded cypress. Three ramps, no straight long enough to rest on.",
                look = new TrackLook
                {
                    cover = .42f, cloudBelow = new Color(.66f, .58f, .58f), airHeight = 160, airBlue = .3f, glare = .012f, cloudSun = .55f, cloudSky = .8f, shadows = new Color(.96f, 1.02f, 1f), highlights = new Color(1.04f, 1f, .95f),
                    id = "bayou", sky = "belfast_sunset_puresky", toSun = new Vector2(.791f, -.612f), skyExposure = .75f, sunPitch = 26, sunIntensity = 2.6f, sun = new Color(1f, .8f, .52f),
                    surface = "weathered_planks", pattern = true, boards = true, markings = .45f, gloss = .4f, ground = "brown_mud_leaves_01", water = new Color(.1f, .15f, .075f),
                    road = new Color(1.5f, 1.5f, 1.5f), grassA = new Color(.75f, .95f, .5f), grassB = new Color(.9f, .85f, .6f), rock = new Color(.7f, .72f, .6f),
                    fog = new Color(.7f, .66f, .56f), fogDensity = .0036f, reflections = .5f,
                    weather = Weather.Fireflies, haze = new Color(.8f, .8f, .62f, .09f), dust = new Color(.3f, .24f, .14f, .36f), leafShade = true, cloudSize = 150, mirror = true, rays = .4f,
                    ambientSky = new Color(.74f, .82f, .76f), ambientMid = new Color(.8f, .78f, .58f), ambientGround = new Color(.34f, .38f, .25f)
                }
            },
            new()
            {
                id = "senja", title = "Senja Avenue", scene = "SenjaAvenue", tagline = "Five o'clock in the big city", photoAt = .06f, photoSide = -4, photoHigh = 5,
                blurb = "Flat out beside the flyover after the rain, then back through the warungs under the power lines.",
                look = new TrackLook
                {
                    cover = .42f, cloudBelow = new Color(.65f, .46f, .38f), airBlue = .4f, glare = .034f, warmth = 4, shadows = new Color(.94f, .98f, 1.1f), highlights = new Color(1.06f, 1f, .92f),
                    id = "senja", sky = "qwantani_late_afternoon_puresky", toSun = new Vector2(.807f, -.59f), skyExposure = 1.15f, sunPitch = 21, sunIntensity = 2.7f, sun = new Color(1f, .79f, .55f), dashes = true, day = true,
                    verge = "concrete_pavement", puddles = 1, mirror = true, gloss = .45f,
                    road = new Color(1f, 1f, 1.04f), grassA = new Color(.6f, .92f, .4f), grassB = new Color(.92f, 1f, .5f), rock = new Color(.7f, .68f, .64f),
                    fog = new Color(.96f, .76f, .56f), fogDensity = .0017f, rays = 1, saturation = 22, grade = new Color(1f, .97f, .92f),
                    weather = Weather.Dust, dust = new Color(.55f, .46f, .36f, .28f), spray = new Color(.7f, .64f, .58f, .1f),
                    ambientSky = new Color(.68f, .74f, .96f), ambientMid = new Color(.86f, .72f, .6f), ambientGround = new Color(.34f, .3f, .26f)
                }
            },
            new()
            {
                id = "frost", title = "Frostpine Rally", scene = "FrostpineRally", tagline = "Snow stage", photoAt = .60f, photoSide = -3, photoHigh = 5,
                blurb = "Packed snow, icy ruts and a frozen lake. Look where you want to go and let the kart slide.",
                look = new TrackLook
                {
                    cover = .46f, warmth = -5, shadows = new Color(.93f, .99f, 1.1f), highlights = new Color(1.04f, 1f, .95f),
                    id = "frost", sky = "drakensberg_solitary_mountain_puresky", toSun = new Vector2(.807f, -.59f), skyExposure = 1.25f, sunPitch = 23, sunIntensity = 2.5f, sun = new Color(1f, .87f, .72f),
                    surface = "snow_01", ground = "snow_02", cliff = "marble_cliff_06", snow = true, markings = 0, gloss = .3f, water = new Color(.05f, .13f, .17f),
                    road = new Color(1f, 1f, 1f), grassA = new Color(.92f, .96f, 1.04f), grassB = new Color(1.02f, 1.02f, 1.02f), rock = new Color(.62f, .62f, .68f),
                    fog = new Color(.74f, .84f, .96f), fogDensity = .0019f, rays = .9f, exposure = .02f, contrast = 16, saturation = 14, grade = new Color(.97f, .99f, 1f),
                    mirror = true, mirrorHeight = 1.1f, mirrorArea = new Vector3(-565, -45, 260),
                    weather = Weather.Snow, haze = new Color(.94f, .97f, 1f, .07f), dust = new Color(.95f, .97f, 1f, .4f), spray = new Color(.95f, .97f, 1f, .34f),
                    ambientSky = new Color(.56f, .70f, 1f), ambientMid = new Color(.60f, .70f, .88f), ambientGround = new Color(.50f, .56f, .68f)
                }
            },
            new()
            {
                id = "heaven", title = "Heaven Above", scene = "HeavenAbove", tagline = "The marble causeway", photoAt = .985f, photoSide = -3, photoHigh = 6,
                blurb = "Marble and gold above a sea of clouds. Long sweepers past temples, with a quiet drop on both sides.",
                look = new TrackLook
                {
                    cover = .42f, cloudBase = 700, cloudDepth = 1300, cloudSky = 1.15f, cloudBelow = new Color(.86f, .84f, .9f), shadows = new Color(.98f, .97f, 1.07f), highlights = new Color(1.06f, 1.02f, .93f),
                    id = "heaven", blossom = true, sky = "evening_road_01_puresky", toSun = new Vector2(.919f, -.395f), skyExposure = .88f, sunPitch = 30, sunIntensity = 2.7f, sun = new Color(1f, .87f, .68f),
                    surface = "floor_tiles_06", pattern = true, markings = .12f, gloss = .75f, verge = "marble_01", water = new Color(1f, .97f, .92f), waterShade = new Color(.62f, .7f, .88f),
                    road = new Color(1.7f, 1.66f, 1.6f), grassA = new Color(.62f, 1.05f, .5f), grassB = new Color(1f, 1.1f, .62f), rock = new Color(1.35f, 1.28f, 1.16f),
                    fog = new Color(.86f, .88f, .93f), fogDensity = .0012f, rays = .9f, saturation = 18, reflections = .8f, exposure = .05f,
                    weather = Weather.Feathers, haze = new Color(1f, .98f, .94f, .11f), dust = new Color(.86f, .82f, .74f, .24f), cloudSize = 520,
                    ambientSky = new Color(.74f, .84f, 1.05f), ambientMid = new Color(.9f, .86f, .82f), ambientGround = new Color(.62f, .6f, .6f)
                }
            },
            new()
            {
                id = "hell", title = "Hellfire Pass", scene = "HellfirePass", tagline = "The lava field", photoAt = .985f, photoSide = 3, photoHigh = 5,
                blurb = "Black rock with fire in its cracks. Tight bends between the spires, and lava on every side.",
                look = new TrackLook
                {
                    cover = .7f, cloudSun = .1f, cloudSky = .04f, cloudBelow = new Color(.45f, .12f, .06f), airBlue = 0, shadows = new Color(1.02f, .98f, 1f), highlights = new Color(1.05f, 1f, .92f),
                    id = "hell", sky = "hell_sky", toSun = new Vector2(.812f, -.584f), skyExposure = .95f, sunPitch = 26, sunIntensity = 3.4f, sun = new Color(1f, .62f, .4f),
                    surface = "dark_rock", ground = "dark_rock_02", cliff = "dark_rock_02", markings = .25f, gloss = .45f, lamp = new Color(6f, 2.3f, .6f), burnt = true,
                    glow = new Color(5f, 1.1f, .14f), ember = new Color(2.6f, .62f, .07f),
                    road = new Color(1.9f, 1.85f, 1.9f), grassA = new Color(.95f, .82f, .8f), grassB = new Color(1.2f, 1f, .94f), rock = new Color(1.15f, 1f, .98f),
                    fog = new Color(.42f, .1f, .045f), fogDensity = .0021f, rays = .5f, reflections = .5f, contrast = 16, saturation = 12, exposure = .15f,
                    weather = Weather.Embers, haze = new Color(.3f, .14f, .1f, .1f), dust = new Color(.14f, .1f, .1f, .4f), cloudSize = 0,
                    ambientSky = new Color(1.3f, .95f, .92f), ambientMid = new Color(1.5f, .95f, .75f), ambientGround = new Color(.95f, .38f, .16f)
                }
            },
            new()
            {
                id = "afterlife", title = "The Afterlife", scene = "TheAfterlife", tagline = "Between heaven and hell", photoAt = .985f, photoSide = -3, photoHigh = 5,
                blurb = "Set off through the graveyard, climb to the clouds in the west, then fall all the way to the fire in the east.",
                look = new TrackLook
                {
                    cover = .58f, cloudSun = .28f, cloudSky = .4f, cloudBelow = new Color(.34f, .34f, .46f), airBlue = .5f, shadows = new Color(.94f, .97f, 1.12f), highlights = new Color(1f, 1.01f, 1.03f),
                    id = "afterlife", burnt = true, sky = "afterlife_sky", toSun = new Vector2(.846f, -.534f), skyExposure = .8f, sunPitch = 30, sunIntensity = 1.8f, sun = new Color(.78f, .8f, 1f),
                    surface = "cobblestone_floor_03", pattern = true, markings = .3f, gloss = .55f, lamp = new Color(.7f, 2.3f, 2.2f), water = new Color(.82f, .85f, 1f), waterShade = new Color(.3f, .34f, .56f),
                    glow = new Color(4f, .9f, .12f), glowEdge = -160,
                    road = new Color(.8f, .84f, 1f), grassA = new Color(.5f, .66f, .62f), grassB = new Color(.72f, .72f, .74f), rock = new Color(.95f, .95f, 1.1f),
                    fog = new Color(.34f, .36f, .54f), fogDensity = .0022f, rays = .9f, reflections = .7f, saturation = 14, exposure = .15f,
                    weather = Weather.Souls, haze = new Color(.62f, .7f, .95f, .1f), dust = new Color(.42f, .44f, .54f, .28f), cloudSize = 420,
                    ambientSky = new Color(.5f, .58f, .92f), ambientMid = new Color(.68f, .68f, .92f), ambientGround = new Color(.46f, .46f, .62f)
                }
            }
        };

        public string Folder => $"Assets/Art/Track/{id}/";
        string PreviewPath => $"Assets/Art/Previews/{id}.png";

        public TrackData Load()
        {
            var d = JsonUtility.FromJson<TrackData>(Art.Load<TextAsset>(Folder + id + "_data.json").text);
            look.halfWidth = d.width * .5f;
            look.lapLength = d.count * d.step;
            look.lampStep = d.lamps * d.step;
            look.lampSide = d.right - 1.2f;
            return d;
        }

        public TrackDefinition Definition()
        {
            Load();
            var def = ProjectBuilder.Asset<TrackDefinition>($"Assets/Data/{id}.asset");
            def.id = id; def.displayName = title; def.sceneName = scene; def.tagline = tagline; def.blurb = blurb;
            def.data = Art.Load<TextAsset>(Folder + id + "_data.json");
            def.lengthKm = look.lapLength / 1000f;
            def.weather = look.weather; def.haze = look.haze; def.dust = look.dust; def.spray = look.spray;
            def.preview = AssetDatabase.LoadAssetAtPath<Texture2D>(PreviewPath);
            EditorUtility.SetDirty(def);
            return def;
        }

        /// Photographs the open race scene for the track card.
        public void CapturePreview(TrackPath path)
        {
            path.Load();
            var cam = Camera.main;
            TrackSample a = path.Sample(path.Length * photoAt), b = path.Sample(path.Length * photoAt + 60);
            cam.transform.position = a.pos + a.right * photoSide + Vector3.up * photoHigh;
            cam.transform.LookAt(b.pos + Vector3.up * 2);
            cam.fieldOfView = 58;
            var rt = new RenderTexture(1024, 512, 24, RenderTextureFormat.DefaultHDR);
            var ldr = new RenderTexture(1024, 512, 0, RenderTextureFormat.ARGB32);
            cam.targetTexture = rt;
            GameObject plants = Plant(cam.transform.position);
            cam.Render();
            Object.DestroyImmediate(plants);
            cam.targetTexture = null;
            Graphics.Blit(rt, ldr);
            RenderTexture.active = ldr;
            var t = new Texture2D(1024, 512, TextureFormat.RGB24, false);
            t.ReadPixels(new Rect(0, 0, 1024, 512), 0, 0);
            RenderTexture.active = null;
            Directory.CreateDirectory("Assets/Art/Previews");
            File.WriteAllBytes(PreviewPath, t.EncodeToPNG());
            AssetDatabase.ImportAsset(PreviewPath);
            Definition();
        }

        /// The game draws plants only while it runs, so the photo needs stand-ins.
        static GameObject Plant(Vector3 eye)
        {
            var root = new GameObject("Photo Plants");
            foreach (InstancedScatter.Kind kind in Object.FindAnyObjectByType<InstancedScatter>().kinds)
                foreach (Matrix4x4 m in kind.matrices)
                {
                    InstancedScatter.Lod lod = kind.lods.FirstOrDefault(l => Vector3.Distance(m.GetPosition(), eye) <= l.distance);
                    if (lod == null) continue;
                    var go = new GameObject(kind.name, typeof(MeshFilter), typeof(MeshRenderer));
                    go.transform.SetParent(root.transform);
                    go.transform.SetPositionAndRotation(m.GetPosition(), m.rotation);
                    go.transform.localScale = m.lossyScale;
                    go.GetComponent<MeshFilter>().sharedMesh = lod.mesh;
                    go.GetComponent<MeshRenderer>().sharedMaterials = lod.materials;
                }
            return root;
        }
    }
}

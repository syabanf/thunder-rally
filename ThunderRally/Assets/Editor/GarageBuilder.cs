using System.IO;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace TR.EditorTools
{
    /// The showroom behind the menus.
    public static class GarageBuilder
    {
        public static void Build()
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(.42f, .47f, .56f);
            RenderSettings.ambientEquatorColor = new Color(.27f, .3f, .36f);
            RenderSettings.ambientGroundColor = new Color(.1f, .1f, .12f);
            RenderSettings.skybox = null;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogColor = new Color(.012f, .015f, .022f);
            RenderSettings.fogDensity = .014f;

            Texture2D wall = Art.Tex("Surfaces/concrete_wall_001_Diffuse_1k.jpg");
            // The floor is see-through so the mirrored car below reads as a polished reflection.
            Material floor = Art.Lit("GarageFloor", new Color(.03f, .034f, .042f, .87f), 0, .86f, m => { Art.Transparent(m); m.SetFloat("_SpecularHighlights", 0); });
            Material walls = Art.Lit("GarageWall", new Color(.42f, .46f, .55f), 0, .3f, m => { m.SetTexture("_BaseMap", wall); m.SetTextureScale("_BaseMap", new Vector2(6, 2)); });
            Material white = Art.Lit("StripWhite", Color.black, 0, .5f, m => Art.Emit(m, new Color(1f, .97f, .92f) * 7f));
            Material amber = Art.Lit("StripAmber", Color.black, 0, .5f, m => Art.Emit(m, new Color(1f, .5f, .04f) * 5f));
            Material dark = Art.Lit("GarageDark", new Color(.02f, .022f, .027f), .6f, .7f);

            var set = new GameObject("Set").transform;
            Block(set, "Floor", new Vector3(0, -.01f, 0), new Vector3(60, .02f, 60), floor);
            Block(set, "Back", new Vector3(0, 4, -11), new Vector3(46, 8, .4f), walls);
            Block(set, "Left", new Vector3(-15, 4, 0), new Vector3(.4f, 8, 40), walls);
            Block(set, "Right", new Vector3(15, 4, 0), new Vector3(.4f, 8, 40), walls);
            Block(set, "Ceiling", new Vector3(0, 7.6f, 0), new Vector3(40, .3f, 40), dark);
            for (int i = -2; i <= 2; i++) Block(set, "Strip", new Vector3(i * 2.6f, 5.6f, -.5f), new Vector3(.22f, .06f, 11), white);
            for (int i = -4; i <= 4; i++) Block(set, "Rib", new Vector3(i * 3.4f, 4, -10.7f), new Vector3(.35f, 8, .5f), dark);
            for (int i = -4; i < 4; i++) Block(set, "WallStrip", new Vector3(i * 3.4f + 1.7f, 2.2f, -10.76f), new Vector3(2.7f, .07f, .06f), i % 2 == 0 ? amber : white);
            Block(set, "SideStripL", new Vector3(-14.7f, 1.6f, -1), new Vector3(.06f, .08f, 20), amber);
            Block(set, "SideStripR", new Vector3(14.7f, 1.6f, -1), new Vector3(.06f, .08f, 20), amber);
            // Softboxes beside the camera: never in shot, but the paint reflects them.
            Block(set, "SoftboxL", new Vector3(-8.5f, 3.4f, 4), new Vector3(.1f, 2f, 8), white);
            Block(set, "SoftboxR", new Vector3(9.5f, 3.4f, 4), new Vector3(.1f, 1.2f, 8), white);
            var ring = new GameObject("Ring");
            ring.transform.SetParent(set, false);
            for (int i = 0; i < 48; i++)
            {
                Quaternion q = Quaternion.Euler(0, i * 7.5f, 0);
                Transform b = Block(ring.transform, "Seg", q * new Vector3(0, .012f, 3.35f), new Vector3(.36f, .02f, .035f), amber);
                b.localRotation = q;
            }

            Lamp("Key", new Vector3(-4.5f, 5.2f, 5.5f), new Color(1f, .95f, .88f), 120, 62);
            Lamp("Rim", new Vector3(5.5f, 4.6f, -5.5f), new Color(.6f, .78f, 1f), 150, 70);
            Lamp("Top", new Vector3(0, 5.5f, .2f), Color.white, 70, 85);
            for (int i = -1; i <= 1; i++) Wash(new Vector3(i * 7f, 5.6f, -8.2f), i == 0 ? new Color(1f, .72f, .38f) : new Color(.5f, .68f, 1f));
            var fill = new GameObject("Shadow Light").AddComponent<Light>();
            fill.type = LightType.Directional; fill.intensity = 1.3f; fill.color = new Color(1f, .96f, .9f); fill.shadows = LightShadows.Soft;
            fill.transform.rotation = Quaternion.Euler(68, 150, 0);

            var probe = new GameObject("Probe").AddComponent<ReflectionProbe>();
            probe.transform.position = new Vector3(0, 1.4f, 0);
            probe.mode = ReflectionProbeMode.Realtime;
            probe.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            probe.size = new Vector3(30, 14, 40);
            probe.resolution = 256;
            probe.hdr = true;
            probe.clearFlags = ReflectionProbeClearFlags.SolidColor;
            probe.backgroundColor = Color.black;
            probe.boxProjection = true;
            probe.intensity = 1.25f;
            probe.cullingMask = 1;           // the room only, never the car

            Camera cam = SceneKit.Camera(80);
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(.012f, .015f, .022f);
            cam.fieldOfView = 34;
            SceneKit.Post("garage", .15f, .5f, 10, 6, Color.white);
            var show = new GameObject("Showroom").AddComponent<Showroom>();
            show.turntable = new GameObject("Turntable").transform;
            show.cam = cam.transform;
            show.probe = probe;
            var menu = SceneKit.Ui<MenuUI>();
            menu.showroom = show;
            menu.credits = File.ReadAllText("../CREDITS.md");
            SceneKit.Save("Garage");
        }

        static Transform Block(Transform parent, string name, Vector3 pos, Vector3 size, Material mat)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localScale = size;
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = ShadowCastingMode.Off;
            return go.transform;
        }

        static void Wash(Vector3 pos, Color color)
        {
            var l = new GameObject("Wall Wash").AddComponent<Light>();
            l.type = LightType.Point;
            l.transform.position = pos;
            l.color = color; l.intensity = 70; l.range = 13;
        }

        static void Lamp(string name, Vector3 pos, Color color, float intensity, float angle)
        {
            var l = new GameObject(name).AddComponent<Light>();
            l.type = LightType.Spot;
            l.transform.position = pos;
            l.transform.LookAt(new Vector3(0, .4f, 0));
            l.color = color; l.intensity = intensity; l.range = 20; l.spotAngle = angle; l.innerSpotAngle = angle * .4f;
        }
    }
}

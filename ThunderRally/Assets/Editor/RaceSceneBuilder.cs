using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace TR.EditorTools
{
    public static class RaceSceneBuilder
    {
        static readonly string[] Driveable = { "Road", "Kerb", "Verge", "Apron" };
        static readonly Vector3 SailHub = new(0, 15.65f, 2.51f);      // printed as HUB by make_themes.py

        public static void Build(TrackSpec spec)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            TrackData data = spec.Load();
            TrackLook look = spec.look;
            Material Rule(string slot) => Art.Track(slot, look);

            var track = new GameObject("Track").transform;
            foreach (Transform src in Art.Load<GameObject>($"{spec.Folder}{spec.id}.fbx").transform)
            {
                GameObject go = SceneKit.Copy(src, track, Rule);
                var r = go.GetComponent<MeshRenderer>();
                bool flat = !(src.name.StartsWith("Wall") || src.name.StartsWith("Rail") || src.name.StartsWith("Fence") || src.name.StartsWith("Flyover"));
                r.shadowCastingMode = flat ? ShadowCastingMode.Off : ShadowCastingMode.On;
                if (!Driveable.Any(src.name.StartsWith)) continue;
                go.layer = 6;
                go.AddComponent<MeshCollider>().sharedMesh = src.GetComponent<MeshFilter>().sharedMesh;
            }

            PlaceProps(data, Rule);
            Light(look);

            var path = new GameObject("TrackPath").AddComponent<TrackPath>();
            path.data = Art.Load<TextAsset>($"{spec.Folder}{spec.id}_data.json");
            Camera cam = SceneKit.Camera(2600);
            Volume post = SceneKit.Post(spec.id, look.exposure, .6f, look.contrast, look.saturation, look.grade, look.shadows, look.highlights, look.warmth);
            cam.gameObject.AddComponent<Lens>().rays = look.rays;
            if (look.mirror)
            {
                var mirror = new GameObject("Mirror").AddComponent<Mirror>();
                mirror.transform.position = Vector3.up * look.mirrorHeight;
                mirror.centre = look.mirrorArea;
                mirror.reach = look.mirrorArea.z;
            }
            var chase = cam.gameObject.AddComponent<ChaseCamera>();
            chase.volume = post;
            var race = new GameObject("Race").AddComponent<RaceManager>();
            race.path = path;
            race.chase = chase;
            race.track = ProjectBuilder.Asset<TrackDefinition>($"Assets/Data/{spec.id}.asset");
            race.gameObject.AddComponent<QualityGuard>();
            SceneKit.Ui<HudUI>();
            spec.CapturePreview(path);
            SceneKit.Save(spec.scene);
        }

        static void PlaceProps(TrackData data, Func<string, Material> rule)
        {
            Transform[] models = Art.Sets.Select(s => $"{s}/{s.ToLower()}").Prepend("Props/props").Select(f => Art.Load<GameObject>($"Assets/Art/Track/{f}.fbx").transform).ToArray();
            Transform Find(string n) => models.Select(m => m.Find(n)).FirstOrDefault(t => t);
            Transform Source(string n) => Find(n) ? Find(n) : throw new Exception("Missing prop " + n);
            var parent = new GameObject("Props").transform;
            var scatter = new Dictionary<string, List<Matrix4x4>>();
            int stands = 0;
            Vector3[] standSpots = data.props.Where(p => p.kind == "Grandstand").Select(p => TrackPath.V(p.pos, 0)).ToArray();

            foreach (PropData p in data.props)
            {
                Quaternion rot = Quaternion.LookRotation(TrackPath.V(p.fwd, 0), TrackPath.V(p.up, 0));
                Vector3 pos = TrackPath.V(p.pos, 0);
                string key = $"{p.kind}_{p.variant}";
                if (Find(key + "_LOD0"))                 // plants and rocks are drawn instanced
                {
                    if (standSpots.Any(s => Vector3.Distance(s, pos) < 24)) continue;
                    if (!scatter.TryGetValue(key, out var list)) scatter[key] = list = new List<Matrix4x4>();
                    list.Add(Matrix4x4.TRS(pos, rot, Vector3.one * p.scale));
                    continue;
                }

                string name = Find(p.kind) ? p.kind : key;
                var root = new GameObject(name);
                root.transform.SetParent(parent, false);
                root.transform.SetPositionAndRotation(pos, rot);
                root.transform.localScale = Vector3.one * p.scale;
                GameObject main = Child(Source(name), root.transform, rule);
                Transform low = Find(name + "_LOD1");
                if (low)
                {
                    GameObject far = Child(low, root.transform, rule);
                    var g = root.AddComponent<LODGroup>();
                    g.SetLODs(new[] { new LOD(.3f, main.GetComponents<Renderer>()), new LOD(.004f, far.GetComponents<Renderer>()) });
                    g.RecalculateBounds();
                }
                if (p.kind == "Windmill")
                {
                    GameObject sails = Child(Source("Sails"), root.transform, rule);
                    sails.transform.localPosition = SailHub;
                    sails.AddComponent<Spin>();
                }
                if (p.kind == "Ramp")
                {
                    main.layer = 6;
                    main.AddComponent<MeshCollider>();
                }
                if (p.kind == "Grandstand")
                {
                    Foundation(main, rule("Concrete"));
                    if (stands++ < 5) Crowd(root);
                }
            }

            var instances = new GameObject("Scatter").AddComponent<InstancedScatter>();
            instances.kinds = scatter.Select(kv => new InstancedScatter.Kind
            {
                name = kv.Key,
                matrices = kv.Value.ToArray(),
                lods = Find(kv.Key + "_LOD2")
                    ? new[] { Lod(Source(kv.Key + "_LOD0"), rule, 42, true), Lod(Source(kv.Key + "_LOD1"), rule, 190, true), Lod(Source(kv.Key + "_LOD2"), rule, 1400, false) }
                    : kv.Key.StartsWith("Baluster")          // small, and thousands of them
                    ? new[] { Lod(Source(kv.Key + "_LOD0"), rule, 24, true), Lod(Source(kv.Key + "_LOD1"), rule, 170, false) }
                    : new[] { Lod(Source(kv.Key + "_LOD0"), rule, 70, true), Lod(Source(kv.Key + "_LOD1"), rule, 600, false) }
            }).ToArray();
        }

        static GameObject Child(Transform src, Transform parent, Func<string, Material> rule)
        {
            GameObject go = SceneKit.Copy(src, parent, rule);
            go.transform.localPosition = Vector3.zero;
            return go;
        }

        static InstancedScatter.Lod Lod(Transform src, Func<string, Material> rule, float distance, bool shadows)
        {
            if (Quaternion.Angle(src.localRotation, Quaternion.identity) > .1f || (src.localScale - Vector3.one).sqrMagnitude > .001f)
                throw new Exception(src.name + " needs its transform baked into the mesh");
            return new InstancedScatter.Lod { mesh = src.GetComponent<MeshFilter>().sharedMesh, materials = Art.Remap(src.GetComponent<Renderer>(), rule), distance = distance, shadows = shadows };
        }

        /// Concrete block under a stand, so it never hangs over sloping ground.
        static void Foundation(GameObject stand, Material concrete)
        {
            Bounds b = stand.GetComponent<MeshFilter>().sharedMesh.bounds;
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            UnityEngine.Object.DestroyImmediate(go.GetComponent<Collider>());
            go.name = "Foundation";
            go.transform.SetParent(stand.transform, false);
            go.transform.localPosition = new Vector3(b.center.x, b.min.y - 5.9f, b.center.z);
            go.transform.localScale = new Vector3(b.size.x * .98f, 12, b.size.z * .9f);
            go.GetComponent<Renderer>().sharedMaterial = concrete;
        }

        static void Crowd(GameObject stand)
        {
            var a = stand.AddComponent<AudioSource>();
            a.clip = Art.Load<AudioClip>("Assets/Audio/crowd.wav");
            a.loop = a.playOnAwake = true;
            a.spatialBlend = 1; a.dopplerLevel = 0; a.minDistance = 18; a.maxDistance = 140; a.rolloffMode = AudioRolloffMode.Linear; a.volume = .55f;
        }

        static void Light(TrackLook look)
        {
            // Matches the sun painted into each sky; the pitch is raised a little so barriers do not black out the road.
            var toSun = new Vector3(look.toSun.x, 0, look.toSun.y);
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = look.sun;
            sun.intensity = look.sunIntensity;
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = .88f;
            sun.transform.rotation = Quaternion.LookRotation(-toSun) * Quaternion.Euler(look.sunPitch, 0, 0);

            if (look.cloudSize > 0)
            {
                sun.cookie = Art.SunCookie(look.leafShade);
                sun.gameObject.AddComponent<UniversalAdditionalLightData>().lightCookieSize = Vector2.one * look.cloudSize;
                var shade = sun.gameObject.AddComponent<SunShade>();
                if (look.leafShade) shade.sway = .22f; else shade.drift = new Vector2(5, 2);
            }

            RenderSettings.sun = sun;
            RenderSettings.skybox = Art.Mat("Sky_" + look.id, "TR/Sky", m =>
            {
                m.SetTexture("_MainTex", Art.Load<Texture2D>($"Assets/Art/Sky/{look.sky}_4k.hdr"));
                m.SetFloat("_Exposure", look.skyExposure);
                m.SetColor("_Tint", look.skyTint);
            });
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = look.ambientSky;
            RenderSettings.ambientEquatorColor = look.ambientMid;
            RenderSettings.ambientGroundColor = look.ambientGround;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
            RenderSettings.customReflectionTexture = Art.Load<Cubemap>($"Assets/Art/Sky/{look.sky}_env.hdr");
            RenderSettings.reflectionIntensity = look.reflections;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogColor = look.fog;
            RenderSettings.fogDensity = look.fogDensity;
            Air(look);
        }

        static void Air(TrackLook look)
        {
            Color fog = look.fog.linear, sun = look.sun.linear * look.sunIntensity;
            Vector4 With(Color c, float w) => new(c.r, c.g, c.b, w);
            var go = new GameObject("Atmosphere");
            go.SetActive(false);                 // it reads its settings the moment it is switched on
            var air = go.AddComponent<Atmosphere>();
            air.thick = With(Color.Lerp(Color.white, new Color(.6f, .92f, 1.5f), look.airBlue) * (look.fogDensity * .6f), 1 / look.airHeight);
            air.sky = With(fog, 0);
            air.sunlight = With(sun * look.glare, .76f);
            if (look.cover > 0) air.clouds = Art.Mat("SkyClouds_" + look.id, "TR/Clouds", m =>
            {
                m.SetTexture("_Noise", Art.CloudNoise());
                m.SetFloat("_Cover", look.cover);
                m.SetFloat("_Base", look.cloudBase);
                m.SetFloat("_Depth", look.cloudDepth);
                m.SetVector("_Sun", sun * look.cloudSun);
                m.SetVector("_Above", look.ambientSky.linear * look.cloudSky);
                m.SetVector("_Below", look.cloudBelow.linear);
            });
            go.SetActive(true);
        }
    }
}

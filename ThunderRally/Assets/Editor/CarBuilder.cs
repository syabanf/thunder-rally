using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace TR.EditorTools
{
    /// Seats each exported character in its own kart: one driveable prefab, one display prefab and a CarDefinition.
    public static class CarBuilder
    {
        [Serializable] class Wheel { public float[] center; public float radius; }
        [Serializable] class Wheels { public Wheel FL, FR, RL, RR; }
        [Serializable] class Steer { public float[] center, normal; }
        [Serializable] class Exhaust { public float[] at; }
        [Serializable] class Maps { public string baseColor, metallicRoughness, normal; }
        [Serializable] class Mat { public string name; public Maps maps; }
        [Serializable] class ModelJson { public Wheels wheels; public Steer steer; public Exhaust[] exhausts; public float[] min, max; public Mat[] materials; }

        class Spec
        {
            public string id, title, group, blurb, engine;
            public float top, accel, grip, nitro;
        }

        // server.mjs clamps to ten racers and six colours: change both together.
        static readonly (string name, Color color)[] Colors =
        {
            ("Cherry", new Color(.78f, .02f, .03f)), ("Ocean", new Color(.01f, .16f, .85f)), ("Lime", new Color(.28f, .72f, .02f)),
            ("Mango", new Color(1f, .33f, .0f)), ("Grape", new Color(.3f, .04f, .65f)), ("Lemon", new Color(1f, .72f, .01f))
        };

        static readonly Spec[] Specs =
        {
            new() { id = "panda", title = "Maple", group = "All-rounder", engine = "engine_exotic", blurb = "Raised above a noodle shop, raced its delivery cart. Does everything well.",
                top = 46, accel = 16.5f, grip = 33f, nitro = 1f },
            new() { id = "rabbit", title = "Juniper Quick", group = "Acceleration", engine = "engine_exotic", blurb = "First off the line, every time. Recovers from a hit before you can laugh.",
                top = 44.5f, accel = 18.5f, grip = 33.5f, nitro = .95f },
            new() { id = "bull", title = "Brannoch", group = "Top speed", engine = "engine_v8", blurb = "Slow to wind up and hard to stop. Give this one a long straight.",
                top = 49, accel = 13.5f, grip = 30f, nitro = 1f },
            new() { id = "hippo", title = "Inspector Figg", group = "Handling", engine = "engine_exotic", blurb = "Studies every apex like a crime scene. Holds a slide on wet leaves.",
                top = 45, accel = 16f, grip = 36.5f, nitro = .9f },
            new() { id = "croc", title = "Captain Bayou", group = "Nitro", engine = "engine_v8", blurb = "Runs swamp gas in the tank, and there is plenty of it.",
                top = 47, accel = 14.5f, grip = 31f, nitro = 1.3f },
            new() { id = "jesus", title = "Jesus", group = "All-rounder", engine = "engine_exotic", blurb = "Drives a fishing boat from Galilee. Steady hands and a calm line in any weather.",
                top = 45.5f, accel = 16.5f, grip = 34f, nitro = 1f },
            new() { id = "hanoman", title = "Hanoman", group = "Acceleration", engine = "engine_exotic", blurb = "Son of the wind, who crossed the sea in one leap. The golden mace rides along.",
                top = 45, accel = 18f, grip = 33f, nitro = 1.05f },
            new() { id = "baphomet", title = "Baphomet", group = "Top speed", engine = "engine_v8", blurb = "Eight open pipes behind a goat skull. Runs hottest on the long straights.",
                top = 48.5f, accel = 14f, grip = 30.5f, nitro = 1.05f },
            new() { id = "anubis", title = "Anubis", group = "Handling", engine = "engine_exotic", blurb = "Guides travellers through the underworld. Knows where every turn leads.",
                top = 45.5f, accel = 15.5f, grip = 36f, nitro = .95f },
            new() { id = "reaper", title = "Grim Reaper", group = "Nitro", engine = "engine_v8", blurb = "Coffin, two lanterns, two scythes and a very large tank. Always on time.",
                top = 46.5f, accel = 15f, grip = 31.5f, nitro = 1.25f }
        };

        public static CarDefinition[] Build() => Specs.Select(BuildRacer).ToArray();

        static Vector3 V(float[] b) => new(-b[0], b[2], -b[1]);

        static (ModelJson json, Transform model, Dictionary<string, Material> mats) Load(string id)
        {
            string dir = $"Assets/Art/Cars/{id}/";
            var json = JsonUtility.FromJson<ModelJson>(File.ReadAllText(dir + id + ".json"));
            return (json, Art.Load<GameObject>(dir + id + ".fbx").transform, json.materials.ToDictionary(m => m.name, m => MakeMaterial(m, dir)));
        }

        static CarDefinition BuildRacer(Spec spec)
        {
            var kart = Load("kart_" + spec.id);
            var character = Load(spec.id);
            var root = new GameObject(spec.id) { layer = 7 };
            var lods = new[] { new List<Renderer>(), new List<Renderer>() };

            Transform Pivot(string name, Transform parent, Vector3 at)
            {
                Transform t = new GameObject(name).transform;
                t.SetParent(parent, false);
                t.localPosition = at;
                return t;
            }

            void Copy((ModelJson, Transform model, Dictionary<string, Material> mats) from, string source, Transform parent, Vector3 offset)
            {
                for (int l = 0; l < 2; l++)
                {
                    Transform src = from.model.Find($"{source}_LOD{l}") ?? throw new Exception($"{from.model.name}: {source}_LOD{l} missing");
                    var go = new GameObject(src.name) { layer = 7 };
                    go.transform.SetParent(parent, false);
                    go.transform.SetLocalPositionAndRotation(offset, src.localRotation);
                    go.transform.localScale = src.localScale;
                    go.AddComponent<MeshFilter>().sharedMesh = src.GetComponent<MeshFilter>().sharedMesh;
                    var r = go.AddComponent<MeshRenderer>();
                    r.sharedMaterials = Art.Remap(src.GetComponent<Renderer>(), n => from.mats[n]);
                    lods[l].Add(r);
                }
            }

            Transform chassis = Pivot("Chassis", root.transform, Vector3.zero);
            Transform body = Pivot("Body", chassis, Vector3.zero);
            Copy(kart, "Body", body, Vector3.zero);
            Transform steering = Pivot("Steering", body, V(kart.json.steer.center));
            Copy(kart, "Steering", steering, Vector3.zero);
            AddDriver(character.model, character.mats, Pivot("Driver", body, Vector3.zero), steering, V(kart.json.steer.normal), lods);

            var rb = root.AddComponent<Rigidbody>();
            rb.mass = 420; rb.linearDamping = 0; rb.angularDamping = .6f; rb.interpolation = RigidbodyInterpolation.Interpolate;

            var car = root.AddComponent<CarController>();
            string[] names = { "FL", "FR", "RL", "RR" };
            Wheel[] wheels = { kart.json.wheels.FL, kart.json.wheels.FR, kart.json.wheels.RL, kart.json.wheels.RR };
            car.wheels = new Transform[4];
            car.wheelRadius = wheels.Select(w => w.radius).ToArray();
            for (int i = 0; i < 4; i++)
            {
                car.wheels[i] = Pivot("Wheel_" + names[i], chassis, V(wheels[i].center));
                Copy(kart, "Wheel_" + names[i], car.wheels[i], Vector3.zero);
            }

            Vector3 a = V(kart.json.min), b = V(kart.json.max), min = Vector3.Min(a, b), max = Vector3.Max(a, b);
            var hull = new GameObject("Hull") { layer = 7 }.AddComponent<BoxCollider>();
            hull.transform.SetParent(root.transform, false);
            hull.center = new Vector3(0, .62f, (min.z + max.z) * .5f);
            hull.size = new Vector3((max.x - min.x) * .92f, .7f, (max.z - min.z) * .96f);
            hull.sharedMaterial = Slick();

            var visuals = root.AddComponent<CarVisuals>();
            visuals.chassis = chassis;
            visuals.body = body;
            visuals.exhausts = kart.json.exhausts.Select(e => Pivot("Exhaust", body, V(e.at))).ToArray();

            var group = root.AddComponent<LODGroup>();
            group.SetLODs(new[] { new LOD(.09f, lods[0].ToArray()), new LOD(.005f, lods[1].ToArray()) });
            group.RecalculateBounds();

            Directory.CreateDirectory("Assets/Prefabs");
            var def = ProjectBuilder.Asset<CarDefinition>($"Assets/Data/{spec.id}.asset");
            car.definition = def;
            def.prefab = PrefabUtility.SaveAsPrefabAsset(root, $"Assets/Prefabs/{spec.id}.prefab");
            foreach (Type t in new[] { typeof(CarVisuals), typeof(CarController), typeof(Rigidbody) }) UnityEngine.Object.DestroyImmediate(root.GetComponent(t));
            UnityEngine.Object.DestroyImmediate(hull.gameObject);
            def.display = PrefabUtility.SaveAsPrefabAsset(root, $"Assets/Prefabs/{spec.id}_display.prefab");
            UnityEngine.Object.DestroyImmediate(root);

            def.id = spec.id; def.displayName = spec.title; def.className = spec.group; def.blurb = spec.blurb;
            def.topSpeed = spec.top; def.acceleration = spec.accel; def.grip = spec.grip; def.nitroPower = spec.nitro;
            def.engineLoop = Art.Load<AudioClip>($"Assets/Audio/{spec.engine}.wav");
            def.paint = kart.mats["kart_" + spec.id];
            def.colors = Colors.Select(c => c.color).ToArray();
            def.colorNames = Colors.Select(c => c.name).ToArray();
            EditorUtility.SetDirty(def);
            return def;
        }

        /// The skinned character with its bones handed to a DriverRig.
        static void AddDriver(Transform model, Dictionary<string, Material> mats, Transform pivot, Transform steering, Vector3 axis, List<Renderer>[] lods)
        {
            GameObject go = UnityEngine.Object.Instantiate(model.gameObject, pivot);
            go.name = "Character";
            UnityEngine.Object.DestroyImmediate(go.GetComponent<Animator>());
            foreach (Transform t in go.GetComponentsInChildren<Transform>()) t.gameObject.layer = 7;
            var rig = pivot.gameObject.AddComponent<DriverRig>();
            rig.wheel = steering;
            rig.wheelAxis = axis;
            foreach (var skin in go.GetComponentsInChildren<SkinnedMeshRenderer>())
            {
                skin.sharedMaterials = Art.Remap(skin, n => mats[n]);
                Bounds b = skin.localBounds;
                b.Expand(b.size.magnitude * .5f);            // room for raised arms
                skin.localBounds = b;
                bool near = skin.name.EndsWith("LOD0");
                if (near) rig.face = skin;
                lods[near ? 0 : 1].Add(skin);
            }
            Transform[] all = go.GetComponentsInChildren<Transform>();
            rig.id = model.name;
            rig.bones = Enum.GetNames(typeof(DriverRig.Part)).Select(n => all.FirstOrDefault(t => t.name == n)).ToArray();
        }

        static PhysicsMaterial Slick()
        {
            const string path = "Assets/Data/Slick.physicMaterial";
            var m = AssetDatabase.LoadAssetAtPath<PhysicsMaterial>(path);
            if (!m)
            {
                m = new PhysicsMaterial("Slick") { dynamicFriction = .05f, staticFriction = .05f, bounciness = .1f, frictionCombine = PhysicsMaterialCombine.Minimum };
                AssetDatabase.CreateAsset(m, path);
            }
            return m;
        }

        /// The kart uses the recolouring paint shader, characters plain Lit. Characters with jewellery or armour bring a metal map.
        static Material MakeMaterial(Mat j, string dir)
        {
            Texture2D T(string file) => string.IsNullOrEmpty(file) ? null : Art.Load<Texture2D>(dir + file);
            bool kart = j.name.StartsWith("kart_"), metal = !string.IsNullOrEmpty(j.maps.metallicRoughness);
            return Art.Mat(j.name, kart ? "TR/CarPaint" : "Universal Render Pipeline/Lit", m =>
            {
                m.SetTexture("_BaseMap", T(j.maps.baseColor));
                m.SetTexture("_BumpMap", T(j.maps.normal));
                if (metal) m.SetTexture("_MetallicGlossMap", T(j.maps.metallicRoughness));
                if (kart)
                {
                    m.SetColor("_Paint", Colors[0].color);
                    m.SetFloat("_Emission", 0);
                    return;
                }
                m.SetColor("_BaseColor", new Color(.86f, .86f, .86f));   // the scans are bright: keeps fur from clipping
                m.SetFloat("_Metallic", 0);
                m.SetFloat("_Smoothness", metal ? .8f : .34f);          // with a map this scales the map
            });
        }
    }
}

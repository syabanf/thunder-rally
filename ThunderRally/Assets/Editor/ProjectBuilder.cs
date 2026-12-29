using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Rendering.Universal;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;

namespace TR.EditorTools
{
    /// Rebuilds every generated asset and scene from the exported art. Safe to run again at any time.
    public static class ProjectBuilder
    {
        [MenuItem("Thunder Rally/Rebuild Everything")]
        public static void All()
        {
            Directory.CreateDirectory("Assets/Data");
            Settings();
            Catalog();
            foreach (TrackSpec t in TrackSpec.All) RaceSceneBuilder.Build(t);
            GarageBuilder.Build();
            WebBuild.Scenes();
        }

        public static T Asset<T>(string path) where T : ScriptableObject
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            var a = AssetDatabase.LoadAssetAtPath<T>(path);
            if (a) return a;
            a = ScriptableObject.CreateInstance<T>();
            AssetDatabase.CreateAsset(a, path);
            return a;
        }

        public static void Settings()
        {
            var tags = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/TagManager.asset")[0]);
            SerializedProperty layers = tags.FindProperty("layers");
            layers.GetArrayElementAtIndex(6).stringValue = "Ground";
            layers.GetArrayElementAtIndex(7).stringValue = "Car";
            tags.ApplyModifiedPropertiesWithoutUndo();

            var urp = Art.Load<UniversalRenderPipelineAsset>("Assets/Settings/PC_RPAsset.asset");
            urp.supportsHDR = true;
            urp.msaaSampleCount = 4;
            urp.shadowDistance = 120;
            urp.shadowCascadeCount = 2;
            urp.cascade2Split = .22f;
            urp.supportsCameraDepthTexture = false;
            urp.supportsCameraOpaqueTexture = false;
            urp.colorGradingMode = ColorGradingMode.HighDynamicRange;
            urp.colorGradingLutSize = 32;
            var so = new SerializedObject(urp);
            so.FindProperty("m_MainLightShadowmapResolution").intValue = 2048;
            so.FindProperty("m_AdditionalLightShadowsSupported").boolValue = false;
            so.FindProperty("m_SoftShadowsSupported").boolValue = true;
            so.FindProperty("m_AdditionalLightsPerObjectLimit").intValue = 6;
            so.FindProperty("m_ReflectionProbeBoxProjection").boolValue = true;
            so.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(urp);

            Renderers(urp);

            // Browsers use the PC tier. The project template ships it to desktop players only.
            int pc = System.Array.IndexOf(QualitySettings.names, "PC"), mobile = System.Array.IndexOf(QualitySettings.names, "Mobile");
            if (!QualitySettings.TryIncludePlatformAt("WebGL", pc, out System.Exception refused) || !QualitySettings.TryExcludePlatformAt("WebGL", mobile, out refused)) throw refused;
            var quality = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/QualitySettings.asset")[0]);
            SerializedProperty perPlatform = quality.FindProperty("m_PerPlatformDefaultQuality");
            for (int i = 0; i < perPlatform.arraySize; i++)
            {
                SerializedProperty p = perPlatform.GetArrayElementAtIndex(i);
                if (p.FindPropertyRelative("first").stringValue == "WebGL") p.FindPropertyRelative("second").intValue = pc;
            }
            SerializedProperty tier = quality.FindProperty("m_QualitySettings").GetArrayElementAtIndex(pc);
            tier.FindPropertyRelative("lodBias").floatValue = 1;
            tier.FindPropertyRelative("vSyncCount").intValue = 1;
            quality.ApplyModifiedPropertiesWithoutUndo();
            QualitySettings.SetQualityLevel(pc);

            Physics.gravity = new Vector3(0, -14f, 0);
            AssetDatabase.SaveAssets();
        }

        /// The plain renderer has no features. The full one adds ambient occlusion and the lens pass, for HIGH graphics.
        static void Renderers(UniversalRenderPipelineAsset urp)
        {
            const string full = "Assets/Settings/Full_Renderer.asset";
            var plain = Art.Load<UniversalRendererData>("Assets/Settings/PC_Renderer.asset");
            plain.renderingMode = RenderingMode.Forward;
            foreach (ScriptableRendererFeature f in plain.rendererFeatures) f.SetActive(false);
            EditorUtility.SetDirty(plain);
            AssetDatabase.SaveAssets();

            if (!File.Exists(full)) AssetDatabase.CopyAsset(AssetDatabase.GetAssetPath(plain), full);
            var rich = Art.Load<UniversalRendererData>(full);
            ScriptableRendererFeature occlusion = rich.rendererFeatures.First(f => f.GetType().Name == "ScreenSpaceAmbientOcclusion");
            occlusion.SetActive(true);
            var ao = new SerializedObject(occlusion);
            void Set(string field, float v)
            {
                SerializedProperty p = ao.FindProperty("m_Settings." + field);
                if (p.propertyType == SerializedPropertyType.Float) p.floatValue = v; else if (p.propertyType == SerializedPropertyType.Boolean) p.boolValue = v > 0; else p.intValue = (int)v;
            }
            Set("Downsample", 1); Set("Source", 0); Set("NormalSamples", 0); Set("Samples", 2); Set("BlurQuality", 1); Set("AOMethod", 1);
            Set("Radius", .55f); Set("Intensity", 1.6f); Set("DirectLightingStrength", .2f); Set("Falloff", 60);
            ao.ApplyModifiedPropertiesWithoutUndo();

            var lens = rich.rendererFeatures.OfType<FullScreenPassRendererFeature>().FirstOrDefault();
            if (!lens)
            {
                lens = ScriptableObject.CreateInstance<FullScreenPassRendererFeature>();
                lens.name = "Lens";
                AssetDatabase.AddObjectToAsset(lens, rich);
                rich.rendererFeatures.Add(lens);
            }
            lens.injectionPoint = FullScreenPassRendererFeature.InjectionPoint.BeforeRenderingPostProcessing;
            lens.fetchColorBuffer = true;
            lens.requirements = ScriptableRenderPassInput.None;
            lens.passMaterial = Art.Mat("Lens", "TR/Lens", _ => { });
            EditorUtility.SetDirty(rich);

            var so = new SerializedObject(urp);
            SerializedProperty list = so.FindProperty("m_RendererDataList");
            list.arraySize = 2;
            list.GetArrayElementAtIndex(QualityGuard.Plain).objectReferenceValue = plain;
            list.GetArrayElementAtIndex(QualityGuard.Full).objectReferenceValue = rich;
            so.ApplyModifiedPropertiesWithoutUndo();
        }

        public static GameCatalog Catalog()
        {
            Directory.CreateDirectory("Assets/Data");
            var cat = Asset<GameCatalog>("Assets/Resources/GameCatalog.asset");
            Art.Effects(cat);
            cat.cars = CarBuilder.Build();
            cat.tracks = TrackSpec.All.Select(t => t.Definition()).ToArray();
            cat.itemBox = PropPrefab("Assets/Art/Track/Props/props.fbx", "ItemBox", s => Art.Track(s, null));
            cat.rocket = PropPrefab("Assets/Art/Items/items.fbx", "Rocket", ItemMaterial);
            cat.nut = PropPrefab("Assets/Art/Items/items.fbx", "Nut", ItemMaterial);
            AudioClip A(string n) => Art.Load<AudioClip>($"Assets/Audio/{n}.wav");
            cat.musicMenu = A("music_menu"); cat.musicRace = A("music_race"); cat.skidLoop = A("skid"); cat.nitroLoop = A("nitro");
            cat.windLoop = A("wind"); cat.crowdLoop = A("crowd"); cat.twisterLoop = A("twister"); cat.impact = A("impact");
            cat.beepLow = A("beep_low"); cat.beepGo = A("beep_go"); cat.uiMove = A("ui_move"); cat.uiSelect = A("ui_select");
            cat.pickup = A("pickup"); cat.shockwave = A("shockwave"); cat.whoosh = A("whoosh");
            EditorUtility.SetDirty(cat);
            AssetDatabase.SaveAssets();
            return cat;
        }

        static Material ItemMaterial(string slot) => slot switch
        {
            "ItemGold" => Art.Lit(slot, new Color(1f, .62f, .08f), .75f, .78f, m => Art.Emit(m, new Color(.5f, .24f, .01f))),
            "ItemRed" => Art.Lit(slot, new Color(.85f, .03f, .03f), .1f, .8f),
            "ItemWhite" => Art.Lit(slot, new Color(.92f, .92f, .9f), 0, .7f),
            _ => Art.Lit(slot, new Color(.03f, .03f, .035f), .5f, .6f)
        };

        static GameObject PropPrefab(string file, string name, System.Func<string, Material> rule)
        {
            Transform model = Art.Load<GameObject>(file).transform.Find(name) ?? throw new System.Exception($"{file}: {name} missing");
            var go = new GameObject(name + "Visual");
            SceneKit.Copy(model, go.transform, rule).transform.localPosition = Vector3.zero;
            GameObject prefab = PrefabUtility.SaveAsPrefabAsset(go, $"Assets/Prefabs/{name}Visual.prefab");
            Object.DestroyImmediate(go);
            return prefab;
        }
    }

    /// Pieces shared by the garage and race scenes.
    public static class SceneKit
    {
        public static GameObject Copy(Transform src, Transform parent, System.Func<string, Material> rule)
        {
            var go = new GameObject(src.name);
            go.transform.SetParent(parent, false);
            go.transform.SetLocalPositionAndRotation(src.localPosition, src.localRotation);
            go.transform.localScale = src.localScale;
            go.AddComponent<MeshFilter>().sharedMesh = src.GetComponent<MeshFilter>().sharedMesh;
            go.AddComponent<MeshRenderer>().sharedMaterials = Art.Remap(src.GetComponent<Renderer>(), rule);
            return go;
        }

        public static Camera Camera(float far)
        {
            var go = new GameObject("Main Camera") { tag = "MainCamera" };
            var cam = go.AddComponent<Camera>();
            cam.nearClipPlane = .15f;
            cam.farClipPlane = far;
            cam.allowHDR = true;
            go.AddComponent<AudioListener>();
            var extra = go.AddComponent<UniversalAdditionalCameraData>();
            extra.renderPostProcessing = true;
            extra.antialiasing = AntialiasingMode.None;
            return cam;
        }

        public static Volume Post(string name, float exposure, float bloom, float contrast, float saturation, Color filter, Color? shadows = null, Color? highlights = null, float warmth = 0)
        {
            string path = $"Assets/Data/{name}_Post.asset";
            AssetDatabase.DeleteAsset(path);
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(profile, path);
            T Add<T>() where T : VolumeComponent
            {
                var c = profile.Add<T>(true);
                c.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                AssetDatabase.AddObjectToAsset(c, profile);
                return c;
            }
            Add<Tonemapping>().mode.value = TonemappingMode.ACES;
            var b = Add<Bloom>();
            b.threshold.value = 1.05f; b.intensity.value = bloom; b.scatter.value = .62f; b.highQualityFiltering.value = false;
            var c = Add<ColorAdjustments>();
            c.postExposure.value = exposure; c.contrast.value = contrast; c.saturation.value = saturation; c.colorFilter.value = filter;
            Add<WhiteBalance>().temperature.value = warmth;
            var tones = Add<ShadowsMidtonesHighlights>();
            Vector4 Tint(Color? c) { Color k = c ?? Color.white; return new Vector4(k.r, k.g, k.b, 0); }
            tones.shadows.value = Tint(shadows); tones.highlights.value = Tint(highlights);
            var v = Add<Vignette>();
            v.intensity.value = .26f; v.smoothness.value = .45f;
            Add<ChromaticAberration>().intensity.value = 0;
            Add<LensDistortion>().intensity.value = 0;
            EditorUtility.SetDirty(profile);

            var volume = new GameObject("Post").AddComponent<Volume>();
            volume.isGlobal = true;
            volume.sharedProfile = profile;
            return volume;
        }

        public static T Ui<T>() where T : MonoBehaviour
        {
            var panel = ProjectBuilder.Asset<PanelSettings>("Assets/UI/Panel.asset");
            panel.themeStyleSheet = Art.Load<ThemeStyleSheet>("Assets/UI/Theme.tss");
            panel.scaleMode = PanelScaleMode.ScaleWithScreenSize;
            panel.referenceResolution = new Vector2Int(1920, 1080);
            panel.screenMatchMode = PanelScreenMatchMode.Expand;   // narrow windows shrink the UI, never crop it
            EditorUtility.SetDirty(panel);
            var go = new GameObject("UI");
            go.AddComponent<UIDocument>().panelSettings = panel;
            return go.AddComponent<T>();
        }

        public static void Save(string scene)
        {
            var active = EditorSceneManager.GetActiveScene();
            EditorSceneManager.SaveScene(active, $"Assets/Scenes/{scene}.unity");
            AssetDatabase.SaveAssets();
        }
    }
}

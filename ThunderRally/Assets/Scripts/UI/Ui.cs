using System;
using UnityEngine;
using UnityEngine.UIElements;

namespace TR
{
    /// Small helpers for building the interface in code.
    public static class Ui
    {
        public static void AddClasses(VisualElement e, string classes)
        {
            if (string.IsNullOrEmpty(classes)) return;
            foreach (string c in classes.Split(' ')) e.AddToClassList(c);
        }

        public static T Add<T>(VisualElement parent, T child, string classes = null) where T : VisualElement
        {
            AddClasses(child, classes);
            parent.Add(child);
            return child;
        }

        public static VisualElement Box(VisualElement parent, string classes) => Add(parent, new VisualElement { pickingMode = PickingMode.Ignore }, classes);
        public static Slant Slant(VisualElement parent, string classes) => Add(parent, new Slant { pickingMode = PickingMode.Ignore }, classes);
        public static Label Text(VisualElement parent, string text, string classes) => Add(parent, new Label(text) { pickingMode = PickingMode.Ignore }, classes);

        public static Slant Button(VisualElement parent, string text, string classes, Action click)
        {
            var b = Add(parent, new Slant { focusable = true }, "btn " + classes);
            Text(b, text, "btn-label");
            b.RegisterCallback<ClickEvent>(_ => { AudioHub.Play(GameCatalog.Get.uiSelect, .6f); click(); });
            b.RegisterCallback<PointerEnterEvent>(_ => AudioHub.Play(GameCatalog.Get.uiMove, .35f));
            return b;
        }

        public static void Click(VisualElement e)
        {
            using var c = ClickEvent.GetPooled();
            c.target = e;
            e.SendEvent(c);
        }

        /// Row of choices where exactly one is active.
        public static void Choice(VisualElement parent, string label, string[] options, int selected, Action<int> changed)
        {
            VisualElement row = Box(parent, "choice");
            Text(row, label, "choice-label");
            VisualElement set = Box(row, "choice-set");
            var items = new Slant[options.Length];
            for (int i = 0; i < options.Length; i++)
            {
                int index = i;
                items[i] = Button(set, options[i], "small", () =>
                {
                    for (int k = 0; k < items.Length; k++) items[k].EnableInClassList("on", k == index);
                    changed(index);
                });
                items[i].EnableInClassList("on", i == selected);
            }
        }

        public static TextField Field(VisualElement parent, string label, string value, int max)
        {
            VisualElement row = Box(parent, "choice");
            Text(row, label, "choice-label");
            return Add(row, new TextField { value = value, maxLength = max, selectAllOnFocus = true }, "field");
        }

        public static void SettingsPanel(VisualElement parent)
        {
            string[] levels = { "OFF", "25", "50", "75", "100" };
            Choice(parent, "Music", levels, Mathf.RoundToInt(GameSession.MusicVolume * 4), i => GameSession.MusicVolume = i / 4f);
            Choice(parent, "Effects", levels, Mathf.RoundToInt(GameSession.SfxVolume * 4), i => GameSession.SfxVolume = i / 4f);
            Choice(parent, "Graphics", new[] { "FAST", "HIGH" }, GameSession.HighQuality ? 1 : 0, i => { GameSession.HighQuality = i == 1; QualityGuard.Apply(); });
        }

        static readonly (string, string)[] Keys =
        {
            ("Accelerate", "W / Up"), ("Brake, reverse", "S / Down"), ("Steer", "A D / Left Right"), ("Hop, hold to slide", "Space"), ("Nitro", "Shift"),
            ("Use power-up", "E / Enter"), ("Change camera", "C"), ("Look back", "Q"), ("Reset kart", "R"), ("Pause", "Esc / P")
        };

        static readonly (string, string)[] TouchKeys =
        {
            ("Steer", "Slide left thumb"), ("Accelerate", "Automatic"), ("Hop, hold to slide", "DRIFT"), ("Nitro", "NITRO"), ("Use power-up", "Item button"),
            ("Brake, reverse", "BRAKE"), ("Launch boost", "Hold NITRO at GO"), ("Reset kart", "Pause menu")
        };

        /// Sets the base style, with larger text and a layout of its own on phones.
        public static void Adapt(UIDocument page)
        {
            page.rootVisualElement.AddToClassList("root");
            if (!TouchControls.Phone) return;
            page.rootVisualElement.AddToClassList("phone");
            page.panelSettings.referenceResolution = new Vector2Int(1140, 640);
        }

        public static void ControlsPanel(VisualElement parent)
        {
            VisualElement grid = Box(parent, "keys");
            foreach (var (action, key) in TouchControls.Active ? TouchKeys : Keys)
            {
                VisualElement row = Box(grid, "key-row");
                Text(row, action, "key-action");
                Text(row, key, "key-name");
            }
            if (!TouchControls.Active) Text(parent, "Gamepad: triggers for throttle and brake, A nitro, RB hop and slide, X power-up, Y reset.", "note");
            if (PhonePad.Code != "") Text(parent, "Phone as controller: " + PhonePad.Invite, "note");
            Text(parent, "Slide through a corner and watch the sparks: blue, orange, pink. Let go of the button for a turbo. Gold nuts raise your top speed.", "note");
        }

        public static void LoadScene(VisualElement root, string scene, string title)
        {
            VisualElement cover = Box(root, "loading");
            Text(cover, title, "loading-title");
            Label status = Text(cover, "LOADING", "loading-sub");
            VisualElement bar = Box(Box(cover, "loading-track"), "loading-fill");
            Time.timeScale = 1;
            root.schedule.Execute(async () =>
            {
                try { await TrackFiles.Load(scene, p => bar.style.width = Length.Percent(p * 100)); }
                catch (Exception e)
                {
                    Debug.LogWarning($"{scene}: {e.Message}");
                    status.text = "THE TRACK DID NOT DOWNLOAD. CHECK YOUR CONNECTION AND TRY AGAIN.";
                    Button(cover, "BACK TO GARAGE", "primary", () => LoadScene(root, "Garage", "GARAGE"));
                }
            }).StartingIn(120);
        }
    }
}

using System;
using System.Collections.Generic;
#if UNITY_WEBGL && !UNITY_EDITOR
using System.Runtime.InteropServices;
#endif
using UnityEngine;
using UnityEngine.Scripting;
using UnityEngine.UIElements;

namespace TR
{
    /// A phone as the controller of this screen, paired by code through the server. In a race it steers.
    /// Everywhere else it shows the buttons that are on the screen. Phone.jslib holds the socket, controller.html is the phone's page.
    public class PhonePad : MonoBehaviour
    {
        const int Drift = 1, Nitro = 2, UseItem = 4, Brake = 8;

        [Serializable] class Message { public string t, code, address; public bool on; public float x; public int b, i, n; }
        [Serializable] class Choice { public string text; public int i; public bool on, main; }
        [Serializable] class Row { public string label; public List<Choice> items = new(); }
        [Serializable] class Page { public string t = "ui", title = "", item = ""; public int n; public bool drive; public List<Row> rows = new(); }

        public static bool Linked { get; private set; }
        public static bool Pressing => held != 0;

        static string code = "", address = "";
        static float steer;
        static int held, tapped;

        readonly List<VisualElement> buttons = new();
        UIDocument document;
        string shown = "";
        int version;
        float nextLook;

        /// How to connect, or nothing while there is no server to pair through.
        public static string Invite => code == "" ? "" : $"open {address} on your phone and type {code}.";
        public static string Code => code;
        /// The address a phone's camera opens to pair at once.
        public static string Link => $"{(Application.absoluteURL.StartsWith("https") ? "https" : "http")}://{address}/?code={code}";

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Boot()
        {
            if (Application.isMobilePlatform) return;
            code = address = "";
            Linked = false;
            DontDestroyOnLoad(new GameObject("PhonePad", typeof(PhonePad)));
            PhoneOpen();
        }

        /// The phone's controls. A tap shorter than a frame still counts once.
        public static CarInput Read()
        {
            int keys = held | tapped;
            var input = new CarInput { steer = steer, drift = (keys & Drift) != 0, nitro = (keys & Nitro) != 0, brake = (keys & Brake) != 0 ? 1 : 0, useItem = (tapped & UseItem) != 0 };
            tapped = 0;
            return input;
        }

        /// Called from Phone.jslib with every message.
        [Preserve]
        public void Receive(string text)
        {
            var m = JsonUtility.FromJson<Message>(text);
            switch (m.t)
            {
                case "code": code = m.code; address = m.address; if (code == "") Pair(false); break;
                case "phone": Pair(m.on); break;
                case "pad": tapped |= m.b & ~held; held = m.b; steer = m.x; break;
                case "pick" when m.n == version: Pick(m.i); break;
            }
        }

        void Pair(bool on)
        {
            if (Linked && !on && RaceManager.Instance) RaceManager.Instance.SetPaused(true);
            Linked = on;
            steer = held = tapped = 0;
            shown = "";
        }

        void Pick(int i)
        {
            if (i < buttons.Count) Ui.Click(buttons[i]);
            else if (RaceManager.Instance) RaceManager.Instance.SetPaused(true);       // the driving page has one button
        }

        void Update()
        {
            if (!Linked || Time.unscaledTime < nextLook) return;
            nextLook = Time.unscaledTime + .15f;
            if (!document) document = FindAnyObjectByType<UIDocument>();
            if (!document) return;
            Page page = Describe(document.rootVisualElement);
            page.n = version;
            string text = JsonUtility.ToJson(page);
            if (text == shown) return;
            page.n = ++version;
            shown = JsonUtility.ToJson(page);
            PhoneSend(shown);
        }

        Page Describe(VisualElement root)
        {
            var page = new Page();
            buttons.Clear();
            VisualElement front = root.Q(className: "loading") ?? root.Q(className: "overlay") ?? root;
            VisualElement parent = null;
            front.Query().Where(e => e.ClassListContains("btn") || e.ClassListContains("card") || e.ClassListContains("swatch")).ForEach(e =>
            {
                if (InHud(e)) return;
                if (e.parent != parent) page.rows.Add(new Row { label = e.parent.ClassListContains("choice-set") ? e.parent.parent.Q<Label>(className: "choice-label").text : "" });
                parent = e.parent;
                page.rows[^1].items.Add(new Choice
                {
                    text = e.ClassListContains("swatch") ? "#" + ColorUtility.ToHtmlStringRGB(e.style.backgroundColor.value) : e.Q<Label>().text,
                    i = buttons.Count, on = e.ClassListContains("on"), main = e.ClassListContains("primary")
                });
                buttons.Add(e);
            });
            RaceManager race = RaceManager.Instance;
            page.drive = race && buttons.Count == 0;
            page.title = (front.Q<Label>(className: "car-name") ?? front.Q<Label>(className: "header-label"))?.text ?? (race ? "" : "THUNDER RALLY");
            if (page.drive && race.Player?.items is { Current: not Item.None } items) page.item = HudUI.ItemStyle[items.Current].name;
            return page;
        }

        static bool InHud(VisualElement e)
        {
            for (; e != null; e = e.parent) if (e.ClassListContains("hud")) return true;
            return false;
        }

#if UNITY_WEBGL && !UNITY_EDITOR
        [DllImport("__Internal")] static extern void PhoneOpen();
        [DllImport("__Internal")] static extern void PhoneSend(string text);
#else
        static void PhoneOpen() { }
        static void PhoneSend(string text) { }
#endif
    }
}

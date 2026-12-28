using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace TR
{
    /// On-screen driving for phones and tablets. The left thumb steers from wherever it lands, the right thumb has the buttons, the throttle is automatic.
    public class TouchControls : VisualElement
    {
        const float Travel = 105, Margin = 14;       // panel units: thumb travel for full lock, extra reach around each button

        /// True while touch is the last thing the player used.
        public static bool Active { get; private set; } = Application.isMobilePlatform;
        public static bool Phone => Application.isMobilePlatform && Mathf.Min(Screen.width, Screen.height) < 800;
        public static CarInput Held { get; private set; }

        readonly VisualElement pad, knob, drift, nitro, item, brake;
        readonly Label itemName;

        public TouchControls()
        {
            pickingMode = PickingMode.Ignore;
            AddToClassList("touch-controls");
            pad = Ui.Box(this, "steer-pad");
            knob = Ui.Box(pad, "steer-knob");
            drift = Key("DRIFT", "key-drift", out _);
            nitro = Key("NITRO", "key-nitro", out _);
            item = Key("", "key-item", out itemName);
            brake = Key("BRAKE", "key-brake", out _);
        }

        VisualElement Key(string text, string classes, out Label label)
        {
            VisualElement key = Ui.Box(this, "touch-key " + classes);
            label = Ui.Text(key, text, "touch-label");
            return key;
        }

        /// Follows the device in use. Call once per frame.
        public static void Detect()
        {
            Gamepad g = Gamepad.current;
            if (Touchscreen.current?.press.isPressed == true) Active = true;
            else if (Keyboard.current?.anyKey.wasPressedThisFrame == true || g != null && (g.rightTrigger.isPressed || g.buttonSouth.isPressed)) Active = false;
        }

        public void ShowItem(string text, Color color, bool ready)
        {
            itemName.text = text;
            itemName.style.color = color;
            item.EnableInClassList("ready", ready);
        }

        public void Read(bool driving)
        {
            CarInput i = default;
            Vector2? thumb = null;
            if (driving && Touchscreen.current != null)
                foreach (var t in Touchscreen.current.touches)
                {
                    if (!t.press.isPressed) continue;
                    Vector2 from = ToPanel(t.startPosition.ReadValue()), at = ToPanel(t.position.ReadValue());
                    if (from.x < layout.width * .45f)
                    {
                        if (from.y < layout.height * .3f) continue;
                        float x = Mathf.Clamp((at.x - from.x) / Travel, -1, 1);
                        i.steer = Mathf.Sign(x) * Mathf.Pow(Mathf.Abs(x), 1.3f);
                        thumb = from;
                        knob.style.translate = new Translate(x * Travel * .6f, 0);
                        continue;
                    }
                    i.drift |= Hit(drift, at);
                    i.nitro |= Hit(nitro, at);
                    if (Hit(brake, at)) i.brake = 1;
                    i.useItem |= t.press.wasPressedThisFrame && Hit(item, at);
                }
            Held = i;

            pad.EnableInClassList("held", thumb.HasValue);
            if (thumb is { } p) pad.style.translate = new Translate(p.x - pad.layout.center.x, p.y - pad.layout.center.y);
            else pad.style.translate = knob.style.translate = new Translate(0, 0);
            drift.EnableInClassList("held", i.drift);
            nitro.EnableInClassList("held", i.nitro);
            brake.EnableInClassList("held", i.brake > 0);
        }

        Vector2 ToPanel(Vector2 screen) => RuntimePanelUtils.ScreenToPanel(panel, new Vector2(screen.x, Screen.height - screen.y));

        static bool Hit(VisualElement key, Vector2 at) => Vector2.Distance(key.worldBound.center, at) < key.worldBound.width * .5f + Margin;
    }
}

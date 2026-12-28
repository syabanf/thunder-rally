using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace TR
{
    [RequireComponent(typeof(UIDocument))]
    public class HudUI : MonoBehaviour
    {
        public static readonly Dictionary<Item, (string name, Color color)> ItemStyle = new()
        {
            { Item.None, ("NO ITEM", new Color(1, 1, 1, .25f)) },
            { Item.Turbo, ("TURBO", new Color(1f, .45f, .1f)) },
            { Item.Twister, ("TWISTER", new Color(.72f, .8f, .95f)) },
            { Item.Oil, ("OIL SLICK", new Color(.66f, .5f, .9f)) },
            { Item.Shield, ("SHIELD", new Color(.25f, .85f, 1f)) },
            { Item.Rocket, ("ROCKET", new Color(1f, .3f, .22f)) },
            { Item.Shockwave, ("SHOCKWAVE", new Color(.35f, .55f, 1f)) }
        };

        RaceManager race;
        VisualElement root, hud, messages, overlay;
        Label place, lap, time, best, speed, gear, item, count, draft, slide, nuts, wrong;
        Slant itemBox;
        Gauge gauge;
        Minimap map;
        TouchControls touch;
        readonly List<(Slant row, Label pos, Label name, Label gap)> board = new();
        float wrongTime, nextBoard;

        void Start()
        {
            race = RaceManager.Instance;
            root = GetComponent<UIDocument>().rootVisualElement;
            Ui.Adapt(GetComponent<UIDocument>());
            if (Net.InRoom && !Net.Racing) { Leave("Garage", "ROOM"); return; }      // the host went back while this scene loaded
            BuildHud();
            race.Message += Message;
            race.Count += ShowCount;
            race.Finished += () => root.schedule.Execute(Results).StartingIn(2200);
            race.PauseChanged += Pause;
            Net.BackToLobby += ToLobby;
            Net.Failed += ConnectionLost;
        }

        void OnDestroy()
        {
            Net.BackToLobby -= ToLobby;
            Net.Failed -= ConnectionLost;
        }

        void ToLobby() => Leave("Garage", "ROOM");

        void ConnectionLost(string why)
        {
            hud.AddToClassList("hidden");
            Ui.Text(Overlay("DISCONNECTED"), why, "note");
            Ui.Button(Ui.Box(overlay, "footer"), "GARAGE", "primary", Quit);
        }

        void Quit()
        {
            Net.Leave();
            Leave("Garage", "GARAGE");
        }

        void BuildHud()
        {
            hud = Ui.Box(root, "hud hidden");
            VisualElement topLeft = Ui.Box(hud, "top-left");
            VisualElement pos = Ui.Box(topLeft, "place-row");
            place = Ui.Text(pos, "1", "place");
            Ui.Text(pos, "/" + race.Racers.Count, "place-of");
            VisualElement standing = Ui.Box(topLeft, "board");
            for (int i = 0; i < race.Racers.Count; i++)
            {
                Slant r = Ui.Slant(standing, "board-row");
                board.Add((r, Ui.Text(r, (i + 1).ToString(), "board-pos"), Ui.Text(r, "", "board-name"), Ui.Text(r, "", "board-gap")));
            }

            VisualElement topRight = Ui.Box(hud, "top-right");
            lap = Ui.Text(topRight, "", "lap");
            time = Ui.Text(topRight, "", "time");
            best = Ui.Text(topRight, "", "best");
            map = Ui.Add(hud, new Minimap(race.path.Points), "hud-map");

            VisualElement cluster = Ui.Box(hud, "cluster");
            gauge = Ui.Add(cluster, new Gauge());
            VisualElement read = Ui.Box(cluster, "readout");
            speed = Ui.Text(read, "0", "speed");
            Ui.Text(read, "KM/H", "unit");
            gear = Ui.Text(cluster, "1", "gear");

            itemBox = Ui.Slant(hud, "item");
            Ui.Text(itemBox, "E", "item-key");
            item = Ui.Text(itemBox, "", "item-name");

            nuts = Ui.Text(hud, "", "nuts");
            draft = Ui.Text(hud, "SLIPSTREAM", "draft");
            slide = Ui.Text(hud, "", "drift");
            wrong = Ui.Text(hud, "WRONG WAY", "wrong");
            messages = Ui.Box(hud, "messages");
            count = Ui.Text(root, "", "count");

            touch = Ui.Add(hud, new TouchControls());
            VisualElement tools = Ui.Box(touch, "touch-tools");
            Ui.Button(tools, "VIEW", "small", race.chase.NextView);
            Ui.Button(tools, "II", "small", () => race.SetPaused(true));
        }

        void ShowCount(int n)
        {
            hud.RemoveFromClassList("hidden");
            count.text = n == 0 ? "GO!" : n.ToString();
            count.EnableInClassList("go", n == 0);
            count.RemoveFromClassList("pop");
            count.schedule.Execute(() => count.AddToClassList("pop")).StartingIn(20);
            if (n == 0) count.schedule.Execute(() => count.text = "").StartingIn(900);
        }

        void Message(string text, Color color)
        {
            Label l = Ui.Text(messages, text, "message in");
            l.style.color = color;
            l.schedule.Execute(() => l.RemoveFromClassList("in")).StartingIn(20);
            l.schedule.Execute(() => l.AddToClassList("out")).StartingIn(1700);
            l.schedule.Execute(l.RemoveFromHierarchy).StartingIn(2100);
            while (messages.childCount > 3) messages.RemoveAt(0);
        }

        void Update()
        {
            bool pause = Keyboard.current?.escapeKey.wasPressedThisFrame == true || Keyboard.current?.pKey.wasPressedThisFrame == true || Gamepad.current?.startButton.wasPressedThisFrame == true;
            if (pause) race.SetPaused(!race.Paused);
            TouchControls.Detect();
            root.EnableInClassList("touch", TouchControls.Active);
            if (TouchControls.Active && Screen.height > Screen.width) race.SetPaused(true);      // the page asks to turn the phone
            touch?.Read(!race.Paused);
            if (race.State == RaceState.Intro) return;

            Racer me = race.Player;
            CarController car = me.car;
            place.text = me.place.ToString();
            lap.text = $"LAP {Mathf.Clamp(me.lap, 1, race.Laps)}/{race.Laps}";
            time.text = GameSession.FormatTime(race.RaceTime);
            best.text = "BEST LAP  " + GameSession.FormatTime(GameSession.BestLap(race.track));
            speed.text = Mathf.RoundToInt(Mathf.Abs(car.Speed) * 3.6f).ToString();
            gear.text = car.Reversing ? "R" : car.Gear.ToString();
            gauge.Set(car.Rpm01, car.Nitro, car.NitroActive);
            map.Refresh(race.Racers);

            var (label, color) = ItemStyle[me.items.Current];
            item.text = label;
            item.style.color = color;
            itemBox.EnableInClassList("ready", me.items.Current != Item.None);
            touch.ShowItem(label, color, me.items.Current != Item.None);

            draft.style.opacity = Mathf.Clamp01(car.slipstream * 2 - .2f);
            nuts.text = $"NUTS  {car.Nuts}/{CarController.MaxNuts}";
            int stage = car.SlideStage;
            slide.text = stage switch { 0 => "", 1 => "TURBO 1", 2 => "TURBO 2", _ => "TURBO 3  RELEASE!" };
            slide.style.color = CarVisuals.StageColors[stage];
            bool backwards = race.State == RaceState.Racing && Vector3.Dot(car.Velocity, race.path.Sample(car.LapDistance).fwd) < -4f;
            wrongTime = backwards ? wrongTime + Time.deltaTime : 0;
            wrong.style.display = wrongTime > 1f && Mathf.Repeat(Time.time, .6f) < .4f ? DisplayStyle.Flex : DisplayStyle.None;

            if (Time.time < nextBoard) return;
            nextBoard = Time.time + .2f;
            for (int i = 0; i < board.Count; i++)
            {
                Racer r = race.Order[i];
                board[i].name.text = r.name.ToUpperInvariant();
                board[i].gap.text = r.isPlayer ? "" : $"{(r.Progress - me.Progress) / Mathf.Max(car.Speed, 25f):+0.0;-0.0}";
                board[i].row.EnableInClassList("me", r.isPlayer);
            }
        }

        VisualElement Overlay(string title)
        {
            overlay?.RemoveFromHierarchy();
            overlay = Ui.Box(root, "overlay");
            Ui.Text(Ui.Slant(overlay, "header"), title, "header-label");
            return Ui.Box(overlay, "panel");
        }

        void Leave(string scene, string title) => Ui.LoadScene(root, scene, title);
        string TrackTitle => race.track.displayName.ToUpperInvariant();

        void Pause(bool on)
        {
            hud.EnableInClassList("hidden", on);
            if (!on) { overlay?.RemoveFromHierarchy(); return; }
            VisualElement p = Overlay("PAUSED");
            Ui.SettingsPanel(p);
            if (!TouchControls.Phone) Ui.ControlsPanel(p);
            VisualElement f = Ui.Box(overlay, "footer");
            Ui.Button(f, "RESUME", "primary", () => race.SetPaused(false));
            if (!Net.InRoom) Ui.Button(f, "RESTART", "", () => Leave(race.track.sceneName, TrackTitle));
            if (TouchControls.Active) Ui.Button(f, "RESET KART", "", () => { race.SetPaused(false); if (!race.Player.car.locked) race.Player.car.Respawn(); });
            Ui.Button(f, Net.InRoom ? "LEAVE ROOM" : "QUIT", "", Quit);
        }

        void Results()
        {
            hud.AddToClassList("hidden");
            Racer me = race.Player;
            VisualElement p = Overlay(me.place == 1 ? "YOU WIN" : me.place <= 3 ? "PODIUM FINISH" : "RACE OVER");
            p.AddToClassList("results");
            VisualElement big = Ui.Box(p, "result-place");
            Ui.Text(big, me.place.ToString(), "result-number");
            Ui.Text(big, me.place switch { 1 => "ST", 2 => "ND", 3 => "RD", _ => "TH" }, "result-suffix");
            VisualElement table = Ui.Box(p, "table");
            FillTable(table);
            table.schedule.Execute(() => FillTable(table)).Every(500);       // late finishers fill in
            Ui.Text(p, $"Your best lap: {GameSession.FormatTime(me.bestLap)}", "note");
            VisualElement f = Ui.Box(overlay, "footer");
            if (Net.InRoom)
            {
                if (Net.IsHost) Ui.Button(f, "BACK TO ROOM", "primary", () => Net.Command("lobby"));
                else Ui.Text(p, "The host takes everyone back to the room.", "note");
                Ui.Button(f, "LEAVE ROOM", "", Quit);
                return;
            }
            Ui.Button(f, "RACE AGAIN", "primary", () => Leave(race.track.sceneName, TrackTitle));
            int next = (GameSession.TrackIndex + 1) % GameCatalog.Get.tracks.Length;
            TrackDefinition t = GameCatalog.Get.tracks[next];
            Ui.Button(f, "NEXT TRACK", "", () => { GameSession.TrackIndex = next; Leave(t.sceneName, t.displayName.ToUpperInvariant()); });
            Ui.Button(f, "GARAGE", "", () => Leave("Garage", "GARAGE"));
        }

        void FillTable(VisualElement table)
        {
            table.Clear();
            Racer leader = race.Order[0];
            foreach (Racer r in race.Order)
            {
                Slant row = Ui.Slant(table, r.isPlayer ? "board-row big me" : "board-row big");
                Ui.Text(row, r.place.ToString(), "board-pos");
                Ui.Text(row, r.name.ToUpperInvariant(), "board-name");
                Ui.Text(row, r.car.definition.displayName, "board-car");
                Ui.Text(row, !r.finished ? "RACING" : r == leader ? GameSession.FormatTime(r.finishTime) : $"+{r.finishTime - leader.finishTime:0.000}", "board-gap");
            }
        }
    }
}

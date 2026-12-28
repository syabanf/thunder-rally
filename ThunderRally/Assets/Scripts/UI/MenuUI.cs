using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace TR
{
    [RequireComponent(typeof(UIDocument))]
    public class MenuUI : MonoBehaviour
    {
        public Showroom showroom;
        [TextArea(6, 20)] public string credits;

        static readonly string[] StatNames = { "TOP SPEED", "ACCELERATION", "HANDLING", "NITRO" };

        VisualElement root, screen;
        Action onLeft, onRight, onEnter, onBack;
        readonly List<Slant> list = new();
        int focus;
        bool leaving, choosingInRoom;
        GameCatalog cat;

        // Car select
        Label carName, carClass, carBlurb, colorName;
        VisualElement swatches;
        readonly VisualElement[] bars = new VisualElement[4];
        readonly Label[] values = new Label[4];
        readonly List<VisualElement> dots = new();

        // Track select
        readonly List<VisualElement> cards = new();
        VisualElement trackPicture, trackMap;
        Label trackTagline, trackName, trackBlurb, trackLength, trackBest;

        void Start()
        {
            cat = GameCatalog.Get;
            root = GetComponent<UIDocument>().rootVisualElement;
            Ui.Adapt(GetComponent<UIDocument>());
            AudioHub.Music(cat.musicMenu);
            AudioHub.Duck(false);
            showroom.Show(GameSession.CarIndex);
            Net.RoomChanged += OnRoomChanged;
            Net.RaceStarting += OnRaceStarting;
            Net.Failed += OnFailed;
            if (Net.InRoom) Lobby();
            else if (InvitedTo() is { Length: 4 } code && !inviteUsed) { inviteUsed = true; Online(code, ""); }
            else Title();
        }

        void OnDestroy()
        {
            Net.RoomChanged -= OnRoomChanged;
            Net.RaceStarting -= OnRaceStarting;
            Net.Failed -= OnFailed;
        }

        static bool inviteUsed;

        /// The room code in a link such as https://host/?room=ABCD
        static string InvitedTo()
        {
            string url = Application.absoluteURL;
            int i = url.IndexOf("room=", StringComparison.Ordinal);
            return i < 0 ? "" : url[(i + 5)..].Split('&', '#')[0].ToUpperInvariant();
        }

        /// The lobby redraws on every change, except while its player is off choosing a racer.
        void OnRoomChanged() { if (!choosingInRoom) Lobby(); }
        void OnFailed(string why) { choosingInRoom = false; Online("", why); }

        void OnRaceStarting()
        {
            choosingInRoom = false;
            GameSession.TrackIndex = Net.Room.track;
            StartRace();
        }

        /// Name entry plus create or join.
        void Online(string code, string problem)
        {
            Clear("sub");
            showroom.Focus(false);
            Ui.Box(screen, "shade-full");
            Header("RACE ONLINE");
            VisualElement p = Ui.Box(screen, "panel");
            TextField name = Ui.Field(p, "Your name", GameSession.PlayerName, 14);
            name.RegisterValueChangedCallback(e => GameSession.PlayerName = e.newValue);
            Label status = null;
            Ui.Button(p, "CREATE ROOM", "wide primary", () => { status.text = "Connecting"; Net.Create(); });
            TextField field = Ui.Field(p, "Room code", code, 4);
            Ui.Button(p, "JOIN ROOM", "wide", () =>
            {
                if (field.value.Trim().Length != 4) { status.text = "Room codes have four letters."; return; }
                status.text = "Connecting";
                Net.Join(field.value.Trim().ToUpperInvariant());
            });
            status = Ui.Text(p, problem, "note");
            onBack = () => { Net.Leave(); Title(); };
            Footer(null, null);
        }

        void Lobby()
        {
            NetMessage room = Net.Room;
            Clear("sub");
            showroom.Focus(false);
            Ui.Box(screen, "shade-full");
            Header("ROOM  " + room.code);
            VisualElement p = Ui.Box(screen, "panel");
            foreach (Entrant e in room.players)
            {
                Slant row = Ui.Slant(p, e.id == room.you ? "board-row big me" : "board-row big");
                Ui.Text(row, e.name.ToUpperInvariant(), "board-name");
                Ui.Text(row, cat.cars[e.car].displayName, "board-car");
                Ui.Text(row, e.id == room.host ? "HOST" : "", "board-gap");
            }
            Ui.Text(p, $"Friends join with the code {room.code}. Up to 8 players.", "note");

            VisualElement setup = Ui.Box(screen, "room-setup");
            if (Net.IsHost)
            {
                int[] laps = { 1, 2, 3, 5 };
                Ui.Choice(setup, "Track", Array.ConvertAll(cat.tracks, t => t.displayName.ToUpperInvariant()), room.track, i => Net.Setup(i, room.laps, room.bots));
                Ui.Choice(setup, "Laps", new[] { "1", "2", "3", "5" }, Array.IndexOf(laps, room.laps), i => Net.Setup(room.track, laps[i], room.bots));
                Ui.Choice(setup, "Fill grid", new[] { "OFF", "ON" }, room.bots ? 1 : 0, i => Net.Setup(room.track, room.laps, i == 1));
            }
            else
            {
                Ui.Text(setup, cat.tracks[room.track].displayName.ToUpperInvariant(), "card-name");
                Ui.Text(setup, $"{room.laps} laps, {(room.bots ? "computer drivers fill the grid" : "players only")}", "note");
                Ui.Text(setup, "Waiting for the host to start.", "note");
            }
            onBack = () => { Net.Leave(); Title(); };
            VisualElement f = Footer(Net.IsHost ? "START RACE" : null, () => Net.Command("start"));
            Ui.Button(f, "CHANGE RACER", "", () => { choosingInRoom = true; CarSelect(); });
        }

        void Clear(string classes)
        {
            screen?.RemoveFromHierarchy();
            screen = Ui.Box(root, "screen " + classes);
            onLeft = onRight = onEnter = onBack = null;
            list.Clear();
            focus = 0;
            VisualElement entering = screen;
            entering.AddToClassList("enter");
            entering.schedule.Execute(() => entering.RemoveFromClassList("enter")).StartingIn(30);
        }

        void Title()
        {
            Clear("title");
            showroom.Focus(false);
            VisualElement logo = Ui.Box(screen, "logo");
            Ui.Text(logo, "THUNDER", "logo-a");
            Ui.Text(logo, "RALLY", "logo-b");
            VisualElement menu = Ui.Box(screen, "menu");
            list.Add(Ui.Button(menu, "RACE", "wide primary", CarSelect));
            list.Add(Ui.Button(menu, "RACE ONLINE", "wide", () => Online("", "")));
            list.Add(Ui.Button(menu, "SETTINGS", "wide", () => Panel("SETTINGS", Ui.SettingsPanel)));
            list.Add(Ui.Button(menu, "CONTROLS", "wide", () => Panel("CONTROLS", Ui.ControlsPanel)));
            list.Add(Ui.Button(menu, "CREDITS", "wide", () => Panel("CREDITS", p =>
            {
                var scroll = Ui.Add(p, new ScrollView(), "credits");
                Ui.Text(scroll, credits, "credits-text");
            })));
            Ui.Text(screen, TouchControls.Active ? "" : "Arrow keys and Enter, mouse or gamepad", "hint");
            PhoneCard();
            Highlight();
        }

        /// The code that turns a phone into the controller. Empty until the server answers.
        void PhoneCard()
        {
            VisualElement card = Ui.Box(screen, "phone-card"), picture = Ui.Box(card, "phone-qr"), text = Ui.Box(card, "phone-text");
            Ui.Text(text, "USE YOUR PHONE AS THE CONTROLLER", "stat-name");
            Label code = Ui.Text(text, "", "phone-code"), how = Ui.Text(text, "", "note");
            string drawn = "";
            Texture2D qr = null;
            card.RegisterCallback<DetachFromPanelEvent>(_ => Destroy(qr));
            card.schedule.Execute(() =>
            {
                if (PhonePad.Code != "" && drawn != PhonePad.Link)
                {
                    Destroy(qr);
                    picture.style.backgroundImage = qr = QrCode.Draw(drawn = PhonePad.Link);
                }
                picture.style.display = qr && !PhonePad.Linked ? DisplayStyle.Flex : DisplayStyle.None;
                card.style.display = PhonePad.Code == "" ? DisplayStyle.None : DisplayStyle.Flex;
                code.text = PhonePad.Linked ? "CONNECTED" : PhonePad.Code;
                how.text = PhonePad.Linked ? "Choose and drive from your phone." : "Scan with your camera, or " + PhonePad.Invite;
            }).Every(300);
        }

        void Panel(string title, Action<VisualElement> fill)
        {
            Clear("sub");
            Ui.Box(screen, "shade-full");
            Header(title);
            fill(Ui.Box(screen, "panel"));
            onBack = Title;
            Footer(null, null);
        }

        void Header(string title) => Ui.Text(Ui.Slant(screen, "header"), title, "header-label");

        VisualElement Footer(string next, Action go)
        {
            VisualElement f = Ui.Box(screen, "footer");
            Ui.Button(f, "BACK", "", () => onBack());
            if (next == null) return f;
            Ui.Button(f, next, "primary", go);
            onEnter = go;
            return f;
        }

        void CarSelect()
        {
            Clear("cars");
            showroom.Focus(true);
            Header("CHOOSE YOUR RACER");

            VisualElement info = Ui.Box(screen, "car-info");
            carClass = Ui.Text(info, "", "car-class");
            carName = Ui.Text(info, "", "car-name");
            carBlurb = Ui.Text(info, "", "car-blurb");
            for (int i = 0; i < 4; i++)
            {
                VisualElement row = Ui.Box(info, "stat");
                VisualElement head = Ui.Box(row, "stat-head");
                Ui.Text(head, StatNames[i], "stat-name");
                values[i] = Ui.Text(head, "", "stat-value");
                bars[i] = Ui.Slant(Ui.Slant(row, "stat-track"), "stat-fill");
            }
            VisualElement paint = Ui.Box(info, "paint");
            colorName = Ui.Text(paint, "", "stat-name");
            swatches = Ui.Box(paint, "swatches");

            Ui.Button(screen, "<", "arrow arrow-left", () => StepCar(-1));
            Ui.Button(screen, ">", "arrow arrow-right", () => StepCar(1));
            VisualElement dotRow = Ui.Box(screen, "dots");
            dots.Clear();
            foreach (CarDefinition _ in cat.cars) dots.Add(Ui.Slant(dotRow, "dot"));

            if (choosingInRoom) Footer("READY", BackToRoom); else Footer("SELECT TRACK", TrackSelect);
            onBack = choosingInRoom ? BackToRoom : Title;
            onLeft = () => StepCar(-1);
            onRight = () => StepCar(1);
            RefreshCar();
        }

        /// The server answers a new look with a room update, which redraws the lobby.
        void BackToRoom()
        {
            choosingInRoom = false;
            Net.Look();
        }

        void StepCar(int d)
        {
            GameSession.CarIndex = (GameSession.CarIndex + d + cat.cars.Length) % cat.cars.Length;
            AudioHub.Play(cat.uiMove, .6f);
            RefreshCar();
        }

        void RefreshCar()
        {
            CarDefinition c = GameSession.Car;
            carClass.text = c.className.ToUpperInvariant();
            carName.text = c.displayName.ToUpperInvariant();
            carBlurb.text = c.blurb;
            string[] text = { $"{c.topSpeed * 3.6f:0} KM/H", $"{100f / 3.6f / c.acceleration * 1.15f:0.0}s 0-100", $"{c.grip / 9.81f:0.0} G", $"x{c.nitroPower:0.00}" };
            for (int i = 0; i < 4; i++)
            {
                bars[i].style.width = Length.Percent(18 + c.Stat(i) * 82);
                values[i].text = text[i];
            }
            for (int i = 0; i < dots.Count; i++) dots[i].EnableInClassList("on", i == GameSession.CarIndex);
            swatches.Clear();
            for (int i = 0; i < c.colors.Length; i++)
            {
                int index = i;
                var s = Ui.Add(swatches, new VisualElement(), "swatch");
                Color shown = c.colors[i];
                shown.a = 1;
                s.style.backgroundColor = shown.gamma.maxColorComponent > 0 ? shown : Color.black;
                s.EnableInClassList("on", i == GameSession.GetColor(c));
                s.RegisterCallback<ClickEvent>(_ => { GameSession.SetColor(c, index); AudioHub.Play(cat.uiMove, .6f); RefreshCar(); });
            }
            colorName.text = "KART  " + c.colorNames[GameSession.GetColor(c)].ToUpperInvariant();
            showroom.Show(GameSession.CarIndex);
        }

        void TrackSelect()
        {
            Clear("tracks");
            showroom.Focus(false);
            Ui.Box(screen, "shade-full");
            Header("CHOOSE YOUR TRACK");
            VisualElement show = Ui.Box(screen, "track-show");
            trackPicture = Ui.Box(show, "track-pic");
            VisualElement body = Ui.Box(show, "track-body");
            trackTagline = Ui.Text(body, "", "car-class");
            trackName = Ui.Text(body, "", "card-name");
            trackBlurb = Ui.Text(body, "", "card-blurb");
            trackMap = Ui.Box(body, "card-map");
            VisualElement facts = Ui.Box(body, "facts");
            trackLength = Ui.Text(facts, "", "fact");
            trackBest = Ui.Text(facts, "", "fact");
            VisualElement row = Ui.Box(screen, "cards");
            cards.Clear();
            for (int i = 0; i < cat.tracks.Length; i++)
            {
                int index = i;
                var card = Ui.Add(row, new VisualElement(), "card");
                Ui.Box(card, "card-pic").style.backgroundImage = new StyleBackground(cat.tracks[i].preview);
                Ui.Text(card, cat.tracks[i].displayName.ToUpperInvariant(), "card-label");
                card.RegisterCallback<ClickEvent>(_ => PickTrack(index));
                cards.Add(card);
            }
            VisualElement options = Ui.Box(screen, "options");
            int[] laps = { 1, 2, 3, 5 };
            Ui.Choice(options, "Laps", new[] { "1", "2", "3", "5" }, Array.IndexOf(laps, GameSession.Laps), i => GameSession.Laps = laps[i]);
            Ui.Choice(options, "Rivals", new[] { "ROOKIE", "PRO", "LEGEND" }, (int)GameSession.Difficulty, i => GameSession.Difficulty = (Difficulty)i);
            Footer("START RACE", StartRace);
            onBack = CarSelect;
            onLeft = () => PickTrack((GameSession.TrackIndex + cards.Count - 1) % cards.Count);
            onRight = () => PickTrack((GameSession.TrackIndex + 1) % cards.Count);
            PickTrack(GameSession.TrackIndex);
        }

        static Vector3[] Outline(TrackDefinition t)
        {
            TrackData d = JsonUtility.FromJson<TrackData>(t.data.text);
            var p = new Vector3[d.count];
            for (int i = 0; i < p.Length; i++) p[i] = TrackPath.V(d.pos, i);
            return p;
        }

        void PickTrack(int i)
        {
            if (i != GameSession.TrackIndex) AudioHub.Play(cat.uiMove, .6f);
            GameSession.TrackIndex = i;
            for (int k = 0; k < cards.Count; k++) cards[k].EnableInClassList("on", k == i);
            TrackDefinition t = GameSession.Track;
            trackPicture.style.backgroundImage = new StyleBackground(t.preview);
            trackTagline.text = t.tagline.ToUpperInvariant();
            trackName.text = t.displayName.ToUpperInvariant();
            trackBlurb.text = t.blurb;
            trackLength.text = $"{t.lengthKm:0.0} KM";
            trackBest.text = "BEST  " + GameSession.FormatTime(GameSession.BestLap(t));
            trackMap.Clear();
            Ui.Add(trackMap, new Minimap(Outline(t)), "card-outline");
        }

        void StartRace()
        {
            if (leaving) return;
            leaving = true;
            AudioHub.Play(cat.whoosh, .8f);
            Ui.LoadScene(root, GameSession.Track.sceneName, GameSession.Track.displayName.ToUpperInvariant());
        }

        void Highlight()
        {
            for (int i = 0; i < list.Count; i++) list[i].EnableInClassList("focus", i == focus);
        }

        void Update()
        {
            TouchControls.Detect();
            if (leaving) return;
            var k = Keyboard.current;
            var g = Gamepad.current;
            bool left = k?.leftArrowKey.wasPressedThisFrame == true || k?.aKey.wasPressedThisFrame == true || g?.dpad.left.wasPressedThisFrame == true;
            bool right = k?.rightArrowKey.wasPressedThisFrame == true || k?.dKey.wasPressedThisFrame == true || g?.dpad.right.wasPressedThisFrame == true;
            bool up = k?.upArrowKey.wasPressedThisFrame == true || k?.wKey.wasPressedThisFrame == true || g?.dpad.up.wasPressedThisFrame == true;
            bool down = k?.downArrowKey.wasPressedThisFrame == true || k?.sKey.wasPressedThisFrame == true || g?.dpad.down.wasPressedThisFrame == true;
            bool enter = k?.enterKey.wasPressedThisFrame == true || k?.spaceKey.wasPressedThisFrame == true || g?.buttonSouth.wasPressedThisFrame == true;
            bool back = k?.escapeKey.wasPressedThisFrame == true || g?.buttonEast.wasPressedThisFrame == true;

            if (list.Count > 0)
            {
                if (up || down)
                {
                    focus = (focus + (down ? 1 : list.Count - 1)) % list.Count;
                    AudioHub.Play(cat.uiMove, .6f);
                    Highlight();
                }
                else if (enter) Ui.Click(list[focus]);
                return;
            }
            if (left) onLeft?.Invoke();
            else if (right) onRight?.Invoke();
            else if (enter && onEnter != null) { AudioHub.Play(cat.uiSelect, .6f); onEnter(); }
            else if (back) onBack?.Invoke();
        }
    }
}

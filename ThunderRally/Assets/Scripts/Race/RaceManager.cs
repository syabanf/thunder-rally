using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace TR
{
    public enum RaceState { Intro, Countdown, Racing, Finished }

    public class RaceManager : MonoBehaviour
    {
        const int PlayerId = 1;      // offline; online the server hands out ids
        static readonly string[] Names = { "Biscuit", "Havoc", "Pepper", "Moss", "Ziggy", "Tango", "Clover" };

        public TrackPath path;
        public TrackDefinition track;
        public ChaseCamera chase;

        public static RaceManager Instance { get; private set; }
        public RaceState State { get; private set; }
        public List<Racer> Racers { get; } = new();
        public List<Racer> Order { get; private set; } = new();
        public Racer Player { get; private set; }
        public int Laps { get; private set; }
        public float RaceTime { get; private set; }
        public bool Paused { get; private set; }

        public event Action<string, Color> Message;
        public event Action<int> Count;             // 3, 2, 1, 0 = go
        public event Action Finished;
        public event Action<Racer> Crossed;          // a kart driven on this machine took the flag
        public event Action<bool> PauseChanged;

        static readonly Color Amber = new(1f, .7f, 0f), Cyan = new(.2f, .9f, 1f), Red = new(1f, .25f, .2f);

        void Awake()
        {
            Instance = this;
            Time.timeScale = 1;
            path.Load();
            int index = Array.FindIndex(GameCatalog.Get.tracks, t => t.id == track.id);     // a downloaded scene holds its own copy
            track = GameCatalog.Get.tracks[index];
            if (index != GameSession.TrackIndex) GameSession.TrackIndex = index;        // when a track scene is opened directly
            Laps = Net.Racing ? Net.Room.laps : GameSession.Laps;
            SpawnField();
            SpawnTrackItems();
            Air.Fill(track.weather, track.haze);
            if (Net.Racing) gameObject.AddComponent<NetRace>();
        }

        IEnumerator Start()
        {
            AudioHub.Music(GameCatalog.Get.musicRace);
            AudioHub.Duck(false);
            State = RaceState.Intro;
            if (Net.Racing) while (Net.Racing && !Net.Go) yield return null;
            else yield return chase.Flyover(path);
            State = RaceState.Countdown;
            for (int i = 3; i > 0; i--)
            {
                Count?.Invoke(i);
                AudioHub.Play(GameCatalog.Get.beepLow);
                yield return new WaitForSeconds(1f);
            }
            Count?.Invoke(0);
            AudioHub.Play(GameCatalog.Get.beepGo);
            State = RaceState.Racing;
            foreach (Racer r in Racers) { r.car.locked = false; r.lapStart = 0; }
            if (Player.car.input.throttle > .5f) { Player.car.Boost(.7f); Say("LAUNCH BOOST", Cyan); }
        }

        /// Seven computer drivers with the player third from the back.
        static Entrant[] OfflineGrid()
        {
            GameCatalog cat = GameCatalog.Get;
            var grid = Names.OrderBy(_ => UnityEngine.Random.value).Select((name, i) =>
            {
                int car = (GameSession.CarIndex + 1 + i) % cat.cars.Length;
                return new Entrant { name = name, car = car, color = UnityEngine.Random.Range(0, cat.cars[car].colors.Length) };
            }).ToList();
            grid.Insert(grid.Count - 2, new Entrant { id = PlayerId, name = "You", car = GameSession.CarIndex, color = GameSession.GetColor(GameSession.Car) });
            return grid.ToArray();
        }

        void SpawnField()
        {
            Entrant[] grid = Net.Racing ? Net.Grid : OfflineGrid();
            int me = Net.Racing ? Net.Room.you : PlayerId;
            for (int seat = 0; seat < grid.Length; seat++)
            {
                Entrant e = grid[seat];
                CarDefinition def = GameCatalog.Get.cars[e.car];
                TrackSample s = path.Sample(-9f - seat * 6.5f);
                GameObject go = Instantiate(def.prefab);
                go.name = $"{seat} {e.name}";
                var car = go.GetComponent<CarController>();
                car.path = path;
                car.Place(s.pos + s.right * (seat % 2 == 0 ? -3f : 3f), s);
                CarVisuals.Paint(go, def, e.color);
                var racer = new Racer { car = car, seat = seat, id = e.id, isPlayer = e.id == me, name = e.name, trackLength = path.Length, lastDistance = car.LapDistance };
                racer.items = go.AddComponent<ItemHolder>();
                go.GetComponentInChildren<DriverRig>().racer = racer;
                racer.items.racer = racer;
                go.AddComponent<CarAudio>().isPlayer = racer.isPlayer;
                Racers.Add(racer);
                if (racer.isPlayer) { Player = racer; go.AddComponent<PlayerDriver>(); }
                else if (e.id == 0 && (!Net.Racing || Net.IsHost)) AddDriver(racer);
                else car.SetRemote(true);
            }
            Order = Racers.ToList();
            chase.target = Player.car;

            Player.car.SlideTurboFired += stage =>
            {
                AudioHub.Play(GameCatalog.Get.whoosh, .35f + stage * .15f);
                if (stage == 3) Say("FULL SLIDE TURBO", Amber);
            };
            Player.car.SpunOut += by => { chase.Shake(.7f); Say(by ? "HIT!" : "SPUN OUT", Red); };
            Player.car.Impact += (_, force) => { if (force > 3) chase.Shake(Mathf.Clamp01(force / 24f)); };
            Player.car.Landed += () => chase.Shake(.3f);
            foreach (Racer r in Racers)
            {
                if (r.isPlayer) continue;
                r.car.SpunOut += by => { if (by == Player.car) { Player.car.AddNitro(.35f); Say("GOT " + r.name.ToUpperInvariant() + "  +NITRO", Red); } };
            }
        }

        void AddDriver(Racer r)
        {
            var d = r.car.gameObject.AddComponent<AIDriver>();
            d.field = Racers;
            d.me = r;
            float skill = GameSession.Difficulty switch { Difficulty.Rookie => .86f, Difficulty.Pro => .94f, _ => 1.0f };
            d.skill = skill + (8 - r.seat) * .006f;
            d.laneBias = UnityEngine.Random.Range(-1.2f, 1.2f);
        }

        /// This machine starts driving a kart that another one left behind.
        public void TakeOver(Racer r)
        {
            r.car.SetRemote(false);
            r.car.locked = State < RaceState.Racing;
            AddDriver(r);
        }

        void SpawnTrackItems()
        {
            const int rows = 9;
            for (int n = 0; n < rows; n++)
                for (int k = 0; k < 5; k++)
                {
                    TrackSample s = path.Sample((n + .4f) / rows * path.Length + k * 4.5f);
                    GoldNut.Create(transform, s, s.line);
                }
            foreach (BoostData b in path.Data.boosts)
            {
                TrackSample s = path.Sample(b.i * path.Data.step);
                BoostPad.Create(transform, s, b.o);
            }
            foreach (int i in path.Data.items)
            {
                TrackSample s = path.Sample(i * path.Data.step);
                for (int k = -1; k <= 1; k++) ItemBox.Create(transform, s, k * path.HalfWidth * .52f);
            }
        }

        public void Say(string text, Color color) => Message?.Invoke(text, color);

        void FixedUpdate()
        {
            if (State == RaceState.Racing || State == RaceState.Finished)
            {
                RaceTime += Time.fixedDeltaTime;
                foreach (Racer r in Racers) Advance(r);
                Slipstreams();
            }
            Rank();
        }

        void Advance(Racer r)
        {
            float d = r.car.LapDistance, delta = d - r.lastDistance;
            r.lastDistance = d;
            if (delta < -path.Length * .5f) CrossLine(r);
            else if (delta > path.Length * .5f) r.lap--;
        }

        void CrossLine(Racer r)
        {
            r.lap++;
            if (r.car.Remote) return;            // its owner reports the finish
            if (r.finished || r.lap <= 1) { if (r.lap == 1) r.lapStart = RaceTime; return; }
            r.lastLap = RaceTime - r.lapStart;
            r.lapStart = RaceTime;
            if (r.bestLap <= 0 || r.lastLap < r.bestLap) r.bestLap = r.lastLap;
            if (r.isPlayer)
            {
                bool record = GameSession.SubmitLap(track, r.lastLap);
                Say(record ? "NEW BEST LAP  " + GameSession.FormatTime(r.lastLap) : "LAP  " + GameSession.FormatTime(r.lastLap), record ? Amber : Color.white);
                if (r.lap == Laps) Say("FINAL LAP", Red);
            }
            if (r.lap <= Laps) return;

            r.finished = true;
            r.finishTime = RaceTime;
            Crossed?.Invoke(r);
            if (r.isPlayer) FinishPlayer();
        }

        void FinishPlayer()
        {
            Rank();
            State = RaceState.Finished;
            Destroy(Player.car.GetComponent<PlayerDriver>());
            var auto = Player.car.gameObject.AddComponent<AIDriver>();
            auto.field = Racers;
            auto.me = Player;
            auto.skill = .8f;
            chase.Orbit = true;
            AudioHub.Duck(true);
            AudioHub.Play(GameCatalog.Get.whoosh);
            Finished?.Invoke();
        }

        void Rank()
        {
            Order.Sort((a, b) =>
            {
                if (a.finished || b.finished) return a.finished && b.finished ? a.finishTime.CompareTo(b.finishTime) : a.finished ? -1 : 1;
                return b.Progress.CompareTo(a.Progress);
            });
            for (int i = 0; i < Order.Count; i++) Order[i].place = i + 1;
        }

        void Slipstreams()
        {
            foreach (Racer r in Racers)
            {
                float best = 0;
                if (r.car.Speed > 22f)
                    foreach (Racer o in Racers)
                    {
                        if (o == r) continue;
                        Vector3 rel = r.car.transform.InverseTransformPoint(o.car.transform.position);
                        if (rel.z > 4f && rel.z < 24f && Mathf.Abs(rel.x) < 1.7f) best = Mathf.Max(best, 1 - (rel.z - 4f) / 24f);
                    }
                r.car.slipstream = Mathf.MoveTowards(r.car.slipstream, best, 2f * Time.fixedDeltaTime);
            }
        }

        public void SetPaused(bool on)
        {
            if (State == RaceState.Finished || on == Paused) return;
            Paused = on;
            Time.timeScale = on && !Net.Racing ? 0 : 1;      // an online race never waits
            AudioHub.Duck(on);
            PauseChanged?.Invoke(on);
        }

        void OnDestroy() => Time.timeScale = 1;
    }
}

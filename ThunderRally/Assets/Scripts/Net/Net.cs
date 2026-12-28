using System;
using UnityEngine;

namespace TR
{
    /// A seat in a room or on the grid. id 0 is a computer driver.
    [Serializable] public class Entrant { public int id, car, color; public string name; }

    [Serializable]
    public class NetMessage
    {
        public string t, code, message, name, kind;
        public int you, host, track, laps, car, color, seat, item, target;
        public bool bots, racing;
        public float d, lat, time;
        public Entrant[] players, grid;
        public float[] k;
    }

    /// The online room: one connection that survives scene loads. server/server.mjs documents the protocol.
    public class Net : MonoBehaviour
    {
        static Net instance;

        public static bool InRoom => Room != null;
        public static bool Racing => Grid != null;
        public static bool IsHost => InRoom && Room.host == Room.you;
        public static NetMessage Room { get; private set; }
        public static Entrant[] Grid { get; private set; }     // set while a race runs
        public static bool Go { get; private set; }

        public static event Action RoomChanged, RaceStarting, BackToLobby;
        public static event Action<string> Failed;
        public static event Action<int> Left;                  // seat
        public static event Action<float[]> States;
        public static event Action<NetMessage> Happened;

        NetMessage hello;                                      // sent once the socket opens

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void Reset()
        {
            instance = null; Room = null; Grid = null; Go = false;
            RoomChanged = RaceStarting = BackToLobby = null; Failed = null; Left = null; States = null; Happened = null;
        }

        static void Connect(NetMessage first)
        {
            if (!instance)
            {
                instance = new GameObject("Net").AddComponent<Net>();
                DontDestroyOnLoad(instance.gameObject);
            }
            first.name = GameSession.PlayerName;
            first.car = GameSession.CarIndex;
            first.color = GameSession.GetColor(GameSession.Car);
            instance.hello = first;
            Socket.Open();
        }

        public static void Create() => Connect(new NetMessage { t = "create" });
        public static void Join(string code) => Connect(new NetMessage { t = "join", code = code });
        public static void Look() => Send(new NetMessage { t = "look", name = GameSession.PlayerName, car = GameSession.CarIndex, color = GameSession.GetColor(GameSession.Car) });
        public static void Setup(int track, int laps, bool bots) => Send(new NetMessage { t = "setup", track = track, laps = laps, bots = bots });
        public static void Command(string t) => Send(new NetMessage { t = t });
        public static void Send(NetMessage m) => Socket.Send(JsonUtility.ToJson(m));

        public static void Leave()
        {
            Socket.Close();
            Room = null;
            Grid = null;
            if (instance) instance.hello = null;
        }

        void OnDestroy() => Socket.Close();

        void Update()
        {
            if (Socket.Connected && hello != null) { Send(hello); hello = null; }
            while (Socket.Next() is { } text) Handle(JsonUtility.FromJson<NetMessage>(text));
            if (Socket.Connected || Socket.Connecting || (Room == null && hello == null)) return;
            string why = hello != null ? "The race server did not answer." : "Lost the connection to the room.";
            Leave();
            Failed?.Invoke(why);
        }

        static void Handle(NetMessage m)
        {
            switch (m.t)
            {
                case "room":
                    Room = m;
                    bool returning = Racing && !m.racing;
                    if (returning) { Grid = null; BackToLobby?.Invoke(); }
                    RoomChanged?.Invoke();
                    break;
                case "err":
                    Leave();
                    Failed?.Invoke(m.message);
                    break;
                case "start":
                    Room.track = m.track; Room.laps = m.laps;
                    Grid = m.grid;
                    Go = false;
                    RaceStarting?.Invoke();
                    break;
                case "go": Go = true; break;
                case "left":
                    Room.host = m.host;
                    if (m.seat >= 0) Grid[m.seat].id = 0;
                    Left?.Invoke(m.seat);
                    break;
                case "s": States?.Invoke(m.k); break;
                case "e": Happened?.Invoke(m); break;
            }
        }
    }
}

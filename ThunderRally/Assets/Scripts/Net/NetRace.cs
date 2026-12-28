using System.Collections.Generic;
using System.Globalization;
using System.Text;
using UnityEngine;

namespace TR
{
    /// Shares a race: sends the karts this machine drives, moves everyone else's.
    public class NetRace : MonoBehaviour
    {
        const float Interval = 1f / 15f;
        const int Stride = 14;      // must match server.mjs

        RaceManager race;
        float nextSend;
        readonly StringBuilder text = new();

        void Start()
        {
            race = GetComponent<RaceManager>();
            Net.States += OnStates;
            Net.Happened += OnHappened;
            Net.Left += OnLeft;
            foreach (Racer r in race.Racers)
            {
                r.car.SpunOut += by => { if (!r.car.Remote) Net.Send(new NetMessage { t = "e", kind = "spin", seat = r.seat, target = SeatOf(by) }); };
                r.items.Used += (item, target) => Net.Send(new NetMessage { t = "e", kind = "use", seat = r.seat, item = (int)item, target = target, d = r.car.LapDistance, lat = r.car.Lateral });
            }
            race.Crossed += r => Net.Send(new NetMessage { t = "e", kind = "fin", seat = r.seat, time = r.finishTime });
            Net.Command("loaded");
        }

        void OnDestroy()
        {
            Net.States -= OnStates;
            Net.Happened -= OnHappened;
            Net.Left -= OnLeft;
        }

        int SeatOf(CarController car) => race.Racers.FindIndex(r => r.car == car);

        void FixedUpdate()
        {
            if (!Net.Go || !Net.Racing || Time.unscaledTime < nextSend) return;
            nextSend = Time.unscaledTime + Interval;
            text.Clear().Append("{\"t\":\"s\",\"k\":[");
            foreach (Racer r in race.Racers)
            {
                if (r.car.Remote) continue;
                CarController c = r.car;
                Vector3 p = c.Body.position, v = c.Velocity;
                Quaternion q = c.Body.rotation;
                Add(r.seat, r.lap, p.x, p.y, p.z, q.x, q.y, q.z, q.w, v.x, v.y, v.z, c.SteerSmooth, c.Flags);
            }
            if (text[^1] != ',') return;
            text.Length--;
            Socket.Send(text.Append("]}").ToString());
        }

        void Add(params float[] values)
        {
            foreach (float f in values) text.Append(f.ToString("0.###", CultureInfo.InvariantCulture)).Append(',');
        }

        void OnStates(float[] k)
        {
            for (int i = 0; i + Stride <= k.Length; i += Stride)
            {
                Racer r = race.Racers[(int)k[i]];
                if (!r.car.Remote) continue;
                // Near the line the local count is fresher than the packet.
                if (r.car.LapDistance > race.path.Length * .05f && r.car.LapDistance < race.path.Length * .95f) r.lap = (int)k[i + 1];
                r.car.Receive(new Vector3(k[i + 2], k[i + 3], k[i + 4]), new Quaternion(k[i + 5], k[i + 6], k[i + 7], k[i + 8]).normalized,
                    new Vector3(k[i + 9], k[i + 10], k[i + 11]), k[i + 12], (int)k[i + 13]);
            }
        }

        void OnHappened(NetMessage m)
        {
            Racer r = race.Racers[m.seat];
            switch (m.kind)
            {
                case "use": r.items.Fire((Item)m.item, m.target, m.d, m.lat); break;
                case "spin": r.car.ShowSpin(m.target >= 0 ? race.Racers[m.target].car : null); break;
                case "fin": r.finished = true; r.finishTime = m.time; break;
            }
        }

        /// Computer karts belong to the host, so a new host picks them all up.
        void OnLeft(int seat)
        {
            if (seat >= 0) { race.Racers[seat].id = 0; race.Say(race.Racers[seat].name.ToUpperInvariant() + " LEFT", Color.white); }
            if (!Net.IsHost) return;
            foreach (Racer r in race.Racers) if (r.id == 0 && r.car.Remote) race.TakeOver(r);
        }
    }
}

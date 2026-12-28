using UnityEngine;

namespace TR
{
    /// Fireworks rocket: follows the road, steers toward the nearest kart ahead and spins out what it hits.
    public class Rocket : MonoBehaviour
    {
        const float Life = 4.5f;

        CarController owner;
        TrackPath path;
        float distance, lateral, speed, age;

        public static void Launch(CarController from, float d, float lat)
        {
            GameObject go = Instantiate(GameCatalog.Get.rocket);
            var r = go.AddComponent<Rocket>();
            r.owner = from;
            r.path = from.path;
            r.distance = d + 3f;
            r.lateral = lat;
            r.speed = Mathf.Max(from.Speed, 0) + 30f;
            var tail = new GameObject("Tail").transform;
            tail.SetParent(go.transform, false);
            tail.localPosition = new Vector3(0, 0, -.6f);
            Fx.Emit(Fx.Flame(tail), 200);
        }

        void Update()
        {
            float dt = Time.deltaTime;
            age += dt;
            distance += speed * dt;
            CarController hit = null;
            float nearest = 40f, aim = path.Sample(distance).line;
            foreach (Racer r in RaceManager.Instance.Racers)
            {
                if (r.car == owner) continue;
                float gap = Mathf.Repeat(r.car.LapDistance - distance + path.Length * .5f, path.Length) - path.Length * .5f;
                if (Mathf.Abs(gap) < 2f + speed * dt && Mathf.Abs(r.car.Lateral - lateral) < 1.9f) hit = r.car;
                if (gap > 0 && gap < nearest) { nearest = gap; aim = r.car.Lateral; }
            }
            lateral = Mathf.MoveTowards(lateral, aim, 13f * dt);
            TrackSample s = path.Sample(distance);
            transform.SetPositionAndRotation(s.pos + s.right * lateral + s.up * .65f, Quaternion.LookRotation(s.fwd, s.up) * Quaternion.Euler(0, 0, age * 420f));
            if (!hit && age < Life) return;
            if (hit) hit.SpinOut(1.5f, owner);
            foreach (var c in new[] { new Color(1f, .3f, .1f), new Color(1f, .8f, .2f), new Color(.3f, .8f, 1f) }) Fx.Burst(transform.position, c, 34, 17f, .3f, .7f);
            if (hit == RaceManager.Instance.Player.car) AudioHub.Play(GameCatalog.Get.shockwave, .8f);
            Destroy(gameObject);
        }
    }
}

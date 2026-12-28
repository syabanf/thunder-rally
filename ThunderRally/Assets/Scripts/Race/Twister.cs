using UnityEngine;

namespace TR
{
    /// A tornado that runs up the track and spins out the car it was sent after.
    public class Twister : MonoBehaviour
    {
        CarController owner, target;
        float distance, lateral, life = 9f;
        TrackPath path;
        Transform[] rings;
        AudioSource sound;

        public static void Launch(CarController from, CarController at, float d, float lat)
        {
            var go = new GameObject("Twister");
            var t = go.AddComponent<Twister>();
            t.owner = from;
            t.target = at;
            t.path = from.path;
            t.distance = d + 6f;
            t.lateral = lat;
        }

        void Start()
        {
            rings = new Transform[9];
            for (int i = 0; i < rings.Length; i++)
            {
                var r = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                Destroy(r.GetComponent<Collider>());
                r.transform.SetParent(transform, false);
                float k = i / (rings.Length - 1f);
                float w = Mathf.Lerp(.8f, 4.6f, k * k * .7f + k * .3f);
                r.transform.localScale = new Vector3(w, 1.5f, w);
                r.transform.localPosition = new Vector3(0, .4f + i * .72f, 0);
                r.GetComponent<Renderer>().sharedMaterial = GameCatalog.Get.twister;
                r.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                rings[i] = r.transform;
            }
            sound = gameObject.AddComponent<AudioSource>();
            sound.clip = GameCatalog.Get.twisterLoop;
            sound.loop = true; sound.spatialBlend = 1; sound.minDistance = 8; sound.maxDistance = 90; sound.rolloffMode = AudioRolloffMode.Linear;
            sound.volume = GameSession.SfxVolume;
            sound.Play();
        }

        void Update()
        {
            float dt = Time.deltaTime;
            life -= dt;
            float gap = Mathf.Repeat(target.LapDistance - distance, path.Length);
            float speed = Mathf.Max(target.Speed, 0) + 26f;
            distance += speed * dt;
            lateral = Mathf.MoveTowards(lateral, target.Lateral, 16f * dt);
            TrackSample s = path.Sample(distance);
            transform.SetPositionAndRotation(s.pos + s.right * lateral, Quaternion.LookRotation(s.fwd, s.up));
            for (int i = 0; i < rings.Length; i++)
            {
                float a = Time.time * (9f - i * .5f) + i * .9f;
                rings[i].localPosition = new Vector3(Mathf.Cos(a) * .1f * i, .4f + i * .72f, Mathf.Sin(a) * .1f * i);
                rings[i].localRotation = Quaternion.Euler(6, a * Mathf.Rad2Deg, 5);
            }
            if (gap < speed * dt + 2.5f || Vector3.Distance(transform.position, target.transform.position) < 3f)
            {
                target.SpinOut(1.7f, owner);
                Fx.Burst(target.transform.position + Vector3.up, new Color(.75f, .8f, .9f), 60, 15f, .5f, .8f);
                life = 0;
            }
            if (life <= 0) Destroy(gameObject);
        }
    }
}

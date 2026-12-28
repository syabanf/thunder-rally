using UnityEngine;

namespace TR
{
    [RequireComponent(typeof(CarController))]
    public class CarAudio : MonoBehaviour
    {
        [System.NonSerialized] public bool isPlayer;
        CarController car;
        AudioSource engine, skid, nitro, wind;
        float lastImpact;

        void Start()
        {
            car = GetComponent<CarController>();
            GameCatalog cat = GameCatalog.Get;
            engine = Loop(car.definition.engineLoop, isPlayer ? 0 : 1);
            engine.pitch = .4f;
            if (isPlayer) { skid = Loop(cat.skidLoop, 0); nitro = Loop(cat.nitroLoop, 0); wind = Loop(cat.windLoop, 0); }
            car.Impact += OnImpact;
        }

        AudioSource Loop(AudioClip clip, float spatial)
        {
            var s = gameObject.AddComponent<AudioSource>();
            s.clip = clip; s.loop = true; s.volume = 0; s.spatialBlend = spatial;
            s.minDistance = 5; s.maxDistance = 90; s.rolloffMode = AudioRolloffMode.Linear; s.dopplerLevel = .6f;
            s.time = Random.value * clip.length * .9f;
            s.Play();
            return s;
        }

        void OnImpact(Vector3 point, float strength)
        {
            if (strength < 2.5f || Time.time - lastImpact < .18f) return;
            lastImpact = Time.time;
            float volume = Mathf.Clamp01(strength / 16f) * GameSession.SfxVolume;
            if (isPlayer) AudioHub.Play(GameCatalog.Get.impact, Mathf.Clamp01(strength / 16f), Random.Range(.85f, 1.15f));
            else AudioSource.PlayClipAtPoint(GameCatalog.Get.impact, point, volume * .6f);
        }

        void Update()
        {
            float sfx = GameSession.SfxVolume * (Time.timeScale == 0 ? 0 : 1), k = 10f * Time.unscaledDeltaTime;
            float load = car.input.throttle > .1f ? 1f : .62f;
            engine.pitch = Mathf.Lerp(engine.pitch, Mathf.Lerp(.42f, 1.62f, car.Rpm01) * (car.NitroActive ? 1.08f : 1f), k);
            engine.volume = Mathf.Lerp(engine.volume, (isPlayer ? .42f : .5f) * load * sfx, k);
            if (!isPlayer) return;
            float slide = car.Grounded ? Mathf.Clamp01((Mathf.Abs(car.Slip) - 2.5f) / 9f) : 0;
            skid.volume = Mathf.Lerp(skid.volume, slide * .4f * sfx, k);
            skid.pitch = .85f + slide * .25f;
            nitro.volume = Mathf.Lerp(nitro.volume, (car.NitroActive || car.Boosting ? .5f : 0) * sfx, k);
            wind.volume = Mathf.Lerp(wind.volume, Mathf.Clamp01(car.Speed / 55f) * .32f * sfx, k);
        }
    }
}

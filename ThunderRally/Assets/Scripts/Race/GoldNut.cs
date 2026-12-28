using UnityEngine;

namespace TR
{
    /// Pickup that adds a little top speed until a spin-out knocks it loose.
    public class GoldNut : MonoBehaviour
    {
        float hiddenUntil;
        Renderer visual;

        public static void Create(Transform parent, TrackSample s, float offset)
        {
            GameObject go = Instantiate(GameCatalog.Get.nut, s.pos + s.right * offset + s.up * .6f, Quaternion.LookRotation(s.fwd, s.up), parent);
            var c = go.AddComponent<SphereCollider>();
            c.isTrigger = true;
            c.radius = 1.1f;
            go.AddComponent<GoldNut>().visual = go.GetComponentInChildren<Renderer>();
        }

        void OnTriggerEnter(Collider other)
        {
            if (!visual.enabled || !other.attachedRigidbody || !other.attachedRigidbody.TryGetComponent(out CarController car)) return;
            car.AddNuts(1);
            visual.enabled = false;
            hiddenUntil = Time.time + 6f;
            if (car != RaceManager.Instance.Player.car) return;
            AudioHub.Play(GameCatalog.Get.uiMove, .7f);
            Fx.Burst(transform.position, new Color(1f, .75f, .15f), 10, 5f, .14f, .4f);
        }

        void Update()
        {
            if (!visual.enabled && Time.time > hiddenUntil) visual.enabled = true;
            transform.Rotate(0, 150f * Time.deltaTime, 0, Space.Self);
        }
    }
}

using UnityEngine;

namespace TR
{
    public class ItemBox : MonoBehaviour
    {
        float hiddenUntil, phase;
        Transform visual;

        public static void Create(Transform parent, TrackSample s, float offset)
        {
            var go = new GameObject("ItemBox");
            go.transform.SetParent(parent);
            go.transform.SetPositionAndRotation(s.pos + s.right * offset + s.up * 1.15f, Quaternion.LookRotation(s.fwd, s.up));
            var c = go.AddComponent<SphereCollider>();
            c.isTrigger = true;
            c.radius = 1.5f;
            var box = go.AddComponent<ItemBox>();
            box.visual = Instantiate(GameCatalog.Get.itemBox, go.transform).transform;
            box.phase = offset;
        }

        void OnTriggerEnter(Collider other)
        {
            if (!visual.gameObject.activeSelf || !other.attachedRigidbody || !other.attachedRigidbody.TryGetComponent(out ItemHolder holder)) return;
            holder.Give();
            hiddenUntil = Time.time + 3.5f;
            visual.gameObject.SetActive(false);
            Fx.Burst(transform.position, new Color(1f, .7f, .15f), 26, 9f, .28f);
        }

        void Update()
        {
            if (!visual.gameObject.activeSelf && Time.time > hiddenUntil) visual.gameObject.SetActive(true);
            visual.localRotation = Quaternion.Euler(28, Time.time * 80f + phase * 30, 18);
            visual.localPosition = Vector3.up * (Mathf.Sin(Time.time * 2.4f + phase) * .14f);
        }
    }
}

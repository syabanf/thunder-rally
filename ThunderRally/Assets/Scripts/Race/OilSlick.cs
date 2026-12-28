using UnityEngine;

namespace TR
{
    public class OilSlick : MonoBehaviour
    {
        CarController owner;
        float armedAt;

        public static void Drop(CarController car, float d, float lat)
        {
            TrackSample s = car.path.Sample(d - 3.4f);
            var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Destroy(go.GetComponent<Collider>());
            go.name = "OilSlick";
            go.transform.SetPositionAndRotation(s.pos + s.right * lat + s.up * .035f, Quaternion.LookRotation(-s.up, s.fwd));
            go.transform.localScale = new Vector3(3.8f, 3.8f, 1);
            go.GetComponent<Renderer>().sharedMaterial = GameCatalog.Get.oil;
            var c = go.AddComponent<BoxCollider>();
            c.isTrigger = true;
            c.size = new Vector3(.75f, .75f, 1.6f);
            var slick = go.AddComponent<OilSlick>();
            slick.owner = car;
            slick.armedAt = Time.time + .8f;
            Destroy(go, 25f);
        }

        void OnTriggerEnter(Collider other)
        {
            if (!other.attachedRigidbody || !other.attachedRigidbody.TryGetComponent(out CarController car)) return;
            if (car == owner && Time.time < armedAt) return;
            car.SpinOut(1.2f, owner == car ? null : owner);
            Destroy(gameObject);
        }
    }
}

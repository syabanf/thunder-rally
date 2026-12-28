using UnityEngine;

namespace TR
{
    public class BoostPad : MonoBehaviour
    {
        static Mesh quad;

        public static void Create(Transform parent, TrackSample s, float offset)
        {
            var go = new GameObject("BoostPad");
            go.transform.SetParent(parent);
            go.transform.SetPositionAndRotation(s.pos + s.right * offset + s.up * .03f, Quaternion.LookRotation(s.fwd, s.up));
            var c = go.AddComponent<BoxCollider>();
            c.isTrigger = true;
            c.center = Vector3.up * .8f;
            c.size = new Vector3(4.2f, 1.8f, 7f);
            go.AddComponent<MeshFilter>().sharedMesh = Quad();
            go.AddComponent<MeshRenderer>().sharedMaterial = GameCatalog.Get.boostPad;
            go.AddComponent<BoostPad>();
        }

        static Mesh Quad()
        {
            if (quad) return quad;
            quad = new Mesh
            {
                vertices = new[] { new Vector3(-1.9f, 0, -3.2f), new Vector3(1.9f, 0, -3.2f), new Vector3(1.9f, 0, 3.2f), new Vector3(-1.9f, 0, 3.2f) },
                uv = new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) },
                triangles = new[] { 0, 2, 1, 0, 3, 2 }
            };
            quad.RecalculateNormals();
            quad.RecalculateBounds();
            return quad;
        }

        void OnTriggerEnter(Collider other)
        {
            if (!other.attachedRigidbody || !other.attachedRigidbody.TryGetComponent(out CarController car)) return;
            car.Boost(1.1f);
            car.AddNitro(.12f);
            if (RaceManager.Instance.Player.car == car) AudioHub.Play(GameCatalog.Get.whoosh, .8f);
        }
    }
}

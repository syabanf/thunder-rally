using UnityEngine;

namespace TR
{
    /// The garage behind the menus: turntable, current car and camera framing.
    public class Showroom : MonoBehaviour
    {
        public Transform turntable, cam;
        public ReflectionProbe probe;

        GameObject current, mirror;    // the mirror is a flipped copy under the glossy floor
        int shownCar = -1;
        float drop;
        bool close;

        static readonly (Vector3 pos, Vector3 look) Wide = (new Vector3(3.4f, 1.3f, 7.9f), new Vector3(1.75f, .95f, 0));
        static readonly (Vector3 pos, Vector3 look) Near = (new Vector3(-2.6f, 1.75f, 8.3f), new Vector3(-1.05f, .55f, 0));

        void Start()
        {
            QualityGuard.Apply();
            Snap();
            probe.RenderProbe();
        }

        public void Focus(bool onCar) => close = onCar;

        public void Show(int index)
        {
            CarDefinition def = GameCatalog.Get.cars[index];
            if (shownCar != index)
            {
                if (current) { Destroy(current); Destroy(mirror); }
                current = DisplayCopy(def);
                mirror = DisplayCopy(def);
                var twin = mirror.GetComponentInChildren<DriverRig>();
                twin.enabled = false;
                current.GetComponentInChildren<DriverRig>().twin = twin;
                mirror.transform.localScale = new Vector3(1, -1, 1);
                foreach (Renderer r in mirror.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                shownCar = index;
                drop = 1;
            }
            CarVisuals.Paint(current, def, GameSession.GetColor(def));
            CarVisuals.Paint(mirror, def, GameSession.GetColor(def));
        }

        GameObject DisplayCopy(CarDefinition def)
        {
            GameObject go = Instantiate(def.display, turntable);
            go.GetComponent<LODGroup>().ForceLOD(0);
            return go;
        }

        void Snap()
        {
            var (p, l) = close ? Near : Wide;
            cam.SetPositionAndRotation(p, Quaternion.LookRotation(l - p));
        }

        void LateUpdate()
        {
            float dt = Time.unscaledDeltaTime, k = 1 - Mathf.Exp(-3.6f * dt);
            turntable.Rotate(0, 11f * dt, 0);
            var (p, l) = close ? Near : Wide;
            p.y += Mathf.Sin(Time.unscaledTime * .35f) * .06f;
            cam.position = Vector3.Lerp(cam.position, p, k);
            cam.rotation = Quaternion.Slerp(cam.rotation, Quaternion.LookRotation(l - p), k);
            drop = Mathf.MoveTowards(drop, 0, dt * 2.6f);
            if (!current) return;
            current.transform.localPosition = new Vector3(0, drop * drop * .35f, 0);
            mirror.transform.localPosition = -current.transform.localPosition;
        }
    }
}

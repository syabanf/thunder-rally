using UnityEngine;

namespace TR
{
    /// Feeds the TR/Lens pass, which runs with HIGH graphics: blur at speed and rays from the sun.
    public class Lens : MonoBehaviour
    {
        public float rays;

        static readonly int Blur = Shader.PropertyToID("_LensBlur"), Sun = Shader.PropertyToID("_LensSun"), SunColor = Shader.PropertyToID("_LensSunColor");
        Camera cam;

        void Awake() => cam = GetComponent<Camera>();
        void OnDisable() { SetBlur(0); Shader.SetGlobalVector(Sun, Vector4.zero); }

        public static void SetBlur(float amount) => Shader.SetGlobalFloat(Blur, amount);

        void LateUpdate()
        {
            Light sun = RenderSettings.sun;
            float facing = Vector3.Dot(transform.forward, -sun.transform.forward);
            Vector3 at = cam.WorldToViewportPoint(transform.position - sun.transform.forward * 1000f);
            Shader.SetGlobalVector(Sun, new Vector4(at.x, at.y, 0, facing > 0 ? rays * Mathf.SmoothStep(0, 1, facing * 1.6f) : 0));
            Shader.SetGlobalColor(SunColor, sun.color);
        }
    }
}

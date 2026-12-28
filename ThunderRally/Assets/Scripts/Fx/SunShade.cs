using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace TR
{
    /// Moves the pattern of cloud or leaf shadow that the sun casts through its cookie.
    [RequireComponent(typeof(UniversalAdditionalLightData))]
    public class SunShade : MonoBehaviour
    {
        public Vector2 drift;       // metres per second
        public float sway;          // metres, for leaves that move but stay in place

        UniversalAdditionalLightData sun;

        void Awake() => sun = GetComponent<UniversalAdditionalLightData>();

        void Update()
        {
            float t = Time.time;
            sun.lightCookieOffset = drift * t + sway * new Vector2(Mathf.Sin(t * .9f) + .5f * Mathf.Sin(t * 2.3f), Mathf.Sin(t * .7f + 1));
        }
    }
}

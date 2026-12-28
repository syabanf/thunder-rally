using UnityEngine;

namespace TR
{
    [CreateAssetMenu(menuName = "Thunder Rally/Racer")]
    public class CarDefinition : ScriptableObject
    {
        public string id, displayName, className;
        [TextArea] public string blurb;
        public GameObject prefab, display;   // display: the model without its driving parts
        public AudioClip engineLoop;

        [Header("Performance")]
        public float topSpeed = 46f;      // m/s
        public float acceleration = 15f;  // m/s² at standstill
        public float grip = 32f;          // lateral m/s² before downforce
        public float nitroPower = 1f;

        [Header("Paint")]
        public Material paint;            // TR/CarPaint, tinted through _Paint
        public Color[] colors;
        public string[] colorNames;

        public float Stat(int i) => i switch
        {
            0 => Mathf.InverseLerp(42f, 50f, topSpeed),
            1 => Mathf.InverseLerp(12f, 19f, acceleration),
            2 => Mathf.InverseLerp(28f, 37f, grip),
            _ => Mathf.InverseLerp(.7f, 1.35f, nitroPower)
        };
    }
}

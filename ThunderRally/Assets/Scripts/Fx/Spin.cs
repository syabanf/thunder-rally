using UnityEngine;

namespace TR
{
    /// Turns windmill sails.
    public class Spin : MonoBehaviour
    {
        public float degreesPerSecond = 24;

        void Update() => transform.Rotate(0, 0, degreesPerSecond * Time.deltaTime, Space.Self);
    }
}

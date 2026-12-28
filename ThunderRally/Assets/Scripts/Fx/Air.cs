using UnityEngine;

namespace TR
{
    public enum Weather { Clear, Confetti, Pollen, Leaves, Seeds, Sand, Rain, Fireflies, Dust, Snow, Feathers, Embers, Souls }

    /// Small things in the air round the camera: one kind of fleck for each track, and low haze on some.
    public class Air : MonoBehaviour
    {
        const float Lead = .9f;      // seconds of travel that flecks are born ahead, so they have faded in when a fast kart arrives

        Transform eye;
        Vector3 last, ahead;

        public static void Fill(Weather weather, Color haze)
        {
            var air = new GameObject("Air").AddComponent<Air>();
            air.eye = Camera.main.transform;
            air.last = air.eye.position;
            air.LateUpdate();
            Fx.Flecks(air.transform, weather);
            if (haze.a > 0) Fx.Haze(air.transform, haze);
        }

        /// Turns with the camera but stays level, so rain falls straight and haze keeps to the ground.
        void LateUpdate()
        {
            Vector3 step = eye.position - last;
            last = eye.position;
            if (step.magnitude < 5 && Time.deltaTime > 0) ahead = Vector3.Lerp(ahead, step / Time.deltaTime * Lead, 3 * Time.deltaTime);     // a longer step is a camera cut
            transform.SetPositionAndRotation(eye.position + ahead, Quaternion.Euler(0, eye.eulerAngles.y, 0));
        }
    }
}

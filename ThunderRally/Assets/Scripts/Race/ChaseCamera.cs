using System.Collections;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace TR
{
    [RequireComponent(typeof(Camera))]
    public class ChaseCamera : MonoBehaviour
    {
        public Volume volume;
        [System.NonSerialized] public CarController target;
        public bool Orbit { get; set; }

        struct View { public float distance, height, look; public bool rigid; }
        static readonly View[] Views =
        {
            new() { distance = 4.9f, height = 2.35f, look = 1.15f },
            new() { distance = 7f, height = 3.3f, look = 1.2f },
            new() { distance = -1.15f, height = .95f, look = .95f, rigid = true }
        };

        Camera cam;
        ParticleSystem lines;
        ChromaticAberration aberration;
        LensDistortion distortion;
        Vector3 heading = Vector3.forward, up = Vector3.up;
        float shake, fov = 62f, orbitAngle, swing, pullBack;
        int view;
        bool cinematic;

        void Awake()
        {
            cam = GetComponent<Camera>();
            lines = Fx.SpeedLines(transform);
            volume.profile.TryGet(out aberration);
            volume.profile.TryGet(out distortion);
        }

        public void Shake(float amount) => shake = Mathf.Max(shake, amount);

        /// Three quick shots of the circuit before the countdown. Any key skips.
        public IEnumerator Flyover(TrackPath path)
        {
            cinematic = true;
            (float at, float side, float high, float ahead)[] shots = { (.30f, .8f, 11, 60), (.62f, -.8f, 7, 55), (.985f, .8f, 4, 42) };     // side: part of the half width, so the camera stays clear of buildings
            foreach (var s in shots)
            {
                float t = 0;
                while (t < 1.9f)
                {
                    t += Time.deltaTime;
                    TrackSample a = path.Sample(path.Length * s.at + t * 16f), b = path.Sample(path.Length * s.at + s.ahead + t * 12f);
                    transform.position = a.pos + a.right * (s.side * path.HalfWidth) + Vector3.up * (s.high + path.HalfWidth * .15f);
                    transform.LookAt(b.pos + Vector3.up);
                    cam.fieldOfView = 55;
                    if (Skip()) { t = 99; }
                    yield return null;
                }
                if (Skip()) break;
            }
            cinematic = false;
            heading = target.transform.forward;
        }

        public void NextView() => view = (view + 1) % Views.Length;

        static bool Skip() => PhonePad.Pressing || (Keyboard.current?.anyKey.isPressed ?? false) || (Pointer.current?.press.isPressed ?? false) || (Gamepad.current?.buttonSouth.isPressed ?? false);

        void LateUpdate()
        {
            if (!target || cinematic) return;
            float dt = Time.deltaTime;
            if (dt <= 0) return;
            Transform car = target.transform;

            if (Orbit)
            {
                orbitAngle += dt * 22f;
                Vector3 p = car.position + Quaternion.Euler(0, orbitAngle, 0) * new Vector3(0, 1.9f, 5.2f);
                transform.position = Vector3.Lerp(transform.position, p, 1 - Mathf.Exp(-7f * dt));
                transform.LookAt(car.position + Vector3.up * .8f);
                cam.fieldOfView = fov = Mathf.Lerp(fov, 50, 3 * dt);
                Fx.Emit(lines, 0);
                Warp(0, dt);
                Lens.SetBlur(0);
                return;
            }

            if (Keyboard.current?.cKey.wasPressedThisFrame == true || Gamepad.current?.selectButton.wasPressedThisFrame == true) NextView();
            bool back = Keyboard.current?.qKey.isPressed == true || Gamepad.current?.leftShoulder.isPressed == true;
            View v = Views[view];

            float speed = Mathf.Max(target.Speed, 0), k = Mathf.Clamp01(speed / 52f);
            bool nitro = target.NitroActive || target.Boosting;
            Vector3 travel = target.Velocity;
            Vector3 aim = speed > 6f && !target.Spinning ? Vector3.Slerp(car.forward, travel.normalized, .55f) : car.forward;
            if (target.Spinning) aim = heading;
            heading = Vector3.Slerp(heading, aim, 1 - Mathf.Exp(-(v.rigid ? 30f : 8.5f) * dt)).normalized;
            up = Vector3.Slerp(up, Vector3.Slerp(Vector3.up, car.up, .7f), 1 - Mathf.Exp(-6f * dt));

            swing = Mathf.Lerp(swing, target.SteerSmooth * k * .55f, 3f * dt);
            pullBack = Mathf.Lerp(pullBack, (nitro ? .95f : 0) + k * .35f, 3.5f * dt);
            Vector3 dir = v.rigid ? car.forward : heading;
            if (back) dir = -dir;
            Vector3 side = Vector3.Cross(up, dir).normalized;
            float distance = v.rigid ? v.distance : v.distance + pullBack;
            Vector3 focus = car.position + up * v.look;
            Vector3 pos = car.position - dir * distance + up * v.height + side * swing;

            shake = Mathf.MoveTowards(shake, 0, dt * 1.6f);
            float rumble = shake * .32f + (nitro ? .016f : 0) + k * k * .008f;
            float t = Time.time * 27f;
            pos += side * ((Mathf.PerlinNoise(t, 0) - .5f) * rumble * 2) + up * ((Mathf.PerlinNoise(0, t) - .5f) * rumble * 2);

            transform.position = pos;
            transform.rotation = Quaternion.LookRotation(focus + dir * (6f + speed * .1f) - pos, up) * Quaternion.Euler(0, 0, -swing * 2.4f);
            fov = Mathf.Lerp(fov, 58f + k * 15f + (nitro ? 11f : 0), 4f * dt);
            cam.fieldOfView = fov;
            Fx.Emit(lines, nitro ? 95 : Mathf.Clamp01((k - .62f) * 2.4f) * 42f);
            Warp(nitro ? 1 : 0, dt);
            Lens.SetBlur(k * k + (nitro ? .8f : 0));
        }

        void Warp(float amount, float dt)
        {
            aberration.intensity.value = Mathf.Lerp(aberration.intensity.value, amount * .22f, 5f * dt);
            distortion.intensity.value = Mathf.Lerp(distortion.intensity.value, amount * -.2f, 5f * dt);
        }
    }
}

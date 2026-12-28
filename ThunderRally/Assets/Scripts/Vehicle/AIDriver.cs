using System.Collections.Generic;
using UnityEngine;

namespace TR
{
    /// Follows the racing line, brakes for the corners ahead, moves around slower karts, slides for turbos and spends nitro on straights.
    [RequireComponent(typeof(CarController))]
    public class AIDriver : MonoBehaviour
    {
        [System.NonSerialized] public float skill = .95f;       // scales cornering speed and top speed
        [System.NonSerialized] public float laneBias;           // metres off the racing line
        [System.NonSerialized] public IReadOnlyList<Racer> field;
        [System.NonSerialized] public Racer me;

        CarController car;
        float avoid, nitroHold, itemDelay = 3f, slideWait;
        bool sliding;

        void Awake() => car = GetComponent<CarController>();

        void FixedUpdate()
        {
            if (!car.path) return;
            TrackPath path = car.path;
            float v = Mathf.Max(car.Speed, 0);

            Avoid(v);
            TrackSample aim = path.Sample(car.LapDistance + 9f + v * .5f);
            float edge = path.HalfWidth - 1.6f;
            Vector3 target = aim.pos + aim.right * Mathf.Clamp(aim.line + laneBias + avoid, -edge, edge);
            Vector3 local = transform.InverseTransformPoint(target);
            float angle = Mathf.Atan2(local.x, Mathf.Max(local.z, .5f));
            // Pure pursuit: the yaw rate that would carry the car through the aim point.
            float wanted = 2f * Mathf.Sin(angle) * Mathf.Max(v, 6f) / Mathf.Max(new Vector2(local.x, local.z).magnitude, 4f);
            float limit = Mathf.Min(Mathf.Max(v, 3f) / 6.5f, car.GripAt(v) / Mathf.Max(v, 6f));
            CarInput i = default;
            float turn = wanted / limit * 1.15f;
            i.steer = Mathf.Clamp(turn, -1, 1);
            i.drift = Slide(turn, ref i.steer);

            float allowed = CornerSpeed(path, v);
            if (v < allowed - 1f) i.throttle = 1;
            else if (v > allowed + 1.5f) i.brake = Mathf.Clamp01((v - allowed) / 7f);
            else i.throttle = .55f;

            nitroHold -= Time.fixedDeltaTime;
            if (nitroHold <= 0 && car.Nitro > .45f && allowed > car.definition.topSpeed && Random.value < .02f) nitroHold = Random.Range(1f, 2.4f);
            i.nitro = nitroHold > 0 && i.brake <= 0;

            itemDelay -= Time.fixedDeltaTime;
            if (itemDelay <= 0) { i.useItem = true; itemDelay = Random.Range(2f, 6f); }
            car.input = i;

            car.speedScale = skill * Rubber();
        }

        /// Slides through any corner that asks for a steady turn, and lets go for the turbo.
        bool Slide(float turn, ref float steer)
        {
            slideWait -= Time.fixedDeltaTime;
            if (car.Drifting)
            {
                float side = car.SlideSide;
                steer = Mathf.Clamp((turn - side * CarController.SlideYaw) / CarController.SlideSteer, -1, 1);
                if (turn * side < .1f || car.SlideStage == 3) { sliding = false; slideWait = 1f; }
            }
            else if (!sliding && slideWait <= 0 && Mathf.Abs(turn) > .42f && car.Speed > 20f) { sliding = true; slideWait = .8f; }
            else if (sliding && slideWait <= 0) { sliding = false; slideWait = 1f; }     // the hop never became a slide
            return sliding;
        }

        float CornerSpeed(TrackPath path, float v)
        {
            float allowed = 200f;
            for (float d = 0; d < 20f + v * 2.4f; d += 8f)
            {
                float c = Mathf.Abs(path.Sample(car.LapDistance + d).curvature) - .0036f;
                if (c <= .0002f) continue;
                float corner = Mathf.Sqrt(car.definition.grip * .9f * skill / c);
                allowed = Mathf.Min(allowed, Mathf.Sqrt(corner * corner + 2f * 17f * d));
            }
            return allowed;
        }

        void Avoid(float v)
        {
            float want = 0, closest = 26f;
            foreach (Racer r in field)
            {
                if (r.car == car) continue;
                Vector3 rel = transform.InverseTransformPoint(r.car.transform.position);
                if (rel.z < -3f || rel.z > closest || Mathf.Abs(rel.x) > 2.6f) continue;
                if (rel.z > 5f && r.car.Speed > v + 1f) continue;
                closest = rel.z;
                float side = Mathf.Abs(car.Lateral) > car.path.HalfWidth * .55f ? -Mathf.Sign(car.Lateral) : rel.x > 0 ? -1 : 1;
                want = side * 3.4f;
            }
            avoid = Mathf.MoveTowards(avoid, want, 4.5f * Time.fixedDeltaTime);
        }

        /// Keeps the pack within reach of the leading human without teleport-style catch-up.
        float Rubber()
        {
            if (me.id != 0) return 1;                 // the autopilot after a player's finish
            float lead = float.MinValue;
            foreach (Racer r in field) if (r.id != 0) lead = Mathf.Max(lead, r.Progress);
            if (lead == float.MinValue) return 1;
            return 1f + Mathf.Clamp((lead - me.Progress) / 200f, -.09f, .07f);
        }
    }
}

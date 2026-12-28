using System;
using UnityEngine;

namespace TR
{
    public struct CarInput { public float throttle, brake, steer; public bool nitro, drift, useItem; }

    /// Kart handling on a Rigidbody: four suspension rays, tyre grip as accelerations, then hop, slide turbos and nitro.
    /// Online, karts driven elsewhere are Remote: kinematic, and moved from received states.
    [RequireComponent(typeof(Rigidbody))]
    public class CarController : MonoBehaviour
    {
        public const int FL = 0, FR = 1, RL = 2, RR = 3;
        const float Travel = .07f;            // spring compression at rest
        public const float SlideYaw = .8f, SlideSteer = .6f;   // a slide's turn rate, and how far steering bends it
        const float DownforceGrip = .0036f;   // lateral grip gained per (m/s)²
        const float BarrierGap = 1.1f;        // half a kart's width
        const float NetTimeout = .35f;        // seconds a remote kart coasts on its last known velocity
        static readonly float[] SlideStages = { .65f, 1.45f, 2.4f };   // seconds of sliding for each turbo
        static readonly float[] SlideTurbo = { 0, .55f, 1.05f, 1.7f };
        public const int MaxNuts = 10;

        public CarDefinition definition;
        public Transform[] wheels;            // FL FR RL RR, resting at their design height
        public float[] wheelRadius;

        [NonSerialized] public CarInput input;
        [NonSerialized] public TrackPath path;
        [NonSerialized] public bool locked = true;
        [NonSerialized] public float speedScale = 1f;
        [NonSerialized] public float slipstream;     // 0..1, set by RaceManager

        public Rigidbody Body { get; private set; }
        public float Speed { get; private set; }                 // signed forward m/s
        public float Slip { get; private set; }                  // sideways m/s
        public float Nitro { get; private set; } = .35f;
        public bool NitroActive { get; private set; }
        public int Nuts { get; private set; }
        public bool Remote { get; private set; }
        public Vector3 Velocity => Remote ? netVelocity : Body.linearVelocity;
        public bool Boosting => boostTimer > 0;
        public bool Drifting => driftDir != 0;
        public int SlideSide => driftDir;                        // -1 left, 1 right
        public bool Spinning => spinTimer > 0;
        public bool Shielded => shieldTimer > 0;
        public bool Grounded { get; private set; }
        public bool OffRoad { get; private set; }
        public int SlideStage => !Drifting ? 0 : driftTime > SlideStages[2] ? 3 : driftTime > SlideStages[1] ? 2 : driftTime > SlideStages[0] ? 1 : 0;
        public float SteerSmooth { get; private set; }
        public float LapDistance { get; private set; }
        public float Lateral { get; private set; }
        public float[] Compression { get; } = new float[4];
        public bool[] WheelGrounded { get; } = new bool[4];
        public float Rpm01 { get; private set; }
        public int Gear { get; private set; } = 1;
        public bool Reversing => Speed < -1f;

        public event Action<Vector3, float> Impact;              // point, strength in m/s
        public event Action<int> SlideTurboFired;                // stage 1 to 3
        public event Action<CarController> SpunOut;              // culprit, or null
        public event Action Landed;

        /// Lateral grip in m/s² at a given speed; the AI plans its corners with this.
        public float GripAt(float speed) => definition.grip + speed * speed * DownforceGrip;

        static readonly int GroundMask = 1 << 6;
        readonly Vector3[] anchors = new Vector3[4];
        float boostTimer, spinTimer, shieldTimer, airTime, badTime, driftTime, ghostTimer, hopTimer, netTime;
        bool driftHeld;
        Vector3 netPosition, netVelocity;
        Quaternion netRotation;
        int driftDir, pathIndex = -1;
        BoxCollider box;

        void Awake()
        {
            Body = GetComponent<Rigidbody>();
            box = GetComponentInChildren<BoxCollider>();
            for (int i = 0; i < 4; i++) anchors[i] = wheels[i].localPosition;
            Body.centerOfMass = new Vector3(0, .28f, (anchors[FL].z + anchors[RL].z) * .5f);
            Body.maxAngularVelocity = 12f;
        }

        public void AddNitro(float amount) => Nitro = Mathf.Clamp01(Nitro + amount);
        public void AddNuts(int n) => Nuts = Mathf.Clamp(Nuts + n, 0, MaxNuts);
        public void Boost(float seconds) => boostTimer = Mathf.Max(boostTimer, seconds);
        public void Shield(float seconds) => shieldTimer = seconds;

        public void SpinOut(float seconds, CarController by = null)
        {
            if (Remote || Shielded || Spinning || ghostTimer > 0) return;   // a remote kart's owner decides its hits
            spinTimer = seconds;
            EndDrift(false);
            boostTimer = 0;
            AddNuts(-3);
            SpunOut?.Invoke(by);
        }

        /// The owner of a remote kart reported a hit.
        public void ShowSpin(CarController by) => SpunOut?.Invoke(by);

        public void SetRemote(bool on)
        {
            Remote = on;
            Body.isKinematic = on;
            if (!on) Body.linearVelocity = netVelocity;
        }

        /// Nitro, boost, shield, spin, off road, slide left, slide right, then two bits of slide stage.
        public int Flags => (NitroActive ? 1 : 0) | (Boosting ? 2 : 0) | (Shielded ? 4 : 0) | (Spinning ? 8 : 0) | (OffRoad ? 16 : 0)
            | (driftDir < 0 ? 32 : 0) | (driftDir > 0 ? 64 : 0) | SlideStage << 7;

        public void Receive(Vector3 position, Quaternion rotation, Vector3 velocity, float steer, int flags)
        {
            netPosition = position; netRotation = rotation; netVelocity = velocity;
            netTime = Time.time;
            SteerSmooth = steer;
            NitroActive = (flags & 1) != 0;
            boostTimer = (flags & 2) != 0 ? NetTimeout : 0;
            shieldTimer = (flags & 4) != 0 ? NetTimeout : 0;
            spinTimer = (flags & 8) != 0 ? NetTimeout : 0;
            OffRoad = (flags & 16) != 0;
            driftDir = (flags & 32) != 0 ? -1 : (flags & 64) != 0 ? 1 : 0;
            int stage = flags >> 7 & 3;
            driftTime = stage == 0 ? 0 : SlideStages[stage - 1] + .01f;
        }

        void FollowNetwork(float dt)
        {
            LapDistance = path.Project(Body.position, ref pathIndex, out float lat, out _);
            Lateral = lat;
            Grounded = true;
            for (int i = 0; i < 4; i++) { WheelGrounded[i] = true; Compression[i] = Travel; }
            Speed = Vector3.Dot(netVelocity, transform.forward);
            Slip = Vector3.Dot(netVelocity, transform.right);
            UpdateGearbox();
            if (netTime <= 0) return;                       // still waiting on the grid
            float age = Time.time - netTime;
            if (age > NetTimeout) netVelocity = Vector3.MoveTowards(netVelocity, Vector3.zero, 30f * dt);
            Vector3 target = netPosition + netVelocity * Mathf.Min(age, NetTimeout);
            Vector3 next = Body.position + netVelocity * dt;
            float k = Vector3.Distance(next, target) > 12f ? 1 : 1 - Mathf.Exp(-9f * dt);
            Body.MovePosition(Vector3.Lerp(next, target, k));
            Body.MoveRotation(Quaternion.Slerp(Body.rotation, netRotation, 1 - Mathf.Exp(-14f * dt)));
        }

        void FixedUpdate()
        {
            float dt = Time.fixedDeltaTime;
            boostTimer -= dt; spinTimer -= dt; shieldTimer -= dt; hopTimer -= dt;
            if (Remote) { FollowNetwork(dt); return; }
            if (ghostTimer > 0 && (ghostTimer -= dt) <= 0) box.excludeLayers = 0;

            Suspension(out Vector3 normal, out int contacts);
            bool wasAir = !Grounded && airTime > .6f;
            Grounded = contacts >= 2;
            if (path)
            {
                LapDistance = path.Project(Body.position, ref pathIndex, out float lat, out float height);
                Lateral = lat;
                Barriers(lat, height, dt);
            }

            Vector3 v = Body.linearVelocity;
            Vector3 fwd = Vector3.ProjectOnPlane(transform.forward, normal).normalized;
            Vector3 right = Vector3.Cross(normal, fwd);
            Speed = Vector3.Dot(v, fwd);
            Slip = Vector3.Dot(v, right);
            UpdateGearbox();

            if (locked)
            {
                Body.AddForce(-(fwd * Speed + right * Slip) * 10f, ForceMode.Acceleration);
                NitroActive = false;
                return;
            }

            if (Grounded && input.drift && !driftHeld && !Spinning && hopTimer <= 0) Hop(normal);
            driftHeld = input.drift;
            if (!Grounded) { Airborne(dt); return; }
            if (wasAir) Landed?.Invoke();
            airTime = 0;
            Drive(fwd, dt);
            Steer(normal, right, dt);
        }

        void Hop(Vector3 normal)
        {
            hopTimer = .3f;
            Body.AddForce(normal * 3.6f, ForceMode.VelocityChange);
        }

        void Suspension(out Vector3 normal, out int contacts)
        {
            float quarter = Body.mass * .25f;
            float k = quarter * 9.81f / Travel, c = 1.5f * Mathf.Sqrt(k * quarter);
            normal = Vector3.zero;
            contacts = 0;
            Vector3 upv = transform.up;
            for (int i = 0; i < 4; i++)
            {
                Vector3 origin = transform.TransformPoint(anchors[i] + Vector3.up * .6f);
                float reach = .6f + wheelRadius[i] + Travel;
                WheelGrounded[i] = Physics.Raycast(origin, -upv, out RaycastHit hit, reach + .12f, GroundMask, QueryTriggerInteraction.Ignore);
                Compression[i] = WheelGrounded[i] ? reach - hit.distance : -.12f;
                if (!WheelGrounded[i]) continue;
                contacts++;
                normal += hit.normal;
                float closing = -Vector3.Dot(Body.GetPointVelocity(origin), hit.normal);
                float force = Mathf.Clamp(k * Compression[i] + c * closing, 0, k * .42f);
                Body.AddForceAtPosition(hit.normal * force, transform.TransformPoint(anchors[i]));
            }
            normal = contacts > 0 ? normal.normalized : Vector3.up;
        }

        void Drive(Vector3 fwd, float dt)
        {
            float throttle = Spinning ? 0 : input.throttle, brake = Spinning ? 0 : input.brake;

            bool wantsNitro = input.nitro && !Spinning && throttle > .1f && Speed > 5f;
            NitroActive = wantsNitro && Nitro > (NitroActive ? 0 : .06f);
            if (NitroActive) AddNitro(-.24f / definition.nitroPower * dt);
            else AddNitro((.022f + slipstream * .07f) * dt);

            float top = definition.topSpeed * speedScale * (1 + slipstream * .05f + Nuts * .006f);
            float accel = definition.acceleration;
            if (NitroActive) { top *= 1.17f; accel *= 1.55f; }
            if (Boosting) { top *= 1.2f; accel *= 2.1f; throttle = 1; }
            OffRoad = path && Mathf.Abs(Lateral) > path.HalfWidth + 1.4f;
            if (OffRoad) top *= .62f;

            float a = 0;
            if (throttle > 0 && Speed > -1f) a = Speed < top ? accel * throttle * (1 - Mathf.Pow(Mathf.Max(Speed, 0) / top, 1.7f)) : 0;
            if (Speed > top) a -= Mathf.Min((Speed - top) * 1.4f, 16f);
            if (brake > 0) a = Speed > .8f ? -30f * brake : Speed > -13f ? -9f * brake : 0;
            else if (throttle > 0 && Speed <= -1f) a = 25f;
            else if (throttle <= 0) a -= Mathf.Clamp(Speed, -1, 1) * (2.2f + Mathf.Abs(Speed) * .035f);
            if (Spinning) a = -Mathf.Clamp(Speed, -1, 1) * 11f;

            // Pull along the direction of travel in a slide, so drifts carry speed.
            Vector3 dir = Drifting ? Vector3.Slerp(fwd, Body.linearVelocity.normalized, .5f) : fwd;
            Body.AddForce(dir * a, ForceMode.Acceleration);
        }

        void Steer(Vector3 normal, Vector3 right, float dt)
        {
            float steer = Spinning ? 0 : Mathf.Clamp(input.steer, -1, 1);
            SteerSmooth = Mathf.MoveTowards(SteerSmooth, steer, (Mathf.Abs(steer) < Mathf.Abs(SteerSmooth) ? 7f : 4.2f) * dt);

            float speed = Mathf.Abs(Speed), grip = GripAt(speed) * (OffRoad ? .7f : 1f);
            float maxYaw = Mathf.Min(speed / 6.5f, grip / Mathf.Max(speed, 6f));

            if (!Drifting && input.drift && Mathf.Abs(steer) > .3f && Speed > 12f && !Spinning && hopTimer <= .05f) { driftDir = (int)Mathf.Sign(steer); driftTime = 0; }
            float yawTarget, lateralGrip, bite;
            if (Drifting)
            {
                driftTime += dt;
                yawTarget = maxYaw * (driftDir * SlideYaw + SteerSmooth * SlideSteer);
                lateralGrip = grip;
                bite = 2.7f;
                if (Slip * driftDir < -.8f * speed) yawTarget = 0;      // past about 40 degrees the kart would swap ends
                AddNitro(Mathf.Clamp01(Mathf.Abs(Slip) / 9f) * .19f * dt);
                if (Speed < 8f || OffRoad) EndDrift(false);
                else if (!input.drift) EndDrift(true);
            }
            else
            {
                yawTarget = maxYaw * SteerSmooth * (Speed < -.5f ? -1 : 1);
                lateralGrip = grip * 1.25f;
                bite = 11f;
            }

            float yaw = Vector3.Dot(Body.angularVelocity, normal);
            Body.AddTorque(normal * ((yawTarget - yaw) * (Drifting ? 5.5f : 9f)), ForceMode.Acceleration);
            Body.AddForce(right * Mathf.Clamp(-Slip * bite, -lateralGrip, lateralGrip), ForceMode.Acceleration);
            if (hopTimer <= 0) Body.AddForce(-normal * (3f + speed * speed * .0022f), ForceMode.Acceleration);   // keeps the kart planted over crests
        }

        void EndDrift(bool reward)
        {
            if (!Drifting) return;
            int stage = SlideStage;
            driftDir = 0;
            if (!reward || stage == 0) return;
            Boost(SlideTurbo[stage]);
            SlideTurboFired?.Invoke(stage);
        }

        void Airborne(float dt)
        {
            airTime += dt;
            if (airTime > .3f) EndDrift(false);
            NitroActive = false;
            if (airTime > .5f) AddNitro(.12f * dt);
            Vector3 up = path ? path.Sample(LapDistance).up : Vector3.up;
            Vector3 align = Vector3.Cross(transform.up, up) * 9f - Body.angularVelocity * 2.2f;
            Body.AddTorque(align + Vector3.up * (input.steer * (airTime < .5f ? 4f : 1.2f)), ForceMode.Acceleration);
            Body.AddForce(Vector3.down * 6f, ForceMode.Acceleration);
        }

        /// Barriers are solved against the track outline: cheaper than wall meshes and nothing tunnels through at 300 km/h.
        void Barriers(float lat, float height, float dt)
        {
            TrackSample s = path.Sample(LapDistance);
            float limit = lat > 0 ? path.Data.right - BarrierGap : path.Data.left - BarrierGap;
            float over = Mathf.Abs(lat) - limit;
            if (over > 0 && height < 6f)
            {
                Vector3 outward = s.right * Mathf.Sign(lat);
                Vector3 v = Body.linearVelocity;
                float hit = Vector3.Dot(v, outward);
                Body.position -= outward * Mathf.Min(over, .6f);
                if (hit > 0)
                {
                    v -= outward * (hit * 1.18f);
                    v *= 1 - Mathf.Clamp(hit * .011f, .001f, .3f);
                    Body.linearVelocity = v;
                    Impact?.Invoke(Body.position + outward * .95f + s.up * .5f, hit);
                }
                float turn = Vector3.SignedAngle(transform.forward, s.fwd * (Speed >= 0 ? 1 : -1), s.up) * Mathf.Deg2Rad;
                Body.AddTorque(s.up * Mathf.Clamp(turn * 14f, -9f, 9f), ForceMode.Acceleration);
            }

            bool bad = height < -3f || Vector3.Dot(transform.up, s.up) < .25f || (!locked && !Spinning && input.throttle > .5f && Mathf.Abs(Speed) < 1.5f);
            badTime = bad ? badTime + dt : 0;
            if (badTime > (height < -3f ? .1f : 1.8f)) Respawn();
        }

        public void Respawn()
        {
            TrackSample s = path.Sample(LapDistance);
            Place(s.pos + s.right * Mathf.Clamp(Lateral, -path.HalfWidth + 3, path.HalfWidth - 3) * .5f, s);
            Body.linearVelocity = s.fwd * 14f;
            ghostTimer = 1.6f;
            box.excludeLayers = 1 << gameObject.layer;
        }

        public void Place(Vector3 pos, TrackSample s)
        {
            badTime = airTime = spinTimer = 0;
            EndDrift(false);
            pathIndex = -1;
            Quaternion rot = Quaternion.LookRotation(s.fwd, s.up);
            transform.SetPositionAndRotation(pos + s.up * .04f, rot);
            Body.position = transform.position;
            Body.rotation = rot;
            Body.linearVelocity = Body.angularVelocity = Vector3.zero;
            LapDistance = path.Project(pos, ref pathIndex, out float lat, out _);
            Lateral = lat;
        }

        void UpdateGearbox()
        {
            float x = Mathf.Clamp01(Mathf.Abs(Speed) / (definition.topSpeed * 1.17f)) * 6f;
            int gear = Mathf.Clamp((int)x + 1, 1, 6);
            if (gear > Gear || x < Gear - 1.15f) Gear = gear;
            float within = Mathf.Clamp01(x - (Gear - 1));
            float target = Gear == 1 ? Mathf.Lerp(.16f, 1f, within) : Mathf.Lerp(.55f, 1f, within);
            if (locked) target = .16f + input.throttle * .7f;
            Rpm01 = Mathf.MoveTowards(Rpm01, Mathf.Clamp01(target + (Drifting ? .1f : 0)), 3.2f * Time.fixedDeltaTime);
        }

        void OnCollisionEnter(Collision c)
        {
            if (c.gameObject.layer != gameObject.layer) return;
            float strength = c.relativeVelocity.magnitude;
            Impact?.Invoke(c.GetContact(0).point, strength);
            var other = c.rigidbody ? c.rigidbody.GetComponent<CarController>() : null;
            if (other && (NitroActive || Boosting) && !(other.NitroActive || other.Boosting) && strength > 6f) other.SpinOut(1.3f, this);
        }
    }
}

using System;
using UnityEngine;
using Random = UnityEngine.Random;

namespace TR
{
    /// Brings a driver to life: turns the wheel with both hands on it, looks around, reacts and makes faces.
    /// Reads the kart's state only, so remote karts act the same. Without a kart (garage) it idles and shows off.
    public class DriverRig : MonoBehaviour
    {
        public enum Part { Hips, Spine, Chest, Neck, Head, UpperArmL, ForearmL, HandL, UpperArmR, ForearmR, HandR, EarL, EarR, Tail }
        static readonly int[] Parent = { -1, 0, 1, 2, 3, 2, 5, 6, 2, 8, 9, 4, 4, 0 };

        public string id;                    // picks the DriverStyle
        public Transform[] bones;            // by Part; ears and tail may be missing
        public Transform wheel;              // sibling of this transform, same frame
        public Vector3 wheelAxis;            // from the dash to the driver
        public SkinnedMeshRenderer face;
        [NonSerialized] public Racer racer;
        [NonSerialized] public DriverRig twin;      // the garage reflection: copies this pose

        // Everything below is in this transform's frame. turn is a bone's rotation away from its rest pose.
        readonly Vector3[] restPos = new Vector3[Parent.Length], pos = new Vector3[Parent.Length];
        readonly Quaternion[] restLocal = new Quaternion[Parent.Length], restRot = new Quaternion[Parent.Length], turn = new Quaternion[Parent.Length];
        Quaternion wheelRest;
        readonly int[] shapes = new int[4];
        readonly float[] mood = new float[4];     // blink, open, happy, angry
        readonly float[] reach = new float[2];    // 0 hand on the wheel, 1 hand free; left, right
        readonly Vector3[] gestures = new Vector3[2];

        CarController car;
        DriverStyle style;
        Quaternion carriage = Quaternion.identity, bearing = Quaternion.identity;      // the pose's body and head
        Vector3 lastVelocity;
        float phase, wheelAngle, lean, nod, look, slump, bounce, bounceSpeed, ear, earSpeed;
        float blinkAt, cheerUntil, angryUntil, throwAt = -9, greetUntil, winUntil, actAt, glanceUntil, glance;
        int lastPlace;

        void Awake()
        {
            car = GetComponentInParent<CarController>();
            style = DriverStyle.Of[id];
            phase = Random.value * 10f;
            blinkAt = Time.time + Random.Range(.5f, 3f);
            actAt = Time.time + Random.Range(2f, 4f);
            Quaternion inverse = Quaternion.Inverse(transform.rotation);
            for (int i = 0; i < bones.Length; i++)
            {
                turn[i] = Quaternion.identity;
                if (!bones[i]) continue;
                restLocal[i] = bones[i].localRotation;
                restRot[i] = inverse * bones[i].rotation;
                restPos[i] = pos[i] = transform.InverseTransformPoint(bones[i].position);
            }
            wheelRest = wheel.localRotation;
            string[] names = { "Blink", "Open", "Happy", "Angry" };
            for (int i = 0; i < 4; i++) shapes[i] = face.sharedMesh.GetBlendShapeIndex(names[i]);
        }

        void OnEnable()
        {
            if (!car) { Greet(); return; }
            car.SpunOut += OnSpun;
            car.SlideTurboFired += OnTurbo;
            car.Landed += OnLanded;
            car.Impact += OnImpact;
        }

        void OnDisable()
        {
            if (!car) return;
            car.SpunOut -= OnSpun;
            car.SlideTurboFired -= OnTurbo;
            car.Landed -= OnLanded;
            car.Impact -= OnImpact;
        }

        public void Throw() => throwAt = Time.time;
        void Greet() => greetUntil = Time.time + 2.6f;
        void Cheer(float seconds) => cheerUntil = Mathf.Max(cheerUntil, Time.time + seconds);
        void Grumble(float seconds) => angryUntil = Mathf.Max(angryUntil, Time.time + seconds);
        void OnSpun(CarController by) => Grumble(3.5f);
        void OnTurbo(int stage) => Cheer(.5f + stage * .4f);
        void OnLanded() => bounceSpeed -= 1.3f;
        void OnImpact(Vector3 point, float strength)
        {
            bounceSpeed += Mathf.Min(strength * .06f, .8f);
            if (strength > 5f) Grumble(1.2f);
        }

        void LateUpdate()
        {
            float dt = Mathf.Min(Time.deltaTime, .05f), t = Time.time + phase;
            if (dt <= 0) return;
            bool dizzy = car && car.Spinning, boost = car && (car.Boosting || car.NitroActive), done = racer != null && racer.finished;
            bool won = done && racer.place <= 3, lost = done && !won;
            if (car) Drive(dt, dizzy); else ShowOff(t);
            React();
            Pose pose = Choose(won);
            float follow = 1 - Mathf.Exp(-6f * dt);
            carriage = Quaternion.Slerp(carriage, pose.Body(t), follow);
            bearing = Quaternion.Slerp(bearing, pose.Head(t), follow);

            // Body: breathing and engine shake, weight thrown about by the kart, lean into the corner.
            float shake = car ? Mathf.Clamp01(Mathf.Abs(car.Speed) / 40f) : 0;
            bounceSpeed += (-bounce * 160f - bounceSpeed * 11f) * dt;
            bounce += bounceSpeed * dt;
            transform.localPosition = new Vector3(0, bounce * .12f + Mathf.Sin(t * 31f) * .004f * shake, 0);
            slump = Mathf.MoveTowards(slump, lost ? 1 : 0, dt * 1.5f);
            float breath = Mathf.Sin(t * 2.1f) * 1.4f;
            Quaternion spine = Quaternion.Euler(nod + breath + slump * 13f - bounce * 30f, lean * 5f, -lean * 8f) * carriage;
            turn[(int)Part.Hips] = Quaternion.identity;
            turn[(int)Part.Spine] = turn[(int)Part.Chest] = Quaternion.Slerp(Quaternion.identity, spine, .6f);

            // Head: looks where the kart goes, stays level, circles when dizzy.
            float yaw = Time.time < glanceUntil ? glance : wheelAngle * .5f + Mathf.PerlinNoise1D(t * .35f) * 16f - 8f;
            look = Mathf.Lerp(look, yaw, 1 - Mathf.Exp(-7f * dt));
            Quaternion head = dizzy
                ? Quaternion.Euler(Mathf.Sin(t * 11f) * 17f, Mathf.Cos(t * 7f) * 12f, Mathf.Cos(t * 11f) * 17f)
                : Quaternion.Euler(-nod * .8f + slump * 20f + bounce * 45f - breath + (boost ? Mathf.Sin(t * 47f) * 1.2f : 0), look, lean * 9f) * bearing;
            turn[(int)Part.Neck] = Quaternion.Slerp(Quaternion.identity, head, .3f);
            turn[(int)Part.Head] = Quaternion.Slerp(Quaternion.identity, head, .75f);

            // Ears fold back with speed and swing with the kart.
            earSpeed += ((-(shake * 16f + (boost ? 16f : 0) + slump * 30f + mood[3] * 10f) + bounce * 160f - ear) * 90f - earSpeed * 8f) * dt;
            ear = Mathf.Clamp(ear + earSpeed * dt, -60f, 30f);
            float flick = Mathf.Max(0, Mathf.Sin(t * 1.3f) - .97f) * 500f;
            turn[(int)Part.EarL] = Quaternion.Euler(ear, 0, -lean * 7f + flick);
            turn[(int)Part.EarR] = Quaternion.Euler(ear + Mathf.Sin(t * 9f) * 2f * shake, 0, -lean * 7f);
            turn[(int)Part.Tail] = Quaternion.Euler(0, Mathf.Sin(t * (2.5f + mood[2] * 7f)) * (12f + mood[2] * 16f), 0);

            for (int i = 0; i <= (int)Part.Head; i++) Solve(i);
            wheel.localRotation = Quaternion.AngleAxis(wheelAngle, wheelAxis) * wheelRest;
            bool corner = pose == style.drive && Mathf.Abs(wheelAngle) > 20f;       // takes both hands
            Arm(Part.UpperArmL, 0, dt, t, dizzy, corner ? null : pose.left?.At(t * pose.speed));
            Arm(Part.UpperArmR, 1, dt, t, dizzy, corner ? null : pose.right?.At(t * pose.speed));
            for (int i = (int)Part.EarL; i < bones.Length; i++) if (bones[i]) Solve(i);
            Express(dt, t, dizzy, boost, won, lost);
            if (twin) Copy(twin);
        }

        Pose Choose(bool won)
        {
            float now = Time.time;
            if (won || now < winUntil) return style.win;
            if (now < greetUntil) return style.greet;
            if (now < cheerUntil) return style.cheer;
            if (now < angryUntil) return style.angry;
            return !car || car.locked ? style.idle : style.drive;
        }

        void Copy(DriverRig to)
        {
            to.transform.localPosition = transform.localPosition;
            to.wheel.localRotation = wheel.localRotation;
            for (int i = 0; i < bones.Length; i++) if (bones[i]) to.bones[i].localRotation = bones[i].localRotation;
            foreach (int s in shapes) to.face.SetBlendShapeWeight(s, face.GetBlendShapeWeight(s));
        }

        void Drive(float dt, bool dizzy)
        {
            Vector3 v = car.Velocity, a = transform.InverseTransformDirection((v - lastVelocity) / dt);
            lastVelocity = v;
            float steer = car.SteerSmooth;
            if (car.Drifting) steer = Mathf.Lerp(steer, -car.SlideSide * .7f, .75f);      // opposite lock
            if (dizzy) steer = Mathf.Sin(Time.time * 17f);
            float k = 1 - Mathf.Exp(-12f * dt);
            wheelAngle = Mathf.Lerp(wheelAngle, steer * 58f, k);
            lean = Mathf.Lerp(lean, Mathf.Clamp(car.Drifting ? car.SlideSide * 1.3f : car.SteerSmooth, -1.3f, 1.3f), k * .6f);
            nod = Mathf.Lerp(nod, Mathf.Clamp(-a.z * .35f, -9f, 9f) + (car.NitroActive || car.Boosting ? -5f : 0), k * .35f);
            if (car.Reversing) { glance = 75f; glanceUntil = Time.time + .2f; }
        }

        /// Garage: rocks the wheel, looks at the camera and does something every few seconds.
        void ShowOff(float t)
        {
            wheelAngle = Mathf.Sin(t * .9f) * 22f + Mathf.Sin(t * 2.3f) * 8f;
            lean = wheelAngle / 45f;
            nod = 0;
            Camera cam = Camera.main;
            if (cam)
            {
                Vector3 to = transform.InverseTransformPoint(cam.transform.position);
                float yaw = Mathf.Atan2(to.x, to.z) * Mathf.Rad2Deg;
                if (Mathf.Abs(yaw) < 110f) { glance = Mathf.Clamp(yaw, -62f, 62f); glanceUntil = Time.time + .2f; }
            }
            if (Time.time < actAt) return;
            actAt = Time.time + Random.Range(5f, 8f);
            switch (Random.Range(0, 4))
            {
                case 0: Cheer(2.2f); break;
                case 1: Grumble(2f); break;
                case 2: winUntil = Time.time + 3f; break;
                default: Greet(); break;
            }
        }

        /// Gloats after passing someone, scowls after being passed, and eyes any kart alongside.
        void React()
        {
            if (racer == null || racer.finished || car.locked) return;
            if (lastPlace != racer.place)
            {
                if (lastPlace > racer.place) Cheer(1.3f);
                else if (lastPlace > 0) Grumble(1.8f);
                lastPlace = racer.place;
            }
            if (Time.time < glanceUntil + 1.2f) return;
            foreach (Racer r in RaceManager.Instance.Racers)
            {
                if (r == racer) continue;
                Vector3 to = transform.InverseTransformPoint(r.car.transform.position);
                if (to.sqrMagnitude > 30f || Mathf.Abs(to.x) < 1.2f || to.z < -2f) continue;
                glance = Mathf.Clamp(Mathf.Atan2(to.x, to.z) * Mathf.Rad2Deg, -65f, 65f);
                glanceUntil = Time.time + .8f;
                break;
            }
        }

        void Express(float dt, float t, bool dizzy, bool boost, bool won, bool lost)
        {
            if (Time.time > blinkAt + .16f) blinkAt = Time.time + (Random.value < .2f ? .12f : Random.Range(1.6f, 4.5f));
            bool cheer = Time.time < Mathf.Max(cheerUntil, greetUntil, winUntil) || won, angry = !cheer && (Time.time < angryUntil || lost);
            float happy = cheer ? 1 : boost ? .8f : 0;
            float open = dizzy ? .75f + Mathf.Sin(t * 13f) * .25f : cheer ? .65f + Mathf.Sin(t * 9f) * .35f : boost ? .7f : angry ? .2f + Mathf.Max(0, Mathf.Sin(t * 12f)) * .35f : 0;
            float shut = Time.time > blinkAt ? 1 : dizzy ? .55f : lost ? .35f : 0;
            float k = 1 - Mathf.Exp(-14f * dt);
            mood[0] = Mathf.Lerp(mood[0], shut, 1 - Mathf.Exp(-45f * dt));
            mood[1] = Mathf.Lerp(mood[1], open, k);
            mood[2] = Mathf.Lerp(mood[2], happy, k);
            mood[3] = Mathf.Lerp(mood[3], angry && !dizzy ? 1 : 0, k);
            if (!face.isVisible) return;
            for (int i = 0; i < 4; i++) face.SetBlendShapeWeight(shapes[i], 100f * (i >= 2 ? mood[i] * (1 - mood[0]) : mood[i]));
        }

        /// Hand on the turning rim, or off it where the pose wants it. s: 0 left, 1 right.
        void Arm(Part upper, int s, float dt, float t, bool dizzy, Vector3? off)
        {
            int u = (int)upper, f = u + 1, h = u + 2, chest = (int)Part.Chest;
            float side = s == 0 ? -1 : 1, thrown = Time.time - throwAt;
            Quaternion body = turn[chest];
            Vector3 shoulder = pos[chest] + body * (restPos[u] - restPos[chest]);
            float l1 = Vector3.Distance(restPos[u], restPos[f]), l2 = Vector3.Distance(restPos[f], restPos[h]), arm = l1 + l2;

            Quaternion spun = Quaternion.AngleAxis(wheelAngle, wheelAxis);
            Vector3 grip = wheel.localPosition - transform.localPosition + spun * (restPos[h] - wheel.localPosition);
            bool free = true;
            Vector3 gesture = default;                       // from the shoulder, in arm lengths
            if (dizzy) gesture = new Vector3(side * (.55f + .25f * Mathf.Sin(t * 19f + s)), .6f + .3f * Mathf.Cos(t * 23f + s * 2), .3f);
            else if (s == 1 && thrown < .55f) gesture = Vector3.Lerp(new Vector3(.45f, .7f, -.35f), new Vector3(.1f, .45f, .85f), Mathf.InverseLerp(.18f, .34f, thrown));
            else if (off is { } hand) gesture = new Vector3(hand.x * side, hand.y, hand.z);
            else free = false;
            reach[s] = Mathf.MoveTowards(reach[s], free ? 1 : 0, dt * 6.5f);
            float w = Mathf.SmoothStep(0, 1, reach[s]);
            if (free) gestures[s] = reach[s] < .2f ? gesture : Vector3.Lerp(gestures[s], gesture, 1 - Mathf.Exp(-22f * dt));
            Vector3 target = Vector3.Lerp(grip, shoulder + gestures[s] * arm, w) + Vector3.up * (Mathf.Sin(w * Mathf.PI) * arm * .12f);

            // Two bones: bend at the elbow, elbow kept on the side it rests on.
            Vector3 to = target - shoulder;
            float d = Mathf.Clamp(to.magnitude, Mathf.Abs(l1 - l2) + .02f, arm * .995f);
            to.Normalize();
            Vector3 pole = body * (restPos[f] - restPos[u]) + new Vector3(side * .1f, -.1f, 0) * l1;
            pole = Vector3.ProjectOnPlane(pole, to).normalized;
            float along = (l1 * l1 - l2 * l2 + d * d) / (2 * d);
            Vector3 elbow = shoulder + to * along + pole * Mathf.Sqrt(Mathf.Max(l1 * l1 - along * along, 0));
            Quaternion upperTurn = Quaternion.FromToRotation(body * (restPos[f] - restPos[u]), elbow - shoulder) * body;
            Quaternion foreTurn = Quaternion.FromToRotation(upperTurn * (restPos[h] - restPos[f]), shoulder + to * d - elbow) * upperTurn;
            Quaternion handTurn = Quaternion.Slerp(spun, foreTurn, w);
            Place(u, body, upperTurn);
            Place(f, upperTurn, foreTurn);
            Place(h, foreTurn, handTurn);
        }

        /// Applies turn[i], given relative to the parent, and stores the total turn and position.
        void Solve(int i)
        {
            int p = Parent[i];
            Quaternion own = turn[i], up = p < 0 ? Quaternion.identity : turn[p];
            pos[i] = p < 0 ? restPos[i] : pos[p] + up * (restPos[i] - restPos[p]);
            Place(i, up, up * own);
        }

        void Place(int i, Quaternion parentTurn, Quaternion total)
        {
            bones[i].localRotation = restLocal[i] * (Quaternion.Inverse(restRot[i]) * Quaternion.Inverse(parentTurn) * total * restRot[i]);
            turn[i] = total;
        }
    }
}

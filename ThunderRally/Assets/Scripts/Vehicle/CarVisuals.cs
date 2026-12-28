using UnityEngine;

namespace TR
{
    /// Everything about a kart that is only for show: wheels, body lean, flames, sparks, smoke, grit, skid marks, contact shadow, shield.
    [RequireComponent(typeof(CarController))]
    public class CarVisuals : MonoBehaviour
    {
        public Transform chassis;            // body and wheels; turns on its own in a spin-out
        public Transform body;
        public Transform[] exhausts;

        CarController car;
        ParticleSystem[] flames, smoke, grit, slide;
        TrailRenderer[] skids;
        ParticleSystem sparks;
        GameObject shield, contactShadow;
        TrackDefinition track;
        readonly float[] spin = new float[4];
        Vector3 lastVelocity;
        float roll, pitch, twirl, sparkCooldown;
        float[] restY;

        /// Slide turbo colours, shared with the HUD.
        public static readonly Color[] StageColors = { new(1f, 1f, 1f), new(.25f, .75f, 1f), new(1f, .55f, .08f), new(1f, .2f, .75f) };
        static readonly int PaintId = Shader.PropertyToID("_Paint");

        /// Paints one car without touching the shared material assets.
        public static void Paint(GameObject root, CarDefinition def, int color)
        {
            foreach (Renderer r in root.GetComponentsInChildren<Renderer>(true))
            {
                Material[] mats = r.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < mats.Length; i++)
                {
                    if (mats[i].name != def.paint.name) continue;
                    mats[i] = new Material(def.paint) { name = def.paint.name };
                    mats[i].SetColor(PaintId, def.colors[color]);
                    changed = true;
                }
                if (changed) r.sharedMaterials = mats;
            }
        }

        void Awake()
        {
            car = GetComponent<CarController>();
            restY = new float[4];
            for (int i = 0; i < 4; i++) restY[i] = car.wheels[i].localPosition.y;

            GameCatalog cat = GameCatalog.Get;
            flames = new ParticleSystem[exhausts.Length];
            for (int i = 0; i < exhausts.Length; i++) flames[i] = Fx.Flame(exhausts[i]);
            track = RaceManager.Instance.track;
            smoke = new ParticleSystem[2];
            grit = new ParticleSystem[2];
            slide = new ParticleSystem[2];
            skids = new TrailRenderer[2];
            for (int i = 0; i < 2; i++)
            {
                Vector3 contact = car.wheels[i + 2].localPosition;
                contact.y = .03f;
                smoke[i] = Fx.TyreSmoke(transform, contact);
                grit[i] = Fx.Grit(transform, contact);
                skids[i] = Fx.Skid(transform, contact);
                slide[i] = Fx.SlideSparks(transform, contact);
            }
            sparks = Fx.Sparks();

            Vector3 front = car.wheels[0].localPosition, rear = car.wheels[2].localPosition;
            contactShadow = Fx.Contact(transform, new Vector3(0, .025f, (front.z + rear.z) / 2), new Vector2(Mathf.Abs(rear.x) * 2 + 1.3f, front.z - rear.z + 1.9f));

            shield = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            Destroy(shield.GetComponent<Collider>());
            shield.transform.SetParent(transform, false);
            shield.transform.localPosition = new Vector3(0, .8f, 0);
            shield.transform.localScale = new Vector3(4.1f, 3.2f, 5f);
            shield.GetComponent<Renderer>().sharedMaterial = cat.shield;
            shield.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            shield.SetActive(false);
        }

        void OnEnable() { car.Impact += OnImpact; car.Landed += OnLanded; }
        void OnDisable() { car.Impact -= OnImpact; car.Landed -= OnLanded; }
        void OnDestroy() { if (sparks) Destroy(sparks.gameObject); }

        void OnLanded()
        {
            foreach (ParticleSystem s in smoke) s.Emit(7);
            foreach (ParticleSystem g in grit) g.Emit(12);
        }

        void OnImpact(Vector3 point, float strength)
        {
            if (Time.time < sparkCooldown) return;
            sparkCooldown = Time.time + .04f;
            sparks.transform.SetPositionAndRotation(point, Quaternion.LookRotation(-car.Velocity.normalized + Vector3.up * .6f));
            sparks.Emit(Mathf.Clamp((int)(4 + strength * 1.6f), 4, 40));
        }

        void FixedUpdate()
        {
            Vector3 v = car.Velocity;
            Vector3 a = transform.InverseTransformDirection((v - lastVelocity) / Time.fixedDeltaTime);
            lastVelocity = v;
            roll = Mathf.Lerp(roll, Mathf.Clamp(a.x * .11f, -4.5f, 4.5f), .12f);
            pitch = Mathf.Lerp(pitch, Mathf.Clamp(-a.z * .08f, -2.4f, 2.4f), .12f);
        }

        void Update()
        {
            float dt = Time.deltaTime;
            float steer = car.SteerSmooth * 24f;
            if (car.Drifting) steer = Mathf.Clamp(Mathf.Atan2(car.Slip, Mathf.Abs(car.Speed)) * Mathf.Rad2Deg, -32f, 32f);
            for (int i = 0; i < 4; i++)
            {
                float rate = car.Speed / car.wheelRadius[i];
                if (i >= 2 && (car.NitroActive || car.Drifting)) rate *= 1.25f;
                spin[i] = Mathf.Repeat(spin[i] + rate * Mathf.Rad2Deg * dt, 360f);
                Transform w = car.wheels[i];
                w.localRotation = Quaternion.Euler(0, i < 2 ? steer : 0, 0) * Quaternion.Euler(spin[i], 0, 0);
                Vector3 p = w.localPosition;
                p.y = Mathf.Lerp(p.y, restY[i] + Mathf.Clamp(car.Compression[i] - .07f, -.07f, .06f), 18f * dt);
                w.localPosition = p;
            }
            body.localRotation = Quaternion.Euler(pitch, 0, roll);
            twirl = car.Spinning ? twirl + 780f * dt : Mathf.MoveTowards(twirl, Mathf.Ceil(twirl / 360f - .01f) * 360f, 780f * dt);
            if (!car.Spinning && twirl % 360f < .01f) twirl = 0;
            chassis.localRotation = Quaternion.Euler(0, twirl, 0);

            foreach (ParticleSystem f in flames) Fx.Emit(f, car.NitroActive || car.Boosting ? 170 : 0);
            bool sliding = car.Grounded && (car.Drifting || car.Spinning || Mathf.Abs(car.Slip) > 5f || (car.input.brake > .6f && car.Speed > 14f));
            for (int i = 0; i < 2; i++)
            {
                bool touch = car.WheelGrounded[i + 2];
                Color ground = car.OffRoad ? track.dust : track.spray;
                bool loose = ground.a > 0, thrown = loose && Mathf.Abs(car.Speed) > 8f;
                Fx.Emit(smoke[i], touch && (sliding || thrown) ? 34 : 0);
                Fx.EmitGrit(grit[i], touch && thrown ? sliding ? 70 : 28 : 0);
                if (!loose) ground = new Color(.86f, .87f, .9f, .26f);      // rubber smoke
                else if (sliding) ground.a = Mathf.Min(ground.a * 1.8f, .6f);
                ParticleSystem.MainModule main = smoke[i].main, crumbs = grit[i].main;
                main.startColor = ground;
                crumbs.startColor = new Color(ground.r * .75f, ground.g * .75f, ground.b * .75f, .9f);
                skids[i].emitting = touch && sliding && !car.OffRoad;
            }

            int stage = car.SlideStage;
            foreach (ParticleSystem s in slide)
            {
                Fx.Emit(s, stage == 0 ? 0 : 50 + stage * 35);
                var main = s.main;
                main.startColor = StageColors[stage];
            }

            contactShadow.SetActive(car.Grounded);
            shield.SetActive(car.Shielded);
            if (car.Shielded) shield.transform.Rotate(0, 140 * dt, 0, Space.Self);
        }
    }
}

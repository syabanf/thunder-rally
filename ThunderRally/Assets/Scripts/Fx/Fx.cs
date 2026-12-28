using UnityEngine;
using UnityEngine.Rendering;

namespace TR
{
    /// Builds every particle system in code, so effects need no prefabs.
    public static class Fx
    {
        /// Share of the small particles to draw: all of them with HIGH on a computer.
        static float Detail => QualityGuard.Rich ? 1 : .4f;

        static ParticleSystem New(string name, Transform parent, Vector3 local, Material mat, float life, float speed, float size, Color color, bool world = true)
        {
            var go = new GameObject(name);
            if (parent) go.transform.SetParent(parent, false);
            go.transform.localPosition = local;
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var m = ps.main;
            m.startLifetime = life; m.startSpeed = speed; m.startSize = size; m.startColor = color; m.maxParticles = 160;
            m.simulationSpace = world ? ParticleSystemSimulationSpace.World : ParticleSystemSimulationSpace.Local;
            var e = ps.emission; e.rateOverTime = 0;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = ShadowCastingMode.Off;
            ps.Play();
            return ps;
        }

        public static void Emit(ParticleSystem ps, float rate) { var e = ps.emission; e.rateOverTime = rate; }

        static void Fade(ParticleSystem ps, Color a, Color b, float sizeFrom, float sizeTo)
        {
            var c = ps.colorOverLifetime;
            c.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(a, 0), new GradientColorKey(b, 1) }, new[] { new GradientAlphaKey(a.a, 0), new GradientAlphaKey(0, 1) });
            c.color = g;
            var s = ps.sizeOverLifetime;
            s.enabled = true;
            s.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.EaseInOut(0, sizeFrom, 1, sizeTo));
        }

        public static ParticleSystem Flame(Transform exhaust)
        {
            var ps = New("Flame", exhaust, Vector3.zero, GameCatalog.Get.additive, .13f, 6f, .27f, Color.white, false);
            ps.transform.localRotation = Quaternion.Euler(0, 180, 0);
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 5; sh.radius = .03f;
            Fade(ps, new Color(.45f, .8f, 1f, 1), new Color(1f, .35f, .08f, 1), 1f, .25f);
            return ps;
        }

        public static ParticleSystem TyreSmoke(Transform parent, Vector3 local)
        {
            var ps = New("TyreSmoke", parent, local, GameCatalog.Get.smoke, 1.05f, 1.1f, 1.1f, Color.white);
            var m = ps.main;
            m.startSize = new ParticleSystem.MinMaxCurve(.7f, 1.3f);
            m.gravityModifier = -.04f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Sphere; sh.radius = .15f;
            var r = ps.GetComponent<ParticleSystemRenderer>();
            r.pivot = new Vector3(0, .42f, 0);      // stand on the road instead of cutting into it
            r.flip = new Vector3(.5f, 0, 0);
            Fade(ps, Color.white, Color.white, .5f, 3.2f);
            return ps;
        }

        public static TrailRenderer Skid(Transform parent, Vector3 local)
        {
            var go = new GameObject("Skid");
            go.transform.SetParent(parent, false);
            go.transform.localPosition = local;
            go.transform.localRotation = Quaternion.Euler(-90, 0, 0);
            var t = go.AddComponent<TrailRenderer>();
            t.alignment = LineAlignment.TransformZ;
            t.sharedMaterial = GameCatalog.Get.skid;
            t.time = 7; t.minVertexDistance = .5f; t.widthMultiplier = .27f; t.emitting = false;
            t.shadowCastingMode = ShadowCastingMode.Off;
            t.startColor = new Color(0, 0, 0, .7f); t.endColor = new Color(0, 0, 0, 0);
            return t;
        }

        public static ParticleSystem Sparks()
        {
            var ps = New("Sparks", null, Vector3.zero, GameCatalog.Get.additive, .5f, 11f, .055f, new Color(1f, .72f, .3f));
            var m = ps.main;
            m.gravityModifier = 1.6f;
            m.startSpeed = new ParticleSystem.MinMaxCurve(4, 16);
            m.startLifetime = new ParticleSystem.MinMaxCurve(.2f, .65f);
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 32; sh.radius = .12f;
            var r = ps.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.Stretch; r.velocityScale = .035f; r.lengthScale = 1.5f;
            Fade(ps, new Color(1, .9f, .6f, 1), new Color(1, .3f, .05f, 1), 1, .4f);
            return ps;
        }

        /// Fan of sparks behind a rear wheel; CarVisuals tints it by slide stage.
        public static ParticleSystem SlideSparks(Transform parent, Vector3 local)
        {
            var ps = New("SlideSparks", parent, local + Vector3.up * .05f, GameCatalog.Get.additive, .4f, 7f, .17f, Color.white);
            ps.transform.localRotation = Quaternion.Euler(-28, 180, 0);
            var m = ps.main;
            m.gravityModifier = 1.2f;
            m.startSpeed = new ParticleSystem.MinMaxCurve(3, 9);
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 30; sh.radius = .1f;
            var r = ps.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.Stretch; r.velocityScale = .04f; r.lengthScale = 1.4f;
            Fade(ps, Color.white, Color.white, 1, .3f);
            return ps;
        }

        /// One-shot expanding burst used by pickups, shockwaves and spin-outs.
        public static void Burst(Vector3 at, Color color, int count, float speed, float size, float life = .6f)
        {
            var ps = New("Burst", null, Vector3.zero, GameCatalog.Get.additive, life, speed, size, color);
            ps.transform.position = at;
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);     // the duration of a running system is locked
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Sphere; sh.radius = .4f;
            var m = ps.main;
            m.startSpeed = new ParticleSystem.MinMaxCurve(speed * .3f, speed);
            m.stopAction = ParticleSystemStopAction.Destroy; m.loop = false; m.duration = .1f;
            Fade(ps, Color.white, Color.white, 1, .2f);
            ps.Play();
            ps.Emit(count);
        }

        /// Fades in as well as out, so a fleck never pops into view.
        static void FadeInOut(ParticleSystem ps, float peak = 1)
        {
            var c = ps.colorOverLifetime;
            c.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0) }, new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(peak, .15f), new GradientAlphaKey(peak, .75f), new GradientAlphaKey(0, 1) });
            c.color = g;
        }

        /// Flecks born in a box ahead of the camera. Velocities are the slowest and fastest drift, in metres per second.
        static ParticleSystem Flecks(Transform air, Material mat, int rate, float life, float small, float large, Vector3 slow, Vector3 fast, params Color[] colors)
        {
            var ps = New("Flecks", air, new Vector3(0, 2, 15), mat, life, 0, large, Color.white);
            var m = ps.main;
            m.maxParticles = 3000;
            m.startSize = new ParticleSystem.MinMaxCurve(small, large);
            var g = new Gradient { mode = GradientMode.Fixed };
            var keys = new GradientColorKey[colors.Length];
            for (int i = 0; i < keys.Length; i++) keys[i] = new GradientColorKey(colors[i], (i + 1f) / keys.Length);
            g.SetKeys(keys, new[] { new GradientAlphaKey(1, 0) });
            m.startColor = new ParticleSystem.MinMaxGradient(g) { mode = ParticleSystemGradientMode.RandomColor };
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(28, 10, 34);
            var v = ps.velocityOverLifetime;
            v.enabled = true;
            v.space = ParticleSystemSimulationSpace.World;
            v.x = new ParticleSystem.MinMaxCurve(slow.x, fast.x); v.y = new ParticleSystem.MinMaxCurve(slow.y, fast.y); v.z = new ParticleSystem.MinMaxCurve(slow.z, fast.z);
            FadeInOut(ps);
            var e = ps.emission;
            float still = rate * Detail, alive = still * life;
            e.rateOverTime = still;
            e.rateOverDistance = Mathf.Min(alive / 34 * .5f, (m.maxParticles - alive) / (50 * life));       // keeps the air filled at 180 km/h
            return ps;
        }

        /// Turns flat flecks over and over as they fall.
        static void Tumble(ParticleSystem ps)
        {
            var m = ps.main;
            m.startRotation3D = true;
            var any = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            m.startRotationX = any; m.startRotationY = any; m.startRotationZ = any;
            var r = ps.rotationOverLifetime;
            r.enabled = r.separateAxes = true;
            var turn = new ParticleSystem.MinMaxCurve(-3.5f, 3.5f);
            r.x = turn; r.y = turn; r.z = turn;
        }

        public static void Flecks(Transform air, Weather weather)
        {
            GameCatalog cat = GameCatalog.Get;
            ParticleSystem ps;
            switch (weather)
            {
                case Weather.Confetti:
                    Tumble(Flecks(air, cat.skid, 75, 4, .05f, .1f, new(-1, -1.3f, -1), new(1, -.6f, 1), new(.9f, .12f, .1f), new(1f, .72f, .1f), new(.12f, .4f, .9f), new(.92f, .92f, .92f)));
                    break;
                case Weather.Pollen:
                    Flecks(air, cat.additive, 420, 4, .02f, .05f, new(-.5f, -.2f, -.5f), new(.5f, .25f, .5f), new Color(.46f, .37f, .2f));
                    break;
                case Weather.Leaves:
                    Tumble(Flecks(air, cat.leaf, 85, 4.5f, .13f, .24f, new(-1.8f, -1.5f, -1), new(.4f, -.7f, 1), new(.62f, .1f, .04f), new(.75f, .24f, .05f), new(.5f, .06f, .05f)));
                    break;
                case Weather.Seeds:
                    Flecks(air, cat.smoke, 150, 5, .05f, .11f, new(.3f, -.3f, -.4f), new(1.4f, .3f, .4f), new Color(.97f, .97f, .92f));
                    break;
                case Weather.Sand:
                    ps = Flecks(air, cat.smoke, 620, 1.8f, .03f, .07f, new(5, -.6f, 1), new(10, .5f, 3), new Color(.86f, .62f, .42f));
                    Streak(ps, .02f);
                    break;
                case Weather.Rain:
                    ps = Flecks(air, cat.additive, 1500, .8f, .018f, .032f, new(-1.4f, -17, -.6f), new(-.8f, -13, .6f), new Color(.42f, .47f, .6f));
                    Streak(ps, .035f);
                    break;
                case Weather.Fireflies:
                    ps = Flecks(air, cat.additive, 65, 4, .06f, .13f, new(-.6f, -.3f, -.6f), new(.6f, .4f, .6f), new(.95f, 1f, .3f), new(1f, .8f, .25f));
                    Wander(ps, 1.1f, .5f);
                    break;
                case Weather.Dust:
                    Flecks(air, cat.additive, 400, 4, .025f, .065f, new(-.6f, -.15f, -.6f), new(.6f, .25f, .6f), new Color(.6f, .42f, .25f));
                    break;
                case Weather.Snow:
                    Flecks(air, cat.additive, 800, 3.2f, .025f, .075f, new(-1.4f, -2.6f, -.8f), new(.6f, -1.4f, .8f), new Color(.55f, .59f, .64f));
                    break;
                case Weather.Feathers:
                    Tumble(Flecks(air, cat.feather, 26, 6, .16f, .32f, new(-.9f, -.8f, -.9f), new(.9f, -.25f, .9f), Color.white, new(1f, .96f, .86f)));
                    Flecks(air, cat.additive, 260, 4, .02f, .05f, new(-.4f, -.1f, -.4f), new(.4f, .3f, .4f), new Color(.6f, .48f, .26f));
                    break;
                case Weather.Embers:
                    ps = Flecks(air, cat.additive, 340, 3, .03f, .085f, new(-1.2f, .6f, -1.2f), new(1.6f, 2.6f, 1.2f), new(1f, .36f, .05f), new(1f, .62f, .16f), new(.9f, .16f, .03f));
                    Wander(ps, 1.6f, .8f);
                    Flecks(air, cat.smoke, 130, 5, .02f, .06f, new(-.8f, -.7f, -.6f), new(.8f, -.1f, .6f), new Color(.16f, .13f, .13f));      // ash
                    break;
                case Weather.Souls:
                    ps = Flecks(air, cat.additive, 34, 5, .14f, .3f, new(-.5f, .15f, -.5f), new(.5f, .9f, .5f), new(.3f, .95f, 1f), new(.6f, .75f, 1f), new(.45f, 1f, .8f));
                    Wander(ps, 1.3f, .35f);
                    Flecks(air, cat.additive, 240, 4, .02f, .05f, new(-.5f, -.2f, -.5f), new(.5f, .25f, .5f), new Color(.34f, .4f, .56f));
                    break;
            }
        }

        static void Wander(ParticleSystem ps, float strength, float frequency)
        {
            var n = ps.noise;
            n.enabled = true; n.strength = strength; n.frequency = frequency;
        }

        static void Streak(ParticleSystem ps, float perSpeed)
        {
            var r = ps.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.Stretch; r.velocityScale = perSpeed; r.lengthScale = 1;
        }

        /// Wide faint puffs that hang low over the ground ahead.
        public static void Haze(Transform air, Color color)
        {
            var ps = New("Haze", air, new Vector3(0, -1.6f, 46), GameCatalog.Get.smoke, 6, 0, 9, color);
            var m = ps.main;
            m.maxParticles = 60;
            m.startSize = new ParticleSystem.MinMaxCurve(5, 11);
            m.startRotation = new ParticleSystem.MinMaxCurve(-.4f, .4f);
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(60, 1, 60);
            var v = ps.velocityOverLifetime;
            v.enabled = true;
            v.space = ParticleSystemSimulationSpace.World;
            v.x = new ParticleSystem.MinMaxCurve(.5f, 2);
            v.y = v.z = new ParticleSystem.MinMaxCurve(0, 0);
            FadeInOut(ps);
            Emit(ps, 9 * Detail);
        }

        /// Crumbs of ground thrown up by a wheel.
        public static ParticleSystem Grit(Transform parent, Vector3 local)
        {
            var ps = New("Grit", parent, local + Vector3.up * .06f, GameCatalog.Get.skid, .7f, 5, .05f, Color.white);
            ps.transform.localRotation = Quaternion.Euler(-38, 180, 0);
            var m = ps.main;
            m.gravityModifier = 1;
            m.startSpeed = new ParticleSystem.MinMaxCurve(2, 7);
            m.startSize = new ParticleSystem.MinMaxCurve(.02f, .07f);
            m.startLifetime = new ParticleSystem.MinMaxCurve(.35f, .8f);
            m.startRotation = new ParticleSystem.MinMaxCurve(0, Mathf.PI);
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 24; sh.radius = .12f;
            return ps;
        }

        public static void EmitGrit(ParticleSystem ps, float rate) => Emit(ps, rate * Detail);

        /// Soft dark patch that seats a kart on the road, also where the sun shadow is thin.
        public static GameObject Contact(Transform parent, Vector3 centre, Vector2 size)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
            go.name = "Contact Shadow";
            Object.DestroyImmediate(go.GetComponent<Collider>());      // must be gone before it joins the kart's rigidbody
            go.transform.SetParent(parent, false);
            go.transform.SetLocalPositionAndRotation(centre, Quaternion.Euler(90, 0, 0));
            go.transform.localScale = new Vector3(size.x, size.y, 1);
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = GameCatalog.Get.contact;
            r.shadowCastingMode = ShadowCastingMode.Off;
            return go;
        }

        /// Air streaks that rush past the camera at speed.
        public static ParticleSystem SpeedLines(Transform camera)
        {
            var ps = New("SpeedLines", camera, new Vector3(0, 0, 26), GameCatalog.Get.additive, .4f, 75f, .05f, new Color(1, 1, 1, .22f), false);
            ps.transform.localRotation = Quaternion.Euler(0, 180, 0);
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 0; sh.radius = 11; sh.radiusThickness = .45f;
            var r = ps.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.Stretch; r.velocityScale = .055f; r.lengthScale = 1;
            return ps;
        }
    }
}

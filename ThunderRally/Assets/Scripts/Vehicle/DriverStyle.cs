using System.Collections.Generic;
using UnityEngine;

namespace TR
{
    /// A hand off the wheel, measured from its shoulder in arm lengths: x out to its own side, y up, z forward.
    /// It moves around "at": swing follows a sine, loop a cosine, and both together make a circle.
    public readonly struct Hand
    {
        readonly Vector3 at, swing, loop;
        public Hand(Vector3 at, Vector3 swing = default, Vector3 loop = default) => (this.at, this.swing, this.loop) = (at, swing, loop);
        public Vector3 At(float angle) => at + swing * Mathf.Sin(angle) + loop * Mathf.Cos(angle);
    }

    /// Hands left out stay on the wheel. Body and head are degrees: x forward, y turn to the right, z tilt to the left.
    public class Pose
    {
        public Hand? left, right;
        public Vector3 body, sway, head, headSway;
        public float speed = 2;

        public Quaternion Body(float t) => Quaternion.Euler(body + sway * Mathf.Sin(t * speed));
        public Quaternion Head(float t) => Quaternion.Euler(head + headSway * Mathf.Sin(t * speed));
    }

    /// How one racer carries itself: idle in the garage and on the grid, seated in a race, and four moves of its own.
    public class DriverStyle
    {
        public Pose idle, drive, greet, cheer, angry, win;

        static Vector3 V(float x, float y, float z) => new(x, y, z);
        static Hand At(float x, float y, float z) => new(V(x, y, z));

        public static readonly Dictionary<string, DriverStyle> Of = new()
        {
            ["panda"] = new()        // cheerful: sways to a tune, claps
            {
                idle = new() { sway = V(0, 0, 7), headSway = V(0, 0, -9), speed = 2.6f },
                drive = new() { head = V(0, 0, 5) },
                greet = new() { right = new(V(.88f, .4f, .15f), V(.06f, .2f, 0)), head = V(0, 0, 10), speed = 11 },
                cheer = new() { left = new(V(-.2f, .25f, .65f), V(.2f, 0, 0)), right = new(V(-.2f, .25f, .65f), V(.2f, 0, 0)), headSway = V(6, 0, 0), speed = 13 },
                angry = new() { left = At(.35f, -.35f, .35f), right = At(.35f, -.35f, .35f), head = V(8, 0, 0), headSway = V(0, 22, 0), speed = 7 },
                win = new() { left = new(V(.85f, .42f, .2f), V(0, .28f, 0)), right = new(V(.85f, .42f, .2f), V(0, -.28f, 0)), sway = V(0, 0, 9), speed = 8 }
            },
            ["rabbit"] = new()       // restless: crouched over the wheel, never still
            {
                idle = new() { body = V(10, 0, 0), sway = V(3, 0, 0), head = V(-10, 0, 0), headSway = V(0, 12, 6), speed = 6 },
                drive = new() { body = V(11, 0, 0), head = V(-11, 0, 0) },
                greet = new() { left = new(V(.45f, .8f, .1f), V(.22f, 0, 0)), right = new(V(.45f, .8f, .1f), V(-.22f, 0, 0)), sway = V(3, 0, 0), speed = 16 },
                cheer = new() { right = new(V(.15f, .5f, .55f), V(0, .38f, 0)), body = V(6, 0, 0), headSway = V(8, 0, 0), speed = 15 },
                angry = new() { left = new(V(.4f, -.1f, .7f), V(0, .22f, 0)), right = new(V(.4f, -.1f, .7f), V(0, -.22f, 0)), body = V(8, 0, 0), speed = 19 },
                win = new() { left = At(.25f, .93f, .1f), right = At(.25f, .93f, .1f), sway = V(9, 0, 0), headSway = V(-10, 0, 0), speed = 12 }
            },
            ["bull"] = new()         // a bruiser: hunched, one fist on the thigh, beats its chest
            {
                idle = new() { right = At(.42f, -.55f, .35f), body = V(9, 12, 0), head = V(6, -8, 0), headSway = V(3, 0, 0), speed = 1.6f },
                drive = new() { body = V(7, 0, 0), head = V(5, 0, 0) },
                greet = new() { right = At(.42f, .6f, .35f), body = V(-4, -6, 0), headSway = V(9, 0, 0), speed = 5 },
                cheer = new() { left = At(.6f, .45f, .2f), right = At(.6f, .45f, .2f), body = V(-8, 0, 0), headSway = V(7, 0, 0), speed = 9 },
                angry = new() { left = new(V(.05f, .15f, .7f), V(0, .33f, 0)), right = new(V(.05f, .15f, .7f), V(0, .33f, 0)), body = V(12, 0, 0), sway = V(-5, 0, 0), speed = 10 },
                win = new() { left = new(V(-.3f, -.1f, .55f), V(0, 0, .16f)), right = new(V(-.3f, -.1f, .55f), V(0, 0, -.16f)), body = V(-9, 0, 0), head = V(-8, 0, 0), speed = 13 }
            },
            ["hippo"] = new()        // the inspector: upright, salutes, wags a finger
            {
                idle = new() { left = At(.5f, -.48f, .05f), body = V(-5, 0, 0), headSway = V(0, 16, 0), speed = .9f },
                drive = new() { body = V(-5, 0, 0), head = V(4, 0, 0) },
                greet = new() { right = At(-.12f, .62f, .3f), body = V(-6, 0, 0) },
                cheer = new() { right = new(V(.3f, .35f, .6f), V(0, .07f, 0)), headSway = V(9, 0, 0), speed = 6 },
                angry = new() { right = new(V(.05f, .45f, .62f), V(.17f, 0, 0)), body = V(7, 0, 0), headSway = V(0, 9, 0), speed = 10 },
                win = new() { left = At(.5f, -.48f, .05f), right = At(-.12f, .62f, .3f), body = V(-8, 0, 0), sway = V(0, 14, 0), speed = 1.8f }
            },
            ["croc"] = new()         // laid back: one hand on the wheel, the other arm over the side
            {
                idle = new() { left = At(.8f, -.3f, .1f), body = V(-10, -10, 6), head = V(6, 8, -4), headSway = V(0, 0, 4), speed = 1.2f },
                drive = new() { left = At(.8f, -.3f, .1f), body = V(-8, 0, 4) },
                greet = new() { left = new(V(.62f, .5f, .2f), V(.06f, .1f, 0)), body = V(-9, -8, 5), headSway = V(-8, 0, 0), speed = 4 },
                cheer = new() { right = new(V(.3f, .82f, 0), V(.2f, 0, 0), V(0, 0, .2f)), body = V(-6, 0, -6), speed = 11 },
                angry = new() { left = new(V(.7f, .3f, .4f), V(.1f, .2f, 0)), right = new(V(.7f, .3f, .4f), V(.1f, .2f, 0)), head = V(-10, 0, 0), speed = 6 },
                win = new() { left = At(-.05f, .6f, -.35f), right = At(-.05f, .6f, -.35f), body = V(-14, 0, 0), sway = V(0, 0, 5), head = V(4, 0, 0), speed = 1.7f }
            },
            ["jesus"] = new()        // serene: a raised hand, open arms, slow movements
            {
                idle = new() { right = new(V(.3f, .42f, .45f), V(0, .03f, 0)), head = V(3, 0, 5), headSway = V(0, 6, 0), speed = 1.1f },
                drive = new() { body = V(-3, 0, 0), head = V(2, 0, 0) },
                greet = new() { left = new(V(.55f, .05f, .6f), V(.08f, .05f, 0)), right = new(V(.55f, .05f, .6f), V(.08f, .05f, 0)), headSway = V(6, 0, 0), speed = 1.8f },
                cheer = new() { left = At(-.45f, .1f, .6f), right = At(-.45f, .1f, .6f), head = V(10, 0, 0), headSway = V(4, 0, 0), speed = 2.4f },
                angry = new() { right = At(-.35f, -.05f, .5f), head = V(9, 0, 0), headSway = V(0, 10, 0), speed = 2.6f },
                win = new() { left = new(V(.72f, .5f, .15f), V(0, .07f, 0)), right = new(V(.72f, .5f, .15f), V(0, .07f, 0)), body = V(-6, 0, 0), head = V(-14, 0, 0), speed = 1.7f }
            },
            ["hanoman"] = new()      // the warrior: scouts the horizon, swings an arm like the mace
            {
                idle = new() { right = At(-.08f, .58f, .38f), body = V(4, 0, 0), sway = V(0, 20, 0), headSway = V(0, 14, 0), speed = 1.1f },
                drive = new() { body = V(5, 0, 0), sway = V(0, 0, 2), head = V(-7, 0, 0), speed = 3 },
                greet = new() { left = At(-.45f, .05f, .55f), right = At(-.45f, .05f, .55f), body = V(9, 0, 0), sway = V(5, 0, 0), speed = 2.4f },
                cheer = new() { left = At(.5f, -.45f, .1f), right = new(V(.35f, .72f, .1f), V(.3f, 0, 0), V(0, .05f, .3f)), sway = V(0, 8, 0), speed = 10 },
                angry = new() { right = new(V(.1f, .22f, .9f), V(0, .05f, 0)), body = V(9, -8, 0), head = V(-6, 0, 0), speed = 9 },
                win = new() { left = At(.5f, -.45f, .1f), right = new(V(.2f, .9f, .1f), V(0, .08f, 0)), body = V(-8, 0, 0), sway = V(0, 12, 0), head = V(-10, 0, 0), speed = 5 }
            },
            ["baphomet"] = new()     // the idol: one arm up, one arm down
            {
                idle = new() { left = At(.5f, -.55f, .4f), right = new(V(.45f, .68f, .25f), V(0, .03f, 0)), body = V(-5, 0, 0), headSway = V(0, 0, 5), speed = .9f },
                drive = new() { body = V(-6, 0, 0), head = V(10, 0, 0) },
                greet = new() { right = new(V(.1f, .3f, .75f), V(0, .1f, 0), V(0, 0, -.14f)), head = V(12, 0, 0), speed = 3.4f },
                cheer = new() { left = At(.75f, .3f, .3f), right = At(.75f, .3f, .3f), body = V(-9, 0, 0), headSway = V(-10, 0, 0), speed = 7 },
                angry = new() { left = new(V(.3f, .3f, .7f), V(.05f, .04f, 0)), right = new(V(.3f, .3f, .7f), V(-.05f, .04f, 0)), body = V(11, 0, 0), head = V(8, 0, 0), speed = 15 },
                win = new() { left = At(.35f, .85f, .1f), right = At(.35f, .85f, .1f), sway = V(8, 0, 0), headSway = V(14, 0, 0), speed = 6 }
            },
            ["anubis"] = new()       // the statue: arms crossed on the chest, precise gestures
            {
                idle = new() { left = At(-.6f, .05f, .42f), right = At(-.6f, .1f, .5f), body = V(-4, 0, 0), headSway = V(0, 22, 0), speed = .7f },
                drive = new() { body = V(-6, 0, 0) },
                greet = new() { left = At(-.6f, .05f, .42f), right = At(.5f, .5f, .5f), body = V(6, 0, 0) },
                cheer = new() { left = new(V(.78f, .15f, .1f), V(0, .18f, 0)), right = new(V(.78f, .15f, .1f), V(0, -.18f, 0)), speed = 5 },
                angry = new() { right = At(.05f, .1f, .95f), body = V(4, -10, 0), head = V(6, 8, 0) },
                win = new() { left = At(.62f, .42f, .1f), right = At(.62f, .42f, .1f), body = V(-7, 0, 0), sway = V(0, 18, 0), head = V(-6, 0, 0), speed = 1.4f }
            },
            ["reaper"] = new()       // patient: stoops, beckons, points at the next one
            {
                idle = new() { left = At(.3f, -.4f, .5f), right = new(V(.15f, .15f, .7f), V(0, .1f, 0), V(0, 0, -.12f)), body = V(12, 0, 0), head = V(-4, 0, 9), headSway = V(0, 0, 5), speed = 1.7f },
                drive = new() { body = V(12, 0, 0), head = V(-8, 0, 0) },
                greet = new() { right = new(V(.2f, .2f, .72f), V(.45f, 0, 0)), body = V(10, 0, 0), headSway = V(0, 16, 0), speed = 2.2f },
                cheer = new() { left = new(V(-.25f, .1f, .6f), V(.16f, 0, 0)), right = new(V(-.25f, .1f, .6f), V(.16f, 0, 0)), body = V(9, 0, 0), speed = 4.5f },
                angry = new() { right = At(.1f, .12f, .97f), body = V(14, 0, 0), head = V(-6, 0, 14) },
                win = new() { left = new(V(.1f, .1f, .8f), V(.55f, .15f, 0)), right = new(V(.1f, .1f, .8f), V(-.55f, .15f, 0)), sway = V(0, 18, 0), body = V(8, 0, 0), speed = 2.6f }
            }
        };
    }
}

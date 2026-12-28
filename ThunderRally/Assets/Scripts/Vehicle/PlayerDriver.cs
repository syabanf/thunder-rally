using UnityEngine;
using UnityEngine.InputSystem;

namespace TR
{
    /// Keyboard, gamepad, touch and paired phone controls. The drift button hops, then slides while held.
    [RequireComponent(typeof(CarController))]
    public class PlayerDriver : MonoBehaviour
    {
        CarController car;

        void Awake() => car = GetComponent<CarController>();

        void Update()
        {
            CarInput i = default;
            var k = Keyboard.current;
            if (k != null)
            {
                i.throttle = k.wKey.isPressed || k.upArrowKey.isPressed ? 1 : 0;
                i.brake = k.sKey.isPressed || k.downArrowKey.isPressed ? 1 : 0;
                i.steer = (k.dKey.isPressed || k.rightArrowKey.isPressed ? 1 : 0) - (k.aKey.isPressed || k.leftArrowKey.isPressed ? 1 : 0);
                i.drift = k.spaceKey.isPressed;
                i.nitro = k.leftShiftKey.isPressed || k.rightShiftKey.isPressed;
                i.useItem = k.eKey.wasPressedThisFrame || k.enterKey.wasPressedThisFrame;
                if (k.rKey.wasPressedThisFrame && !car.locked) car.Respawn();
            }
            var g = Gamepad.current;
            if (g != null)
            {
                i.throttle = Mathf.Max(i.throttle, g.rightTrigger.ReadValue());
                i.brake = Mathf.Max(i.brake, g.leftTrigger.ReadValue());
                float x = g.leftStick.x.ReadValue();
                if (Mathf.Abs(x) > .08f) i.steer = Mathf.Sign(x) * Mathf.Pow(Mathf.Abs(x), 1.3f);
                i.drift |= g.rightShoulder.isPressed;
                i.nitro |= g.buttonSouth.isPressed;
                i.useItem |= g.buttonWest.wasPressedThisFrame;
                if (g.buttonNorth.wasPressedThisFrame && !car.locked) car.Respawn();
            }
            if (PhonePad.Linked || TouchControls.Active)
            {
                CarInput t = PhonePad.Linked ? PhonePad.Read() : TouchControls.Held;
                t.throttle = t.brake > 0 ? 0 : car.locked && !t.nitro ? 0 : 1;      // nitro on GO is the touch launch boost
                i = t;
            }
            car.input = i;
        }
    }
}

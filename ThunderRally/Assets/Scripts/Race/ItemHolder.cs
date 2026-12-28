using System;
using System.Linq;
using UnityEngine;
using Random = UnityEngine.Random;

namespace TR
{
    public enum Item { None, Turbo, Twister, Oil, Shield, Shockwave, Rocket }

    /// Holds one power-up and fires it.
    public class ItemHolder : MonoBehaviour
    {
        [NonSerialized] public Racer racer;
        public Item Current { get; private set; }
        public event Action<Item, int> Used;       // item, target seat or -1

        public void Give()
        {
            if (Current != Item.None || racer.car.Remote) return;
            // The leader mostly gets defence, the back of the field gets attack and speed.
            Item[] pool = racer.place <= 2
                ? new[] { Item.Oil, Item.Oil, Item.Shield, Item.Shield, Item.Rocket, Item.Shockwave }
                : new[] { Item.Turbo, Item.Turbo, Item.Rocket, Item.Rocket, Item.Rocket, Item.Twister, Item.Shockwave, Item.Shield, Item.Oil };
            Current = pool[Random.Range(0, pool.Length)];
            if (racer.isPlayer) AudioHub.Play(GameCatalog.Get.pickup, .7f);
        }

        void Update()
        {
            if (Current == Item.None || !racer.car.input.useItem || racer.car.locked || racer.car.Spinning || Time.timeScale == 0) return;
            Item item = Current;
            int target = item == Item.Twister ? TwisterTarget() : -1;
            Current = Item.None;
            Fire(item, target, racer.car.LapDistance, racer.car.Lateral);
            Used?.Invoke(item, target);
        }

        /// The next kart ahead, or the runner-up when the leader fires. -1 when racing alone.
        int TwisterTarget()
        {
            var order = RaceManager.Instance.Order;
            return (order.LastOrDefault(r => r.place < racer.place && !r.finished) ?? order.FirstOrDefault(r => r != racer))?.seat ?? -1;
        }

        /// Runs on every machine. d and lat are where the kart was when it fired.
        public void Fire(Item item, int target, float d, float lat)
        {
            CarController car = racer.car;
            car.GetComponentInChildren<DriverRig>().Throw();
            RaceManager race = RaceManager.Instance;
            switch (item)
            {
                case Item.Turbo:
                    car.Boost(2.2f);
                    if (racer.isPlayer) AudioHub.Play(GameCatalog.Get.whoosh);
                    break;
                case Item.Shield:
                    car.Shield(7f);
                    break;
                case Item.Oil:
                    OilSlick.Drop(car, d, lat);
                    break;
                case Item.Rocket:
                    Rocket.Launch(car, d, lat);
                    if (racer.isPlayer) AudioHub.Play(GameCatalog.Get.whoosh);
                    break;
                case Item.Shockwave:
                    Fx.Burst(car.transform.position + Vector3.up * .5f, new Color(.4f, .7f, 1f), 90, 30f, .7f, .5f);
                    if (racer.isPlayer) AudioHub.Play(GameCatalog.Get.shockwave);
                    foreach (Racer r in race.Racers)
                        if (r != racer && Vector3.Distance(r.car.transform.position, car.transform.position) < 14f) r.car.SpinOut(1.4f, car);
                    break;
                case Item.Twister when target >= 0 && target < race.Racers.Count:
                    Racer victim = race.Racers[target];
                    Twister.Launch(car, victim.car, d, lat);
                    if (victim.isPlayer) race.Say("TWISTER BEHIND YOU", new Color(1f, .25f, .2f));
                    break;
            }
        }
    }
}

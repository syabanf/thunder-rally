using UnityEngine;

namespace TR
{
    /// Everything loaded by code rather than by scene reference. Lives in Resources.
    public class GameCatalog : ScriptableObject
    {
        public CarDefinition[] cars;
        public TrackDefinition[] tracks;

        [Header("Effects")]
        public Material smoke, additive, skid, shield, oil, twister, boostPad, leaf, feather, contact;
        public GameObject itemBox, rocket, nut;

        [Header("Audio")]
        public AudioClip musicMenu, musicRace, skidLoop, nitroLoop, windLoop, crowdLoop, twisterLoop;
        public AudioClip impact, beepLow, beepGo, uiMove, uiSelect, pickup, shockwave, whoosh;

        static GameCatalog instance;
        public static GameCatalog Get => instance ? instance : instance = Resources.Load<GameCatalog>("GameCatalog");
    }
}

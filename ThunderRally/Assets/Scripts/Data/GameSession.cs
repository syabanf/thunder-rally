using UnityEngine;

namespace TR
{
    public enum Difficulty { Rookie, Pro, Legend }

    /// Player choices that survive scene loads and browser refreshes.
    public static class GameSession
    {
        static int GetInt(string k, int d) => PlayerPrefs.GetInt("tr." + k, d);
        static void Set(string k, int v) { PlayerPrefs.SetInt("tr." + k, v); PlayerPrefs.Save(); }

        public static int CarIndex { get => Mathf.Clamp(GetInt("car", 0), 0, GameCatalog.Get.cars.Length - 1); set => Set("car", value); }
        public static int TrackIndex { get => Mathf.Clamp(GetInt("track", 0), 0, GameCatalog.Get.tracks.Length - 1); set => Set("track", value); }
        public static Difficulty Difficulty { get => (Difficulty)Mathf.Clamp(GetInt("diff", 1), 0, 2); set => Set("diff", (int)value); }
        public static int Laps { get => GetInt("laps", 3); set => Set("laps", value); }
        public static bool HighQuality { get => GetInt("hq", Application.isMobilePlatform ? 0 : 1) == 1; set => Set("hq", value ? 1 : 0); }
        public static float MusicVolume { get => PlayerPrefs.GetFloat("tr.music", .6f); set { PlayerPrefs.SetFloat("tr.music", value); PlayerPrefs.Save(); } }
        public static float SfxVolume { get => PlayerPrefs.GetFloat("tr.sfx", .8f); set { PlayerPrefs.SetFloat("tr.sfx", value); PlayerPrefs.Save(); } }

        public static string PlayerName
        {
            get => PlayerPrefs.GetString("tr.name", "Racer");
            set { PlayerPrefs.SetString("tr.name", value); PlayerPrefs.Save(); }
        }

        public static CarDefinition Car => GameCatalog.Get.cars[CarIndex];
        public static TrackDefinition Track => GameCatalog.Get.tracks[TrackIndex];

        public static int GetColor(CarDefinition car) => Mathf.Clamp(GetInt("color." + car.id, 0), 0, car.colors.Length - 1);
        public static void SetColor(CarDefinition car, int i) => Set("color." + car.id, i);

        /// Best lap in seconds, or 0 when none has been set.
        public static float BestLap(TrackDefinition t) => PlayerPrefs.GetFloat("tr.best." + t.id, 0);
        public static bool SubmitLap(TrackDefinition t, float time)
        {
            float best = BestLap(t);
            if (best > 0 && best <= time) return false;
            PlayerPrefs.SetFloat("tr.best." + t.id, time);
            PlayerPrefs.Save();
            return true;
        }

        public static string FormatTime(float s) => s <= 0 ? "--:--.---" : $"{(int)(s / 60)}:{(int)(s % 60):00}.{(int)(s * 1000 % 1000):000}";
    }
}

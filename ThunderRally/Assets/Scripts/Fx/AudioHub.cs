using UnityEngine;

namespace TR
{
    /// Music and one-shot sounds, kept alive across scenes.
    public class AudioHub : MonoBehaviour
    {
        static AudioHub instance;
        AudioSource music;
        readonly AudioSource[] shots = new AudioSource[6];
        int next;
        float duck = 1;

        static AudioHub Get
        {
            get
            {
                if (instance) return instance;
                var go = new GameObject("AudioHub");
                DontDestroyOnLoad(go);
                instance = go.AddComponent<AudioHub>();
                instance.music = go.AddComponent<AudioSource>();
                instance.music.loop = true;
                for (int i = 0; i < instance.shots.Length; i++) instance.shots[i] = go.AddComponent<AudioSource>();
                return instance;
            }
        }

        public static void Music(AudioClip clip)
        {
            AudioSource m = Get.music;
            if (m.clip == clip && m.isPlaying) return;
            m.clip = clip;
            m.volume = 0;
            m.Play();
        }

        public static void Duck(bool on) => Get.duck = on ? .3f : 1f;

        public static void Play(AudioClip clip, float volume = 1, float pitch = 1)
        {
            AudioHub h = Get;
            AudioSource s = h.shots[h.next++ % h.shots.Length];
            s.pitch = pitch;
            s.PlayOneShot(clip, volume * GameSession.SfxVolume);
        }

        void Update() => music.volume = Mathf.MoveTowards(music.volume, GameSession.MusicVolume * .55f * duck, Time.unscaledDeltaTime * .8f);
    }
}

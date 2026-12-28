using UnityEngine;

namespace TR
{
    [CreateAssetMenu(menuName = "Thunder Rally/Track")]
    public class TrackDefinition : ScriptableObject
    {
        public string id, displayName, sceneName, tagline;
        [TextArea] public string blurb;
        public Texture2D preview;
        public TextAsset data;
        public int defaultLaps = 3;
        public float lengthKm;
        public Weather weather;
        public Color haze;          // alpha 0: none
        public Color dust;          // thrown up beside the road
        public Color spray;         // thrown up on the road itself; alpha 0: none
    }
}

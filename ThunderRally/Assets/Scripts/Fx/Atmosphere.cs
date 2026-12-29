using UnityEngine;
using UnityEngine.Rendering;

namespace TR
{
    /// Gives the shaders the colour and thickness of the air, and keeps a map of the sky dome filled with ray-marched clouds.
    /// One tile of the map is drawn each frame; the sky fades from the last finished map to the newest one.
    [ExecuteAlways]
    public class Atmosphere : MonoBehaviour
    {
        const int Tiles = 8;        // along each side of the map

        public Vector4 thick, sky, sunlight;       // see Scatter.hlsl
        public Material clouds;

        static readonly int Thick = Shader.PropertyToID("_AirThick"), Sky = Shader.PropertyToID("_AirSky"), Sunlight = Shader.PropertyToID("_AirSun"), ToSun = Shader.PropertyToID("_AirToSun"),
            Old = Shader.PropertyToID("_CloudsOld"), New = Shader.PropertyToID("_CloudsNew"), Mix = Shader.PropertyToID("_CloudsMix"), On = Shader.PropertyToID("_CloudsOn"),
            Tile = Shader.PropertyToID("_CloudTile"), Clock = Shader.PropertyToID("_CloudTime"), Steps = Shader.PropertyToID("_CloudSteps");

        readonly RenderTexture[] maps = new RenderTexture[3];       // shown before, shown now, being drawn
        CommandBuffer draw;
        int next;
        float clock;

        void OnEnable()
        {
            Vector3 toSun = -RenderSettings.sun.transform.forward;
            Shader.SetGlobalVector(Thick, thick);
            Shader.SetGlobalVector(Sky, sky);
            Shader.SetGlobalVector(Sunlight, sunlight);
            Shader.SetGlobalVector(ToSun, new Vector4(toSun.x, toSun.y, toSun.z, 1));
            Shader.SetGlobalFloat(On, clouds ? 1 : 0);
            if (!clouds) return;

            int size = QualityGuard.Rich ? 2048 : 1024;
            RenderTextureFormat format = SystemInfo.SupportsRenderTextureFormat(RenderTextureFormat.ARGBHalf) ? RenderTextureFormat.ARGBHalf : RenderTextureFormat.ARGB32;
            for (int i = 0; i < maps.Length; i++) maps[i] = new RenderTexture(size, size, 0, format, RenderTextureReadWrite.Linear) { name = "Clouds", hideFlags = HideFlags.DontSave };
            draw = new CommandBuffer { name = "Clouds" };
            for (int cycle = 0; cycle < 2; cycle++) Draw(Tiles * Tiles);
        }

        void OnDisable()
        {
            Shader.SetGlobalVector(ToSun, Vector4.zero);
            Shader.SetGlobalFloat(On, 0);
            foreach (RenderTexture map in maps) if (map) { map.Release(); DestroyImmediate(map); }
            draw?.Release();
            draw = null;
        }

        void Update()
        {
            if (clouds && Application.isPlaying) Draw(1);
        }

        void Draw(int count)
        {
            draw.Clear();
            draw.SetRenderTarget(maps[2]);
            draw.SetGlobalFloat(Clock, clock);
            draw.SetGlobalFloat(Steps, QualityGuard.Rich ? 48 : 28);
            float side = maps[2].width / Tiles;
            for (; count > 0 && next < Tiles * Tiles; count--, next++)
            {
                int x = next % Tiles, y = next / Tiles;
                draw.SetViewport(new Rect(x * side, y * side, side, side));
                draw.SetGlobalVector(Tile, new Vector4(x, y, 1, 1) / Tiles);
                draw.DrawProcedural(Matrix4x4.identity, clouds, 0, MeshTopology.Triangles, 3);
            }
            Graphics.ExecuteCommandBuffer(draw);
            if (next == Tiles * Tiles)
            {
                (maps[0], maps[1], maps[2]) = (maps[1], maps[2], maps[0]);
                next = 0;
                clock = Application.isPlaying ? Time.timeSinceLevelLoad : 0;
                Shader.SetGlobalTexture(Old, maps[0]);
                Shader.SetGlobalTexture(New, maps[1]);
            }
            Shader.SetGlobalFloat(Mix, next / (float)(Tiles * Tiles));
        }
    }
}

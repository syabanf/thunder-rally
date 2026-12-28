using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace TR
{
    /// Applies the graphics setting and lowers render resolution when the browser cannot hold the frame rate.
    public class QualityGuard : MonoBehaviour
    {
        float window, scale;
        int frames;

        /// Renderers in the pipeline asset. The full one adds ambient occlusion and the lens pass.
        public const int Plain = 0, Full = 1;

        /// Screen effects and reflections: HIGH graphics on a computer.
        public static bool Rich => GameSession.HighQuality && !Application.isMobilePlatform;

        public static void Apply()
        {
            var urp = (UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline;
            bool high = GameSession.HighQuality;
            Camera.main.GetUniversalAdditionalCameraData().SetRenderer(Rich ? Full : Plain);
            urp.renderScale = high ? 1f : .75f;
            urp.shadowDistance = Rich ? 170f : high ? 120f : 60f;
            urp.msaaSampleCount = high ? 4 : 1;
            urp.shadowCascadeCount = Rich ? 3 : high ? 2 : 1;
            urp.mainLightShadowmapResolution = Rich ? 4096 : high ? 2048 : 1024;
            if (RenderSettings.sun) RenderSettings.sun.shadows = high ? LightShadows.Soft : LightShadows.Hard;
        }

        void Start() { Apply(); scale = ((UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline).renderScale; }

        void Update()
        {
            if (Time.timeSinceLevelLoad < 3f || Time.timeScale == 0) return;
            window += Time.unscaledDeltaTime;
            frames++;
            if (window < 2f) return;
            float fps = frames / window;
            window = 0;
            frames = 0;
            float max = GameSession.HighQuality ? 1f : .75f;
            float next = fps < 42f ? scale - .1f : fps > 57f ? scale + .05f : scale;
            next = Mathf.Clamp(next, .55f, max);
            if (Mathf.Approximately(next, scale)) return;
            scale = next;
            ((UniversalRenderPipelineAsset)GraphicsSettings.currentRenderPipeline).renderScale = scale;
        }
    }
}

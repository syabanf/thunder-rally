using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace TR
{
    /// Planar reflection for puddles and ice: a second camera under the surface draws the scene upside down. Runs with HIGH graphics.
    [DefaultExecutionOrder(100)]
    public class Mirror : MonoBehaviour
    {
        public Vector2 centre;
        public float reach;         // metres round the centre where the mirror is worth its cost; 0 means everywhere

        static readonly int Tex = Shader.PropertyToID("_MirrorTex"), On = Shader.PropertyToID("_MirrorOn");
        Camera eye;
        RenderTexture image;

        void Start()
        {
            image = new RenderTexture(640, 360, 16, RenderTextureFormat.DefaultHDR);
            eye = new GameObject("Mirror Eye").AddComponent<Camera>();
            eye.transform.SetParent(transform);
            eye.enabled = false;
            eye.targetTexture = image;
            eye.depth = -10;
            var extra = eye.GetUniversalAdditionalCameraData();
            extra.renderShadows = extra.renderPostProcessing = false;
            extra.SetRenderer(QualityGuard.Plain);
            Shader.SetGlobalTexture(Tex, image);
        }

        void OnEnable() { RenderPipelineManager.beginCameraRendering += Flip; RenderPipelineManager.endCameraRendering += Unflip; }

        void OnDisable()
        {
            RenderPipelineManager.beginCameraRendering -= Flip;
            RenderPipelineManager.endCameraRendering -= Unflip;
            Shader.SetGlobalFloat(On, 0);
        }

        void OnDestroy() { if (image) image.Release(); }

        void Flip(ScriptableRenderContext _, Camera c) { if (c == eye) GL.invertCulling = true; }
        void Unflip(ScriptableRenderContext _, Camera c) { if (c == eye) GL.invertCulling = false; }

        void LateUpdate()
        {
            Camera main = Camera.main;
            Vector3 p = main.transform.position;
            float y = transform.position.y;
            eye.enabled = QualityGuard.Rich && p.y > y && (reach == 0 || Vector2.Distance(centre, new Vector2(p.x, p.z)) < reach);
            Shader.SetGlobalFloat(On, eye.enabled ? 1 : 0);
            if (!eye.enabled) return;

            Matrix4x4 flip = Matrix4x4.Translate(new Vector3(0, 2 * y, 0)) * Matrix4x4.Scale(new Vector3(1, -1, 1));
            eye.transform.position = new Vector3(p.x, 2 * y - p.y, p.z);
            eye.fieldOfView = main.fieldOfView;
            eye.aspect = main.aspect;
            eye.nearClipPlane = main.nearClipPlane;
            eye.farClipPlane = 900;
            eye.ResetProjectionMatrix();
            eye.worldToCameraMatrix = main.worldToCameraMatrix * flip;
            var plane = new Vector4(0, 1, 0, -y - .02f);       // keeps what lies under the surface out of the picture
            eye.projectionMatrix = eye.CalculateObliqueMatrix(Matrix4x4.Transpose(eye.cameraToWorldMatrix) * plane);
        }
    }
}

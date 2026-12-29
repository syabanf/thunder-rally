Shader "TR/Sky"
{
    // Photographed sky, haze that thickens towards the horizon, and the clouds drawn by TR/Clouds.
    Properties
    {
        [NoScaleOffset] _MainTex("Panorama", 2D) = "grey" {}
        _Tint("Tint", Color) = (.5,.5,.5,1)
        _Exposure("Exposure", Float) = 1
        _Haze("Haze", Range(0,1)) = .13
    }
    SubShader
    {
        Tags { "Queue" = "Background" "RenderType" = "Background" "PreviewType" = "Skybox" "RenderPipeline" = "UniversalPipeline" }
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Assets/Shaders/Scatter.hlsl"
            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
            TEXTURE2D(_CloudsOld); TEXTURE2D(_CloudsNew); SAMPLER(sampler_CloudsNew);
            float _CloudsMix, _CloudsOn;
            CBUFFER_START(UnityPerMaterial)
            half4 _Tint; float _Exposure, _Haze;
            CBUFFER_END
            struct Varyings { float4 positionCS : SV_POSITION; float3 dir : TEXCOORD0; };

            Varyings Vert(float4 positionOS : POSITION)
            {
                Varyings o;
                o.positionCS = TransformObjectToHClip(positionOS.xyz);
                o.dir = positionOS.xyz;
                return o;
            }

            half4 Frag(Varyings i) : SV_Target
            {
                float3 dir = normalize(i.dir);
                float2 uv = float2(.5 - atan2(dir.z, dir.x) * INV_TWO_PI, 1 - acos(dir.y) * INV_PI);
                half3 c = SAMPLE_TEXTURE2D_LOD(_MainTex, sampler_MainTex, uv, 0).rgb * _Tint.rgb * 4.594794 * _Exposure;
                float up = max(dir.y, 0);
                if (_AirToSun.w > 0) c = lerp(c, AirLight(normalize(float3(dir.x, up, dir.z))), 1 - exp(-_AirThick.rgb * _Haze / (_AirThick.w * (up + .015))));
                if (_CloudsOn > 0)
                {
                    float2 at = dir.xz / (1 + up) * .5 + .5;
                    half4 cloud = lerp(SAMPLE_TEXTURE2D_LOD(_CloudsOld, sampler_CloudsNew, at, 0), SAMPLE_TEXTURE2D_LOD(_CloudsNew, sampler_CloudsNew, at, 0), _CloudsMix);
                    cloud = lerp(half4(0, 0, 0, 1), cloud, smoothstep(-.01, .03, dir.y));
                    c = c * cloud.a + cloud.rgb;
                }
                return half4(c, 1);
            }
            ENDHLSL
        }
    }
}

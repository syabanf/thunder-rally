Shader "TR/Flame"
{
    // Fire on crossed cards. UV0.x: 0 to 1 across, plus the number of the card; y: 0 at the coals.
    Properties { [HDR] _BaseColor("Colour", Color) = (3,1.1,.2,1) }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One One
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma target 3.5
            #pragma multi_compile_instancing
            #pragma vertex Vert
            #pragma fragment FragFlame
            #include "Assets/Shaders/TRLit.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _BaseColor;
            CBUFFER_END
            TRSurface Surface(float2 uv, float3 p, half3 n) { return (TRSurface)0; }
            half4 FragFlame(Varyings i) : SV_Target
            {
                float card = floor(i.uv.x + i.uv.y * .0001), seed = card * 3.7 + floor(i.positionWS.x * .1) * 5.1, t = _Time.y;
                float2 q = float2(frac(i.uv.x) * 2 - 1, i.uv.y);
                q.x += (ValueNoise(float2(seed, q.y * 2.4 - t * 2.6)) - .5) * q.y * 1.3;
                half body = saturate(1 - abs(q.x) / (.62 * pow(saturate(1 - q.y), .75) + .02));
                half lick = ValueNoise(float2(q.x * 3 + seed, q.y * 3 - t * 3.4)) * .65 + ValueNoise(float2(q.x * 7 - seed, q.y * 6 - t * 5.2)) * .35;
                half fire = smoothstep(.12, .75, body * 1.25 - q.y * .55 * lick * 1.6 - (1 - lick) * .45) * smoothstep(0, .1, q.y);
                half facing = abs(dot(normalize(i.normalWS), GetWorldSpaceNormalizeViewDir(i.positionWS)));
                return half4(_BaseColor.rgb * half3(1, .3 + .7 * fire, fire * fire) * fire * smoothstep(.05, .5, facing) * .75, 1);
            }
            ENDHLSL
        }
    }
}

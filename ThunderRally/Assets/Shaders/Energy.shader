Shader "TR/Energy"
{
    // Rim-lit shell with scrolling noise: the shield bubble and the twister funnel.
    Properties
    {
        [HDR] _BaseColor("Colour", Color) = (0.3,0.8,1,1)
        _Rim("Rim Power", Float) = 2.5
        _Fill("Fill", Range(0,1)) = 0.08
        _Noise("Noise", Range(0,1)) = 0.5
        _Scroll("Scroll", Vector) = (1,0.4,0,0)
        _Tiling("Noise Tiling", Vector) = (8,8,0,0)
        [Enum(UnityEngine.Rendering.BlendMode)] _Dst("Destination Blend", Float) = 1
    }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha [_Dst]
            ZWrite Off
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex VertE
            #pragma fragment FragE
            #include "Assets/Shaders/TRLit.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _BaseColor; float4 _Scroll, _Tiling; half _Rim, _Fill, _Noise;
            CBUFFER_END
            TRSurface Surface(float2 uv, float3 p, half3 n) { return (TRSurface)0; }
            Varyings VertE(Attributes v) { return Vert(v); }
            half4 FragE(Varyings i) : SV_Target
            {
                half facing = abs(dot(normalize(i.normalWS), GetWorldSpaceNormalizeViewDir(i.positionWS)));
                half rim = pow(saturate(1 - facing), _Rim);
                half n = ValueNoise(i.uv * _Tiling.xy + _Time.y * _Scroll.xy) * .65 + ValueNoise(i.uv * _Tiling.xy * 2.3 + _Time.y * _Scroll.xy * 1.7) * .35;
                half a = saturate((_Fill + rim) * lerp(1, n * 1.8, _Noise)) * _BaseColor.a;
                return half4(_BaseColor.rgb, a);
            }
            ENDHLSL
        }
    }
}

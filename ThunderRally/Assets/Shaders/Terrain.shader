Shader "TR/Terrain"
{
    // World-space grass that turns to triplanar cliff rock as the slope steepens.
    Properties
    {
        _BaseMap("Grass", 2D) = "gray" {}
        [NoScaleOffset] _NormalMap("Grass Normal", 2D) = "bump" {}
        [NoScaleOffset] _RockMap("Rock", 2D) = "gray" {}
        [NoScaleOffset] _RockNormal("Rock Normal", 2D) = "bump" {}
        [NoScaleOffset] _RoughMap("Grass Roughness", 2D) = "gray" {}
        [NoScaleOffset] _RockRough("Rock Roughness", 2D) = "gray" {}
        _TintA("Grass Tint A", Color) = (1,1,1,1)
        _TintB("Grass Tint B", Color) = (1,1,1,1)
        _RockTint("Rock Tint", Color) = (1,1,1,1)
        _SlopeStart("Rock Slope Start", Range(0,1)) = 0.78
        _SlopeEnd("Rock Slope End", Range(0,1)) = 0.62
        _Snow("Snow", Range(0,1)) = 0
        [HDR] _Glow("Light From Lava", Color) = (0,0,0,1)
        _GlowEdge("Lava Lies Below This World X", Float) = 100000
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" }
        HLSLINCLUDE
        #include "Assets/Shaders/TRLit.hlsl"
        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
        TEXTURE2D(_NormalMap); TEXTURE2D(_RockMap); TEXTURE2D(_RockNormal); TEXTURE2D(_RoughMap); TEXTURE2D(_RockRough);
        CBUFFER_START(UnityPerMaterial)
        float4 _BaseMap_ST; half4 _TintA, _TintB, _RockTint; half _SlopeStart, _SlopeEnd, _Snow; half4 _Glow; float _GlowEdge;
        CBUFFER_END

        TRSurface Surface(float2 uv, float3 p, half3 n)
        {
            half big = ValueNoise(p.xz * .021), mid = ValueNoise(p.xz * .13 + 31);
            float2 g1 = p.xz / 2.3, g2 = float2(p.x * .8 + p.z * .6, p.z * .8 - p.x * .6) / 7.1;
            half3 a = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, g1).rgb, b = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, g2).rgb;
            half far = saturate(distance(p, GetCameraPositionWS()) / 90);
            half3 grass = lerp(a, b, .35 + .45 * far) * lerp(_TintA.rgb, _TintB.rgb, saturate(big * 1.3 - .15 + mid * .25)) * (.78 + .44 * mid);
            half3 gn = UnpackN(SAMPLE_TEXTURE2D(_NormalMap, sampler_BaseMap, g1), 1 - .7 * far);

            float3 r = p / 9;
            half3 w = pow(abs(n), 5); w /= w.x + w.y + w.z;
            half3 rock = SAMPLE_TEXTURE2D(_RockMap, sampler_BaseMap, r.zy).rgb * w.x + SAMPLE_TEXTURE2D(_RockMap, sampler_BaseMap, r.xz).rgb * w.y + SAMPLE_TEXTURE2D(_RockMap, sampler_BaseMap, r.xy).rgb * w.z;
            half3 nx = UnpackN(SAMPLE_TEXTURE2D(_RockNormal, sampler_BaseMap, r.zy), 1.3), ny = UnpackN(SAMPLE_TEXTURE2D(_RockNormal, sampler_BaseMap, r.xz), 1.3), nz = UnpackN(SAMPLE_TEXTURE2D(_RockNormal, sampler_BaseMap, r.xy), 1.3);
            half3 rn = normalize(half3(0, nx.y, nx.x) * w.x + half3(ny.x, 0, ny.y) * w.y + half3(nz.x, nz.y, 0) * w.z + n);
            if (_Snow > 0)      // clean snow, granite instead of warm cliff, and drifts on every ledge
            {
                grass = lerp(half3(.80, .84, .91), 1, saturate(Luminance(grass) * 1.5 - .15)) * .92;
                rock = lerp(rock, Luminance(rock), .85);
            }
            rock *= _RockTint.rgb * (.75 + .5 * big);

            half k = smoothstep(_SlopeStart, _SlopeEnd, n.y + (mid - .5) * .16 + (Luminance(rock) - .3) * .12 + _Snow * (rn.y - n.y) * .5);
            TRSurface o;
            o.albedo = lerp(grass, rock, k);
            o.normalWS = normalize(lerp(half3(gn.x, 0, gn.y) + n * gn.z, rn, k));
            half rockRough = SAMPLE_TEXTURE2D(_RockRough, sampler_BaseMap, r.zy).r * w.x + SAMPLE_TEXTURE2D(_RockRough, sampler_BaseMap, r.xz).r * w.y + SAMPLE_TEXTURE2D(_RockRough, sampler_BaseMap, r.xy).r * w.z;
            o.smoothness = lerp((1 - SAMPLE_TEXTURE2D(_RoughMap, sampler_BaseMap, g1).r) * .7, (1 - rockRough) * .9, k) * (1 - .4 * far);
            o.occlusion = lerp(.92, saturate(.35 + Luminance(rock) * 2.4), k);
            o.emission = _Snow > 0 ? SnowLight(p, o.normalWS) * (1 - k) : 0;
            if (_Glow.r > 0)    // red light that climbs the rocks from the lava at height 0
                o.emission += (o.albedo + .03) * _Glow.rgb * exp(-max(p.y, 0) * .32) * (.7 + .6 * mid) * saturate((_GlowEdge - p.x) * .02);
            return o;
        }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }
            ColorMask 0
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex VertShadow
            #pragma fragment FragDepth
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ColorMask R
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment FragDepth
            ENDHLSL
        }
        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode" = "DepthNormals" }
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment FragDepthNormals
            ENDHLSL
        }
    }
}

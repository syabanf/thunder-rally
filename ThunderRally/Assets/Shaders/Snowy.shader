Shader "TR/Snowy"
{
    // Props in winter: snow lies wherever the surface faces up. Leaves use the true side of each card, so branches stay green below.
    Properties
    {
        [MainTexture] _BaseMap("Colour", 2D) = "white" {}
        [NoScaleOffset] _BumpMap("Normal", 2D) = "bump" {}
        [MainColor] _BaseColor("Tint", Color) = (1,1,1,1)
        _Cutoff("Cutoff", Range(0,1)) = 0
        _Cover("Snow Cover", Range(0,1)) = 0.6
        _Grey("Grey", Range(0,1)) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull("Cull", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" }
        Cull [_Cull]
        HLSLINCLUDE
        #define TR_CUTOUT
        #include "Assets/Shaders/TRLit.hlsl"
        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
        TEXTURE2D(_BumpMap); SAMPLER(sampler_BumpMap);
        CBUFFER_START(UnityPerMaterial)
        float4 _BaseMap_ST; half4 _BaseColor; half _Cutoff, _Cover, _Grey;
        CBUFFER_END

        void Cut(float2 uv) { clip(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uv).a - _Cutoff); }

        TRSurface Surface(float2 uv, float3 p, half3 n)
        {
            half4 c = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uv);
            clip(c.a - _Cutoff);
            float3 dx = ddx(p), dy = ddy(p);
            half3 v = GetWorldSpaceNormalizeViewDir(p), face = normalize(cross(dy, dx));
            face *= dot(face, v) < 0 ? -1 : 1;
            half lumps = ValueNoise(p.xz * 2.3 + p.y) * .5 + ValueNoise(p.xz * 9 + p.y * 3) * .3;
            TRSurface o;
            half up;
            if (_Cutoff > 0) up = face.y + n.y * .35 + dot(c.rgb, .6);
            else
            {
                float2 ux = ddx(uv), uy = ddy(uv);      // tangent frame from the screen, as these meshes carry no tangents here
                float3 px = cross(dy, n), py = cross(n, dx), t = px * ux.x + py * uy.x, b = px * ux.y + py * uy.y;
                float scale = rsqrt(max(max(dot(t, t), dot(b, b)), 1e-12));
                half3 tn = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, uv));
                n = normalize(t * scale * tn.x + b * scale * tn.y + n * tn.z);
                up = n.y;
            }
            half snow = smoothstep(1 - _Cover, 1.25 - _Cover, up - .35 + lumps * .55);
            if (_Cutoff > 0) snow *= saturate(.35 + ValueNoise(p.xz * 5 + p.y * 7) * .7 + dot(c.rgb, 1.2) - .25);     // needles show through
            c.rgb = lerp(c.rgb, Luminance(c.rgb), _Grey);
            o.albedo = lerp(c.rgb * _BaseColor.rgb, half3(.88, .92, .98), snow);
            o.normalWS = normalize(lerp(n, half3(n.x, max(n.y, .35), n.z), snow));
            o.smoothness = lerp(.18, .25, snow);
            o.occlusion = 1;
            o.emission = SnowLight(p, o.normalWS) * snow * .6;
            return o;
        }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma target 3.5
            #pragma multi_compile_instancing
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
            #pragma multi_compile_instancing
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
            #pragma multi_compile_instancing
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
            #pragma multi_compile_instancing
            #pragma vertex Vert
            #pragma fragment FragDepthNormals
            ENDHLSL
        }
    }
}

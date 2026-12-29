Shader "TR/CarPaint"
{
    // Lit car texture whose red paint can be swapped for any colour, with clear coat on the painted parts.
    Properties
    {
        [NoScaleOffset] _BaseMap("Base", 2D) = "white" {}
        [NoScaleOffset] _MetallicGlossMap("Metallic (R) Smoothness (A)", 2D) = "black" {}
        [Normal][NoScaleOffset] _BumpMap("Normal", 2D) = "bump" {}
        [NoScaleOffset] _EmissionMap("Emission", 2D) = "black" {}
        _Paint("Paint", Color) = (0.85,0.05,0.04,1)
        _Emission("Emission Strength", Float) = 0
        _Smoothness("Smoothness Scale", Range(0,1.5)) = 1
        _Coat("Clear Coat", Range(0,1)) = 1
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" }
        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
        #include "Assets/Shaders/Scatter.hlsl"
        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
        TEXTURE2D(_MetallicGlossMap); TEXTURE2D(_BumpMap); TEXTURE2D(_EmissionMap);
        CBUFFER_START(UnityPerMaterial)
        half4 _Paint; half _Emission, _Smoothness, _Coat;
        CBUFFER_END
        float3 _LightDirection;

        struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float4 tangentOS : TANGENT; float2 uv : TEXCOORD0; };
        struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; half3 normalWS : TEXCOORD2; half4 tangentWS : TEXCOORD3; };

        Varyings Vert(Attributes v)
        {
            Varyings o;
            o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
            o.positionCS = TransformWorldToHClip(o.positionWS);
            o.normalWS = TransformObjectToWorldNormal(v.normalOS);
            o.tangentWS = half4(TransformObjectToWorldDir(v.tangentOS.xyz), v.tangentOS.w * GetOddNegativeScale());
            o.uv = v.uv;
            return o;
        }

        half4 Frag(Varyings i) : SV_Target
        {
            half3 base = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv).rgb;
            half4 mg = SAMPLE_TEXTURE2D(_MetallicGlossMap, sampler_BaseMap, i.uv);
            half3 nt = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMap, sampler_BaseMap, i.uv));

            half hi = Max3(base.r, base.g, base.b), lo = Min3(base.r, base.g, base.b), chroma = hi - lo;
            half mask = saturate((chroma / (hi + 1e-3) - .5) * 4) * saturate((base.r - max(base.g, base.b)) / (hi + 1e-3) * 3 - 1);
            half shade = saturate(chroma * 1.7);
            half3 albedo = lerp(base, lo + shade * _Paint.rgb, mask);

            half3 n = normalize(i.normalWS);
            half3 b = cross(n, i.tangentWS.xyz) * i.tangentWS.w;
            InputData d = (InputData)0;
            d.positionWS = i.positionWS;
            d.positionCS = i.positionCS;
            d.normalWS = normalize(nt.x * i.tangentWS.xyz + nt.y * b + nt.z * n);
            d.viewDirectionWS = GetWorldSpaceNormalizeViewDir(i.positionWS);
            d.shadowCoord = TransformWorldToShadowCoord(i.positionWS);
            d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS);
            d.bakedGI = SampleSH(d.normalWS);
            d.shadowMask = half4(1, 1, 1, 1);
            d.preExposureMultiplier = GetPreExposureMultiplier();
            SurfaceData s = (SurfaceData)0;
            s.albedo = albedo;
            s.metallic = mg.r;
            s.smoothness = saturate(mg.a * _Smoothness);
            s.occlusion = 1;
            s.normalTS = nt;
            s.emission = SAMPLE_TEXTURE2D(_EmissionMap, sampler_BaseMap, i.uv).rgb * _Emission;
            s.alpha = 1;
            s.clearCoatMask = mask * _Coat;
            s.clearCoatSmoothness = .94;
            half4 c = UniversalFragmentPBR(d, s, false, true, false, true, true, false, true);
            return half4(Aerial(c.rgb, i.positionWS, i.positionCS), 1);
        }

        float4 VertShadow(Attributes v) : SV_POSITION
        {
            float4 p = TransformWorldToHClip(ApplyShadowBias(TransformObjectToWorld(v.positionOS.xyz), TransformObjectToWorldNormal(v.normalOS), _LightDirection));
            return ApplyShadowClamping(p);
        }
        float4 VertDepth(Attributes v) : SV_POSITION { return TransformObjectToHClip(v.positionOS.xyz); }
        half4 FragNone() : SV_Target { return 0; }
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
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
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
            #pragma fragment FragNone
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ColorMask R
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex VertDepth
            #pragma fragment FragNone
            ENDHLSL
        }
    }
}

Shader "TR/Sea"
{
    // The sea of clouds under Heaven Above and the lava under Hellfire Pass. UV0.x: metres of it above the ground, worked out in Blender.
    Properties
    {
        _Color("Lit Colour", Color) = (1,1,1,1)
        _Shade("Shaded Colour", Color) = (.6,.68,.85,1)
        [HDR] _Hot("Molten Colour", Color) = (4,1.1,.12,1)
        _Lava("Lava", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent-50" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite On
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment FragSea
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "Assets/Shaders/TRLit.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _Color, _Shade, _Hot; half _Lava;
            CBUFFER_END
            TRSurface Surface(float2 uv, float3 p, half3 n) { return (TRSurface)0; }

            float Billow(float2 p)      // round tops with sharp creases between them
            {
                float sum = 0, weight = .5;
                for (int o = 0; o < 4; o++) { sum += weight * (1 - abs(ValueNoise(p) * 2 - 1)); p = float2(p.x * .8 - p.y * .6, p.x * .6 + p.y * .8) * 2.13 + 7; weight *= .5; }
                return sum;
            }

            half3 Clouds(float3 p, half3 n, float depth, out half alpha)
            {
                float2 q = p.xz * .035 + _Time.y * float2(.02, .008);
                float e = .22, h = Billow(q);
                half near = 1 - saturate(distance(p, GetCameraPositionWS()) / 900);
                half3 bump = half3(h - Billow(q + float2(e, 0)), 0, h - Billow(q + float2(0, e))) * 3.4 * (.35 + .65 * near);
                n = normalize(n * half3(1.6, 1, 1.6) + bump);
                half3 sun = _MainLightPosition.xyz;
                half lit = smoothstep(.05, .95, dot(n, sun) * .95 + h * .7 - .12);
                half glow = pow(saturate(dot(-GetWorldSpaceNormalizeViewDir(p), sun)), 6) * (1 - h) * .6;      // thin edges towards the sun
                alpha = smoothstep(.2, 5.5, depth + (h - .5) * 7);
                return lerp(_Shade.rgb, _Color.rgb * (.55 + .45 * _MainLightColor.rgb / max(Max3(_MainLightColor.r, _MainLightColor.g, _MainLightColor.b), .01)), lit) + _MainLightColor.rgb * glow * .35;
            }

            half3 Lava(float3 p, float depth, out half alpha)
            {
                float2 flow = _Time.y * float2(.05, .03);
                float2 warp = float2(ValueNoise(p.xz * .05 + flow), ValueNoise(p.zx * .05 - flow)) * 2.4;
                float2 q = p.xz * .075 + warp;
                // Dark plates that drift apart: the glow sits in the creases of two layers of noise.
                half a = abs(ValueNoise(q) - .5) * 2, b = abs(ValueNoise(q * 2.6 + 4.7 - flow) - .5) * 2;
                half far = saturate(distance(p, GetCameraPositionWS()) / 350);
                half crack = saturate(exp(-a * 7) + .6 * exp(-b * 10) * (1 - .6 * far));
                half pools = smoothstep(.56, .8, ValueNoise(p.xz * .017 + warp * .15));
                half shore = exp(-max(depth, 0) * .7);
                half heat = saturate(max(max(crack, pools * (.55 + .45 * crack)), shore)) * (.88 + .12 * sin(_Time.y * 1.3 + p.x * .05));
                half grain = ValueNoise(p.xz * 1.7) * .6 + ValueNoise(p.xz * 5.3) * .4;
                half3 crust = _Color.rgb * (.4 + .9 * grain);
                alpha = 1;
                return lerp(crust, _Hot.rgb * half3(1, .35 + .65 * heat, heat), smoothstep(.16, .85, heat));
            }

            half4 FragSea(Varyings i) : SV_Target
            {
                half alpha;
                half3 c = _Lava > 0 ? Lava(i.positionWS, i.uv.x, alpha) : Clouds(i.positionWS, normalize(i.normalWS), i.uv.x, alpha);
                clip(alpha - .01);
                return half4(Aerial(c, i.positionWS, i.positionCS), alpha);
            }
            ENDHLSL
        }
    }
}

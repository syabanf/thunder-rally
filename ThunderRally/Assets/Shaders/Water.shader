Shader "TR/Water"
{
    // Dark still water: moving ripples over the sky reflection.
    Properties
    {
        _Color("Water", Color) = (0.03,0.06,0.04,1)
        _Ripple("Ripple", Range(0,1)) = 0.12
        _Ice("Ice", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry+10" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "Assets/Shaders/TRLit.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _Color; half _Ripple, _Ice;
            CBUFFER_END

            float Waves(float2 p)
            {
                float t = _Time.y;
                return ValueNoise(p * .55 + float2(t * .22, t * .13)) + .6 * ValueNoise(p * 1.3 - float2(t * .31, -t * .2)) + .3 * ValueNoise(p * 3.1 + float2(-t * .4, t * .5));
            }

            TRSurface Surface(float2 uv, float3 p, half3 n)
            {
                float h = Waves(p.xz), e = .15;
                half calm = _Ripple / (1 + distance(p, GetCameraPositionWS()) * .02);
                half murk = ValueNoise(p.xz * .06);
                TRSurface o;
                o.albedo = _Color.rgb * (.6 + .8 * murk);
                o.normalWS = normalize(half3((h - Waves(p.xz + float2(e, 0))) / e * calm, 1, (h - Waves(p.xz + float2(0, e))) / e * calm));
                o.smoothness = .93;
                o.occlusion = 1;
                o.emission = 0;
                if (_Ice > 0)       // frozen: white cracks and drifts of blown snow over dark ice
                {
                    float2 q = p.xz * .16 + ValueNoise(p.xz * .4) * .8;
                    half crack = smoothstep(.035, 0, abs(ValueNoise(q) - .5)) + .6 * smoothstep(.03, 0, abs(ValueNoise(q * 2.7 + 9) - .5));
                    half drift = smoothstep(.5, .72, murk * .55 + ValueNoise(p.xz * float2(.05, .22) + 5) * .45);
                    o.albedo = lerp(lerp(_Color.rgb * (.7 + .6 * murk), .75, saturate(crack) * .5), .92, drift);
                    o.normalWS = normalize(half3((ValueNoise(p.xz * 1.7) - .5) * .03, 1, (ValueNoise(p.zx * 1.7) - .5) * .03));
                    o.smoothness = lerp(.94, .2, drift);
                }
                half mirror = _MirrorOn * o.smoothness * (o.smoothness > .5);
                o.occlusion = 1 - mirror * .9;
                o.emission += Mirrored(p, o.normalWS) * mirror;
                return o;
            }
            ENDHLSL
        }
    }
}

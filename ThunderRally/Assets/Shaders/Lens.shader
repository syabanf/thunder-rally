Shader "TR/Lens"
{
    // Full-screen pass before bloom: speed blur towards the edges, and sun rays cut by whatever stands in front of the sky.
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        ZTest Always ZWrite Off Cull Off
        Pass
        {
            Name "Lens"
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"
            float _LensBlur;
            float4 _LensSun, _LensSunColor;     // screen position, unused, strength

            half3 Tap(float2 uv) { return SAMPLE_TEXTURE2D_X(_BlitTexture, sampler_LinearClamp, uv).rgb; }

            half4 Frag(Varyings i) : SV_Target
            {
                float2 uv = i.texcoord;
                float dither = InterleavedGradientNoise(i.positionCS.xy, 0);
                float2 out_ = uv - float2(.5, .52);
                float edge = smoothstep(.2, .75, length(out_ * float2(1.15, uv.y < .5 ? .75 : 1.1)));      // the kart sits low in the middle and stays sharp
                float2 stride = out_ * edge * _LensBlur * .02;
                half3 c = 0;
                for (int k = 0; k < 6; k++) c += Tap(uv - stride * (k + dither));
                c /= 6;

                if (_LensSun.w > .001)
                {
                    float2 to = (_LensSun.xy - uv) * .085;
                    half light = 0, fade = 1;
                    for (int j = 0; j < 9; j++)
                    {
                        half3 s = Tap(uv + to * (j + dither));
                        light += saturate(dot(s, half3(.3, .5, .2)) * .5 - .55) * fade;
                        fade *= .9;
                    }
                    c += _LensSunColor.rgb * light * _LensSun.w / 9 * saturate(1.25 - length((uv - _LensSun.xy) * float2(1.4, 1)));
                }
                return half4(c, 1);
            }
            ENDHLSL
        }
    }
}

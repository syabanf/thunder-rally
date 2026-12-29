Shader "TR/Clouds"
{
    // Ray-marches the cloud layer into a map of the sky dome, tile by tile. rgb: light from the cloud, a: how much sky shows through.
    Properties
    {
        [NoScaleOffset] _Noise("Noise", 3D) = "grey" {}
        _Cover("Cover", Range(0,1)) = .5
        _Density("Density", Float) = .03
        _Base("Height Of The Base", Float) = 900
        _Depth("Thickness", Float) = 900
        _Size("Metres Per Noise Tile", Float) = 3900
        _Wind("Wind", Vector) = (12,5,0,0)
        [HDR] _Sun("Sunlight", Color) = (1,1,1,1)
        [HDR] _Above("Light From Above", Color) = (.6,.7,.9,1)
        [HDR] _Below("Light From Below", Color) = (.3,.3,.3,1)
        _Reach("Distance Where Clouds Dissolve In Haze", Float) = 16000
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        ZTest Always ZWrite Off Cull Off
        Pass
        {
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Assets/Shaders/Scatter.hlsl"
            TEXTURE3D(_Noise); SAMPLER(sampler_Noise);
            CBUFFER_START(UnityPerMaterial)
            float _Cover, _Density, _Base, _Depth, _Size, _Reach; float4 _Wind; half4 _Sun, _Above, _Below;
            CBUFFER_END
            float4 _CloudTile;      // corner and size of the tile in the map, 0 to 1
            float _CloudTime, _CloudSteps;
            #define PLANET 400000.0     // smaller than the Earth, so the layer bends down to the horizon sooner

            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; };
            Varyings Vert(uint id : SV_VertexID)
            {
                Varyings o;
                float2 corner = float2((id << 1) & 2, id & 2);
                o.positionCS = float4(corner * 2 - 1, 0, 1);
                o.uv = _CloudTile.xy + corner * _CloudTile.zw;
            #if UNITY_UV_STARTS_AT_TOP
                o.positionCS.y = -o.positionCS.y;
            #endif
                return o;
            }

            float Reach(float y, float height) { float b = PLANET * y; return -b + sqrt(b * b + 2 * PLANET * height + height * height); }

            float Density(float3 p, float high, bool fine)
            {
                float3 q = float3(p.x, p.y * 1.7, p.z) / _Size + float3(_Wind.x, 0, _Wind.y) * _CloudTime / _Size;
                float2 shape = SAMPLE_TEXTURE3D_LOD(_Noise, sampler_Noise, q, 0).rg;
                float field = SAMPLE_TEXTURE3D_LOD(_Noise, sampler_Noise, float3(q.x * .23, .37, q.z * .23), 0).r;
                float cover = saturate(_Cover + (field - .5) * .9);
                float profile = smoothstep(0, .12, high) * smoothstep(1, .25 + .35 * cover, high);      // flat base, round top
                float d = saturate((shape.r * profile - (1 - cover)) / max(cover, .05));
                if (fine && d > 0)
                {
                    float2 edge = SAMPLE_TEXTURE3D_LOD(_Noise, sampler_Noise, q * 4.1 + shape.g * .1, 0).rg;
                    d = saturate((d - (1 - edge.g) * .55) / .45);
                }
                return d * (.45 + .55 * high);
            }

            half4 Frag(Varyings i) : SV_Target
            {
                float2 disc = i.uv * 2 - 1;
                float r = dot(disc, disc);
                if (r > 1.03) return half4(0, 0, 0, 1);
                float3 dir = float3(2 * disc.x, max(1 - r, 0), 2 * disc.y) / (1 + r);
                float3 sun = _AirToSun.xyz;
                float t = Reach(dir.y, _Base), end = min(Reach(dir.y, _Base + _Depth), t + _Depth * 9);
                if (t > _Reach * 2.2) return half4(0, 0, 0, 1);
                float haze = exp(-pow(t / _Reach, 1.5));
                float stride = (end - t) / _CloudSteps, start = t;
                t += stride * InterleavedGradientNoise(i.positionCS.xy, (int)(_CloudTime * 7) & 63);

                float mu = dot(dir, sun);
                float phase = .75 * (1 - .36) * pow(1.36 - 1.2 * mu, -1.5) + .35 * (1 - .06) * pow(1.06 + .5 * mu, -1.5);       // a bright rim towards the sun, a soft glow away from it
                float through = 1;
                float3 light = 0;
                for (int k = 0; k < (int)_CloudSteps && through > .02; k++, t += stride)
                {
                    float3 p = dir * t;
                    p.y += t * t * (1 - dir.y * dir.y) / (2 * PLANET);
                    float high = saturate((p.y - _Base) / _Depth);
                    float d = Density(p, high, true);
                    if (d < .003) continue;
                    float shade = 0;
                    float hop = _Depth * .07;
                    for (int j = 1; j <= 4; j++)
                    {
                        float3 s = p + sun * hop * j * j * .5;
                        shade += Density(s, saturate((s.y - _Base) / _Depth), false) * hop * j;
                    }
                    float deep = shade * _Density;
                    float sunlit = (exp(-deep) + .3 * exp(-deep * .22)) * (1 - .7 * exp(-d * 9 - deep * 2));      // the second term stands in for light that bounces inside the cloud
                    float3 glow = _Sun.rgb * phase * sunlit + lerp(_Below.rgb, _Above.rgb, high * .85 + .15 * dir.y);
                    float kept = exp(-d * _Density * stride);
                    light += glow * through * (1 - kept);
                    through *= kept;
                }
                light = lerp(AirLight(dir) * (1 - through), light, haze);
                float seen = smoothstep(0, .25, haze);
                return half4(light * seen, lerp(1, through, seen));
            }
            ENDHLSL
        }
    }
}

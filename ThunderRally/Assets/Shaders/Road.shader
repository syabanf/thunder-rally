Shader "TR/Road"
{
    // UV0 is in metres: x across the road from the centre line, y along the lap.
    Properties
    {
        _BaseMap("Asphalt", 2D) = "gray" {}
        [NoScaleOffset] _NormalMap("Normal", 2D) = "bump" {}
        [NoScaleOffset] _RoughMap("Roughness", 2D) = "white" {}
        _Tint("Tint", Color) = (1,1,1,1)
        _HalfWidth("Half Width", Float) = 7.5
        _LapLength("Lap Length", Float) = 1000
        _Markings("Markings", Range(0,1)) = 1
        _Dashes("Centre Dashes", Range(0,1)) = 1
        _EdgeColor("Edge Line", Color) = (0.85,0.85,0.82,1)
        _Gloss("Gloss", Range(0,1)) = 0.35
        _Variation("Second Layer", Range(0,1)) = 0.75
        _Tile("Tile Size", Float) = 3
        _Across("Boards Across", Range(0,1)) = 0
        _LampColor("Street Lamp Light", Color) = (0,0,0,1)
        _LampStep("Street Lamp Spacing", Float) = 0
        _LampSide("Street Lamp Offset", Float) = 7
        _Wet("Puddles", Range(0,1)) = 0
        _Snow("Packed Snow", Range(0,1)) = 0
        [HDR] _Ember("Glow In The Cracks", Color) = (0,0,0,1)
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" }
        HLSLINCLUDE
        #include "Assets/Shaders/TRLit.hlsl"
        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
        TEXTURE2D(_NormalMap); SAMPLER(sampler_NormalMap);
        TEXTURE2D(_RoughMap);
        CBUFFER_START(UnityPerMaterial)
        float4 _BaseMap_ST; half4 _Tint, _EdgeColor; float _HalfWidth, _LapLength; half _Markings, _Dashes, _Gloss, _Variation, _Across; half4 _LampColor; float _LampStep, _LampSide, _Tile; half _Wet, _Snow; half4 _Ember;
        CBUFFER_END

        half Band(float x, float c, float w) { float a = fwidth(x); return saturate((w - abs(x - c)) / max(a, 1e-4) + .5) * saturate(w * 2 / max(a, 1e-4)); }

        TRSurface Surface(float2 uv, float3 p, half3 n)
        {
            float2 a = lerp(uv, uv.yx, _Across) / _Tile;
            float2 b = float2(uv.x * .31 + uv.y * .11, uv.y * .29 - uv.x * .13) * .55;
            half blend = smoothstep(.35, .65, ValueNoise(uv * float2(.16, .05))) * _Variation;
            half3 col = lerp(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, a).rgb, SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, b).rgb, blend);
            half3 nt = UnpackN(lerp(SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, a), SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, b), blend), .8);
            half rough = SAMPLE_TEXTURE2D(_RoughMap, sampler_BaseMap, a).r;
            half patchy = ValueNoise(uv * float2(.5, .035) + 7);
            col *= _Tint.rgb * (.82 + .32 * patchy);

            // Rubbered-in groove where cars run, broken up along the lap.
            float x = uv.x / _HalfWidth;
            half groove = exp(-pow((abs(x + .12 * sin(uv.y * .011)) - .34) / .17, 2)) * (.45 + .55 * ValueNoise(uv * float2(1.6, .022)));
            half streak = ValueNoise(float2(uv.x * 5.5, uv.y * .045));
            col *= 1 - _Markings * groove * (.22 + .28 * streak);
            half smooth = saturate((1 - rough) * 1.1) * _Gloss + groove * .16 * _Markings;

            // Painted markings with wear.
            half wear = smoothstep(.12, .5, ValueNoise(uv * 3.1) * .6 + ValueNoise(uv * 11) * .5);
            half edge = Band(abs(uv.x), _HalfWidth - .42, .085);
            half dash = Band(uv.x, 0, .07) * step(frac(uv.y / 12), .3) * _Dashes;
            float s = uv.y > _LapLength * .5 ? uv.y - _LapLength : uv.y;
            half check = step(0, s) * step(s, 1.8) * step(abs(uv.x), _HalfWidth - .2);
            half checker = fmod(floor((uv.x + 100) / .6) + floor((s + 100) / .6), 2);
            float slot = frac(-s / 9);
            half grid = step(s, -2) * step(-74, s) * step(1.2, abs(uv.x)) * step(abs(uv.x), 5.2) *
                saturate(step(slot, .02) + step(slot, .28) * (Band(abs(uv.x), 1.75, .06) + Band(abs(uv.x), 4.65, .06))) * step(1.7, abs(uv.x)) * step(abs(uv.x), 4.7);
            half paint = saturate(edge + dash + grid) * wear * _Markings;
            col = lerp(col, _EdgeColor.rgb, paint * .9);
            col = lerp(col, lerp(half3(.03, .03, .035), half3(.86, .86, .84), checker), check * _Markings * (.7 + .3 * wear));
            smooth = lerp(smooth, .42, saturate(paint + check * _Markings));

            float3 fwd = normalize(cross(n, float3(1, 0, .001)));
            float3 side = cross(n, fwd);
            TRSurface o;
            o.albedo = col;
            o.normalWS = normalize(side * nt.x + fwd * nt.y + n * nt.z);
            o.smoothness = smooth;
            o.occlusion = 1;

            // Pools of light: a lamp every _LampStep metres on alternating sides.
            float lamp = max(1, round(uv.y / max(_LampStep, 1)));
            float2 d = float2(uv.x - _LampSide * (fmod(lamp, 2) * 2 - 1), uv.y - lamp * _LampStep);
            o.emission = min(col, .3) * _LampColor.rgb * step(1, _LampStep) * exp(-dot(d, d) / 62);

            if (_Ember.r > 0)   // the golden veins of the stone are still hot
            {
                half vein = smoothstep(.05, .22, col.r - col.b) * smoothstep(.3, .75, ValueNoise(uv * float2(.13, .05) + 21));
                o.emission += _Ember.rgb * vein * (.75 + .25 * sin(_Time.y * 1.7 + uv.y * .3));
            }
            if (_Wet > 0)       // damp patches with standing water in their low middle, on level road only
            {
                half low = ValueNoise(uv * float2(.21, .055) + 3.7) * .68 + ValueNoise(uv * float2(.75, .28)) * .32;
                half level = smoothstep(.9975, .9997, n.y);
                half damp = smoothstep(.46, .60, low) * _Wet, water = smoothstep(.585, .625, low) * level * _Wet;
                o.albedo *= 1 - .5 * damp - .3 * water;
                o.smoothness = lerp(lerp(o.smoothness, .56, damp), .97, water);
                o.normalWS = normalize(lerp(o.normalWS, n, max(damp * .5, water)));
                half mirror = water * _MirrorOn;
                o.occlusion = lerp(1, .45, damp) * (1 - mirror);      // rough damp ground would pick up the sun disc of the sky and glare
                if (mirror > .01) o.emission += Mirrored(p, o.normalWS) * mirror;
            }
            if (_Snow > 0)      // two worn lines, each a pair of dark icy ruts
            {
                float wander = 1.1 * sin(uv.y * .021) + .5 * sin(uv.y * .057 + 2);
                float lane = abs(uv.x + wander) - 2.3, rutX = abs(lane) - .82;
                half worn = .45 + .75 * ValueNoise(uv * float2(.7, .05) + 11);
                half rut = exp(-pow(rutX / .30, 2)) * worn, dirt = ValueNoise(uv * float2(7, .5)) * .6 + ValueNoise(uv * 5) * .4;
                half3 snow = lerp(half3(.80, .84, .92), half3(1, 1, 1), patchy) * saturate(Luminance(col) * 1.1 + .28);
                o.albedo = lerp(snow, lerp(half3(.30, .32, .36), half3(.13, .12, .115), dirt), saturate(rut * .95));
                half slope = (rutX / .30) * exp(-pow(rutX / .30, 2)) * sign(lane) * sign(uv.x + wander);
                o.normalWS = normalize(o.normalWS - side * slope * .35 * worn);
                o.smoothness = lerp(.22, .62, saturate(rut));
                o.occlusion = 1 - .35 * saturate(rut);
                o.emission = SnowLight(p, o.normalWS) * (1 - saturate(rut));
            }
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

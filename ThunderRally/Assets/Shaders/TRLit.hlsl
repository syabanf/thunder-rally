#ifndef TR_LIT_INCLUDED
#define TR_LIT_INCLUDED
// Shared forward pass for the track shaders. The including shader supplies Surface(uv, positionWS, normalWS).
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
#include "Assets/Shaders/Scatter.hlsl"

struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; float3 normalWS : TEXCOORD2; };

struct TRSurface { half3 albedo; half3 normalWS; half smoothness; half occlusion; half3 emission; };
TRSurface Surface(float2 uv, float3 positionWS, half3 normalWS);

half3 UnpackN(half4 s, half strength)
{
    half3 n = s.xyz * 2 - 1;
    n.xy *= strength;
    return n;
}

float Hash21(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
float ValueNoise(float2 p)
{
    float2 i = floor(p), f = frac(p);
    f = f * f * (3 - 2 * f);
    return lerp(lerp(Hash21(i), Hash21(i + float2(1, 0)), f.x), lerp(Hash21(i + float2(0, 1)), Hash21(i + 1), f.x), f.y);
}

// Planar reflection drawn by Mirror.cs. The caller falls back to the sky when _MirrorOn is 0.
TEXTURE2D(_MirrorTex); SAMPLER(sampler_MirrorTex);
half _MirrorOn;
half3 Mirrored(float3 positionWS, half3 normalWS)
{
    float4 cs = TransformWorldToHClip(positionWS);
#if UNITY_UV_STARTS_AT_TOP
    float2 uv = cs.xy / cs.w * float2(.5, -.5) + .5;
#else
    float2 uv = cs.xy / cs.w * .5 + .5;
#endif
    half fresnel = .05 + .95 * pow(1 - saturate(dot(normalWS, GetWorldSpaceNormalizeViewDir(positionWS))), 5);
    return SAMPLE_TEXTURE2D(_MirrorTex, sampler_MirrorTex, uv + normalWS.xz * .06).rgb * fresnel;
}

// Light that snow adds to plain diffuse: blue scatter where the sun grazes it, and crystals that catch the sun.
half3 SnowLight(float3 p, half3 n)
{
    half3 v = GetWorldSpaceNormalizeViewDir(p), sun = _MainLightPosition.xyz;
    half graze = saturate(1 - abs(dot(n, sun)) * 1.6);
    float3 cell = floor(p * 38);
    half3 tilt = normalize(half3(Hash21(cell.xz), Hash21(cell.zx + 7.7), Hash21(cell.xy + 3.1)) * 2 - 1 + n);
    half spark = pow(saturate(dot(tilt, normalize(v + sun))), 90) * saturate(1 - distance(p, GetCameraPositionWS()) / 22);
    return half3(.10, .17, .28) * graze * .35 + _MainLightColor.rgb * spark * 1.6;
}

Varyings Vert(Attributes v)
{
    Varyings o;
    UNITY_SETUP_INSTANCE_ID(v);
    o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
    o.positionCS = TransformWorldToHClip(o.positionWS);
    o.normalWS = TransformObjectToWorldNormal(v.normalOS);
    o.uv = v.uv;
    return o;
}

half4 Frag(Varyings i) : SV_Target
{
    TRSurface t = Surface(i.uv, i.positionWS, normalize(i.normalWS));
    InputData d = (InputData)0;
    d.positionWS = i.positionWS;
    d.positionCS = i.positionCS;
    d.normalWS = normalize(t.normalWS);
    d.viewDirectionWS = GetWorldSpaceNormalizeViewDir(i.positionWS);
    d.shadowCoord = TransformWorldToShadowCoord(i.positionWS);
    d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS);
    d.bakedGI = SampleSH(d.normalWS);
    d.shadowMask = half4(1, 1, 1, 1);
    d.preExposureMultiplier = GetPreExposureMultiplier();
    SurfaceData s = (SurfaceData)0;
    s.albedo = t.albedo;
    s.smoothness = t.smoothness;
    s.occlusion = t.occlusion;
    s.emission = t.emission;
    s.normalTS = half3(0, 0, 1);
    s.alpha = 1;
    half4 c = UniversalFragmentPBR(d, s, false, true, false, false, true, false, true);
    c.rgb = Aerial(c.rgb, i.positionWS, i.positionCS);
    return half4(c.rgb, 1);
}

float3 _LightDirection;
Varyings VertShadow(Attributes v)
{
    Varyings o = Vert(v);
    o.positionCS = ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(o.positionWS, o.normalWS, _LightDirection)));
    return o;
}

#ifdef TR_CUTOUT
void Cut(float2 uv);
#else
#define Cut(uv)
#endif
half4 FragDepth(Varyings i) : SV_Target { Cut(i.uv); return 0; }
half4 FragDepthNormals(Varyings i) : SV_Target { Cut(i.uv); return half4(normalize(i.normalWS), 0); }
#endif

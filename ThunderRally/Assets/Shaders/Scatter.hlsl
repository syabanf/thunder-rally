#ifndef TR_SCATTER_INCLUDED
#define TR_SCATTER_INCLUDED
// Sunlight scattered by the air between the camera and a surface. Atmosphere.cs sets the values for each track.
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DistanceFog.hlsl"

float4 _AirThick;       // rgb: share of light lost per metre at ground level, w: how fast the air thins with height
float4 _AirSky;         // rgb: light from the whole sky, w: height of the ground
float4 _AirSun;         // rgb: light from the sun, w: how narrow the glow round the sun is
float4 _AirToSun;       // w: 0 in scenes without an Atmosphere

/// Colour of endless air in a direction: Rayleigh for the sky part, Henyey-Greenstein for dust round the sun.
half3 AirLight(float3 dir)
{
    float mu = dot(dir, _AirToSun.xyz), g = _AirSun.w;
    float mie = (1 - g * g) * pow(max(1 + g * g - 2 * g * mu, 1e-3), -1.5);
    return _AirSky.rgb * (.86 + .19 * mu * mu) + _AirSun.rgb * mie;
}

/// Light that survives the way from the camera to a point. Air thins with height, so the sum along the way has a closed form.
half3 AirThrough(float3 to)
{
    float3 from = GetCameraPositionWS(), way = to - from;
    float fall = _AirThick.w * way.y;
    float slope = abs(fall) > .001 ? (1 - exp(-fall)) / fall : 1;
    float amount = length(way) * slope * exp(-_AirThick.w * max(from.y - _AirSky.w, 0));
    return exp(-_AirThick.rgb * amount);
}

half3 Aerial(half3 color, float3 positionWS, float4 positionCS)
{
    if (_AirToSun.w == 0) return BlendDistanceFog(color, positionCS);
    half3 through = AirThrough(positionWS);
    return color * through + AirLight(normalize(positionWS - GetCameraPositionWS())) * (1 - through);
}
#endif

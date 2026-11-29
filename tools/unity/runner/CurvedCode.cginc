#include "UnityCG.cginc"
#include "StudioStreetLight.cginc"

struct appdata
{
    float4 vertex : POSITION;
    float2 uv : TEXCOORD0;
    half4 color : COLOR;
    half3 normal : NORMAL;
};
struct v2f
{
    float2 uv : TEXCOORD0;
    UNITY_FOG_COORDS(1)
    half4 color : TEXCOORD2;
    float4 vertex : SV_POSITION;
};

sampler2D _MainTex;
float4 _MainTex_ST;
float _CurveStrength;

v2f vert(appdata v)
{
    v2f o;
    o.vertex = UnityObjectToClipPos(v.vertex);
    float dist = UNITY_Z_0_FAR_FROM_CLIPSPACE(o.vertex.z);
    o.vertex.y -= _CurveStrength * dist * dist * _ProjectionParams.x;
    o.uv = TRANSFORM_TEX(v.uv, _MainTex);
    o.color = v.color;
#if defined(STUDIO_CLOUD)
    half up = saturate(UnityObjectToWorldNormal(v.normal).y * 0.5h + 0.5h);
    o.color.rgb *= lerp(half3(0.83h, 0.80h, 0.93h), half3(1.10h, 1.02h, 0.92h), up);
#elif defined(STUDIO_OPAQUE)
    o.color.rgb *= StudioStreetLight(UnityObjectToWorldNormal(v.normal));
#endif
    UNITY_TRANSFER_FOG(o, o.vertex);
    return o;
}
half4 frag(v2f i) : SV_Target
{
    half4 col = tex2D(_MainTex, i.uv) * i.color;
    UNITY_APPLY_FOG(i.fogCoord, col);
    return col;
}

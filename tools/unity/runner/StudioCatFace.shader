Shader "Studio/Cat Face"
{
    Properties {
        _MainTex ("Fur atlas", 2D) = "white" {}
        _StudioFace ("Prepared face", 2D) = "black" {}
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            CGPROGRAM
            #pragma target 3.0
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "UnityCG.cginc"
            #include "../../Art/Shaders/StudioStreetLight.cginc"
            sampler2D _MainTex, _StudioFace;
            half _BlinkingValue;
            struct Input { float4 vertex : POSITION; half3 normal : NORMAL; float2 rimUV : TEXCOORD0; float3 face : TEXCOORD1; };
            struct Output { float4 position : SV_POSITION; float2 uv : TEXCOORD0; UNITY_FOG_COORDS(1) half4 light : TEXCOORD2; half3 fur : TEXCOORD3; };
            Output vert(Input v)
            {
                Output o;
                o.position = UnityObjectToClipPos(v.vertex);
                o.uv = v.face.xy;
                half3 n = UnityObjectToWorldNormal(v.normal);
                half rim = 1.0h - saturate(dot(n, normalize(WorldSpaceViewDir(v.vertex))));
                o.light = half4(StudioStreetLight(n), rim * rim * rim);
                // Read the clean fur strip in CatAlbedo, then meet the exact fur colour along the seam.
                half3 clean = tex2Dlod(_MainTex, float4(0.6, lerp(0.08, 0.53, saturate(v.face.y)), 0, 0)).rgb;
                half3 boundary = tex2Dlod(_MainTex, float4(v.rimUV, 0, 0)).rgb;
                o.fur = lerp(clean, boundary, smoothstep(0.74, 1.0, v.face.z));
                UNITY_TRANSFER_FOG(o, o.position);
                return o;
            }
            half4 frag(Output i) : SV_Target
            {
                half4 paint = tex2D(_StudioFace, saturate(i.uv));
                half radius = length(i.uv * 2 - 1);
                half3 color = lerp(i.fur, paint.rgb, paint.a * (1.0h - smoothstep(0.90h, 1.0h, radius)));
                color = color * i.light.rgb + half3(0.24h, 0.15h, 0.085h) * i.light.a;
                half4 pixel = half4(lerp(color, half3(1, 1, 0.75h), _BlinkingValue), 1);
                UNITY_APPLY_FOG(i.fogCoord, pixel);
                return pixel;
            }
            ENDCG
        }
    }
}

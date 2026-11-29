Shader "Unlit/UnlitBlinking"
{
    Properties {
        _MainTex ("Texture", 2D) = "white" {}
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "UnityCG.cginc"
            #include "StudioStreetLight.cginc"
            half _BlinkingValue;
            sampler2D _MainTex;
            float4 _MainTex_ST;
            struct Input { float4 vertex : POSITION; half3 normal : NORMAL; float2 uv : TEXCOORD0; };
            struct Output { float4 position : SV_POSITION; float2 uv : TEXCOORD0; UNITY_FOG_COORDS(1) half4 light : TEXCOORD2; };
            Output vert(Input v)
            {
                Output o;
                o.position = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                half3 n = UnityObjectToWorldNormal(v.normal);
                half3 view = normalize(WorldSpaceViewDir(v.vertex));
                half rim = 1.0h - saturate(dot(n, view));
                o.light = half4(StudioStreetLight(n), rim * rim * rim);
                UNITY_TRANSFER_FOG(o, o.position);
                return o;
            }
            half4 frag(Output i) : SV_Target
            {
                half4 col = tex2D(_MainTex, i.uv);
                col.rgb = col.rgb * i.light.rgb + half3(0.24h, 0.15h, 0.085h) * i.light.a;
                col.rgb = lerp(col.rgb, half3(1, 1, 0.75h), _BlinkingValue);
                UNITY_APPLY_FOG(i.fogCoord, col);
                return col;
            }
            ENDCG
        }
    }
}

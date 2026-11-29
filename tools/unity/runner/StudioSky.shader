Shader "Trash Dash/Evening Sky"
{
    SubShader
    {
        Tags { "Queue"="Geometry-10" "RenderType"="Opaque" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            half _StudioDaySky;

            struct Input { float4 vertex : POSITION; half4 color : COLOR; };
            struct Output { float4 position : SV_POSITION; half3 color : COLOR; float3 direction : TEXCOORD0; };
            Output vert(Input v)
            {
                Output o;
                o.position = UnityObjectToClipPos(v.vertex);
                o.direction = mul(unity_ObjectToWorld, v.vertex).xyz - _WorldSpaceCameraPos;
                o.color = v.color.rgb;
                return o;
            }
            half4 frag(Output i) : SV_Target
            {
                float3 ray = normalize(i.direction);
                half height = saturate(ray.y);
                half3 sky = lerp(half3(1.0h, 0.73h, 0.61h), half3(0.69h, 0.83h, 0.91h), smoothstep(0.0h, 0.18h, height));
                sky = lerp(sky, half3(0.21h, 0.53h, 0.82h), smoothstep(0.12h, 0.62h, height));
                float sun = saturate(dot(ray, normalize(float3(-0.34, 0.24, 1.0))));
                sky = lerp(sky, half3(1.0h, 0.83h, 0.62h), smoothstep(0.94, 0.999, sun) * 0.46h);
                sky = lerp(sky, half3(1.0h, 0.95h, 0.78h), smoothstep(0.9986, 0.99885, sun));
                return half4(lerp(i.color, sky, _StudioDaySky), 1);
            }
            ENDCG
        }
    }
}

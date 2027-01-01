// Işığın yayılması: ortası parlak, kenarı sönen yuvarlak. Resim değildir, hesaplanır.
shader_type canvas_item;
render_mode unshaded, blend_add;

uniform float guc = 1.0;

void fragment() {
	float d = length(UV - 0.5) * 2.0;
	float p = max(0.0, 1.0 - d);
	COLOR = vec4(COLOR.rgb * COLOR.a * p * p * guc, 1.0);
}

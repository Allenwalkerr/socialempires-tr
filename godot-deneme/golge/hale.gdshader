// Işığın yayılması: ortası parlak, kenarı sönen yuvarlak. Resim değildir, hesaplanır. Gücü çizimin saydamlığıdır.
shader_type canvas_item;
render_mode unshaded, blend_add;

void fragment() {
	float d = length(UV - 0.5) * 2.0;
	float p = max(0.0, 1.0 - d);
	COLOR = vec4(COLOR.rgb * COLOR.a * p * p, 1.0);
}

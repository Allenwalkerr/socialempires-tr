// Dokunulan çizimin çevresine, kendi biçiminden çıkan parlak kenar.
shader_type canvas_item;
render_mode unshaded;

// "uniform" değil sabit: Android emülatöründe yanlış geliyordu, kenar hiç çizilmiyordu (dunya.gdshader).
const vec3 renk = vec3(1.0, 0.92, 0.45);
uniform vec4 kalinlik = vec4(5.0, 0.0, 0.0, 0.0); // x; yalnız vertex()'te okunur, aynı nedenle
varying flat float kalin;

void vertex() {
	kalin = kalinlik.x;
}

void fragment() {
	float a = texture(TEXTURE, UV).a;
	float k = 0.0;
	for (int i = 0; i < 12; i++) {
		float t = float(i) * 0.5235988;
		k = max(k, texture(TEXTURE, UV + vec2(cos(t), sin(t)) * TEXTURE_PIXEL_SIZE * kalin).a);
	}
	float nabiz = 0.75 + 0.25 * sin(TIME * 5.0);
	COLOR = vec4(renk + 0.1 * nabiz, max(k * nabiz * (1.0 - a), a * 0.14 * nabiz));
}

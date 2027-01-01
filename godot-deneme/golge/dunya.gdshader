// Haritadaki her çizim bununla boyanır. guc = 0 iken renk oyunun kendi rengidir, hiçbir şey değişmez.
shader_type canvas_item;
render_mode unshaded;

uniform sampler2D isik_dokusu : filter_linear, hint_default_black; // meşale ve pencere ışığı, ekranın dörtte biri
uniform sampler2D maske : filter_linear, hint_default_black; // R: pencere, G: alev ve vitray (kendi rengiyle ışır)
uniform sampler2D bulut : filter_linear_mipmap, repeat_enable, hint_default_black;
uniform vec3 ortam = vec3(1.0);
uniform vec3 golge_rengi = vec3(1.0);
uniform float doygunluk = 1.0;
uniform float gece = 0.0;
uniform float bulut_gucu = 0.0;
uniform float guc = 1.0;
uniform vec2 ruzgar = vec2(0.0);
uniform vec2 ekran = vec2(2000.0, 1250.0);
varying vec2 dunya;

void vertex() {
	dunya = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
}

void fragment() {
	vec4 r = COLOR;
	if (guc > 0.001) {
		vec3 ham = r.rgb;
		float parlak = dot(ham, vec3(0.299, 0.587, 0.114));
		vec3 c = mix(vec3(parlak), ham, doygunluk) * mix(golge_rengi, vec3(1.0), smoothstep(0.0, 0.75, parlak)) * ortam;
		float b = texture(bulut, dunya * vec2(0.00022, 0.00044) + ruzgar).r;
		b = smoothstep(0.50, 0.68, b) * bulut_gucu;
		c *= mix(vec3(1.0), vec3(0.62, 0.68, 0.80), b);
		vec3 isik = texture(isik_dokusu, FRAGCOORD.xy / ekran).rgb;
		c += ham * (1.0 - exp(-isik * 1.9)) * 1.05 * gece; // üst üste binen ışıklar beyaza patlamaz
		vec3 m = texture(maske, UV).rgb * gece;
		c = mix(c, vec3(1.0, 0.76, 0.36) * (0.78 + 0.35 * parlak), m.r);
		c = mix(c, ham * 1.15 + vec3(0.10, 0.06, 0.0), m.g);
		r.rgb = mix(ham, c, guc);
	}
	COLOR = r;
}

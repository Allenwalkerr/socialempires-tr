// Haritadaki her çizim bununla boyanır. guc = 0 iken renk oyunun kendi rengidir, hiçbir şey değişmez.
shader_type canvas_item;
render_mode unshaded;

uniform sampler2D isik_dokusu : filter_linear, hint_default_black; // meşale ve pencere ışığı, ekranın dörtte biri
uniform sampler2D maske : filter_linear, hint_default_black; // R: pencere, G: alev ve vitray (kendi rengiyle ışır)
uniform sampler2D bulut : filter_linear, repeat_enable, hint_default_black;
// Sayılar hep dörtlü gruplarda: vec3 ve tekil float karışınca Android emülatörünün sürücüsü yerlerini kaydırıp
// köyü kıpkırmızı çizdi (masaüstünde görünmez).
uniform vec4 ortam = vec4(1.0); // rgb: ışık rengi, a: doygunluk
uniform vec4 golge_rengi = vec4(1.0, 1.0, 1.0, 0.0); // rgb: gölge rengi, a: gece (ışıkların gücü)
uniform vec4 hava = vec4(0.0); // x: bulut gücü, yz: rüzgâr
uniform vec4 ekran = vec4(2000.0, 1250.0, 1.0, 0.0); // xy: boyut, z: efekt gücü
varying vec2 dunya;

void vertex() {
	dunya = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
}

void fragment() {
	vec4 r = COLOR;
	float guc = ekran.z;
	float gece = golge_rengi.a;
	if (guc > 0.001 && r.a > 0.0) { // saydam pikseller ekranın üçte biri kadar iş: dokular hiç okunmaz
		vec3 ham = r.rgb;
		float parlak = dot(ham, vec3(0.299, 0.587, 0.114));
		vec3 c = mix(vec3(parlak), ham, ortam.a) * mix(golge_rengi.rgb, vec3(1.0), smoothstep(0.0, 0.75, parlak)) * ortam.rgb;
		float b = textureLod(bulut, dunya * vec2(0.00022, 0.00044) + hava.yz, 0.0).r; // dallanma içinde düzey elle verilir
		b = smoothstep(0.50, 0.68, b) * hava.x;
		c *= mix(vec3(1.0), vec3(0.62, 0.68, 0.80), b);
		if (gece > 0.0) { // gündüz ışık ve maske okunmaz
			vec3 isik = textureLod(isik_dokusu, FRAGCOORD.xy / ekran.xy, 0.0).rgb;
			float acik = clamp(max(c.r, max(c.g, c.b)), 0.0, 1.0);
			// üst üste binen ışıklar beyaza patlamaz; zaten aydınlık yere (gün batımındaki beyaz mermer) az eklenir
			c += ham * (1.0 - exp(-isik * 1.9)) * 1.05 * gece * (1.0 - acik * acik * acik);
			vec3 m = textureLod(maske, UV, 0.0).rgb * gece;
			c = mix(c, vec3(1.0, 0.76, 0.36) * (0.78 + 0.35 * parlak), m.r);
			c = mix(c, ham * 1.15 + vec3(0.10, 0.06, 0.0), m.g);
		}
		r.rgb = mix(ham, c, guc);
	}
	COLOR = r;
}

shader_type spatial;
// Concrete with a thin line every metre and a strong one every 10 m.
uniform vec3 base : source_color = vec3(0.46, 0.46, 0.44);
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float lines(vec2 p, float spacing, float width) {
	vec2 q = p / spacing;
	vec2 w = fwidth(q);
	vec2 d = abs(fract(q - 0.5) - 0.5);
	float half_width = width / spacing * 0.5;
	vec2 l = 1.0 - smoothstep(vec2(half_width), half_width + w * 1.2, d);
	l *= clamp(half_width * 2.0 / w, 0.0, 1.0) * 0.6 + 0.4;       // far lines get fainter
	l *= 1.0 - smoothstep(0.25, 0.6, w);                          // and vanish before they shimmer
	return max(l.x, l.y);
}

void fragment() {
	vec2 slab = floor(world.xz / 10.0);
	float tone = fract(sin(dot(slab, vec2(12.99, 78.23))) * 43758.5);
	vec3 c = base * (0.94 + 0.12 * tone);
	c *= 1.0 - 0.16 * lines(world.xz, 1.0, 0.04);
	c *= 1.0 - 0.45 * lines(world.xz, 10.0, 0.22);
	ALBEDO = c;
	ROUGHNESS = 0.95;
}

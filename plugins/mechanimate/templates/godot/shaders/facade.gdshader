shader_type spatial;
// Floors every 3.4 m and windows about every 3 m, measured in metres whatever the size of the block.
uniform vec3 wall : source_color = vec3(0.6);
uniform vec3 glass : source_color = vec3(0.14, 0.2, 0.27);
uniform vec3 size = vec3(20.0);
varying vec3 local;
varying vec3 side;

void vertex() {
	local = VERTEX;
	side = NORMAL;
	local.y = (MODEL_MATRIX * vec4(VERTEX, 1.0)).y;
}

float band(float x, float lo, float hi, float w) {
	return smoothstep(lo - w, lo + w, x) - smoothstep(hi - w, hi + w, x);
}

void fragment() {
	float across = abs(side.x) > 0.5 ? local.z : local.x;
	float width = abs(side.x) > 0.5 ? size.z : size.x;
	float columns = max(1.0, round(width / 3.0));
	vec2 cell = vec2((across / width + 0.5) * columns, local.y / 3.4);
	vec2 w = fwidth(cell) * 0.7;
	vec2 f = fract(cell);
	float window = band(f.x, 0.22, 0.78, w.x) * band(f.y, 0.3, 0.8, w.y);
	window *= step(1.0, cell.y) * step(abs(side.y), 0.5);
	float slab = (1.0 - smoothstep(0.05, 0.05 + w.y, f.y)) * step(abs(side.y), 0.5);
	float detail = 1.0 - smoothstep(0.3, 0.7, max(w.x, w.y));
	ALBEDO = mix(wall * mix(1.0, 0.75, slab), glass, mix(0.28, window, detail) * step(abs(side.y), 0.5));
	ROUGHNESS = mix(0.9, 0.25, window * detail);
}

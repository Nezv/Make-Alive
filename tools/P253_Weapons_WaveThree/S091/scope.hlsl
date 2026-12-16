// The eyepiece, drawn over the player's finished picture (make_content.py puts this into M_Scope).
// Sizes are in screen pixels; line widths are given at 1080 lines and scale with the screen.
struct FScope
{
	float k; // screen height / 1080

	float Line(float d, float w) { return 1.0 - smoothstep(w * 0.5 - 0.5, w * 0.5 + 0.5, d); }
	float Seg(float2 p, float2 a, float2 b, float w)
	{
		float2 ab = b - a;
		float t = saturate(dot(p - a, ab) / dot(ab, ab));
		return Line(length(p - a - ab * t), w);
	}

	// T-5000: fine crosshair, mil dots, thick posts left, right and below and above.
	float Duplex(float2 q, float r)
	{
		float fine = r * 0.32;
		float thin = max(Line(abs(q.y), 1.4 * k) * step(abs(q.x), fine), Line(abs(q.x), 1.4 * k) * step(abs(q.y), fine));
		float post = max(3.0 * k, r * 0.014);
		float posts = max(Line(abs(q.y), post) * step(fine, abs(q.x)), Line(abs(q.x), post) * step(fine, abs(q.y)));
		float dots = 0.0;
		for (int i = 1; i <= 4; i++)
		{
			float d = i * fine / 5.0;
			dots = max(dots, Line(length(abs(q) - float2(d, 0.0)), 4.0 * k));
			dots = max(dots, Line(length(abs(q) - float2(0.0, d)), 4.0 * k));
		}
		return max(max(thin, posts), dots);
	}

	float Chevron(float2 q, float2 tip, float s, float w)
	{
		return max(Seg(q, tip, tip + float2(-s, s), w), Seg(q, tip, tip + float2(s, s), w));
	}

	// Dragunov: the PSO-1's chevrons, windage scale and range-finder curve.
	float Pso(float2 q, float r)
	{
		float s = r * 0.045;
		float c = Chevron(q, float2(0.0, 0.0), s, 1.8 * k);
		c = max(c, Chevron(q, float2(0.0, r * 0.13), s * 0.7, 1.4 * k));
		c = max(c, Chevron(q, float2(0.0, r * 0.22), s * 0.7, 1.4 * k));
		c = max(c, Chevron(q, float2(0.0, r * 0.31), s * 0.7, 1.4 * k));
		float scale = Line(abs(q.y), 1.2 * k) * step(r * 0.08, abs(q.x)) * step(abs(q.x), r * 0.45);
		float ticks = 0.0;
		for (int i = 1; i <= 5; i++)
		{
			float x = r * (0.08 + 0.074 * i);
			float h = (i == 5) ? r * 0.05 : r * 0.025;
			ticks = max(ticks, Seg(float2(abs(q.x), q.y), float2(x, 0.0), float2(x, -h), 1.2 * k));
		}
		float y = r * 0.36 + (q.x + r * 0.42) * (q.x + r * 0.42) / (r * 3.0);
		float curve = Line(abs(q.y - y), 1.2 * k) * step(-r * 0.42, q.x) * step(q.x, -r * 0.12);
		float base = Line(abs(q.y - r * 0.47), 1.2 * k) * step(-r * 0.42, q.x) * step(q.x, -r * 0.12);
		return max(max(c, scale), max(ticks, max(curve, base)));
	}
};

FScope S;
S.k = ViewSize.y / 1080.0;

float2 p = UV * ViewSize.xy;
float2 q = p - Centre.xy;
float d = length(q);
float r = max(Radius, 1.0);
float3 base = Scene.rgb;

// Around the eyepiece: the world dimmed and out of focus.
float3 outside = base;
if (d > r)
{
	float3 sum = base;
	float blur = 9.0 * S.k * Surround;
	for (int i = 0; i < 16; i++)
	{
		float a = i * 2.39996;
		float2 o = float2(cos(a), sin(a)) * sqrt((i + 0.5) / 16.0) * blur;
		sum += SceneTextureLookup(ViewportUVToSceneTextureUV(saturate(UV + o / ViewSize.xy), 14), 14, true).rgb;
	}
	outside = sum / 17.0 * lerp(1.0, 0.28, Surround);
}

// Inside: the second camera's picture (or, without one, the narrowed view itself).
float3 inside = base;
if (d <= r + 1.0)
{
	if (Picture > 0.5)
	{
		// A whisper of colour fringing toward the rim, as glass does.
		float edge = saturate(d / r);
		float2 uv = q / (2.0 * r) + 0.5;
		float2 fringe = (q / r) * edge * edge * 0.0022;
		inside.r = Texture2DSample(ScopeTex, ScopeTexSampler, uv - fringe).r;
		inside.g = Texture2DSample(ScopeTex, ScopeTexSampler, uv).g;
		inside.b = Texture2DSample(ScopeTex, ScopeTexSampler, uv + fringe).b;
	}
	float vignette = smoothstep(r, r * 0.86, d);
	float eye = smoothstep(r * 1.04, r * 0.80, length(q - ShadowOffset.xy));
	inside *= lerp(0.25, 1.0, vignette) * eye;
	float ink = Reticle > 0.5 ? S.Pso(q, r) : S.Duplex(q, r);
	inside = lerp(inside, float3(0.015, 0.015, 0.015), ink);
	// Lit: the Dragunov's top chevron, the T-5000's centre.
	float lit = Reticle > 0.5
		? S.Chevron(q, float2(0.0, 0.0), r * 0.045, 2.0 * S.k)
		: max(S.Line(abs(q.y), 1.8 * S.k) * step(abs(q.x), r * 0.064), S.Line(abs(q.x), 1.8 * S.k) * step(abs(q.y), r * 0.064));
	inside = lerp(inside, float3(1.0, 0.12, 0.05), lit * saturate(ReticleLight));
}

// The tube: black, with the faint shine of the eyepiece's bezel, soft at its outer edge.
float ring = smoothstep(r * 1.19, r * 1.12, d);
outside = lerp(outside, float3(0.006, 0.006, 0.007), ring);
float bezel = S.Line(abs(d - r * 1.075), r * 0.022) * (0.55 + 0.45 * saturate(-q.y / max(d, 1.0)));
outside += bezel * 0.045;

float3 scope = lerp(inside, outside, smoothstep(r - 1.0, r + 1.0, d));
// While the eyepiece grows out of the gun, the far surround darkens with it.
float near = smoothstep(r * 1.4, r * 1.2, d);
float cover = Shown * max(near, Surround);
return lerp(base, scope, cover);

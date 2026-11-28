// Stages 36 and 64 (D81, D103): the ROM screen as on a TV, the model of docs/design/tv-look.md
// (tools/test/check_tv.py holds it in numpy and checks this against it).
//
// Both looks give each window column a light h per channel (0..1, after the TV's gamma 2.5 against the
// monitor's 2.2), then draw a ROM line as two window rows: the line itself, 1.10 h, and the gap under it,
// lit by the beams of the line above and below: 1.10 (w(h) + w(h below)) / 2, w(h) = h (0.40 + 0.45 h).
// TV: a clean signal; the beam spreads a quarter of a point into each neighbour, 0.2 0.6 0.2 over window
// columns. AV: composite. Each H40 pixel is held for 16 subsamples; the colour subcarrier is 30 of them
// (1.875 pixels) and has the same phase on every line and frame. s = Y + I sin p + Q cos p; the TV takes
// luma as the mean over one cycle and demodulates the rest twice through 45-subsample means. Window
// column 2x + k samples subsample 16x + 4 + 8k.
#include "tv.h"

#include <math.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#define TV_W 320
#define TV_H_MAX 240
#define COLS (2 * TV_W)
#define SUB 16
#define N (TV_W * SUB)
#define CYCLE 30
#define CHROMA 45
#define GAMMA_STEPS 4096
#define GAIN 1.10f

struct tv_cache {
	int look;
	int height;
	bool valid[TV_H_MAX];
	uint32_t source[TV_H_MAX][TV_W];
	// Per line: the line's window row, and the light its beam gives the gaps above and below it.
	uint32_t line[TV_H_MAX][COLS];
	uint32_t gap[TV_H_MAX][COLS];
};

tv_cache *tv_cache_new(void)
{
	return calloc(1, sizeof(tv_cache));
}

void tv_cache_free(tv_cache *cache)
{
	free(cache);
}

static float gamma_table[GAMMA_STEPS + 1];
static float gamma_byte[256];
static float sin2[CYCLE], cos2[CYCLE];
static bool tables_made;

static void make_tables(void)
{
	for (int i = 0; i <= GAMMA_STEPS; i++) {
		gamma_table[i] = (float)pow((double)i / GAMMA_STEPS, 2.5 / 2.2);
	}
	for (int v = 0; v < 256; v++) {
		gamma_byte[v] = (float)pow(v / 255.0, 2.5 / 2.2);
	}
	for (int i = 0; i < CYCLE; i++) {
		const double p = 2 * 3.14159265358979323846 * i / CYCLE;
		sin2[i] = (float)(2 * sin(p));
		cos2[i] = (float)(2 * cos(p));
	}
	tables_made = true;
}

// The TV's gamma of a decoded value, clipped to 0..1 first.
static float tv_gamma(float c)
{
	if (c <= 0) {
		return 0;
	}
	if (c >= 1) {
		return 1;
	}
	const float at = c * GAMMA_STEPS;
	const int i = (int)at;
	return gamma_table[i] + (gamma_table[i + 1] - gamma_table[i]) * (at - (float)i);
}

// Prefix sums of `a` with its edges repeated, for a centred mean of n: the mean at k is
// (prefix[k + n] - prefix[k]) / n over a[k - n/2 .. k - n/2 + n - 1], as make_tv.py's box().
static void prefix_of(const float *a, int n, double *prefix)
{
	const int left = n / 2;
	prefix[0] = 0;
	for (int t = 0; t < N + n - 1; t++) {
		int k = t - left;
		k = k < 0 ? 0 : k >= N ? N - 1 : k;
		prefix[t + 1] = prefix[t] + a[k];
	}
}

static void box_all(const float *a, int n, float *out, double *prefix)
{
	prefix_of(a, n, prefix);
	for (int k = 0; k < N; k++) {
		out[k] = (float)((prefix[k + n] - prefix[k]) / n);
	}
}

static uint32_t channel_byte(float v)
{
	v = v < 0 ? 0 : v > 1 ? 1 : v;
	return (uint32_t)(v * 255 + 0.5f);
}

// AV: the light of each window column, h[column][channel].
static void composite_light(const uint32_t *source, float (*h)[3])
{
	static float s[N], y[N], ci[N], cq[N], i1[N], q1[N];
	static double prefix[N + CHROMA + 1], prefix_i[N + CHROMA + 1], prefix_q[N + CHROMA + 1];
	for (int x = 0; x < TV_W; x++) {
		const float r = (float)(source[x] >> 16 & 0xFF) / 255, g = (float)(source[x] >> 8 & 0xFF) / 255, b = (float)(source[x] & 0xFF) / 255;
		const float Y = 0.299f * r + 0.587f * g + 0.114f * b;
		const float I = 0.596f * r - 0.274f * g - 0.322f * b;
		const float Q = 0.211f * r - 0.523f * g + 0.312f * b;
		for (int j = 0; j < SUB; j++) {
			const int at = x * SUB + j, phase = at % CYCLE;
			s[at] = Y + I * sin2[phase] / 2 + Q * cos2[phase] / 2;
		}
	}
	box_all(s, CYCLE, y, prefix);
	for (int k = 0; k < N; k++) {
		const float c = s[k] - y[k];
		ci[k] = c * sin2[k % CYCLE];
		cq[k] = c * cos2[k % CYCLE];
	}
	box_all(ci, CHROMA, i1, prefix);
	box_all(cq, CHROMA, q1, prefix);
	prefix_of(i1, CHROMA, prefix_i);
	prefix_of(q1, CHROMA, prefix_q);
	for (int col = 0; col < COLS; col++) {
		const int k = (col / 2) * SUB + 4 + 8 * (col & 1);
		const float i = (float)((prefix_i[k + CHROMA] - prefix_i[k]) / CHROMA);
		const float q = (float)((prefix_q[k + CHROMA] - prefix_q[k]) / CHROMA);
		const float l = y[k];
		h[col][0] = tv_gamma(l + 0.956f * i + 0.621f * q);
		h[col][1] = tv_gamma(l - 0.272f * i - 0.647f * q);
		h[col][2] = tv_gamma(l - 1.106f * i + 1.703f * q);
	}
}

// TV: each point held for two window columns, the beam 0.2 0.6 0.2 over columns, edges repeated.
static void clean_light(const uint32_t *source, float (*h)[3])
{
	for (int col = 0; col < COLS; col++) {
		const int left = col > 0 ? col - 1 : 0, right = col < COLS - 1 ? col + 1 : COLS - 1;
		const uint32_t a = source[left / 2], p = source[col / 2], b = source[right / 2];
		for (int ch = 0; ch < 3; ch++) {
			const int shift = 16 - 8 * ch;
			h[col][ch] = 0.2f * gamma_byte[a >> shift & 0xFF] + 0.6f * gamma_byte[p >> shift & 0xFF] + 0.2f * gamma_byte[b >> shift & 0xFF];
		}
	}
}

static void tv_line(int look, const uint32_t *source, uint32_t *line, uint32_t *gap)
{
	static float h[COLS][3];
	if (look == TV_AV) {
		composite_light(source, h);
	} else {
		clean_light(source, h);
	}
	for (int col = 0; col < COLS; col++) {
		uint32_t lit = 0, beam = 0;
		for (int ch = 0; ch < 3; ch++) {
			const float v = h[col][ch] < 0 ? 0 : h[col][ch] > 1 ? 1 : h[col][ch];
			lit = lit << 8 | channel_byte(GAIN * v);
			beam = beam << 8 | channel_byte(GAIN * v * (0.40f + 0.45f * v));
		}
		line[col] = lit;
		gap[col] = beam;
	}
}

// The gap under a line: the mean of its beam and the next line's, by channel, rounded up.
static void gap_row(const uint32_t *upper, const uint32_t *lower, uint32_t *out)
{
	for (int col = 0; col < COLS; col++) {
		const uint32_t a = upper[col], b = lower ? lower[col] : 0;
		const uint32_t even = (a & 0xFF00FF) + (b & 0xFF00FF) + 0x010001, odd = (a & 0x00FF00) + (b & 0x00FF00) + 0x000100;
		out[col] = (even >> 1 & 0xFF00FF) | (odd >> 1 & 0x00FF00);
	}
}

void tv_draw(tv_cache *cache, int look, const uint32_t *frame, int stride, int height, uint32_t *out, int out_stride)
{
	if (!tables_made) {
		make_tables();
	}
	height = height > TV_H_MAX ? TV_H_MAX : height;
	if (cache && (cache->look != look || cache->height != height)) {
		memset(cache->valid, 0, sizeof(cache->valid));
		cache->look = look;
		cache->height = height;
	}
	// Without a cache, two lines of rows, the one drawn and the one under it.
	static uint32_t lines[2][COLS], gaps[2][COLS];
	static uint32_t source[TV_W];
	uint32_t *line_of[2] = {NULL, NULL}, *gap_of[2] = {NULL, NULL};
	for (int y = 0; y <= height; y++) {
		// Line y is worked out (or taken from the cache); line y - 1 is drawn once its lower neighbour is known.
		if (y < height) {
			for (int x = 0; x < TV_W; x++) {
				source[x] = frame[y * stride + x] & 0xFFFFFF;
			}
			uint32_t *line = lines[y & 1], *gap = gaps[y & 1];
			if (cache) {
				line = cache->line[y];
				gap = cache->gap[y];
			}
			if (!cache || !cache->valid[y] || memcmp(cache->source[y], source, sizeof(source))) {
				tv_line(look, source, line, gap);
				if (cache) {
					memcpy(cache->source[y], source, sizeof(source));
					cache->valid[y] = true;
				}
			}
			line_of[y & 1] = line;
			gap_of[y & 1] = gap;
		}
		if (y > 0) {
			const int above = (y - 1) & 1;
			memcpy(out + (2 * (y - 1)) * out_stride, line_of[above], sizeof(lines[0]));
			gap_row(gap_of[above], y < height ? gap_of[y & 1] : NULL, out + (2 * (y - 1) + 1) * out_stride);
		}
	}
}

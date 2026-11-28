// Stages 36 and 64 (D81, D103): the ROM screen as on a TV, the model of docs/design/tv-look.md
// (tools/test/check_tv.py holds it in numpy and checks this against it).
//
// A signal, then one tube for both looks. The signal gives each window column a light h per channel
// (0..1, after the TV's gamma 2.5 against the monitor's 2.2). TV: a clean RGB signal through a consumer
// set's amplifier, 0.1 0.2 0.4 0.2 0.1 over window columns. AV: composite. Each H40 pixel is held for 16
// subsamples; the colour subcarrier is 30 of them (1.875 pixels) and has the same phase on every line and
// frame. s = Y + I sin p + Q cos p; the TV takes luma as the mean over one cycle and demodulates the rest
// twice through 45-subsample means. Window column 2x + k samples subsample 16x + 4 + 8k.
//
// The tube: a halo of bright light, halo = mean of h^1.5 over 13 columns; b = min(1, h + 0.35 halo +
// 0.12 (halo above + halo below)). A ROM line is two window rows: 1.10 b, and the gap under it lit by the
// beams of this line and the next, 1.10 (w(b) + w(b below)) / 2, w(b) = b (0.40 + 0.45 b); the last gap
// is black. Then the slot mask (window column c lights phosphor c % 3 fully, the others at 0.60, gain
// 1.35) and the glass (black at 6/255, edges down to 0.80 in the corners).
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
#define HALO 13
#define GAMMA_STEPS 4096

typedef float light_row[COLS][3];

struct tv_cache {
	int look;
	int height;
	bool valid[TV_H_MAX];
	uint32_t source[TV_H_MAX][TV_W];
	// Per line: the signal's light and its halo, then the two window rows drawn from them and from the
	// neighbours' halos (valid while none of lines y - 1 .. y + 2 changed).
	light_row light[TV_H_MAX];
	light_row halo[TV_H_MAX];
	bool rows_valid[TV_H_MAX];
	uint32_t rows[TV_H_MAX][2][COLS];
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
static float mask[COLS][3];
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
	for (int c = 0; c < COLS; c++) {
		for (int ch = 0; ch < 3; ch++) {
			mask[c][ch] = (c % 3 == ch ? 1.0f : 0.60f) * 1.35f;
		}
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

// AV: the light of each window column.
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

// TV: each point held for two window columns, the amplifier 0.1 0.2 0.4 0.2 0.1, edges repeated.
// `held` gets the light before the amplifier (the halo's source).
static void clean_light(const uint32_t *source, float (*h)[3], float (*held)[3])
{
	static const float K[5] = {0.1f, 0.2f, 0.4f, 0.2f, 0.1f};
	for (int col = 0; col < COLS; col++) {
		const uint32_t p = source[col / 2];
		for (int ch = 0; ch < 3; ch++) {
			held[col][ch] = gamma_byte[p >> (16 - 8 * ch) & 0xFF];
		}
	}
	for (int col = 0; col < COLS; col++) {
		for (int ch = 0; ch < 3; ch++) {
			float v = 0;
			for (int k = 0; k < 5; k++) {
				int at = col + k - 2;
				at = at < 0 ? 0 : at >= COLS ? COLS - 1 : at;
				v += K[k] * held[at][ch];
			}
			h[col][ch] = v;
		}
	}
}

// One line's light and halo from its source.
static void signal_line(int look, const uint32_t *source, float (*light)[3], float (*halo)[3])
{
	static float held[COLS][3];
	if (look == TV_AV) {
		composite_light(source, light);
		memcpy(held, light, sizeof(held));
	} else {
		clean_light(source, light, held);
	}
	// The halo: a centred mean of 13 columns of held^1.5, edges repeated.
	for (int ch = 0; ch < 3; ch++) {
		static float p[COLS + HALO];
		p[0] = 0;
		for (int t = 0; t < COLS + HALO - 1; t++) {
			int at = t - HALO / 2;
			at = at < 0 ? 0 : at >= COLS ? COLS - 1 : at;
			const float v = held[at][ch] < 0 ? 0 : held[at][ch];
			p[t + 1] = p[t] + v * sqrtf(v);
		}
		for (int col = 0; col < COLS; col++) {
			halo[col][ch] = (p[col + HALO] - p[col]) / HALO;
		}
	}
}

static uint32_t channel_byte(float v)
{
	v = v < 0 ? 0 : v > 1 ? 1 : v;
	return (uint32_t)(v * 255 + 0.5f);
}

static float beam_of(float b)
{
	return b * (0.40f + 0.45f * b);
}

// b of line y at column col, channel ch: its light and the halos of it and its neighbours.
static float lit(const light_row *light, const light_row *halo, int height, int y, int col, int ch)
{
	float v = light[y][col][ch] + 0.35f * halo[y][col][ch];
	v += 0.12f * ((y > 0 ? halo[y - 1][col][ch] : 0) + (y < height - 1 ? halo[y + 1][col][ch] : 0));
	v = v < 0 ? 0 : v;
	return v > 1 ? 1 : v;
}

// Line y's two window rows (rows 2y and 2y + 1 of 2 * height).
static void tube_rows(const light_row *light, const light_row *halo, int height, int y, uint32_t *bright, uint32_t *gap)
{
	const float span_y = (float)(2 * height - 1);
	const float yy0 = 2.0f * (float)(2 * y) / span_y - 1, yy1 = 2.0f * (float)(2 * y + 1) / span_y - 1;
	const float vy0 = 1 - 0.12f * yy0 * yy0, vy1 = 1 - 0.12f * yy1 * yy1;
	for (int col = 0; col < COLS; col++) {
		const float xx = 2.0f * (float)col / (COLS - 1) - 1, vx = 1 - 0.08f * xx * xx;
		uint32_t hi = 0, lo = 0;
		for (int ch = 0; ch < 3; ch++) {
			const float b = lit(light, halo, height, y, col, ch);
			float row = 1.10f * b;
			float under = y < height - 1 ? 1.10f * (beam_of(b) + beam_of(lit(light, halo, height, y + 1, col, ch))) / 2 : 0;
			row = (row > 1 ? 1 : row) * mask[col][ch];
			under = (under > 1 ? 1 : under) * mask[col][ch];
			row = row > 1 ? 1 : row;
			under = under > 1 ? 1 : under;
			hi = hi << 8 | channel_byte((6.0f / 255 + (1 - 6.0f / 255) * row) * vx * vy0);
			lo = lo << 8 | channel_byte((6.0f / 255 + (1 - 6.0f / 255) * under) * vx * vy1);
		}
		bright[col] = hi;
		gap[col] = lo;
	}
}

void tv_draw(tv_cache *cache, int look, const uint32_t *frame, int stride, int height, uint32_t *out, int out_stride)
{
	if (!tables_made) {
		make_tables();
	}
	height = height > TV_H_MAX ? TV_H_MAX : height;
	tv_cache *c = cache;
	if (!c) {
		c = tv_cache_new();
		if (!c) {
			return;
		}
	}
	if (c->look != look || c->height != height) {
		memset(c->valid, 0, sizeof(c->valid));
		memset(c->rows_valid, 0, sizeof(c->rows_valid));
		c->look = look;
		c->height = height;
	}
	static uint32_t source[TV_W];
	bool changed[TV_H_MAX];
	for (int y = 0; y < height; y++) {
		for (int x = 0; x < TV_W; x++) {
			source[x] = frame[y * stride + x] & 0xFFFFFF;
		}
		changed[y] = !c->valid[y] || memcmp(c->source[y], source, sizeof(source));
		if (changed[y]) {
			signal_line(look, source, c->light[y], c->halo[y]);
			memcpy(c->source[y], source, sizeof(source));
			c->valid[y] = true;
		}
	}
	for (int y = 0; y < height; y++) {
		// Rows of y take lines y - 1 .. y + 2 (b below takes the halo two lines down).
		bool again = !c->rows_valid[y];
		for (int k = y - 1; k <= y + 2 && !again; k++) {
			again = k >= 0 && k < height && changed[k];
		}
		if (again) {
			tube_rows((const light_row *)c->light, (const light_row *)c->halo, height, y, c->rows[y][0], c->rows[y][1]);
			c->rows_valid[y] = true;
		}
		memcpy(out + (2 * y) * out_stride, c->rows[y][0], sizeof(c->rows[y][0]));
		memcpy(out + (2 * y + 1) * out_stride, c->rows[y][1], sizeof(c->rows[y][1]));
	}
	if (!cache) {
		tv_cache_free(c);
	}
}

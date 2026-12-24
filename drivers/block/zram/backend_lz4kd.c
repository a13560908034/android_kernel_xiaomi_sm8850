// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * LZ4KD (LZ4K 4KB-page + Delta) zram backend for the 6.12 zcomp_ops framework.
 *
 * This is the 6.12 adaptation layer. The upstream LZ4KD tree historically
 * shipped a crypto/scomp (scompress) registration; that layer is dropped here.
 * Only the raw encode/decode core (lz4kd_encode/decode*) is wrapped by the
 * zcomp_ops callback interface used by drivers/block/zram.
 */

#include <linux/kernel.h>
#include <linux/slab.h>
#include <linux/vmalloc.h>
#include <linux/string.h>

#include "zcomp.h"
#include "lz4kd/lz4kd.h"

struct lz4kd_ctx {
	void *state;
};

static void lz4kd_release_params(struct zcomp_params *params)
{
}

static int lz4kd_setup_params(struct zcomp_params *params)
{
	/* LZ4KD has no per-device quality level; treat unset level as 0. */
	if (params->level == ZCOMP_PARAM_NO_LEVEL)
		params->level = 0;
	return 0;
}

static void lz4kd_destroy(struct zcomp_ctx *ctx)
{
	struct lz4kd_ctx *zctx = ctx->context;

	if (!zctx)
		return;

	vfree(zctx->state);
	kfree(zctx);
	ctx->context = NULL;
}

static int lz4kd_create(struct zcomp_params *params, struct zcomp_ctx *ctx)
{
	struct lz4kd_ctx *zctx;
	unsigned int state_size;

	zctx = kzalloc(sizeof(*zctx), GFP_KERNEL);
	if (!zctx)
		return -ENOMEM;

	state_size = lz4kd_encode_state_bytes_min();
	if (state_size) {
		zctx->state = vmalloc(state_size);
		if (!zctx->state) {
			kfree(zctx);
			return -ENOMEM;
		}
	}

	ctx->context = zctx;
	return 0;
}

static int lz4kd_compress(struct zcomp_params *params, struct zcomp_ctx *ctx,
			  struct zcomp_req *req)
{
	struct lz4kd_ctx *zctx = ctx->context;
	int out_len;

	out_len = lz4kd_encode(zctx->state, req->src, req->dst, req->src_len,
			       req->dst_len, 0);
	if (out_len <= 0 || (unsigned int)out_len >= req->src_len) {
		/*
		 * Incompressible / expanded: copy the raw page to the output and
		 * report the source length. zram tags the entry huge and never
		 * decompresses it, matching the reference LZ4KD behaviour and
		 * avoiding -EINVAL on the read-back path.
		 */
		memcpy(req->dst, req->src, req->src_len);
		req->dst_len = req->src_len;
		return 0;
	}

	req->dst_len = out_len;
	return 0;
}

static int lz4kd_decompress(struct zcomp_params *params, struct zcomp_ctx *ctx,
			     struct zcomp_req *req)
{
	int out_len;

	out_len = lz4kd_decode(req->src, req->dst, req->src_len, req->dst_len);
	if (out_len <= 0)
		return -EINVAL;

	return 0;
}

const struct zcomp_ops backend_lz4kd = {
	.compress	= lz4kd_compress,
	.decompress	= lz4kd_decompress,
	.create_ctx	= lz4kd_create,
	.destroy_ctx	= lz4kd_destroy,
	.setup_params	= lz4kd_setup_params,
	.release_params	= lz4kd_release_params,
	.name		= "lz4kd",
};

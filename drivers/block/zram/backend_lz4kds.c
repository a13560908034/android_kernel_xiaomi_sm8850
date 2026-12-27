// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * LZ4KDS (LZ4KD + SDDC similar-page delta) zram backend for the 6.12
 * zcomp_ops framework.
 *
 * The plain stream is Huawei LZ4KD; the delta stream comes from the Crystal
 * SDDC codec (sddc/crystal_sddc_codec.c).  Cross-page alias/delta bookkeeping
 * is not done here - it lives in sddc/crystal_sddc.c and is driven from the
 * zram_drv write/read/free paths.
 */

#include <linux/kernel.h>
#include <linux/slab.h>
#include <linux/vmalloc.h>
#include <linux/string.h>

#include "zcomp.h"
#include "sddc/crystal_sddc_codec.h"

struct lz4kds_ctx {
	struct crystal_sddc_codec *codec;
};

static void lz4kds_release_params(struct zcomp_params *params)
{
}

static int lz4kds_setup_params(struct zcomp_params *params)
{
	/* LZ4KDS has no per-device quality level; treat unset level as 0. */
	if (params->level == ZCOMP_PARAM_NO_LEVEL)
		params->level = 0;
	return 0;
}

static void lz4kds_destroy_ctx(struct zcomp_ctx *ctx)
{
	struct lz4kds_ctx *zctx = ctx->context;

	if (!zctx)
		return;

	crystal_sddc_codec_destroy(zctx->codec);
	kfree(zctx);
	ctx->context = NULL;
}

static int lz4kds_create_ctx(struct zcomp_params *params, struct zcomp_ctx *ctx)
{
	struct lz4kds_ctx *zctx;
	struct crystal_sddc_codec *codec;

	zctx = kzalloc(sizeof(*zctx), GFP_KERNEL);
	if (!zctx)
		return -ENOMEM;

	codec = crystal_sddc_codec_create();
	if (IS_ERR(codec)) {
		kfree(zctx);
		return PTR_ERR(codec);
	}

	zctx->codec = codec;
	ctx->context = zctx;
	return 0;
}

static int lz4kds_compress(struct zcomp_params *params, struct zcomp_ctx *ctx,
			   struct zcomp_req *req)
{
	struct lz4kds_ctx *zctx = ctx->context;
	unsigned int dst_len = req->dst_len;
	int ret;

	if (req->src_len != PAGE_SIZE)
		return -EINVAL;

	ret = crystal_sddc_codec_compress(zctx->codec, req->src, req->src_len,
					  req->dst, &dst_len);
	if (ret || !dst_len || dst_len >= req->src_len) {
		/*
		 * Incompressible / expanded: store the raw page and report the
		 * source length, so zram tags the entry huge and never
		 * decompresses it.
		 */
		memcpy(req->dst, req->src, req->src_len);
		req->dst_len = req->src_len;
		return 0;
	}

	req->dst_len = dst_len;
	return 0;
}

static int lz4kds_decompress(struct zcomp_params *params, struct zcomp_ctx *ctx,
			     struct zcomp_req *req)
{
	struct lz4kds_ctx *zctx = ctx->context;
	unsigned int dst_len = req->dst_len;

	return crystal_sddc_codec_decompress(zctx->codec, req->src, req->src_len,
					     req->dst, &dst_len);
}

static int lz4kds_compress_delta(struct zcomp_ctx *ctx, const void *ref,
				 unsigned int ref_len, const void *src,
				 unsigned int src_len, void *dst,
				 unsigned int *dst_len, unsigned int out_limit)
{
	struct lz4kds_ctx *zctx = ctx->context;

	return crystal_sddc_codec_compress_delta(zctx->codec, ref, ref_len, src,
						 src_len, dst, dst_len,
						 out_limit);
}

static int lz4kds_decompress_delta(struct zcomp_ctx *ctx, const void *src,
				   unsigned int src_len, const void *ref,
				   unsigned int ref_len, void *dst,
				   unsigned int *dst_len)
{
	struct lz4kds_ctx *zctx = ctx->context;

	return crystal_sddc_codec_decompress_delta(zctx->codec, src, src_len,
						   ref, ref_len, dst, dst_len);
}

static int lz4kds_decompress_delta_borrowed(struct zcomp_ctx *ctx,
					    const void *src, unsigned int src_len,
					    const void *ref, unsigned int ref_len,
					    const void **restored,
					    unsigned int *restored_len)
{
	struct lz4kds_ctx *zctx = ctx->context;

	return crystal_sddc_codec_decompress_delta_borrowed(zctx->codec, src,
							    src_len, ref,
							    ref_len, restored,
							    restored_len);
}

const struct zcomp_ops backend_lz4kds = {
	.compress			= lz4kds_compress,
	.decompress			= lz4kds_decompress,
	.compress_delta			= lz4kds_compress_delta,
	.decompress_delta		= lz4kds_decompress_delta,
	.decompress_delta_borrowed	= lz4kds_decompress_delta_borrowed,
	.create_ctx			= lz4kds_create_ctx,
	.destroy_ctx			= lz4kds_destroy_ctx,
	.setup_params			= lz4kds_setup_params,
	.release_params			= lz4kds_release_params,
	.name				= "lz4kds",
};

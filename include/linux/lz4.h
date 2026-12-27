/* SPDX-License-Identifier: BSD-2-Clause */
/* LZ4 1.11.1 compatibility wrapper for the Linux kernel */

#ifndef __LINUX_LZ4_H__
#define __LINUX_LZ4_H__

/* expose the static-linking-only section: stream sizes / full types */
#ifndef LZ4_STATIC_LINKING_ONLY
#define LZ4_STATIC_LINKING_ONLY
#endif
#ifndef LZ4_HC_STATIC_LINKING_ONLY
#define LZ4_HC_STATIC_LINKING_ONLY
#endif

#include "../../lib/lz4/lz4.h"
#include "../../lib/lz4/lz4hc.h"

#define LZ4_MEM_COMPRESS	LZ4_STREAM_MINSIZE
#define LZ4HC_MEM_COMPRESS	LZ4_STREAMHC_EXTSIZE

#define LZ4HC_MIN_CLEVEL	LZ4HC_CLEVEL_MIN
#define LZ4HC_DEFAULT_CLEVEL	LZ4HC_CLEVEL_DEFAULT
#define LZ4HC_MAX_CLEVEL	LZ4HC_CLEVEL_MAX

/*
 * Backward compatibility for out-of-tree callers (crypto/, zram backends)
 * that used this helper name. LZ4_decompress_safe() already dispatches to
 * the armv8 NEON decoder internally, so this is a plain alias.
 */
static inline int LZ4_arm64_decompress_safe(const void *src, void *dst,
					    int srcSize, int dstCapacity,
					    bool dip)
{
	return LZ4_decompress_safe((const char *)src, (char *)dst,
				   srcSize, dstCapacity);
}

#endif

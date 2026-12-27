/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * Compatibility shim that lets the AOSP 6.12 zram driver (Kokuban / MI 17 Pro)
 * reuse the Crystal SDDC manager.
 *
 * Differences against the vendor (OPPO/realme) port this is derived from:
 *  - the Xiaomi tree exposes the plain zs_* zsmalloc API (no _oplus aliases),
 *    so no symbol renaming is needed here;
 *  - zs_lookup_class_index() is exported, so the real size-class lookup is
 *    used instead of the byte-size approximation;
 *  - there is no hybridswap log level, so logging goes straight to pr_*.
 */
#ifndef _CRYSTAL_SDDC_COMPAT_H_
#define _CRYSTAL_SDDC_COMPAT_H_

#include <linux/atomic.h>
#include <linux/types.h>
#include <linux/zsmalloc.h>

struct zram;

/* Minimal logging facade: the zram driver has no hybridswap log level. */
enum {
	CHS_LOG_ERR = 0,
	CHS_LOG_WARN,
	CHS_LOG_INFO,
	CHS_LOG_DEBUG,
};

#define chs_log(level, fmt, ...)		pr_info(fmt, ##__VA_ARGS__)
#define chs_log_ratelimited(level, fmt, ...)	\
	pr_info_ratelimited(fmt, ##__VA_ARGS__)

/* No per-memcg accounting hooked into SDDC; the entry stays inert. */
struct zram_memcg_stats_entry {
	atomic64_t zram_compressed_size;
};

static inline void zram_memcg_stats_update(atomic64_t *counter, s64 size,
					   bool add)
{
	if (add)
		atomic64_add(size, counter);
	else
		atomic64_sub(size, counter);
}

static inline void zram_memcg_stats_sub_current(struct zram *zram, u32 index)
{
}

static inline void zram_memcg_stats_add_current(struct zram *zram, u32 index)
{
}

static inline struct zram_memcg_stats_entry *
zram_memcg_stats_find_locked(struct zram *zram, u64 memcg_id)
{
	return NULL;
}

#endif /* _CRYSTAL_SDDC_COMPAT_H_ */

#!/usr/bin/env python3
"""Install the Crystal SDDC (LZ4KDS) layer into the Kokuban 6.12 zram driver.

Why a script instead of committed sources
-----------------------------------------
drivers/block/zram/sddc/crystal_sddc.c is ~158 KB and is a verbatim copy of
the upstream LZ4KDS integration branch.  Keeping it out of the tree keeps the
repository reviewable; this script downloads it from the pinned commit and
applies the two mechanical fix-ups the 6.12 zram frontend requires:

  * zcomp_decompress() gained the zcomp argument in 6.12
  * crystal_lz4kd_encode*/decode*() are the bundled Huawei LZ4KD entry points
    in this tree, spelled lz4kd_* here

Everything else (compat header, codec wrapper, backend, zcomp glue, Kconfig,
Makefile, zram_drv.h) is committed normally.  zram_drv.c is patched in place
by this script because of its size; every edit is asserted, so a silent
upstream change fails the build instead of producing a broken kernel.

Pinned upstream: jkHXQ/RMX5010-lz4kds-zram @ b699fcc54c0b (src/sddc)
"""

import pathlib
import re
import sys
import urllib.request

PIN = "b699fcc54c0b1043a7499373f0d5ce66d7421274"
UPSTREAM = ("https://raw.githubusercontent.com/jkHXQ/RMX5010-lz4kds-zram/"
            f"{PIN}/src/sddc")
ZRAM = pathlib.Path("drivers/block/zram")


def fetch(name):
    url = f"{UPSTREAM}/{name}"
    last = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                return resp.read().decode()
        except Exception as exc:  # noqa: BLE001 - retry then report
            last = exc
    raise SystemExit(f"cannot download {url}: {last}")


def save(rel, text):
    path = ZRAM / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    print(f"  wrote {path} ({len(text)} bytes)")


def install_sddc():
    print("=== download Crystal SDDC sources ===")

    sddc_c = fetch("crystal_sddc.c")
    hits = sddc_c.count("zcomp_decompress(zstrm, ")
    if hits != 3:
        raise SystemExit(f"crystal_sddc.c: {hits} zcomp_decompress() call sites")
    sddc_c = sddc_c.replace("zcomp_decompress(zstrm, ",
                            "zcomp_decompress(comp, zstrm, ")
    if "zcomp_decompress(zstrm, " in sddc_c:
        raise SystemExit("crystal_sddc.c: zcomp_decompress() fix-up incomplete")

    # 6.12 dropped asm/unaligned.h in favour of linux/unaligned.h
    if sddc_c.count("#include <asm/unaligned.h>") != 1:
        raise SystemExit("crystal_sddc.c: unexpected asm/unaligned.h include")
    sddc_c = sddc_c.replace("#include <asm/unaligned.h>",
                            "#include <linux/unaligned.h>")

    # The vendor manager locks a slot with bit_spin_lock(ZRAM_LOCK); this tree
    # uses a per-slot spinlock, so route SDDC through the same helpers as
    # zram_drv.c does (declared in zram_drv.h).
    sddc_c = sddc_c.replace("\t__acquires(bitlock)\n", "")
    sddc_c = sddc_c.replace("\t__releases(bitlock)\n", "")
    if sddc_c.count("ZRAM_LOCK") != 5:
        raise SystemExit(f"crystal_sddc.c: {sddc_c.count('ZRAM_LOCK')} ZRAM_LOCK")
    sddc_c = re.sub(
        r"bit_spin_lock\(ZRAM_LOCK,\s*&zram->table\[index\]\.flags\);",
        "zram_slot_lock(zram, index);", sddc_c)
    sddc_c = re.sub(
        r"bit_spin_unlock\(ZRAM_LOCK,\s*&zram->table\[index\]\.flags\);",
        "zram_slot_unlock(zram, index);", sddc_c)
    sddc_c = re.sub(
        r"bit_spin_trylock\(ZRAM_LOCK,\s*&zram->table\[index\]\.flags\)",
        "zram_slot_trylock(zram, index)", sddc_c)
    if "ZRAM_LOCK" in sddc_c or "bit_spin_" in sddc_c:
        raise SystemExit("crystal_sddc.c: slot lock fix-up incomplete")
    save("sddc/crystal_sddc.c", sddc_c)

    codec_c = fetch("crystal_sddc_codec.c")
    hits = codec_c.count("crystal_lz4kd_")
    if hits != 5:
        raise SystemExit(f"crystal_sddc_codec.c: {hits} crystal_lz4kd_ symbols")
    codec_c = codec_c.replace("crystal_lz4kd_", "lz4kd_")
    save("sddc/crystal_sddc_codec.c", codec_c)

    save("sddc/crystal_sddc.h", fetch("crystal_sddc.h"))
    save("sddc/crystal_sddc_codec.h", fetch("crystal_sddc_codec.h"))


# ---------------------------------------------------------------------------
# zram_drv.c hooks.  Each entry is (old, new, expected_hits).
# Tabs are written as \t so this file stays free of literal tab characters.
# ---------------------------------------------------------------------------
EDITS = [
    # 0. the slot-lock helpers moved to zram_drv.h so sddc/ can share them
    (
        "static int zram_slot_trylock(struct zram *zram, u32 index)\n"
        "{\n"
        "\treturn spin_trylock(&zram->table[index].lock);\n"
        "}\n"
        "\n"
        "static void zram_slot_lock(struct zram *zram, u32 index)\n"
        "{\n"
        "\tspin_lock(&zram->table[index].lock);\n"
        "}\n"
        "\n"
        "static void zram_slot_unlock(struct zram *zram, u32 index)\n"
        "{\n"
        "\tspin_unlock(&zram->table[index].lock);\n"
        "}\n"
        "\n",
        "",
        1,
    ),
    # 1. pull in the SDDC API
    (
        '#include "zram_drv.h"\n',
        '#include "zram_drv.h"\n#include "sddc/crystal_sddc.h"\n',
        1,
    ),
    # 2. zram_free_page(): let SDDC release its REF/ALIAS/DELTA state first
    (
        "static void zram_free_page(struct zram *zram, size_t index)\n"
        "{\n"
        "\tunsigned long handle;\n",
        "static void zram_free_page(struct zram *zram, size_t index)\n"
        "{\n"
        "\tunsigned long handle;\n"
        "\tenum crystal_sddc_kind sddc_kind;\n"
        "\n"
        "\tsddc_kind = crystal_sddc_slot_free_locked(zram, index,\n"
        "\t\t\t\t\t\t  CRYSTAL_SDDC_RELEASE_OTHER);\n"
        "\n",
        1,
    ),
    # 3. zram_free_page(): a managed slot owns no zs handle of its own
    (
        "\thandle = zram_get_handle(zram, index);\n"
        "\tif (!handle)\n"
        "\t\treturn;\n"
        "\n"
        "\tzs_free(zram->mem_pool, handle);\n",
        "\thandle = zram_get_handle(zram, index);\n"
        "\t/*\n"
        "\t * A managed REF/ALIAS/DELTA slot owns no handle of its own: the\n"
        "\t * payload lives in the SDDC reference object, which\n"
        "\t * slot_free_locked() already released above.  Keep the\n"
        "\t * pages_stored bookkeeping in that case.\n"
        "\t */\n"
        "\tif (!handle && sddc_kind == CRYSTAL_SDDC_NONE)\n"
        "\t\treturn;\n"
        "\tif (!handle)\n"
        "\t\tgoto out;\n"
        "\n"
        "\tzs_free(zram->mem_pool, handle);\n",
        1,
    ),
    # 4. zram_read_page(): retry + SDDC restore path
    (
        "\tint ret;\n"
        "\n"
        "\tzram_slot_lock(zram, index);\n"
        "\tif (!zram_test_flag(zram, index, ZRAM_WB)) {\n"
        "\t\t/* Slot should be locked through out the function call */\n"
        "\t\tret = read_from_zspool(zram, page, index);\n"
        "\t\tzram_slot_unlock(zram, index);\n"
        "\t} else {\n",
        "\tint ret;\n"
        "\tint sddc_retries = 0;\n"
        "\n"
        "retry:\n"
        "\tzram_slot_lock(zram, index);\n"
        "\tif (!zram_test_flag(zram, index, ZRAM_WB)) {\n"
        "\t\tif (crystal_sddc_slot_allocated_locked(zram, index)) {\n"
        "\t\t\t/* read_page_locked() always drops the slot lock */\n"
        "\t\t\tret = crystal_sddc_read_page_locked(zram, page, index);\n"
        "\t\t\tif (ret == -EAGAIN && sddc_retries++ < 4)\n"
        "\t\t\t\tgoto retry;\n"
        "\t\t} else {\n"
        "\t\t\t/* Slot should be locked through out the call */\n"
        "\t\t\tret = read_from_zspool(zram, page, index);\n"
        "\t\t\tzram_slot_unlock(zram, index);\n"
        "\t\t}\n"
        "\t} else {\n",
        1,
    ),
    # 5. zram_write_page(): job key for the observation worker
    (
        "\tunsigned long element = 0;\n"
        "\tenum zram_pageflags flags = 0;\n",
        "\tunsigned long element = 0;\n"
        "\tenum zram_pageflags flags = 0;\n"
        "\tstruct crystal_sddc_job_key sddc_key = { 0 };\n",
        1,
    ),
    # 6. zram_write_page(): mark the slot stored, queue observation
    (
        "\t}  else {\n"
        "\t\tzram_set_handle(zram, index, handle);\n"
        "\t\tzram_set_obj_size(zram, index, comp_len);\n"
        "\t}\n"
        "\tzram_slot_unlock(zram, index);\n"
        "\n"
        "\t/* Update stats */\n"
        "\tatomic64_inc(&zram->stats.pages_stored);\n"
        "\treturn ret;\n",
        "\t}  else {\n"
        "\t\tzram_set_handle(zram, index, handle);\n"
        "\t\tzram_set_obj_size(zram, index, comp_len);\n"
        "\t\tcrystal_sddc_slot_stored_locked(zram, index);\n"
        "\t\tcrystal_sddc_job_key_locked(zram, index, &sddc_key);\n"
        "\t}\n"
        "\tzram_slot_unlock(zram, index);\n"
        "\n"
        "\t/* Update stats */\n"
        "\tatomic64_inc(&zram->stats.pages_stored);\n"
        "\n"
        "\tif (!flags)\n"
        "\t\tcrystal_sddc_queue_observation(zram, &sddc_key);\n"
        "\treturn ret;\n",
        1,
    ),
    # 7. reset: tear the SDDC workers down before the pool goes away
    (
        "\t/* I/O operation under all of CPU are done so let's free */\n"
        "\tzram_meta_free(zram, zram->disksize);\n",
        "\tmutex_lock(&zram->sddc_lifecycle_lock);\n"
        "\tcrystal_sddc_stop(zram);\n"
        "\tcrystal_sddc_destroy(zram);\n"
        "\tmutex_unlock(&zram->sddc_lifecycle_lock);\n"
        "\n"
        "\t/* I/O operation under all of CPU are done so let's free */\n"
        "\tzram_meta_free(zram, zram->disksize);\n",
        1,
    ),
    # 8. disksize_store(): bring SDDC up for the new size
    (
        "\tzram->disksize = disksize;\n"
        "\tset_capacity_and_notify(zram->disk, "
        "zram->disksize >> SECTOR_SHIFT);\n",
        "\tzram->disksize = disksize;\n"
        "\tmutex_lock(&zram->sddc_lifecycle_lock);\n"
        "\terr = crystal_sddc_create(zram, disksize >> PAGE_SHIFT);\n"
        "\tmutex_unlock(&zram->sddc_lifecycle_lock);\n"
        "\tif (err)\n"
        "\t\tpr_warn(\"zram: SDDC disabled for %s (%d)\\n\",\n"
        "\t\t\tzram->disk->disk_name, err);\n"
        "\tset_capacity_and_notify(zram->disk, "
        "zram->disksize >> SECTOR_SHIFT);\n",
        1,
    ),
    # 9. zram_add(): init the new fields
    (
        "\tinit_rwsem(&zram->init_lock);\n",
        "\tinit_rwsem(&zram->init_lock);\n"
        "\trefcount_set(&zram->refcount, 1);\n"
        "\tinit_completion(&zram->unref_completion);\n"
        "\tmutex_init(&zram->sddc_lifecycle_lock);\n"
        "\tspin_lock_init(&zram->sddc_lock);\n",
        1,
    ),
    # 10. zram_remove(): kill workers, then wait for in-flight refs
    (
        "\tput_disk(zram->disk);\n"
        "\tkfree(zram);\n"
        "\treturn 0;\n"
        "}\n",
        "\tmutex_lock(&zram->sddc_lifecycle_lock);\n"
        "\tcrystal_sddc_stop(zram);\n"
        "\tcrystal_sddc_destroy(zram);\n"
        "\tmutex_unlock(&zram->sddc_lifecycle_lock);\n"
        "\n"
        "\tzram_put(zram);\n"
        "\twait_for_completion(&zram->unref_completion);\n"
        "\n"
        "\tput_disk(zram->disk);\n"
        "\tkfree(zram);\n"
        "\treturn 0;\n"
        "}\n",
        1,
    ),
    # 11. recompression must never touch an SDDC managed slot
    (
        "\t\tif (zram_prefetch_cache_exist(zram, pps->index))\n"
        "\t\t\tgoto next;\n",
        "\t\tif (zram_prefetch_cache_exist(zram, pps->index))\n"
        "\t\t\tgoto next;\n"
        "\n"
        "\t\t/* SDDC managed slots are owned by LZ4KDS, never recompress. */\n"
        "\t\tif (crystal_sddc_slot_allocated_locked(zram, pps->index))\n"
        "\t\t\tgoto next;\n",
        1,
    ),
    # 12. sysfs knob for the SDDC counters
    (
        "static DEVICE_ATTR_RO(debug_stat);\n",
        "static DEVICE_ATTR_RO(debug_stat);\n"
        "\n"
        "static ssize_t sddc_stat_show(struct device *dev,\n"
        "\t\t\t      struct device_attribute *attr, char *buf)\n"
        "{\n"
        "\tstruct zram *zram = dev_to_zram(dev);\n"
        "\tstruct crystal_sddc_stats_snapshot st;\n"
        "\tsize_t sz = 0;\n"
        "\n"
        "\tcrystal_sddc_get_stats(zram, &st);\n"
        "\n"
        "\tsz += sysfs_emit_at(buf, sz, \"enabled %u\\n\", st.enabled);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"pending %u\\n\", st.pending);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"pending_max %llu\\n\",\n"
        "\t\t\t   st.pending_max);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"refs %llu\\n\", st.refs);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"ref_bytes %llu\\n\", st.ref_bytes);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"aliases %llu\\n\", st.aliases);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"deltas %llu\\n\", st.deltas);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"delta_bytes %llu\\n\",\n"
        "\t\t\t   st.delta_bytes);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"saved_bytes %llu\\n\",\n"
        "\t\t\t   st.saved_bytes);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"saved_bytes_total %llu\\n\",\n"
        "\t\t\t   st.saved_bytes_total);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"observed %llu\\n\", st.observed);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"stale %llu\\n\", st.stale);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"alias_hits %llu\\n\", st.alias_hits);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"delta_hits %llu\\n\", st.delta_hits);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"conversion_failures %llu\\n\",\n"
        "\t\t\t   st.conversion_failures);\n"
        "\tsz += sysfs_emit_at(buf, sz, \"decode_failures %llu\\n\",\n"
        "\t\t\t   st.decode_failures);\n"
        "\treturn sz;\n"
        "}\n"
        "static DEVICE_ATTR_RO(sddc_stat);\n",
        1,
    ),
    # 13. expose it next to the other statistics
    (
        "\t&dev_attr_debug_stat.attr,\n",
        "\t&dev_attr_debug_stat.attr,\n"
        "\t&dev_attr_sddc_stat.attr,\n",
        1,
    ),
]


def patch_zram_drv():
    print("=== patch zram_drv.c ===")
    path = ZRAM / "zram_drv.c"
    text = path.read_text()
    for idx, (old, new, want) in enumerate(EDITS, 1):
        got = text.count(old)
        if got != want:
            raise SystemExit(
                f"zram_drv.c edit #{idx}: pattern matched {got} times, "
                f"expected {want}\n--- pattern ---\n{old}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"  applied {len(EDITS)} edits to {path}")


def main():
    root = pathlib.Path.cwd()
    zram = root / ZRAM
    if not (zram / "zram_drv.c").is_file():
        raise SystemExit(f"run me from the kernel tree root, "
                         f"{zram / 'zram_drv.c'} not found")
    install_sddc()
    patch_zram_drv()
    print("=== LZ4KDS layer ready ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# SPDX-License-Identifier: GPL-2.0-only

zram-y	:=	zcomp.o zram_drv.o

zram-$(CONFIG_ZRAM_BACKEND_LZO)		+= backend_lzorle.o backend_lzo.o
zram-$(CONFIG_ZRAM_BACKEND_LZ4)		+= backend_lz4.o
zram-$(CONFIG_ZRAM_BACKEND_LZ4HC)	+= backend_lz4hc.o
zram-$(CONFIG_ZRAM_BACKEND_ZSTD)	+= backend_zstd.o
zram-$(CONFIG_ZRAM_BACKEND_LZ4KD)	+= backend_lz4kd.o \
					   lz4kd/lz4kd_encode.o lz4kd/lz4kd_decode.o \
					   lz4kd/lz4kd_encode_delta.o lz4kd/lz4kd_decode_delta.o
zram-$(CONFIG_ZRAM_BACKEND_LZ4KDS)	+= backend_lz4kds.o
zram-$(CONFIG_CRYSTAL_HYBRIDSWAP_SDDC)	+= sddc/crystal_sddc.o sddc/crystal_sddc_codec.o
zram-$(CONFIG_ZRAM_BACKEND_DEFLATE)	+= backend_deflate.o
zram-$(CONFIG_ZRAM_BACKEND_842)		+= backend_842.o
zram-$(CONFIG_ZRAM_ANDROID_IOCTL)	+= zram_ioctl.o

ccflags-y += -I$(src)/lz4kd -I$(src)/lz4kd/include -DLZ4K_DELTA -O3

obj-$(CONFIG_ZRAM)	+=	zram.o

### AnyKernel3 Ramdisk Mod Script
## osm0sis @ xda-developers
## 小米 17 Pro（pandora / nezha / popsicle / pudding）专用

### AnyKernel setup
# global properties
properties() { '
kernel.string=Xiaomi17-Kokuban-Next-SUSFS
do.devicecheck=1
do.modules=0
do.systemless=0
do.cleanup=1
do.cleanuponabort=0
device.name1=nezha
device.name2=popsicle
device.name3=pandora
device.name4=pudding
device.name5=
supported.versions=
supported.patchlevels=
supported.vendorpatchlevels=
'; } # end properties


### AnyKernel install
## boot shell variables
BLOCK=/dev/block/by-name/boot;
IS_SLOT_DEVICE=1;
RAMDISK_COMPRESSION=auto;
PATCH_VBMETA_FLAG=auto;

# import functions/variables and setup patching - see for reference (DO NOT REMOVE)
. tools/ak3-core.sh;

# boot install
split_boot; # 跳过 ramdisk 解包（本机有 init_boot ramdisk）

flash_boot; # 跳过 ramdisk 重打包，直接写 boot 分区
## end boot install

# 小米 17 Pro 全自动内核编译说明（Root + SUSFS + LZ4KD zram）

## 一、这套是什么

在你 fork 的内核树 `a13560908034/android_kernel_xiaomi_sm8850` 里，通过自建 GitHub Actions 流水线，**全程自动**完成：集成 Root、配 SUSFS、内置 LZ4KD zram 后端，最后编译内核 `Image` 并按 AnyKernel3 `canoe` 配置打成可直接刷的 zip。

提供**两条流水线，二选一**：

| 流水线文件 | Root 方案 | SUSFS 来源 | 说明 |
|---|---|---|---|
| `.github/workflows/build-kernel.yml` | 官方 tiann/KernelSU | susfs4ksu 对接补丁 + 本地适配补丁，内建进 Image | 首跑更稳，推荐 |
| `.github/workflows/build-next.yml` | KernelSU-Next（dev / 可换 tag） | Next 仓**自带** `kernel/susfs` 源码，随内核内建 | 无需 susfs4ksu 对接补丁；susfs 官方原为独立 LKM，内建为流水线适配，首跑风险略高 |

- 机型：小米 17 Pro（pandora / 25098PN5AC，SM8850）
- 内核：6.12.69-android16，KMI6（与真机档位对齐）
- 编译方式：裸 `make`（复刻上游 Kokuban CI 链路，不依赖其私有核心）

> 重要：这套改动**尚未在真机上编译验证过**（本地云主机内存不足编不动 6.12）。首次编译在 GitHub Actions 跑，可能需要 1–2 轮按报错补依赖。动手前请先看完第九节风险说明。

---

## 二、选型说明（务必先看）

### 路线 A：官方 tiann/KernelSU（build-kernel.yml，推荐）

实测比对：

- susfs4ksu 的 `10_enable_susfs_for_ksu.patch` 对 **KernelSU-Next** v3.4.2 / dev 分支有 **57 处冲突**，打不上；
- 对 **官方 tiann/KernelSU** main 分支 **0 失败**，可干净对接。

所以 tiann 路线用 susfs4ksu 对接补丁把 SUSFS 内建进 Image。

### 路线 B：KernelSU-Next（build-next.yml）

- Next 主线**自带 SUSFS**（`kernel/susfs/`），官方形态是独立可加载模块（LKM），**不需要** susfs4ksu 的 10_enable / GKI 对接补丁。
- 本流水线按"内进 Image"适配：把 Next 自带 susfs 目录挂进内建构建（`obj-m` → `obj-y`）。若首跑在 susfs 符号/编译处报错，需按报错把 susfs 回退为独立模块（LKM）构建。
- Next 内核侧 Kconfig 没有 SUSFS 独立编译开关，`CONFIG_KSU_SUSFS_*` 不是编译项，defconfig 只写 `CONFIG_KSU=y` 等基础项。

### SUSFS（仅路线 A）：锁定 commit

- 仓库：`https://gitlab.com/simonpunk/susfs4ksu.git`
- 分支：`gki-android16-6.12`
- 锁定 commit：`9b0b13f069673b9b07b713a5c66977de4d62b175`

### zram LZ4KD

6.12 内核走 `zcomp_ops` 后端机制（**不是**老内核 crypto/scomp 注册）。`CONFIG_ZRAM=y` 已把 zram 与 LZ4KD 后端**内置进内核 Image**（不再作为独立 `zram.ko` 模块）。第一版**没有**把 lz4kd 设为系统默认算法，仍沿用上游默认（lzo-rle），作为可选后端在算法列表里；真机测稳后再切默认，避免首跑影响现有 zram 行为。

---

## 三、文件对照表（对照仓库根目录）

`delivery/` 里的路径，就是要放到内核仓库里的目标路径。

### 新增文件（直接上传，不覆盖原有文件）

| delivery 内文件 | 仓库目标路径 | 作用 |
|---|---|---|
| `drivers/block/zram/backend_lz4kd.h` | 同路径 | LZ4KD 后端对外声明 |
| `drivers/block/zram/backend_lz4kd.c` | 同路径 | 6.12 `zcomp_ops` 适配层 |
| `drivers/block/zram/lz4kd/lz4kd.h` | 同路径 | LZ4KD 核心头 |
| `drivers/block/zram/lz4kd/lz4kd_private.h` | 同路径 | 核心私有头 |
| `drivers/block/zram/lz4kd/lz4kd_encode_private.h` | 同路径 | 编码私有头 |
| `drivers/block/zram/lz4kd/lz4kd_encode.c` | 同路径 | 编码核心（非 delta） |
| `drivers/block/zram/lz4kd/lz4kd_decode.c` | 同路径 | 解码核心（非 delta） |
| `drivers/block/zram/lz4kd/lz4kd_encode_delta.c` | 同路径 | 差分编码单元（预留） |
| `drivers/block/zram/lz4kd/lz4kd_decode_delta.c` | 同路径 | 差分解码单元（预留） |
| `drivers/block/zram/lz4kd/include/linux/lz4kd.h` | 同路径 | 对内核头 |
| `kokuban/patches/susfs-mi17.patch` | 同路径 | 小米树 SUSFS 本地适配补丁（**仅路线 A**） |
| `.github/workflows/build-kernel.yml` | 同路径 | 路线 A：官方 tiann KSU + susfs4ksu + LZ4KD 全自动 |
| `.github/workflows/build-next.yml` | 同路径 | 路线 B：KernelSU-Next + 自带 SUSFS + LZ4KD 全自动 |
| `.github/workflows/build-lz4kd.yml` | 同路径 | 纯 zram LZ4KD 版流水线（备份/对照） |
| `.gitignore` | 同路径 | 已放行 `kokuban/patches/` 补丁目录 |

### 替换文件（用 delivery 同名文件覆盖，改动已内置好）

| delivery 内文件 | 仓库目标路径 | 改了什么 |
|---|---|---|
| `drivers/block/zram/Makefile` | 同路径 | 加入 lz4kd 后端对象与头文件包含路径 |
| `drivers/block/zram/Kconfig` | 同路径 | 新增 `CONFIG_ZRAM_BACKEND_LZ4KD` 选项、默认算法映射 |
| `drivers/block/zram/zcomp.c` | 同路径 | include 后端头、在 `backends[]` 注册 `backend_lz4kd` |
| `arch/arm64/configs/gki_defconfig` | 同路径 | `CONFIG_ZRAM=y`、`CONFIG_ZRAM_BACKEND_LZ4KD=y`；KSU/SUSFS 开关由流水线在编译前自动写入 |

> 说明：KernelSU、SUSFS 的内核源码不是随仓库提交的，流水线在编译前自动 clone 官方 `tiann/KernelSU`、拉取锁定版本 susfs4ksu，打对接补丁、拷 payload、接入 `drivers/`，无需你手动放 KSU/SUSFS 源码。

---

## 四、操作前必做：备份

刷机有变砖风险，动手前先在手机或电脑上备份原厂镜像：

- 备份 `boot.img`、`init_boot.img`（`fastboot boot` 或 Recovery 均可）；
- 保存当前内核版本号、基带版本，方便对照回滚；
- 确认已解锁 Bootloader，准备好 TWRP/OrangeFox 或 fastboot 环境。

---

## 五、把文件放进 fork 仓库

### 方式 A：电脑 + Git（推荐，最稳）

```bash
# 1. 克隆你的 fork（main 分支）
git clone https://github.com/a13560908034/android_kernel_xiaomi_sm8850.git
cd android_kernel_xiaomi_sm8850

# 2. 把本 delivery 目录里的文件按上面对照表复制进仓库对应路径
#    保持 drivers/block/zram/、arch/arm64/configs/、kokuban/patches/、.github/workflows/ 目录结构

# 3. 提交并推送
git add -A
git commit -m "KernelSU + SUSFS + LZ4KD zram full auto build"
git push origin main
```

### 方式 B：手机 / 电脑网页逐文件上传

1. 打开 `https://github.com/a13560908034/android_kernel_xiaomi_sm8850`；
2. 进对应目录，点 **Add file → Upload files** 逐个上传新增文件；替换文件点开原文件，用铅笔编辑整体替换保存；
3. 提交到 `main` 分支。

> 网页方式一次只能传单文件、不能直接传文件夹，`lz4kd/` 子目录里的文件要逐个新建上传，注意保持目录层级。

---

## 六、触发编译并下载产物

1. 打开仓库 **Actions** 标签页；
2. 左侧选对应流水线：
   - 路线 A：**Build Mi17 Kernel (KSU + SUSFS + LZ4KD zram)**
   - 路线 B：**Build Mi17 Kernel (KernelSU-Next + SUSFS + LZ4KD zram)**
3. 工作流刚加入时 push 不会自动触发：点右侧 **Run workflow**，分支选 `main` 手动跑一次；之后 push 到 `main` 且改动涉及 zram/defconfig/补丁/workflow 时会自动触发；
4. 等任务跑完（首次约 20–60 分钟）。进入这次运行的 **Artifacts**，下载对应产物（路线 A `Mi17_Kernel_KSU_SUSFS`，路线 B `Mi17_Kernel_Next_SUSFS`），解压得到刷机 zip。

两条流水线共同动作：装宿主依赖 → 下载 Clang19 r536225 / Rust 1.82 / build-tools / bindgen → 接入 KSU 仓 → 写 defconfig → 删 ABI 受保护导出清单 → `gki_defconfig` → `make Image` → 渲染 AnyKernel3 → 拷 Image → 打 zip。
路线 A 额外：拉锁定版 susfs4ksu、打对接补丁与本地适配补丁、拷 payload；路线 B 额外：把 Next 自带 susfs 目录挂进内建构建。

---

## 七、刷入与验证

### 刷入

- Recovery（TWRP/OrangeFox）：安装镜像 → 选下载的 zip → 刷入；
- 或 fastboot 刷对应分区（按你现有 Root/槽位方案）。

### 验证 Root / SUSFS

- 装好 **KernelSU Manager**（官方），打开应能识别已挂载、版本与内核一致；
- 隐藏类功能在 Manager 内按 SUSFS 选项配置；具体可用项以 `KSU_SUSFS_*` 开关编译结果为准。

### 验证 LZ4KD 生效

开机后在终端（需 root/shell）执行：

```bash
cat /proc/version                                   # 内核版本与编译标识
cat /sys/block/zram0/comp_algorithm                 # 算法列表里应能看到 lz4kd
# 若当前不是 lz4kd，且 zram0 未承载 swap 时可切换：
echo lz4kd > /sys/block/zram0/comp_algorithm
```

`comp_algorithm` 列表出现 `lz4kd` 即后端已内置成功。压缩率、解压速度建议真机冷/热数据各测一轮再定默认（参考同类 LZ4 系曾出现解压速度腰斩的先例，**不要只看压缩率**）。

---

## 八、defconfig 里的 KSU / SUSFS 开关

流水线在编译前自动写入 defconfig（已在工作流 `Apply ... defconfig` 步骤处理）：

- **路线 A（tiann）**：`CONFIG_KSU=y`、`CONFIG_KSU_SUSFS=y`，以及 `SUS_PATH / SUS_MOUNT / SUS_KSTAT / SPOOF_UNAME / ENABLE_LOG / HIDE_KSU_SUSFS_SYMBOLS / SPOOF_CMDLINE_OR_BOOTCONFIG / OPEN_REDIRECT / SUS_MAP` 全部 `=y`。
- **路线 B（Next）**：`CONFIG_KSU=y`、`CONFIG_KPROBES=y`、`CONFIG_KPROBE_EVENTS=y`、`CONFIG_MODULES=y`。Next 无 SUSFS 独立编译开关，不写 `CONFIG_KSU_SUSFS_*`。

> 注意：`CONFIG_KSU_MANUAL_HOOK`、`CONFIG_KSU_TRACEPOINT_HOOK` 是 BakaSU/hook 体系专属项，官方 tiann Kconfig 没有，**不要**写进 defconfig。

---

## 九、已知风险与首跑排查清单

1. **首次编译可能缺宿主/内核主机工具**：如 `dtc`、`lz4`、`objtool`、bpf `resolve_btfids`、libbpf 等。Actions 报 `XXX not found` / 头文件缺失时，在工作流 `Install host dependencies` 步骤补对应 apt 包，或从工具链 `build-tools` 补。
2. **工具链解压目录层级**：工作流假设四个工具链包解压后顶层直接是 `bin/`、`build-tools/bin/`、`bindgen-cli-x86_64-unknown-linux-gnu/`。日志里 clang/rustc/bindgen 找不到时，看 `toolchain layout` 输出，按实际层级调整 `PATH`。
3. **10_enable 补丁对 KSU 版本的上下文匹配（仅路线 A）**：流水线默认 clone `tiann/KernelSU` main。若后续 main 结构变动导致对接补丁 hunk 失败，把 `KSU_REF` 锁定到与补丁兼容的 tag/commit 即可。
4. **Next 内建 susfs 兼容性（仅路线 B）**：Next 官方 susfs 是独立 LKM，流水线改为 `obj-y` 内建尝试。若首跑在 susfs 符号未定义、模块入口或 CFI 处报错，说明内建不兼容，需把 susfs 回退为独立 ko 构建（复刻 Next 官方 DDK：`make -C $KDIR M=.../susfs modules`），再由 Manager/ksud 加载。
5. **KMI / vendor 模块**：android14+ 已在流水线删除 `abi_gki_protected_exports_*`，避免 WiFi 等 vendor 模块加载失败；首跑仍需确认产物模块与系统 ABI 不冲突。
6. **zram 改为内置（`CONFIG_ZRAM=y`）**：上游基线 zram 原为模块（`=m`），本次改为内置进 Image。内置后 zram 不再产出 `zram.ko`，需确认与系统 vendor 侧对 zram 模块的预期不冲突；若开机后 zram 异常，可改回 `=m` 并在流水线补 `make modules` 收集模块。
7. **delta 单元**：`encode_delta/decode_delta` 已编进树内，但当前适配层只调用非 delta 编码/解码（跨页差分需要上一页上下文，标准 zram 后端未传入），预留不影响运行。
8. **未在真机验证性能表现**：内置成功 ≠ 性能最优，务必真机实测后再日常使用。

---

## 十、回滚

刷回备份的原厂 `boot.img`（必要时连 `init_boot.img` 一起）即可恢复；本包只动内核 Image，未改其他分区时回滚不涉及数据分区。

## 免责声明

刷机有变砖与数据丢失风险，请务必先完整备份个人数据。因刷入本内核导致的设备损坏或数据丢失，由操作者自行承担。

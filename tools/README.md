# tools/ 里的模型流程

完工巨树要走下面这条「全三角」流程才能得到和已发布版一致的 UV 和法线。**不要把 `scale_wonder_fbx.py` 的输出直接送进 SDK 转换**：那样得到 116,214 条顶点记录、近景三角明暗断裂的树。

只改材质、贴图、`.ast`、ArtDef 时用不着它：烘焙直接读已入库的 `.geo` / `.fgx`。要改尺寸、切线或网格时才需要重建。

`export_arrays.py` 和 `make_compatible_fbx.py` 是 2026-11-29 重写的。原版（`.sorin-build/cn6-smooth/`）从未进 git，回收站已清空。**重写版的 SDK 转换这一步还没在 Windows 上跑过**，验收步骤见下。

## 重建完工树

在仓库根运行。`B` 是 Blender 5.3（盒子上是 Steam 版；Windows 上换成 `blender.exe`）。

```bash
B=~/.steam/debian-installation/steamapps/common/Blender/blender
W=.sorin-build/tree-fbx
run() { "$B" -b --factory-startup --python-exit-code 1 --python "$@"; }
run tools/scale_wonder_fbx.py -- $W/scaled --no-turf
run tools/export_arrays.py -- $W/scaled/SUOLIN_GREAT_TREE.fbx $W/fbx-arrays.npz
run tools/make_compatible_fbx.py -- $W/fbx-arrays.npz $W/compatible
cp $W/scaled/SORIN_Construction.fbx $W/compatible/      # 转换脚本两个模型都要
run tools/check_fgx.py -- $W/compatible/SUOLIN_GREAT_TREE.fbx $W/fbx-arrays.npz    # 预测结果，应为 PASS
```

## 能在哪里跑

| 步骤 | 工具 | Linux 盒子 | Windows |
|---|---|---|---|
| 缩放、取角数据、生成全三角 FBX、预测验收 | Blender 脚本 | 能（已跑过） | 能 |
| 读回 `.fgx` 成 CN6 | `fgx_to_cn6.sh`（盒子）/ `CivNexus6.exe export`（Windows） | 能（已跑过） | 能 |
| 比较 | `check_fgx.py`（只比 `.cn6` / `.npz` 时有 numpy 就行） | 能 | 能 |
| FBX 转 FGX | `export_wonder_fgx.ps1`（SDK AssetEditor，只用过 2.9.29） | 不能 | 能 |
| 烘焙 BLP、进游戏看 | `ArtSource/TSODSorinGiantTree.civ6proj` | 不能烘焙 | 能 |
| `prepare_fbx.py`、`prepare_wonder_art.py` | Blender，读素材库 GLB | 没跑过 | 能 |

## 必须在 Windows 上验证

先在 `.sorin-build\tree-fbx\` 下建好 `fgx`、`readback\new`、`readback\shipped` 三个文件夹。`<CivNexus6>` 是塞西尔仓库的 `models\amber\civnexus6\bin\Release`。

1. 转换：

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\export_wonder_fgx.ps1 -EditorPath "<SDK>\AssetModTools\AssetEditor" -InputDirectory .sorin-build\tree-fbx\compatible -OutputDirectory .sorin-build\tree-fbx\fgx
   ```

2. 把新的 `SORIN_GREAT_TREE.fgx` 拷进 `readback\new`，已入库的拷进 `readback\shipped`，各运行一次 `<CivNexus6>\CivNexus6.exe export <完整路径>`，`.cn6` 写在 `.fgx` 旁边。
3. 两次比较都要 `RESULT: PASS`（参数换成实际路径）：

   ```powershell
   blender -b --factory-startup --python-exit-code 1 --python tools\check_fgx.py -- <new.cn6> <shipped.cn6>
   blender -b --factory-startup --python-exit-code 1 --python tools\check_fgx.py -- <new.cn6> <fbx-arrays.npz>
   ```

| 判定项 | 标准 | 预期 |
|---|---|---|
| 三角面 | 相等 | 44,174 |
| 网格名、材质名 | 相同 | `SUOLIN_GREAT_TREE`、`tripo_material_c9c4434d-…` |
| 位置最大差（FGX 单位） | < 0.01 | 约 0.0002 |
| UV 最大差 | < 1e-4 | 约 1e-7 |
| 法线夹角 | 中位数 < 0.01°，99 分位 < 0.05°，最大 < 2° | 99 分位约 0.01° 到 0.02°，最大约 0.7° |
| 顶点记录 | 与已发布的 45,532 相差不超过 5% | 约 44,659；接近 116,000 说明转换器读错了 |
| 角法线与面朝向一致的比例（只打印） | | 95.8%；约 27% 说明法线方向反了 |

4. 前三步通过后，若真要替换：覆盖 `ArtSource/Geometries/SORIN_GREAT_TREE.fgx`；把同名 `.geo` 的 `m_nVertexCount` 改成新的记录数（转换脚本不写 `.geo`；`m_nPrimitiveCount` 仍是 44174）；用套件 `build_mod.py` 烘焙；完整重启，在同一存档同一机位和旧版对比。

只是确认流程可用时，做到第 3 步即可，不要覆盖已入库文件。

## 盒子上的自检（2026-11-29，Blender 5.3.0）

| 比较 | 结果 |
|---|---|
| 新 FBX 的预测结果对源角数据 | PASS |
| 新 FBX 的预测结果对已发布的树 | PASS：44,174 面，UV 差 8e-8，法线 99 分位 0.008°，记录 44,659 对 45,532 |
| 已发布的树（真实转换结果）对源角数据 | PASS |
| 现缩放脚本的直出 FBX（含四边形） | FAIL（应该失败） |
| 去掉法线预旋转的 FBX | FAIL，法线中位数差 133°（应该失败） |
| 标定：施工树苗的预测结果对它真实的 `.fgx` | PASS，记录 48,503 对 48,502 |

读回已入库文件（只拷贝，不改原件；用 `~/.cache/fgx_to_cn6` 里自己的 Wine 前缀，不碰游戏的）：

```bash
tools/fgx_to_cn6.sh <塞西尔仓库>/models/amber/civnexus6/bin/Release $W/readback ArtSource/Geometries/SORIN_GREAT_TREE.fgx
```

它依赖塞西尔工作区里编好的 CivNexus6（不在 git 里）和 Steam 的 Proton Experimental。

## 做法依据（逐角实测）

源是 `scale_wonder_fbx.py --no-turf` 的 FBX：43,808 个点，42,836 个三角形加 1,338 个切口四边形。

| 已发布 `.fgx` 里的量 | 和源的关系 |
|---|---|
| 三角面 | 每个源多边形一个，顺序相同，取第 0、1、2 角（四边形丢第 3 角） |
| 位置 | `(x, z, -y) × 100` |
| UV | `(u, 1 - v)` |
| 法线 | `(x, z, -y)` |

官方转换器对 Blender 导出的全三角 FBX（用施工树苗测的）：位置和 UV 如上，**法线变成 `(x, -z, y)`**（相对位置绕 X 转了半圈），**三角面倒序**，位置、法线、UV 全同的角合并成一条记录。所以 `make_compatible_fbx.py` 预先把法线转回去、把面倒着写。

记录数和原版不同（44,659 对 45,532）：多出来的是自定义法线量化的细小差异，同组内法线绝大多数相差不到 0.1°。试过几种建网格方式都没有恰好得到 45,532，几何、UV 和法线在上表标准内一致。

直出网格为什么坏：它含四边形。按「转换器每面固定取 3 个角属性」模拟得 115,924 条记录，接近实测的 116,214 但不相等，所以只是疑似原因。全三角网格没有这个问题。

## 已知问题：施工状态的模型（未修）

施工树苗和六根木架走的是直出流程，已发布版里：

- 树苗法线方向错（与面朝向一致的只有 27.6%，完工树 95.8%）。
- 每根木架只有 6 个三角面（立方体应有 12 个；`.geo` 里写的仍是 12），每个面缺一半。

只从数据上确认过，没有在游戏里专门看。修它要改已发布的美术并在 Windows 上重转、烘焙。

# tools/ 里的模型流程

给官方 SDK 转换的 FBX 要走「全三角」流程，UV 和法线才对。**不要把 `scale_wonder_fbx.py` 的输出直接送进转换**：完工树会得到 116,214 条顶点记录、近景三角明暗断裂；施工树苗法线反向；木架每面缺一半。

只改材质、贴图、`.ast`、ArtDef 时用不着它：烘焙直接读已入库的 `.geo` / `.fgx`。

`export_arrays.py` 和 `make_compatible_fbx.py` 是 2026-11-29 重写的（原版从未进 git，回收站已清空）。同日在 Windows 上用 SDK 2.9.29 转换过一次，下面三条验收都是 `PASS`；施工模型已替换并烘焙，完工树没有覆盖。

实际读回的顶点记录：树苗 48,503，木架各 24，完工树 43,548（预测 44,659，和已发布版相差 -4.4%，门限 5%）。

## ⚠ 施工模型现在在地图上看不到

2026-11-29 盒子实测（风云变幻，DX12）：开工、进度 100 到 235/290、过回合、读档，地图上画的都是**完工树**；同一局里金字塔建到 100/220 能看到半成品和脚手架。所以只修施工树苗和木架，画面不会有变化。

- `.ast` 里可见性设得对（`Construction` 状态只显示树苗和木架），但地图上看来没有用这个状态。
- 地图用的是 `WonderMovie.artdef` 指向的资产（`MinVisualProgress` 9、`MaxVisualProgress` 86）。原版奇观的施工画面来自完工动画里的可见性关键帧（SDK 文档《Wonder Movie Buildups》）；本模组的时间线只有借来的镜头。推测要在 AssetEditor 里补可见性关键帧，**没验证**。
- 11 月 15 日 Windows 上的记录说开工时看到过施工树苗，和这次结果矛盾，原因不明。

盒子上复看（游戏启动并开新局后；弹窗要先关掉）：

```bash
python scripts/check/tuner_client.py run GameCore_Tuner <仓库>/tools/construction_view.lua    # 在套件目录里
python scripts/check/tuner_client.py run InGame <仓库>/tools/construction_view_start.lua
```

## 生成 FBX

在仓库根运行。`B` 是 Blender 5.3（盒子上是 Steam 版；Windows 上换成 `blender.exe`）。

```bash
B=~/.steam/debian-installation/steamapps/common/Blender/blender
W=.sorin-build/tree-fbx
run() { "$B" -b --factory-startup --python-exit-code 1 --python "$@"; }
run tools/scale_wonder_fbx.py -- $W/scaled --no-turf

# 完工树：每个切口四边形只留第 0、1、2 角（已发布版就是这样）
run tools/export_arrays.py -- $W/scaled/SUOLIN_GREAT_TREE.fbx $W/tree.npz
run tools/make_compatible_fbx.py -- $W/tree.npz $W/compatible
# 施工树苗和木架：四边形拆成两个三角面
run tools/export_arrays.py -- $W/scaled/SORIN_Construction.fbx $W/construction.npz --split-quads
run tools/make_compatible_fbx.py -- $W/construction.npz $W/compatible

# 预测转换结果，两条都应为 PASS
run tools/check_fgx.py -- $W/compatible/SUOLIN_GREAT_TREE.fbx $W/tree.npz
run tools/check_fgx.py -- $W/compatible/SORIN_Construction.fbx $W/construction.npz
```

## 能在哪里跑

| 步骤 | 工具 | Linux 盒子 | Windows |
|---|---|---|---|
| 缩放、取角数据、生成全三角 FBX、预测验收 | Blender 脚本 | 能（已跑过） | 能 |
| 读回 `.fgx` 成 CN6 | `fgx_to_cn6.sh`（盒子）/ `CivNexus6.exe export`（Windows） | 能（已跑过） | 能 |
| 比较 | `check_fgx.py`（只比 `.cn6` / `.npz` 时有 numpy 就行） | 能 | 能 |
| FBX 转 FGX | `export_wonder_fgx.ps1`（SDK AssetEditor，只用过 2.9.29） | 不能 | 能 |
| 烘焙 BLP | `ArtSource/TSODSorinGiantTree.civ6proj` | 不能 | 能 |
| `prepare_fbx.py`、`prepare_wonder_art.py` | Blender，读素材库 GLB | 没跑过 | 能 |

## Windows 上要做的和验收标准

在 `.sorin-build\tree-fbx\` 下建好 `fgx`、`readback\new`、`readback\shipped` 三个文件夹。`<CivNexus6>` 是塞西尔仓库的 `models\amber\civnexus6\bin\Release`。

1. 转换（`compatible` 里要同时有两个 FBX；输出 8 个 `.fgx`）：

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\export_wonder_fgx.ps1 -EditorPath "<SDK>\AssetModTools\AssetEditor" -InputDirectory .sorin-build\tree-fbx\compatible -OutputDirectory .sorin-build\tree-fbx\fgx
   ```

2. 新的 `.fgx` 拷进 `readback\new`，`ArtSource\Geometries` 里的拷进 `readback\shipped`，逐个读回（`.cn6` 写在 `.fgx` 旁边）：

   ```powershell
   Get-ChildItem .sorin-build\tree-fbx\readback\*\*.fgx | ForEach-Object { & "<CivNexus6>\CivNexus6.exe" export $_.FullName | Out-Host }
   ```

3. 下面三条都要 `RESULT: PASS`：

   ```powershell
   $c = ".sorin-build\tree-fbx"
   blender -b --factory-startup --python-exit-code 1 --python tools\check_fgx.py -- $c\readback\new $c\construction.npz
   blender -b --factory-startup --python-exit-code 1 --python tools\check_fgx.py -- $c\readback\new\SORIN_GREAT_TREE.cn6 $c\tree.npz
   blender -b --factory-startup --python-exit-code 1 --python tools\check_fgx.py -- $c\readback\new\SORIN_GREAT_TREE.cn6 $c\readback\shipped\SORIN_GREAT_TREE.cn6
   ```

通用判定（`check_fgx.py` 自带）：网格名和材质名相同；三角面相等；位置最大差 < 0.01（FGX 单位）；UV 最大差 < 1e-4；法线夹角中位数 < 0.01°、99 分位 < 0.05°、最大 < 2°。和已发布版比时，顶点记录相差不超过 5%。

| 网格 | 三角面 | 顶点记录（预期） | 角法线与面朝向一致 | 现在已发布的 |
|---|---|---|---|---|
| `SORIN_GREAT_TREE` | 44,174 | 约 44,659（接近 116,000 说明读错了） | 95.8% | 45,532，正常 |
| `SORIN_ConstructionTree` | 50,000 | 约 48,508 | 95.3% | 48,502，法线反向（27.6%） |
| `Cube` 到 `Cube.005` | 各 12 | 各 24 | 100% | 各 6 面、18 条 |

4. 替换（只拷要换的那几个）：覆盖 `ArtSource\Geometries\` 里的同名 `.fgx`；核对同名 `.geo` 的 `m_nPrimitiveCount` 和 `m_nVertexCount`（转换脚本不写 `.geo`：木架现写 12 / 24，正好对上；树苗写 50000 / 48490，改成读回的记录数；完工树若替换，改记录数）。
5. 用套件 `build_mod.py` 烘焙，把两个平台的 BLP 装进 `Platforms\`，提交；完整重启后看完工树和旧版一致。

完工树已发布版是好的，只确认流程时做到第 3 步即可，不要覆盖它。

## 盒子上的自检（2026-11-29，Blender 5.3.0）

| 比较 | 结果 |
|---|---|
| 完工树：预测结果对源角数据、对已发布版 | PASS（对已发布版：UV 差 8e-8，法线 99 分位 0.008°，记录 44,659 对 45,532） |
| 施工 7 个网格：预测结果对源角数据 | PASS（法线最大差 0.78°） |
| 已发布的完工树（真实转换结果）对源角数据 | PASS |
| 已发布的施工模型对源角数据 | FAIL（应该失败：木架 6 面，树苗法线中位数差 133°） |
| 标定：直出树苗的预测结果对它真实的 `.fgx` | PASS，记录 48,503 对 48,502 |
| 重建树苗对已发布树苗 | 只有法线不同，位置和 UV 一致 |
| 直出 FBX（含四边形或带旋转节点） | 拒绝预测（应该失败） |
| 去掉法线预旋转的 FBX | FAIL（应该失败） |

读回已入库文件（只拷贝，不改原件；用 `~/.cache/fgx_to_cn6` 里自己的 Wine 前缀，不碰游戏的）：

```bash
tools/fgx_to_cn6.sh <塞西尔仓库>/models/amber/civnexus6/bin/Release $W/readback/shipped ArtSource/Geometries/*.fgx
```

它依赖塞西尔工作区里编好的 CivNexus6（不在 git 里）和 Steam 的 Proton Experimental。Windows 转出的新 `.fgx` 拷到盒子上也能用它读回验收。

## 做法依据（逐角实测）

官方转换器对 Blender 导出的 FBX（节点只有默认的 -90° 旋转和 100 倍缩放）：

| Blender 里的量 | `.fgx` 里 |
|---|---|
| 位置 `(x, y, z)` | `(x, z, -y) × 100` |
| UV `(u, v)` | `(u, 1 - v)` |
| 法线 `(x, y, z)` | `(x, -z, y)`，相对位置绕 X 多转了半圈 |
| 三角面顺序 | 倒序 |
| 位置、法线、UV 全同的角 | 合并成一条顶点记录 |

所以 `make_compatible_fbx.py` 预先把法线转回去、把面倒着写；节点变换在 `export_arrays.py` 里烘进顶点。

遇到四边形：每个面只出一个三角形（位置取第 0、1、2 角），UV 却按「每面固定 3 个角」的步长去读，于是整体错位（六根木架逐角吻合）。

完工树已发布版是「每个源多边形一个三角面、顺序相同、取第 0、1、2 角」。重建的记录数少约 900 条：原版多出来的是自定义法线量化的细小差异，试过几种建网格方式都没有恰好得到 45,532。

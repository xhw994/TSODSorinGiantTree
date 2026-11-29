# tools/ 里的模型流程

**先看这条：现有脚本重建不出已发布的完工巨树。不要用它们的输出覆盖 `ArtSource/Geometries/SORIN_GREAT_TREE.fgx`。**

改材质、贴图、`.ast`、ArtDef 后重新烘焙用不着这些脚本：烘焙直接读已入库的 `.geo` / `.fgx`。只有要从 FBX 重新生成几何（改尺寸、改去草皮的切线、换网格）时才会碰到这个缺口。

## 步骤和能在哪里跑

| 步骤 | 脚本或工具 | 依赖 | 能在 Linux 盒子上跑吗 |
|---|---|---|---|
| GLB 导成 FBX 和贴图 | `prepare_fbx.py` | Blender，素材库里的 50k GLB | 装了 Blender 应该可以（盒子没装，没试过） |
| 施工树苗和图标渲染 | `prepare_wonder_art.py` | 同上 | 同上 |
| 缩放 7×7×8、去草皮 | `scale_wonder_fbx.py` | Blender | 同上 |
| UV 和法线配对 | **脚本已丢失** | Blender；当时还用 CivNexus6 读回 FGX | CivNexus6 只有 Windows |
| FBX 转 FGX | `export_wonder_fgx.ps1` | 官方 SDK 的 AssetEditor（只在 2.9.29 上用过） | 不能，只能 Windows |
| 烘焙 BLP | `ArtSource/TSODSorinGiantTree.civ6proj` | SDK、MSBuild | 不能，只能 Windows |

## 用法（`<输出目录>` 放在仓库外或 `.sorin-build/` 里）

```bash
blender -b --python tools/scale_wonder_fbx.py -- <输出目录> --no-turf
```

```powershell
powershell -ExecutionPolicy Bypass -File tools\export_wonder_fgx.ps1 `
  -EditorPath "<SDK>\AssetModTools\AssetEditor" -InputDirectory <上一步输出> -OutputDirectory <fgx 目录>
```

`export_wonder_fgx.ps1` 只写 `.fgx`，不写 `.geo`。施工树苗用这条路几乎能复现已入库文件（差 44 字节）。

## 缺口

| 完工树的 FGX | 三角面 | 顶点记录 | 不同位置 |
|---|---|---|---|
| 已入库（已发布） | 44,174 | 45,532 | 39,150 |
| 现脚本 + SDK 导出器 | 44,174 | 116,214 | 39,150 |

2026-11-25 的比较只覆盖顶点位置和数量，两者位置一致；UV 和法线没比过。2026-11-16 加配对步骤之前的那版同样是 116,214 条顶点记录，游戏近景有大块三角明暗断裂；次日读回它，UV 和源网格对不上（距离中位数约 0.49）。所以跳过配对得到的树不能用。

切口处的四边形进 SDK 后只剩一个三角面（42,836 个三角面加 1,338 个四边形，得 44,174）。先在 Blender 里三角化会得到 45,512。

## 丢失的脚本

当时放在 `.sorin-build/cn6-smooth/`：`export_arrays.py`、`make_compatible_fbx.py`（那次列目录只截了前 8 项，可能还有别的），中间文件 `fbx-arrays.npz`、`control.cn6`、`control.fgx`。从未进过 git。2026-11-22 清理时**送进了 Windows 回收站**，没有永久删除。2026-11-29 在盒子上查过 git 历史（含清理前的 bundle）、`.sorin-build`、其他仓库、套件和会话记录，都没有源码。

找回顺序：

1. Windows 回收站里还原 `cn6-smooth`（原位置是本仓库的 `.sorin-build\`）。
2. 当时做这一步的代理在 Windows 上的会话记录里搜 `make_compatible_fbx`。
3. 都没有就按套件 `civ6-modding/domains/model3d/fgx-shading-checks.md` 重写。验收：44,174 个三角面、45,532 个顶点记录；位置和 UV 与源网格匹配；法线角误差第 99 百分位约 0.021 度。

找回后放进本目录，并把输入、输出和运行环境补进上表。

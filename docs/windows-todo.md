# 索林巨树：Windows 待办

更新于 2026-11-29。命令和验收标准在 `tools/README.md`。`docs/` 里只有本文件入库；盒子上的 `docs/开发状态.md` 要看得另拷。

## 一、Windows 上要做的（按顺序）

| 顺序 | 事项 | 具体做什么 | 说明 |
|---|---|---|---|
| 0 | 同步 | `git pull`（套件仓库也拉） | |
| 1 | 看一眼施工画面 | 用现在的包开建索林巨树，进度过 9% 后看地图：是树苗加木架，还是完工树 | 盒子实测是**完工树**（同局金字塔正常显示半成品）；11-15 的记录说看到过树苗。结果决定第 5 步 |
| 2 | 生成并转换 | `tools/README.md`「生成 FBX」加「Windows 上要做的」第 1 步 | Blender 5.3 |
| 3 | 读回验收 | 同一节第 2、3 步，三条都 `PASS` | 完工树那两条顺带确认重写的配对流程 |
| 4 | 替换施工模型 | 覆盖 `SORIN_ConstructionTree.fgx` 和 `Cube*.fgx`；树苗 `.geo` 的 `m_nVertexCount` 改成读回值；套件 `build_mod.py` 烘焙；BLP 装进 `Platforms\` 并提交 | 完工树已发布版是好的，不覆盖 |
| 5 | 让施工模型显示出来（待决定） | 只有第 1 步看到的也是完工树时才需要。推测要在 AssetEditor 给完工动画时间线加可见性关键帧，没验证 | **要 Dylan 定**：做，还是保持现状（那第 4 步在画面上没有效果） |
| 6 | 新包拷到盒子 | 游戏关着时拷进 `mods-cooked/` 和游戏 `Mods/` | |
| 7 | 工坊上传 | 更新说明用 `WORKSHOP_UPDATE.md`；传前对部署目录跑静态检查 | **上传要 Dylan 明确点头**。后期科技值只改了数据和文本，不等第 2–6 步也能传 |

## 二、盒子上做

| 项 | 依赖 | 内容 |
|---|---|---|
| 施工画面复验 | 第 6 步 | `tools/construction_view.lua`、`construction_view_start.lua`，和修复前截图对比（`.sorin-build/construction-check/`） |
| 转换结果复核 | 第 2 步的 `.fgx` 拷过来 | `tools/fgx_to_cn6.sh` 读回后跑 `check_fgx.py`（Windows 上读回有问题时用） |

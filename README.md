# 尼罗河回声 · 两颗星 4.0.0

[下载试玩包或完整工程](https://github.com/Mrtanhui/nile-echoes/releases/tag/v4.0.0) · [原工程说明](NileUE59/先读我.md) · [开发目录](NileUE59/README.md) · [关卡编辑](NileUE59/Verification/场景工作坊.md)

这是 Apple 芯片 Mac 上的原生游戏。试玩请下载 Mac 版。参与开发请克隆仓库并补齐资源。GitHub 自动生成的 Source code 压缩包只含 Git 跟踪的文件。

## 试玩

1. 下载 [Join-Mac.sh](https://github.com/Mrtanhui/nile-echoes/releases/download/v4.0.0/Join-Mac.sh)，保留文件名并放入 Mac 的「下载」文件夹。建议预留 16 GB 空间。
2. 打开终端，运行下面的命令。脚本会从本仓库自动下载 32 个分卷（共约 3.78 GB），校验后合并为 ZIP。中断后重新运行即可继续，已经校验通过的分卷可以复用。

```bash
bash ~/Downloads/Join-Mac.sh
```

3. 双击合并出的 `NileEchoes-4.0.0-Mac.zip`。解压后先读 `00_试玩说明.txt`，再打开「尼罗河回声.app」。选「开始旅程」按回车，游戏中按 K 查看帮助。

最低系统目标为 macOS 14，游戏采用本机签名，未经 Apple 公证。系统可能会阻止打开。请确认文件来源，不要关闭系统安全保护。试玩不需要 UE 编辑器，M 键离线摄影需要另外安装 Blender。

## 参与开发

建议在克隆前预留约 22 GB 用于下载和还原，另留出 UE 编译空间。本仓库可公开读取。确保已安装 Git、Python 3 和 curl，在终端运行以下命令。

```bash
git clone https://github.com/Mrtanhui/nile-echoes.git
cd nile-echoes
python3 restore.py
```

首次运行会将约 6.11 GB 的 Dev 分卷下载到被 Git 忽略的 `.cache/`，检查各卷与整包的 SHA-256，按清单只补齐缺失文件。已有文件即使不同也会保留并报告。首次还原 4.0.0 应显示「匹配 2089 项，缺少 0 项，差异 0 项」。另外还有清单本身，共 2090 个工程文件。

如果只想下载一份完整工程，获取 [Join-Dev.sh](https://github.com/Mrtanhui/nile-echoes/releases/download/v4.0.0/Join-Dev.sh) 后运行 `bash ~/Downloads/Join-Dev.sh`，脚本会自动下载 64 个 Dev 分卷并合并为可独立解压的 ZIP。已下载的 ZIP 或全部 Dev 分卷也可用于离线还原。在已克隆的仓库根目录运行 `python3 restore.py --from-dir ~/Downloads`。两个下载脚本都支持 `--offline`，用于合并已经备齐的分卷。

### 第一次构建

安装 Unreal Engine 5.9.0、Xcode、Metal 编译器和 Python 3。使用 Blender 5.3.1 编辑四景和材质。引擎默认目录为 `/Users/Shared/Epic Games/UE_5.9/Engine`，可用 `UE59_ENGINE` 指定其他位置。确认上一步已补齐资源后，在仓库根目录运行以下命令。

```bash
cd NileUE59
bash Tools/rebuild.sh first
```

完成后打开 `Build/Local-first/尼罗河回声.app`。再次构建换一个名称，或不传 `first`。要编辑关卡，先生成本机模块，再打开 [Game/Nile.uproject](NileUE59/Game/Nile.uproject)。

### 协作约定

| 要改的内容 | 位置 |
| --- | --- |
| 角色、故事、交互、音频与存档 | [Bridge/Core](NileUE59/Bridge/Core/) 和 [Bridge](NileUE59/Bridge/) |
| UE 入口、视口与界面合成 | [Game/Source](NileUE59/Game/Source/) 和 [Game/Shaders](NileUE59/Game/Shaders/) |
| 主地图与两张工作坊地图 | [Game/Content](NileUE59/Game/Content/) 下的三个 .umap 文件 |
| Blender 场景、材质与实时数据 | 补齐资源后的 `NileUE59/Art/Scenes`、`Art/PBR` 和 `Game/Content/River` |

- 每项改动单独建分支，提交前检查 `git status`，通过 Pull Request 合并。地图和 Blender 文件不适合同时编辑同一份，请提前分工。
- Git 跟踪源代码、配置、脚本、文档和三张地图。原始二进制资源放在对应版本的 Release。根目录 `.gitignore` 逐项列出还原的资源，普通 `git add` 不会收录这些文件。可在仓库根目录运行 `python3 restore.py --check` 查看相对原始版的变化。改动过的文件或有意删除的文件会产生差异，先核对再处理。
- 如果要接管某个小型二进制文件，从根目录 `.gitignore` 删除对应行，再单独提交该文件与规则。对大文件，另建版本化资源包和清单并同步更新下载脚本，保留旧版供回退。请勿向 Git 提交引擎、缓存、编译输出或整份压缩包。
- 日常构建直接使用已转换的资源。重新生成早期美术、做旧版对照或运行 `Tools/assets.sh all` 还要另备旧版本素材，详见[原工程说明](NileUE59/先读我.md)。独立 WorkshopHost 的资源副本可按[工作坊说明](NileUE59/Verification/场景工作坊.md)生成。

### 版本说明

公开工程已将七份历史构建记录中的用户目录与临时目录换为占位符，并同步更新校验信息。游戏代码、地图、Blender 原件、运行资源和 Mac 试玩包保持原样。

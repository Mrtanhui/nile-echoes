# 尼罗河回声 · 两颗星

**开发工程**　请先阅读 [构建与启动](先读我.md) 和 [分工与验收](Tasks/分工与验收.md)。下文同时记录原工作目录的发布流程。游玩包、测试日志和本机生成文件单独存放。

本版以工作区原有的「光影试玩 01」为底本。剧情、两时代的地图、人物、交通、手记、探索和相册来自原作。新应用单独构建，原应用与其存档保留。游玩用 Delivery（见原工作目录 `Delivery`），开发用整个 NileUE59 目录。

## 从哪里修改

| 位置 | 修改内容 |
|---|---|
| [UE 主工程](Game/Nile.uproject) · [TwoStars](Game/Content/NileGame/Maps/TwoStars.umap) | 实时入口，4 个展示相机、15 盏可控补光和玩家起点。关卡灯具经位置、颜色、时代和时段过滤后用于实时与相机渲染 |
| [UE 视口](Game/Source/Nile/NileViewport.cpp) · [最终合成](Game/Shaders/NileFinish.usf) | 加载、视点、输入、帧率控制、界面前后的渲染处理与采样 |
| [运行模块](Bridge/README.md) · [桥接接口](Bridge/NileBridge.h) | 玩法、菜单、音频、照片、存档与多人姿态更新。单机四位可选主角 |
| [渲染器](Bridge/Core/Renderer.hpp) · [Metal 着色器](Bridge/Core/Light.metal) | 遮挡与距离筛选、索引压缩、阴影、玻璃、河面、人物、时序采样、曝光适应与镜头虚化 |
| [跨时代资源](Bridge/Core/EraResidency.hpp) · [动态分辨率](Bridge/Core/FramePacing.hpp) | 在预算允许时提前准备两岸的不可变资源，复用最多两组旧画幅。硬切换镜头时重新采样负载，避免将一次孤立停顿连续计入降档判断 |
| [场景工作坊](Verification/场景工作坊.md) · [原生关卡核对](Verification/场景核对.html) | 用 UE 的静态网格、材质与相机编辑或检查现代和古代关卡。通过工具回传 101 件指定陈设的位置偏移 |
| [Blender 成片与材质](Art/场景与渲染.md) · [四景对照](Art/四景对照.html) | 4 个独立工程、4 张 4K 静帧、环境贴图与 29 组可追加材质 |
| [实拍脚本](Bridge/Blender/Photograph.py) · [相机输出](Bridge/Core/Photography.hpp) | 游戏内 M 键输出机位、人物、手势与灯光，再用本机 Blender 创建场景、渲染照片及可选工程 |

### 运行与编辑的边界

UE 5.9.0 负责游戏进程、原生关卡、窗口与输入、相机、补光和最终的 Render Dependency Graph 合成。原作使用 Apple Metal 的场景绘制代码，已整理为本项目的原生 C++ / Objective-C++ 模块。场景与界面由该模块更新，经 IOSurface 和 Core Video 纹理接入 UE，走同一 Metal 队列。UE 采样结束后由 GPU 栅栏归还表面。没有把逐帧图像从 GPU 读到 CPU 再上传。

保留这条管线可以直接复用原作的表演、驾驶、碰撞、材质编号和双时代状态。当前交付目标是 Apple 芯片 Mac。实时版没有迁移到 Lumen、Nanite 或全蓝图管线。工作坊地图保留摆放时的姿势。改变普通网格、材质或碰撞不会自动改写实时游戏。详见工作坊的可回传名单、备份与复原步骤。

### 在编辑器中检查

直接打开 [Game/Nile.uproject](Game/Nile.uproject)，先看 Content/NileGame/Maps/TwoStars 的机位和灯具。要看完整网格布局，另开 Content/NileWorkshop/Maps/NileModern 或 NileAncient。要运行完整游戏，可打开交付应用，或在项目目录执行以下命令启动单独的游戏进程。下方运行命令使用本版正式存档。

```bash
engine="/Users/Shared/Epic Games/UE_5.9/Engine"
"$engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$PWD/Game/Nile.uproject" -game -windowed -ResX=1920 -ResY=1080
```

### 本机重建

使用已安装的 UE 5.9、Xcode、Metal 编译器和 Python 3。Blender 制作与实拍在 5.3.1 上验证。以下命令从 NileUE59 目录执行。引擎装在别处时可将环境变量 UE59_ENGINE 指向其 Engine 目录。

```bash
bash Tools/rebuild.sh
```

重建读取已经整理好的 Game/Content/River 资源，刷新着色器和拍照脚本，编译静态库、编辑器模块及 Shipping 程序，烘焙 TwoStars 并打包。新的应用在 Build/Local-时间戳 下，仅作本机签名，不修改 Delivery。校验会将发布时的工作坊和 Blender 资料与初始清单比对。主动改过这些文件时需复核自己变更的文件。不要把重建生成的临时签名或构建目录提交到发布渠道。

若只改了 C++，可组合运行 `bash Bridge/build.sh` 与 `bash Tools/relink.sh`。若重做了游戏着色器，执行 `bash Tools/assets.sh release` 后再测试。重新生成材质和动作时才需要原始试玩包、人物成图、numpy、Pillow，以及 `bash Tools/assets.sh all`。该命令会重做当前工程的衍生资源。

### 验证入口

以下命令使用独立的测试目录，测试编号应互不重复。图形测试在图形会话运行。测实际呈现时需要屏幕处于解锁状态并保持游戏可见。帧率计时和 Cycles 渲染请分开运行。

```bash
bash Bridge/check.sh
bash Bridge/smoke.sh
bash Bridge/live-photo.sh
bash Tools/local-py.sh Bridge/verify.py
bash Verification/Tools/check-project.sh
python3 Tools/check-package.py
bash Tools/screen-tests.sh audit app gallery input lens lighting cast extra stills portrait
bash Tools/local-py.sh Tools/check-screens.py audit
bash Tools/measure.sh test app base extra
python3 Tools/session.py Reports/test-base Reports/test-extra
```

图像回归走视口的模拟按键和拍摄入口。主线、支线、结局、室内通行与存档回归直接调用共用玩法模块。固定镜头的 GPU 对照用 Tools/bench.sh 分别编译 before、after，再运行 `bash Tools/trace-pair.sh comparison`。离屏 GPU 渲染耗时、游戏窗口最终合成和显示器实际呈现分开记录。

游玩包另附「一键测帧.command」，通过本机 Python 3 运行六段标准动作。加 `--extended` 可测另一条六段路线。脚本使用独立临时目录和无声窗口，输出终端摘要、原始表和单页网页。修改测量脚本后，使用 `python3 Tools/install-runner.py` 更新游玩包内的工具副本。

单独复测出片时的负载可运行 `bash Tools/photo-load.sh printtest`。会按 CPU、Metal、Metal、CPU 的顺序在同一处拍四张 2560 × 1440 夜景，分别保存照片和工程，并复开验证。对照的是拍摄时 UE 的有效提交速率、三维画面的内部像素和 Blender 渲染用时。参见[本机同机位拍摄对照](Reports/printload/photo-cost.json)。

### 预览片

可用 `bash Tools/reel.sh footage2 app base extra cast` 导出三组逐帧画面，再用 `bash Tools/local-py.sh Tools/preview.py footage2` 剪辑。需要较多临时空间及带 libx264 的 ffmpeg。剪辑命令会更新 Delivery/实机漫游.mp4。剪辑表见 [movie-cuts.json](Tools/movie-cuts.json)。录制时不播放声音，只记下游戏触发的声音名称和速度，混音阶段从本机 WAV 读取。视频为每秒 60 个固定模拟步，与真实帧率测试分开。

### 交付文件与实测

玩家导览（见原工作目录 `Delivery/从这里开始.html`） 与 帧率实测（见原工作目录 `Delivery/实测报告.html`） 均可在离线浏览器打开。网页直接读取随附图像、媒体和验收数据，不需要启动服务器。导览里的划线对比采用同机位的实时画面和独立的 Blender 渲染。

要在开发工程中检查单独解压的游玩包，将其文件夹的绝对路径填入 `bash Tools/test-webkit.sh "游玩包路径"` 和 `node Tools/test-edition.cjs --player="游玩包路径"`。前者用系统 WebKit 检查四种宽度的本地图像、交互和媒体信息。后者使用 Playwright 检查六种窗口的链接、图表、播放和跳转。两者均采用独立临时配置，记录写到 Reports/edition-copy。若使用原工作目录内的 Delivery，可省略路径，记录位于 Reports/edition。

- 正式应用画面（见原工作目录 `Delivery/画面/实机`） 来自游戏视口，涵盖四角色、两个时代、过场入口、街道、驾驶舱、骑乘和水面。
- 固定机位（见原工作目录 `Delivery/Blender`） 包含四景原片、带贴图的独立工程和材质库。游戏内相机（见原工作目录 `Delivery/游戏相册`） 另有四次正式 M 键拍摄的成片与工程。重新渲染默认写入同目录的 Nile.png，保留原片.png。
- [基础路线](Reports/ship-base/verified.json) 与 [扩展路线](Reports/ship-extra/verified.json) 是 UE 提交和 GPU 完成核对。逐段数据（见原工作目录 `Delivery/数据/分段记录.csv`） 和 长测统计（见原工作目录 `Delivery/数据/本机记录.json`） 可用来核查画面内部尺寸、间隔和显示回调。
- [切换时代](Reports/crossing/comparison.json) 使用同一可执行文件。只有隔离的 QA 进程读取 NILE_CUT_WIDTH，设为 0 可将提前调整内部宽度关闭作为对照。实际玩家使用默认限制。
- [基础路线](Reports/residency-short/entries.json) 和 [扩展路线](Reports/residency/entries.json) 分别比较资源预载与画幅复用的开关效果。关组使用隔离测试参数 NILE_COLD_ERAS。另有 [重新绘制与复用的像素核对](Reports/era-reuse/pixels.json)。
- [本版场景固定轨迹对照](Reports/confirm/paired.json) 与 [修复码头镜头前的独立复测](Reports/measured/paired.json) 均按 ABBA 顺序采样。相机、时间和固定内部尺寸逐帧对齐，不计启动和窗口合成。对照程序固定为旧版轨迹。实机环视对比（见原工作目录 `Delivery/画面/栈桥环视.mp4`） 展示修复的实际效果。[旧图机位验证](Reports/plates/camera-match.json) 另对四个固定机位做数值核对。
- [打包检查](Reports/package-Delivery/integrity.json) 与 原作保护记录（见原工作目录 `Reports/preservation.json`） 分开保存。Build、Game/Saved、Game/Intermediate、开发构建输出和各个测试存档不属于玩家交付包。不要将其打包上传。

### 复现本次检查

运行时使用电脑的图形会话。以下命令均从 NileUE59 目录执行。脚本会检查测试编号，已有同名记录时应选新编号。完整时序比较需要分开运行每组测试。复测会更新正在制作的导览截图时，请先另存想长期保留的导览副本。

```bash
bash Tools/check-core.sh
bash Tools/check-eras.sh
bash Tools/stream-test.sh trialquick app standard
python3 -B Tools/arrival_cost.py trialquick
bash Tools/stream-test.sh trialstream app extended
python3 -B Tools/arrival_cost.py trialstream
bash Tools/cut-test.sh trialcuts app offA onA onB offB
python3 Tools/analyze-cuts.py trialcuts
bash Tools/measure.sh trial app base extra ultra light 40 30
bash Tools/measure.sh trial app hour
bash Tools/measure.sh triallong app soak soakextra
bash Tools/resolutions.sh trialsize
bash Tools/release-tests.sh trialshots
bash Tools/photo-tests.sh trialalbum draft car river portrait
```

资源预载对照需要能实际启用预载的设备。当前项目只在 macOS 15 或更新版本、统一内存至少 24 GiB、支持 Apple GPU Family 6 的设备尝试。还要求加载时 Metal 已分配容量不超过推荐工作集的一半，预载集合不超过推荐工作集的四分之一。使用 [Metal 资源驻留集合](https://developer.apple.com/documentation/metal/simplifying-gpu-resource-management-with-residency-sets)，仅关联场景命令缓冲区。游戏失焦或调用 Blender 时释放请求。遇到警告或严重内存压力，释放预载和备用画幅。只有收到系统明确的[内存压力恢复正常通知](https://developer.apple.com/documentation/dispatch/dispatchsource/memorypressureevent/normal)至少 30 秒、期间没有再收到警告、游戏回到前台且未在拍照时，才会重新检查预算。仍不满足预算就延后复核。没有足够预算时，游戏使用常规编码路径，离屏预载对照程序返回 77。

### 内存压力与复核

首轮整合版和交付版均为本地 4.0.0，可用应用 UUID 区分。两版的运行素材、主地图、工作坊与 Blender 原始校验清单相同。首轮整合版的 [构建记录](Reports/initial-build/integrity.json) 和 [一小时测试](Reports/endurance-hour/quarters.json) 保留在工程中。长测中间电脑休眠，不能当作连续一小时的性能保证。交付版增加了资源预载的恢复逻辑。见 [交付版复核](Reports/recovery-audit.json) 和 两份签名的汇总对照（见原工作目录 `Delivery/实测报告.html`）。

- 运行 `bash Tools/check-eras.sh`。测试依次关闭、重复关闭、开启、警告后恢复资源复用，四组各五次。比较深度、属性与画面。保留单次图像和逐通道中位数两组差异，见 [像素记录](Reports/era-reuse/pixels.json)。
- 运行 `bash Tools/check-pressure.sh`。仅给测试实例发送模拟信号，实际渲染 69 秒。检查释放、恢复等待时间、逐帧 GPU 完成数与备用画幅。输出 [22 次跨时代首帧记录](Reports/pressure/release.json)。两项测试均不修改系统内存压力。
- 在原工作目录下运行 `bash Tools/quiet-tests.sh fresh` 可以复测交付应用的操作和画面。设置 `NILE_OFFSCREEN=1` 仅用于本地回归，启用 UE 的 RenderOffScreen 和 MetalOffscreenOnly，在屏幕帧率测试中须关闭。交付应用放在独立的 Mac 游玩包里，不将用户存档或临时数据随源码打包。

固定步长取景时，脚本将中间 PNG 输出到系统临时目录，路径见各镜头组的 temporary-frames.txt。相机、音轨、接片表和检查记录保存在 Reports。系统回收临时帧后，如需重新剪辑可以另取新编号重新导出。最终影片不依赖这些缓存。

[导览数据脚本](Tools/edition_data.py) 和 [实测报告脚本](Tools/edition_report.py) 读取本次指定组名。需要更换数据时先核对组名和测试长度。文档生成使用 Python Markdown，图像检查使用 Pillow 与 NumPy，影片使用 ffmpeg 和 ffprobe。网页检查使用本机 Playwright，在临时测试配置下离线运行。

### 摄影与工程归档

第三人称镜头沿用行走网格检测墙壁。栈桥的低系船桩允许高度超过 2.8 米的镜头越过。可使用 `bash Tools/local-py.sh Tools/quay-clearance.py --check` 复查用于判定高度的静态场景及导航网格。修改相关场景后用 `--write` 更新高度数据，再重新编译。行走和车辆的碰撞没有使用这份例外名单。

`bash Tools/check-quay.sh` 在同一游戏模块中复放七处栈桥、四种时间步长的原地转身，比较旧规则和新规则。运行时保留新规则。仅在独立的绘制成本对照中使用旧相机路径，确保两版观察完全相同的场景。参见 [环视记录](Reports/quay-sweep/summary.json) 与 同步对照（见原工作目录 `Delivery/画面/栈桥环视.mp4`）。

人像在 Blender 中对衣物的重合边界添加局部焊接，再进行柔化。控制点、眼部坐标、纹理坐标与实时动作保持可编辑。执行 `bash Tools/local-py.sh Tools/panel-check.py` 可用程序保留的动作数据核对针脚位置。执行 `bash Tools/reopen-release.sh` 可从游玩包重新载入 8 份带机位的场景和一份材质库，不需要原试玩资料。

[工程包说明](Tools/工程包说明.md) 介绍了在新位置构建项目的方法。游玩包由 Tools/archive.py 汇集，开发工程由 Tools/project-archive.py 单独归档。两份包均可用 `shasum -a 256 -c` 加对应的 .zip.sha256 文件名核对。开发工程保留游戏资产、源码、三张地图及生成和查验所需的工具，排除本地编译结果、玩家档案、调试日志和引擎安装文件。

原工作目录保留了逐帧记录。在生成主报告后，`python3 Tools/verify-delivery.py` 会从原始 CSV 独立核算分段和连续绘制速率、慢帧、完成信号与显示回调，并复核导览数据文件。压缩包生成后，可用 `python3 Tools/readback-zip.py player` 和 `python3 Tools/readback-zip.py project` 在新的系统临时目录逐项核实解压结果。运行前请预留足够的临时空间。

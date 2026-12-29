# 《尼罗河回声》玩法与渲染接入

UE 进程通过 [NileBridge.h](NileBridge.h) 调用 libNileBridge.a（见原工作目录 `Bridge/libNileBridge.a`）。[Core](Core/) 复用原作的两时代世界、任务、碰撞、音频、过场、菜单和 Metal 场景管线。UE 负责窗口、输入、关卡、最终显示与呈现计时。只有玩家主动按 M 拍照时，游戏才会调用本机 Blender 渲染静帧。

## 接口约定

- 每个进程使用一个游戏实例。除取帧和释放外，全部在 UE GameThread 调用。资源与存档传入不同的绝对路径。项目正式档使用 NileEchoes-UE59，测试使用各自的 TestProfile 或 Reports 子目录。主线 Journey.plist 和探索 Explore.plist 分开保存。
- 主菜单数字键 7、8、9、6 依次进入商业街、码头、车旁和驿站。游戏内 M 拍照，L 打开相册。照片按窗口比例定高，预览、精细和典藏分别为 1280、2560 和 3840 像素宽，采样上限为 12、48、128 次。默认使用精细。选项中可开启保存可编辑工程。影集、截图和 Blender 离线照片各有独立用途。
- NileTick 按窗口尺寸生成画面。场景的内部渲染宽度与 HUD 输出宽度可分别设置。NileState.gpuMS 只计算本模块最近完成的 Metal 工作，实际显示帧率使用 UE 的呈现时间。
- 每个输出槽持有一张 IOSurface 支持的 CVPixelBuffer、CVMetalTexture 和 BGRA8Unorm 纹理。四个槽中最多同时写入两个。NileAcquire 借出的纹理和 cvTexture 由对应 lease 保护。跨队列选 ordered=0，只取 GPU 已完成帧。同一串行 MTLCommandQueue 允许 ordered=1，读取已经提交的帧。
- UE 保留 lease 到读取完成后调用一次 NileRelease。若共用队列，也可在读取命令确定已提交到该队列后释放。所有取帧调用须在销毁实例前结束。已借出的帧可在销毁之后释放。NileDrain 和 NileWritePNG 仅用于调试或退出。
- NileSetView 使用米制源坐标、方向向量与水平视场角，传空指针恢复游戏机位。NileSetLights 最多读取 64 盏来自 UE 的线性 RGB 补光，按时代、时段、范围筛选后附加。有效灯光的颜色、位置、半径和能量会写入 Blender 拍照任务。NilePhotoSpot 仅供开启 background 的测试实例使用，索引 0 至 3 分别锁定商业街、河面、角色和夜景，传 -1 恢复模拟。
- 可选 Workshop.json 只允许平移同一时代的固定装饰，并与 WorkshopAllowed.json 的名单取交集。每轴最多 8 米，重复对象只接受第一条合法偏移。文件缺失或无法解析时保留原场景。校验见 [Workshop.hpp](Tests/Workshop.hpp)。

## 复验

在本目录运行下列命令。需要 Apple Silicon Mac、Xcode 的 macOS SDK、Metal 访问和已安装的 Blender。实测环境是 M2 Max 与 Blender 5.3.1。脚本优先读取本项目 Game/Content/River 资源副本，开发机上也可读取原试玩包的资源。

    bash build.sh
    bash check.sh
    bash smoke.sh
    bash live-photo.sh
    bash ../Tools/local-py.sh verify.py

首条命令生成正式静态库。修改 Core 头文件后要重新构建并重新链接 UE。修改着色器或 Blender 脚本后要刷新应用资源。最后三条分别验证正式库、独立的低采样拍照测试程序及各份日志和图像，结果汇入 [verification.json](Reports/verification.json)。

## 本次验证

| 测试 | 结果 |
| --- | --- |
| 主线（见原工作目录 `Bridge/Reports/story/run.log`） | 3 条路线 × 2 种坐骑或车辆 × 2 种战斗选择。每组从 0 到 26 走完 27 个剧情阶段并恢复通关存档。 |
| 支线（见原工作目录 `Bridge/Reports/sides/run.log`） 与 结局（见原工作目录 `Bridge/Reports/endings/run.log`） | 7 条支线、5 种载具、4 个分支组合、4 张可保存重播的人物合照。 |
| 道路（见原工作目录 `Bridge/Reports/ride/run.log`）、室内（见原工作目录 `Bridge/Reports/district/run.log`） 与 影集（见原工作目录 `Bridge/Reports/album/run.log`） | 20 组道路无阻塞，36 个室内可双向通行，81 个地点与 366 张照片通过索引与存档检查。 |
| 场景装饰（见原工作目录 `Bridge/Reports/workshop/run.log`） | 古代 51 件、现代 50 件均按名单移动，其余 7242 件保持不变。 |
| 交互与纹理（见原工作目录 `Bridge/Reports/smoke.WpzatA/run.log`） | 六段操作、主线与探索分档重读、四槽占满与释放、分辨率切换、共享及独立队列通过。 |
| [固定机位](../Tools/reference_views.json) 与 补光（见原工作目录 `Bridge/Reports/smoke.WpzatA/11-native-after.png`） | 四个机位对齐参考值。固定曝光起点、采样相位与分辨率时，红灯使平均红通道增加 50.22，关闭后与初始画面逐像素一致。 |
| 游戏内 M 键（见原工作目录 `Bridge/Reports/live.TsSqd4/run.log`） | 游戏启动 Blender 并等待返回，连续两次按键只生成一份任务。重开工程后共 1601 个物件，80 张使用中的图片均已打包，113 个材质使用 33 层细节，机位及 1 个测试补光通过数值比对。 |

拍照检查使用单独编译的 512 × 288、3 次采样预览。仅该测试程序定义 NILE_CAMERA_PREVIEW_TEST。正式应用另做 1280、2560、3840 三档拍照，记录见 相机出片数据（见原工作目录 `Delivery/数据/游戏拍照.csv`）。上述验证覆盖共用玩法代码、C 接口、Metal 输出和 Blender 接入，九章为自动化逻辑回归。UE 打包程序的运行与显示帧率由上层实机测试记录。

## 近景与跨时代过渡

[PortraitFinish.py](Blender/PortraitFinish.py) 为导出的近景主角保留原服装颜色和虹膜位置。纹理坐标从绑定姿势计算，眨眼与表情使用的副本也按位置对齐，附加一级可关闭的细分。F4 摄影灯不会放宽 4K 档的自适应噪声阈值。

[FramePacing.hpp](Core/FramePacing.hpp) 单独处理跨时代最初几帧，上一时代回传的命令耗时在切换时失效。只在精细 60 且窗口足够宽时使用这一过渡，不降低菜单、人像及超清模式的上限。

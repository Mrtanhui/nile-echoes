"""Summarize measured evidence in a portable guide, then checksum bundled assets."""
from pathlib import Path
import json,hashlib
A=Path(__file__).resolve().parents[1]
def doc(k):return json.loads((A/'Checks'/(k+'.json')).read_text())
def filehash(f):
    h=hashlib.sha256()
    with f.open('rb') as src:
        for d in iter(lambda:src.read(2**20),b''):h.update(d)
    return h.hexdigest()
result=doc('output')
data=result['frames']
assets=doc('copy-assets')
comparison=doc('comparison')
library=doc('library')
game_gallery=doc('game-gallery')
projection=doc('projection')
assert len(game_gallery)==4 and all(filehash(A/'Runtime/Gallery'/r['output'])==r['sha256'] for r in game_gallery)
assert len(data)==4 and not comparison['issues'] and library['asset_count']==29
assert library['environment_previews']==21
assert assets['ao_unchanged'] and assets['base_color_unchanged'] and assets['photo_material_loader_matches']
assert (A/'四景对照.html').exists() and (A/'Preview/四景.jpg').exists()
assert library['proof_sha256']==filehash(A/'Preview/环境材质.png')
assert library['blend_hash']==filehash(A/'PBR/西岸与开罗 · 29 组材质.blend')
source=A.parents[1]/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources'
copy=A.parent/'Game/Content/River'
cost={}
assert assets['atlas_layer_count']==58 and len(assets['car_plate_sha256'])==2
for file in ['Data/detail.raw','Data/paint.raw']+[f'Sky/West{i}.rgba16f' for i in range(3)]:
    original=(source/file).stat().st_size
    applied=(copy/file).stat().st_size
    assert filehash(copy/file)==assets['assets'][file]
    assert applied-original==(4194304 if file.startswith('Data/') else 0)
    cost[file]=dict(source=original,copy=applied,added=applied-original)
extra_atlas=sum(d['added'] for d in cost.values())
for era in ['modern','old']:
    file='Detail-'+era
    old=new=0
    for ext in ('.idx','.raw','.json'):
        name=file+ext
        old+=(source/name).stat().st_size
        new+=(copy/name).stat().st_size
        assert filehash(copy/name)==assets['assets'][name]
    cost[file]=dict(source=old,copy=new,added=new-old)
extra_geo=sum(d['added'] for name,d in cost.items() if name.startswith('Detail-'))
gallery_bytes=sum(r['bytes'] for r in game_gallery)
cost['gallery_jpeg_bytes']=gallery_bytes
(A/'Checks/asset-size.json').write_text(json.dumps(cost,indent=2)+'\n')
name={'street':'开罗商业街','river':'尼罗河与吉萨','hero':'集市人物近景','night':'照相馆夜街'}
def duration(t):
    m,s=divmod(round(t),60)
    return str(m)+' 分 '+str(s)+' 秒'
def link(label,path):
    assert (A/path).is_file(),str(path)
    return '['+label+']('+str(path).replace(' ','%20')+')'
rows=[];camerr=[]
for key in ['street','river','hero','night']:
    row=data[key]
    evidence=doc(key+'-render')
    project=doc(key+'-build')
    assert evidence['sha256']==filehash(A/row['frame'])
    assert evidence['scene_sha256']==filehash(A/row['master'])
    camerr.append(row['camera_error'])
    fov=f"{evidence['fov']:.1f}°"
    samples=str(row['samples'])
    timing=duration(row['render_seconds'])
    links=' · '.join(link(label,x) for label,x in [('预览',row['preview']),('原图',row['frame']),('工程',row['master']),('记录','Checks/'+key+'-render.json')])
    rows.append(f"| {name[key]} | {fov} | {row['linked_materials']} | {row['packed_count']} | {samples} | {timing} | {links} |")
table='\n'.join(rows)
max_xyz,max_axis,max_fov=[max(v) for v in zip(*camerr)]
surface=doc('river-build')['changes']['adjustments']
hero=doc('hero-render')
total=duration(result['render_seconds'])
summary=f"""# 尼罗河回声 · 四景与材质

[拖动分隔线对照四景](四景对照.html)　[四景速览](Preview/四景.jpg)　[查看环境材质](Preview/环境材质.png)

这四张画面来自 Blender {hero['blender']} 的 Cycles 离线渲染。游戏性能以实时版的帧率测试为准。

**在游戏里对照新画面**　从标题页按 V 打开四景相册，按 Tab 依次切换成片、同机位分屏和实时画面。分屏左侧为 Cycles，右侧为 UE 5.9 实时画面。可以拖动中线、用方向键换景、按空格隐藏界面，按 Esc 返回标题。

**在网页里对照旧画面**　左侧可选原试玩截图或旧版 Cycles 图，右侧显示 4K 新图。按 1 至 4 换景，双击放大后可以拖动。点击“车窗反光”或“船头绳结”等局部按钮，左右两张会同步放大四倍。

![四景速览](Preview/四景.jpg)

## 成图与工程

| 机位 | 水平视角 | 已接入表面贴图的材质 | 内嵌图像 | 采样上限 | 本机耗时 | 文件 |
|---|---:|---:|---:|---:|---:|---|
{table}

每张成图均为 3840 × 2160、RGB 每通道 16 位 PNG。旧版 Cycles 图为 1920 × 1080，原试玩截图为 1728 × 972。交互页读取原图，速览用的 JPEG 仅用于快速查看。

本次使用 {hero['devices'][0]}，四次渲染合计 {total}。耗时包括追踪、降噪、合成与写图。每张至少 14 次采样，噪声阈值为 0.012 至 0.014，像素达到阈值后可以提前结束。四景采用 AgX 显示变换和 OpenImageDenoise，降噪同时读取固有色和法线。不同景别会复用同一材质，表内统计按工程单独计算。

## 现场细节

- **商业街**　卡里姆沿原来的路线走过巴士。沥青、门阶和墙面各自读取微表面粗糙度。车漆有独立清漆层，玻璃保留微小变化，街道两侧补入树冠和花盆里的九重葛。
- **吉萨渡口**　沿用原来有 {surface['verts']:,} 个顶点的河面。根据 {len(surface['hulls'])} 条船的水线生成局部细波，减轻远岸倒影的破碎感。近景绳结按码头木桩的位置缠绕。原机位的金字塔顶接近画面上边缘，保留这一构图以便直接对照。
- **集市**　玛雅的近眼对焦距离为 {hero['focus_m']:.3f} 米，光圈 f/{hero['fstop']:.1f}，让身后的车辆与铺面轻微虚化。沿实机姿态的肩带边缘重建压边与两排鞍缝，眼部保留角膜高光，发束用独立曲线细化。
- **照相馆**　努尔走近相馆。冷白橱窗和暖色咖啡馆分别照亮湿石板，门楣附近补入铜边花窗灯，反射随石面粗糙度变化。

三张有人物的画面读取原角色工程的全精度形态键，按原先的动作帧、过渡权重和头部姿态定格。原实时主角保留在副本内并隐藏。离线角色发丝、肩带曲线、补光与局部水面细分均留在 Blender 工程里，动态角色仍由游戏驱动。

## 交给实时版的资产

- **相册**　游戏相册版从四张 4K 原图等比例输出。每张为 2560 × 1440、8 位 sRGB JPEG，质量设为 96，无覆盖文字。[导出记录](Checks/game-gallery.json)保留原图和缩放图各自的校验数据。四张图均通过 [macOS NSImage 解码检查](Checks/NSImage.txt)。

- **表面**　[材质清单](Runtime/manifest.json)更新原图集 57 层中的 29 层。R、G 存法线 X、Y，B 存粗糙度，A 保留原有环境遮蔽。每层 1024 × 1024，首行为游戏的 V = 0。原固有色和其余 28 层未变动。游戏副本另将搪瓷车牌加入第 58 层。人物的反射与粗糙度还受游戏着色器中的专用参数约束。
- **天空**　[古今同穹](Skydome/西岸天光%20·%20古今同穹.blend)中的第 1、2、3 帧分别对应[日光](Studies/West0.png)、[日落](Studies/West1.png)和[夜航](Studies/West2.png)。实时版按原布局读取 4096 × 1024 的半浮点线性上半球，地平线在首行。环境图不画太阳盘、月亮或星点，由引擎单独叠加。离线静帧对高亮环境进行压缩，再与独立主灯叠加。
- **场景**　[灯影与纸莎草](Skydome/灯影与纸莎草%20·%20材质道具.blend)内有古今两组物件。现代以 {assets['district']['modern']['added_triangles']:,} 个三角形补灯具、树冠和花枝，古代以 {assets['district']['old']['added_triangles']:,} 个三角形补绑缆和纸莎草。每个时代增加 6 个批次，花叶保留风动权重。原顶点、索引、材质和物件编号保持原顺序，新增批次位于原数组尾部。没有写入原始碰撞、导航或动作文件。
- **游戏拍照**　[NileSurface.py](Runtime/NileSurface.py) 给 Cycles 中的投影纹理和模型 UV 纹理分别建立法线与粗糙度连接。真实设备上的随手拍照取决于拍照位置、在场物件与时间。这里的四个工程是单独布光的定格作品。

[资源文件增量](Checks/asset-size.json)按未压缩打包前的文件长度计算。原有 57 层和三份天光的字节数保持不变，新增车牌的固有色与表面数据合计增加 {extra_atlas/(2**20):.0f} MiB，两时代的补景顶点、索引和描述文件合计增加 {extra_geo/(2**20):.2f} MiB，四张相册 JPEG 合计 {gallery_bytes/(2**20):.2f} MiB。这里统计的是文件大小，运行时显存和帧率需要分别测量。

## 使用可编辑文件

用 Blender 5.3.1 打开上表任何工程即可检查物体、灯光和材质。纹理都已打包，移动工程无需重新寻找原图。按数字小键盘 0 进入相机视图，F12 可重渲。输出路径默认指向同级的 `Frames` 文件夹，手工另存时可选择新路径。

[西岸与开罗 · 29 组材质](PBR/西岸与开罗%20·%2029%20组材质.blend)含 29 个已标记的 Blender 材质资产和 58 张内嵌图像。用“文件 → 追加”选中该工程的 Material 目录，即可按中文名或图层编号取用。样片台展示 21 种环境材质，资产浏览器的缩略图也取自同一次 Cycles 样片渲染。编号 42、43、46 至 51 的 8 种角色材质需要对应人物的原始 UV。

`PBR` 还提供每层的两张线性数据 PNG。带 `_Normal` 的文件将 Z 分量从原始 XY 重建，带 `_ORM` 的文件按 R 遮蔽、G 粗糙度、B 金属度排列。本项目金属度来自材质参数，ORM 的蓝通道填零。用其他引擎导入时关闭 sRGB，并保留原游戏的 UV 行序。

## 如何复核

[交付画面校验](Checks/output.json)记录每张图的 PNG 数据块校验、完整解码、亮度分布和文件散列。[源文件与预览](Checks/preflight.json)记录对照用原工程与小样。[资源副本校验](Checks/copy-assets.json)验证游戏中的接收版本。[交互页测试](Checks/comparison.json)检查离线打开、横向拖动、缩放、键盘和三类视口。

四次正式渲染各自在新启动的 Blender 进程中重开已保存工程。相机对照 [原始机位](Reference/Cameras) 的最大位置误差为 {max_xyz:.3g} 米，方向向量差为 {max_axis:.3g}，水平视角误差为 {max_fov:.3g} 度。所有表面图层重开后逐字节比对成功，天空按半浮点容差检查。四个工程均没有缺图或外部库依赖，合成器使用三维渲染层，参考截图仅在网页中显示。

[机位投影校准](Checks/projection.json)读取 UE 5.9 的 TwoStars 地图制作参数和四份工程中的真实相机。按 16∶9 画幅在 0.75 米到 200 米之间投影 {projection['total_test_points']} 个网格点，4K 视口下最大计算偏差为 {projection['max_pixel_error']:.6f} 像素。这个数值衡量镜头参数的一致性。角色动作、景深、光照、抗锯齿和非 16∶9 的窗口会影响实际图像。

[重建与验证命令](Tools/使用说明.md)覆盖原素材重建、独立重开、单镜头低采样检查和图集副本更新。只看成图或编辑现有工程时可以跳过重建。
"""
(A/'场景与渲染.md').write_text(summary)
folders=['Frames','Preview','Scenes','PBR','Runtime','Skydome','Reference','Tools']
extra=['场景与渲染.md','四景对照.html','Checks/output.json','Checks/preflight.json','Checks/copy-assets.json','Checks/comparison.json','Checks/library.json','Checks/district.json','Checks/skydome.json']
files=[f for top in folders for f in (A/top).rglob('*') if f.is_file() and not f.name.startswith('.') and '__pycache__' not in f.parts]
files += [A/p for p in extra]+[A/'Studies'/('West%d.png'%j) for j in range(3)]
files += [A/'Checks/game-gallery.json',A/'Checks/NSImage.txt',A/'Checks/projection.json',A/'Checks/asset-size.json']
for k in data:files += [A/'Checks'/(k+'-'+stage+'.json') for stage in ('render','verify','build','output','gallery')]
assert all(f.is_file() for f in files)
(A/'Checks/成品校验.sha256').write_text(''.join(filehash(f)+'  '+str(f.relative_to(A))+'\n' for f in sorted(set(files))))
print('Verified',len(set(files)),'artifacts, render duration',total)

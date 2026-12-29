"""Write a Chinese report from trace summaries. No guessed display or transfer numbers."""
from edition_data import *
from readers import publish as reader

def report():
    groups=gather()
    core=groups[:2];game=merge(core)
    displays=presented(groups)
    compare=baseline();photos=photo_section()
    config=load(R/'package-Delivery/integrity.json')
    before=compare['before']['overall'];after=compare['after']['overall'];per=compare['percent']
    checkpoint=load(R/'pictures/screens.json')
    api=load(ROOT/'Bridge/Reports/verification.json')
    keep=load(R/'preservation.json')
    assert keep['intact'] and config['ok']
    assert api['story']['campaigns']==12 and api['rides']['blocked']==0
    text=[]
    def para(t):text.append(t.strip()+'\n')
    def table(header,rows,nums):
        def line(a):return '| '+' | '.join(map(str,a))+' |'
        para('\n'.join([line(header),line(['---:'if i in nums else '---'for i in range(len(header))])]+[line(vals) for vals in rows]))
    def short(a,d=2):return f"{a:.{d}f}"
    def delta(a,b):
        change=(b/a-1)*100
        return f"{'减少' if change<0 else '增加'} {abs(change):.1f}%"
    app=config['application'];nbytes=app['bytes']/10**9
    p=performance(core,compare,displays)
    para('# 尼罗河回声 · 实机测试')
    para('[返回导览](从这里开始.html)　[操作与拍照](使用说明.md)　[观看实机漫游](实机漫游.mp4)')
    para(f"""本机为 Apple M2 Max，30 核 GPU、32 GB 统一内存，macOS 26.4.1。测试对象为本地签名的 Apple 芯片 Mac 版 {app['version']}，应用大小约 {nbytes:.2f} GB。使用 UE 5.9.0 和 Blender 5.3.1。""")
    para(f"""**画面绘制节省了多少时间**　相同 1080p 镜头下，原试玩场景平均用时 {before['gpu_mean']:.2f} ms，新版 {after['gpu_mean']:.2f} ms，下降 {-per['gpu_mean']:.1f}%。这一项比较场景 GPU 成本，不能直接换算成窗口的 FPS 增幅。""")
    para(f"""**UE 最终画面提交速率**　默认精细档，1920 × 1080 窗口，12 段动作各测 3 轮。排除每段首秒后，UE 最终合成平均每秒有效提交 {game['rate']:.2f} 帧。把换景首秒也计入后为 {game['continuous']:.2f} 帧。三维场景在稳定段有 {game['full']:.1f}% 的帧保持 1920 像素宽。""")
    para('> **屏幕实际呈现**　'+p['visible'])
    if any(row.name=='release-soakextra'for row in groups):
        worst=next(x for x in groups if x.name=='release-soakextra').continuous['ue']['total']
        para(f"**仍有偶发停顿**　交付版 7.2 分钟离屏测试计入换景后每秒提交 {worst['rate']:.2f} 帧，最长一次间隔 {worst['max']/1000:.2f} 秒。可查看[异常位置与原路线复跑](#夜间驾驶的长间隔)。")
    review=load(R/'recovery-audit.json')
    identity=review['initial']['application']['uuid'][:8]
    para(f"**测试版本**　长测后修正了内存压力解除时的资源恢复。首轮整合版与交付版都是 4.0.0，程序标识开头分别为 {identity} 和 {app['uuid'][:8]}。两版的 774 份运行资源、关卡与着色器一致。以下画质、三轮操作、切换对照、拍照、影片和长测取自首轮整合版。交付版的复核单列，屏幕数据标明了来源。[查看构建和连续运行记录](数据/连续运行.csv)")
    para('## 画质和帧率怎么选')
    para('日常游玩建议先用默认的「精细 · 60 FPS」。在同一台 Mac 上同时进行长时间 GPU 渲染时，可以切换到轻量，或把 Blender 的拍照设备改回 CPU。想拍一张干净的游戏画面，用超清档配合 O 和 F10。需要能重新布光的工程，用 M 键并选择同时保存工程。')
    para('下表用基础六段路线比较画质和帧率上限。窗口均为 1920 × 1080。精细 60 测了三轮，其余组合各一轮。UI 和场景在最终合成前分开绘制，降低内部宽度时保留文字清晰度。')
    rows=[]
    for label,run in [('精细 · 60',groups[0]),('超清 · 60',groups[2]),('轻量 · 60',groups[3]),('精细 · 40',groups[4]),('精细 · 30',groups[5])]:
        stat=run.ue['overall']; scene=run.gpu['overall']
        rows.append([label,'、'.join(str(x)for x in sorted(map(int,stat['widths']))),short(stat['unique_per_s']),short(stat['submit_p95']),short(scene['gpu_p95']),run.continuous['skipped']['steady']])
    table(['组合','实际内部宽度','提交帧/秒','提交间隔 P95','GPU P95','跳过更新'],rows,{2,3,4,5})
    para('表中时间均为毫秒。提交间隔越稳定，操作时越少出现忽快忽慢的感觉。P95 表示 95% 的样本小于或等于这个值。GPU P95 指场景与界面命令缓冲区的绘制用时，提交间隔还会受引擎调度影响。跳过更新只计稳定段内没有生成新场景画面的尝试。')
    para('### 大窗口与笔记本比例')
    para('用同一款正式应用另跑六次基础路线。每次连续移动 54 秒，统计各动作后 8 秒。窗口为 UE 最终输出，合成尺寸是三维画面和界面合并的分辨率。最后一列只在系统给出完整显示回调时填写。')
    rows=[]
    for test in resolution_runs():
        preset='精细'if test['preset']==1 else '超清'
        rows.append([test['target'],test['output'],preset+' · '+str(test['limit']),
            short(test['ue_rate']),short(test['ue_p95_ms']),short(test['scene_cost_p95_ms']),
            test['steady_skips'],short(test['display_rate'])if test['display_rate']else '—'])
    table(['窗口','合成尺寸','画质与目标','UE 提交/秒','间隔 P95','GPU P95','跳过更新','实际 FPS'],rows,set(range(3,8)))
    para('在 2560 × 1440 的窗口，精细档先合成 1920 × 1080 再放大，超清档直接按 2560 × 1440 绘制。三维场景实际用过的每档尺寸和帧数见 [窗口与运动](数据/窗口与运动.csv)。')
    motion=resolution_runs()
    cost=motion[3];saving=motion[4]
    if cost['steady_skips']>saving['steady_skips']:
        para(f"在这台 Mac 上，1440p 超清 60 档的均值接近目标，但仍有 {cost['steady_skips']} 次稳定段更新被跳过。降到 40 档后为 {saving['steady_skips']} 次。想保持 60 档时建议使用精细。更看重 1440p 原生细节且屏幕支持 120 Hz 时，可以选超清 40。")
    para('## 十二段实机操作')
    para('从独立测试存档启动正式应用。每组 6 段，每段 9 秒，连续重复 3 轮。统计每段后 8 秒，合计 288 秒的计划采样时间。每段计算真实帧间隔，不跨镜头拼接。下面同时给出场景完成和 UE 最终合成两个阶段的数据。')
    rows=[]
    for run in core:
        for g,v in zip(run.gpu['scenes'],run.ue['scenes']):
            rows.append([v['label'],short(v['unique_per_s']),short(v['submit_p95']),short(g['fps']),short(g['gpu_p95']),short(v['full'],1)+'%',min(map(int,v['widths']))])
    table(['动作','UE 提交/秒','间隔 P95','场景完成/秒','GPU P95','全宽比例','最低宽度'],rows,set(range(1,7)))
    para(f"两组共记录 {game['attempts']:,} 次稳定段场景更新尝试。其中 {game['steady']:,} 次因没有空闲画面而跳过。提交速率对同一张画面去重，按间隔总数除以所有段的有效时长计算。")
    para('### 不去掉换景首秒会怎样')
    rows=[]
    for label,run in zip(['街道与河面','骑乘与近景'],core):
        c=run.continuous;t=c['ue']['total']
        rows.append([label,short(t['rate']),short(t['low1_per_s']),short(t['p95']),short(t['max']),t['over50'],c['skipped']['entry'],c['skipped']['steady']])
    table(['分组','提交帧/秒','提交 1% 低帧','间隔 P95','最长间隔','超过 50 ms','换景首秒跳过','稳定段跳过'],rows,set(range(1,8)))
    para('这里的 1% 低帧取全程最慢的 1% 有效间隔，数量向上取整，用 1000 除以其平均毫秒数。用于比较相同条件下的卡顿程度。表内按 UE 提交时刻计算。稳定段、全程与有效显示记录见 [慢帧](数据/慢帧.csv)。')
    para('连续统计保留切换时代、载具和光线的成本，只排除路线前 1.25 秒的初始准备。跨场景时有额外的资源和阴影更新。偶发的长间隔与稳定段的平均数需要一起看。')
    para('### 哪些地方容易卡顿')
    rows=[]
    for run,part in zip(('三轮','长测'),arrivals()['summary'].values()):
        for name,kind in [('跨时代','crossing'),('同一时代','within')]:
            s=part[kind]
            rows.append([run,name,s['count'],short(s['median']),short(s['p95']),short(s['worst']),s['over50']])
    table(['测试','切换类型','次数','峰值中位数','峰值 P95','最长间隔','超过 50 ms'],rows,set(range(2,7)))
    para('每次取切换后第一秒内最长的 UE 有效提交间隔，单位为毫秒。上表按这些峰值统计，最后一列按切换次数计数。[切换明细](数据/切换明细.csv) 还列出对应场景的 GPU 用时。测试路线会依次跳转到相距很远的位置，实际剧情里切换的频率会不同。')
    end=arrivals()['traces'][2:]
    late=[(c['peak'],c['label'],c['route']+1,q['name'])for q in end for c in q['cuts']]
    peak,label,idx,source=max(late)
    slow=sum(len(t['over50']) for t in end)
    near=sum(g['age']<1 for t in end for g in t['over50'])
    slow_text=(f"18 分钟长测中，超过 50 ms 的 {slow} 个间隔有 {near} 个出现在切换后第一秒。"
               if slow else "18 分钟长测中，没有超过 50 ms 的有效提交间隔。")
    para(slow_text+f"换景首秒内最慢的一次为 {peak:.2f} ms，出现在 {source} 第 {idx} 段进入「{label}」时。")
    change=load(R/'crossing/comparison.json')
    off=change['0'];on=change['default']
    assert len(off['trials'])==len(on['trials'])==2 and on['transitions']==off['transitions']==22
    assert all(set(a)=={1536} for a in on['entryWidths'].values())
    para('### 提前准备两岸的资源')
    para('两岸的几何、动画和光照资源合计约 3.28 GiB。系统允许时，游戏在加载时请求 Metal 预先准备这些资源，并在场景绘制命令中一并声明。内部画幅变化时，最多保留两组可复用的渲染目标，重新开始累积画面，避免上一机位的图像残留。')
    para('这项优化会核对设备能力、已分配内存和可用图形预算。本机实现要求 macOS 15 或更新版本、支持对应 Metal 功能、统一内存至少 24 GiB。失去焦点或使用 Blender 拍摄时释放预载请求与备用画面。收到内存压力警告后先用常规路径。交付版在系统恢复正常且预算允许后，可以再次启用预载。其他内存配置尚未实机测试。')
    para('在同一个正式应用中，按关、开、开、关的顺序，分别测基础路线与扩展路线。只切换资源准备与渲染目标复用。每次都以新进程启动，基础路线每段 3 秒、重复 6 轮，扩展路线每段 9 秒、重复 4 轮。下表只取切换时代的那部分。')
    rows=[]
    for label,suite in zip(('基础','扩展'),resource_trials()):
        for key,name in [('without','关'),('with','开')]:
            record=suite['summary'][key]
            c=record['crossing']
            rows.append([label,name,c['count'],short(c['mean']),short(c['p95']),short(c['worst']),c['over50'],short(record['peak_memory_mib']/1024)])
    table(['路线','预载与复用','跨时代次数','平均峰值','峰值 P95','最差一次','超过 50 ms','峰值内存'],rows,set(range(2,8)))
    old,new=resource_chart()[0]
    para(f"两条路线合计，开关两组各有 {old['count']} 次跨时代切换。峰值间隔的 P95 从 {old['p95']:.2f} ms 降到 {new['p95']:.2f} ms。最长间隔超过 50 ms 的切换由 {old['over50']} 次减少到 {new['over50']} 次。这个结果汇总了每次切换的原始峰值。[查看分组图](从这里开始.html#arrivals)")
    para('时间单位为毫秒，峰值内存为进程在这一组测试中的最高采样值，单位为 GiB。[跨时代对照](数据/跨时代对照.csv) 逐次列出提交间隔与首张画面的 GPU 耗时。这里的比较只说明本机这两组路线的表现。')
    pixels=load(R/'era-reuse/pixels.json')
    assert pixels['fallbacks'] and pixels['frames']==12 and pixels['reused']>=9 and pixels['max']<=2
    para('### 交付版的图像核对')
    para(f"取 12 个机位与画幅组合，在同一台 Mac 上离屏绘制。预热后对关闭预载、重复关闭、开启、警告后重新开启四种情况各绘制五遍。深度和表面属性共做了 {pixels['geometry_matches']} 次逐字节比对，全部相同。每种情况取各通道五次绘制的中位数后，再与第一组逐个比较。")
    rows=[]
    for label,values,median,peak in zip(['关闭','重复关闭','开启','恢复后开启'],pixels['individual'],[0,pixels['repeat_difference'],pixels['different'],pixels['resumed_different']],[0,pixels['repeat_max'],pixels['max'],pixels['resumed_peak']]):
        rows.append([label,f"{values['different']:,}",values['above2'],values['peak'],f"{median:,}",peak])
    table(['预载状态','单次结果差异合计','相差超过两级','单次最大差','中位图差异数','中位图最大差'],rows,set(range(1,6)))
    para(f"每组单次结果合计 {pixels['individual'][0]['channels']:,} 个通道值，中位图有 {pixels['channels']:,} 个通道值，范围均为 0 至 255。部分单次绘制有零星差异，关闭复用后重复绘制也能观察到。首遍冷启动数据在 [汇总数据](数据/本机记录.json) 的 reused_pixels 中单列。")
    para('### 过渡时的内部画幅')
    para('额外做一次快速换景对照。使用同一份正式包，把每段操作压缩到 3 秒，按关闭、开启、开启、关闭的顺序运行。每次 36 段，每种设置实际跨时代 22 次。只切换预先调整内部分辨率这一项，常规负载调节一直开启。')
    rows=[]
    for label,stat in [('关闭',off),('开启',on)]:
        rows.append([label,short(stat['mean_city_gap_ms']),short(stat['mean_dock_gap_ms']),short(stat['mean_peak_ms']),short(stat['max_gap']),stat['skipped_entry'],short(stat['full_pct_steady'],1)+'%'])
    table(['过渡调节','回开罗','到码头','平均峰值','最差一次','首秒跳过','稳定段全宽'],rows,set(range(1,7)))
    para('时间单位为 ms。每次跨时代取首秒内最长的有效提交间隔，再按方向或全部次数求均值。最差一次保留单次最大值。首秒跳过统计全部 72 段的进入阶段。连续场景中仍会有短暂的换景停顿，表中的数字不代表任意单次换景都能缩短。')
    para('精细 60 档下，进入开罗的前 14 张场景画面上限为 1536 像素宽，进入西岸的前 6 张上限为 1664。此后回到常规调节。这个过程不改变文字尺寸，也不作用于人像、超清或 30、40 档。')
    para('### 显示器记录')
    if displays:
        para('实测系统对当前窗口提供的 CAMetalDrawable.presentedTime。仅使用正时间戳，合并同一时刻的回调，并对重复画面编号去重。要求每个片段内的有效时间跨度至少覆盖预定采样跨度的 95.5%。')
        rows=[]
        for run in displays:
            for g in run.screen['scenes']:
                rows.append([g['label'],short(g['unique_fps']),short(g['low1_per_s']),short(g['unique_p95']),short(g['unique_p99']),g['zero'],g['duplicates']])
        table(['动作','实际显示 FPS','显示 1% 低帧','去重间隔 P95','去重间隔 P99','零时间戳','重复画面'],rows,set(range(1,7)))
        para('显示复核使用 '+'、'.join('‘'+a.name+'’' for a in displays)+'。系统未给出正时间戳的回调不算显示帧。空段未经插值或补帧。')
        for run in displays:
            route=run.screen['overall'];cont=run.continuous['screen']['total']
            para(f"{run.name} 来自{run.build}。去掉每段首秒后，显示间隔 P99 为 {route['unique_p99']:.2f} ms，1% 低帧为 {route['low1_per_s']:.2f} 帧/秒，内部全宽画面占 {route['full']:.1f}%。保留换景首秒后为 {cont['rate']:.2f} FPS，最长间隔 {cont['max']:.2f} ms。这个平均数不表示每帧都在 16.67 毫秒内完成。")
        initial_record=next(x for x in groups if x.name=='visible-single')
        partial=next(x for x in groups if x.name=='visible-singleextra')
        assert initial_record.screen and not partial.screen
        missing=[int(k)+1 for k,seg in partial.coverage['segments'].items()if not seg['timestamps']]
        assert missing==[5,6]
        if initial_record not in displays:
            para(f"首轮整合版的基础路线曾另测一轮，六段平均实际显示 {initial_record.screen['overall']['unique_fps']:.2f} FPS，计入换景后 {initial_record.continuous['screen']['total']['rate']:.2f} FPS。")
        para('首轮整合版的扩展路线 visible-singleextra 中，第五、六段没有有效显示时间，整组未计入屏幕均值。')
        old=before_display()
        standard=next((a.screen for a in displays if a.ue['scenes'][0]['name']=='street'),None)
        if old and standard:
            para('### 原试玩窗口复测')
            para('用原应用内置的测试与本版的基础路线做同机比较。原应用只保存正值显示时间，没有画面编号。为保持口径一致，下表两边均按不同的显示时刻计数。两次测量分开进行，窗口合成方式和动态像素选择均有差异。固定像素的场景 GPU 对照另列。')
            rows=[]
            for a,b in zip(old['scenes']+[old['overall']],standard['scenes']+[standard['overall']]):
                assert a.get('name')==b.get('name')
                rows.append([a.get('label','合计'),short(a['fps']),short(b['fps']),short(a['p95']),short(b['p95']),short(a['full'],1)+'%',short(b['full'],1)+'%'])
            table(['动作','原显示/秒','新显示/秒','原间隔 P95','新间隔 P95','原全宽','新全宽'],rows,set(range(1,7)))
    else:
        para('锁屏期间，系统没有给出足够的正值 CAMetalDrawable.presentedTime。无效时间戳不能解释为看见了 0 帧，也不能用游戏循环、GPU 完成信号或导出视频的帧率替代。数据表中的显示列留空。')
    path=load(R/'quay-sweep/summary.json')
    quay=path['reference']
    assert quay['pier']==362 and quay['hz']==60 and len(path['tracks'])==28
    assert all(t['after']['sudden_25cm']==0 for t in path['tracks'])
    para('## 栈桥转身时的镜头')
    para(f"""[查看同步慢放](从这里开始.html#dock-test)　[直接打开对照片段](画面/栈桥环视.mp4)

初测时，人物行走用的导航网格也阻挡了高处的镜头。转过码头的一根低桩，视点会突然向前。新版检查了栈桥网格和周围场景的三角形高度，只在确认上方没有静态布景的 {path['post_geometry']['eligible']} 个网格内，允许高度超过 2.8 米的视线通过。人物和船只的碰撞规则保持原样。

从旧码头的默认位置原地转身，按每秒 60 步重放同一路线。相邻两步的最大视点位移从 {quay['before']['maximum_m']:.2f} 米减到 {quay['after']['maximum_m']*100:.2f} 厘米。这个数字衡量镜头路径连续性，帧率需单独测量。""")
    para(f"同样的操作在七处栈桥按 30、40、60、120 四种模拟频率验证，前后共记录 {path['total_samples']:,} 个相机位置。在这些原地环视样本中，修正后没有相邻两步位移超过 25 厘米的情况。未穷举任意鼠标速度和场地。")
    para('## 长时间连续运行')
    para('在精细 60 档连续重复整组动作。两组分别在单独进程内完成，中途不重启。内存通过 UE 每秒读取本进程的物理内存用量。Apple 芯片采用统一内存，无法把这些数等同于独立显存，也不能将图形分配量与进程用量相加。')
    rows=[]
    for label,r in zip(['街道与河面','骑乘与近景'],groups[6:8]):
        mem=r.session['memory'];loops=r.ue['loops']
        assert len(mem['loop_medians_mib'])==len(loops)
        m=mem['loop_medians_mib'];lo=min(q['unique_per_s']for q in loops)
        rows.append([label,len(loops),short(r.continuous['ue']['total']['seconds']/60,1),short(r.ue['overall']['unique_per_s']),
           short(lo),short(m[0]/1024),short(m[-1]/1024),short(mem['peak_ue_mib']/1024)])
    table(['分组','轮次','分钟','提交/秒','最慢一轮','首轮内存','末轮内存','进程峰值'],rows,set(range(1,8)))
    para('首轮与末轮均取对应一轮的内存中位数，单位为 GiB。提交速率按各段后 8 秒计算。长测覆盖不断换景和移动，无法据此保证所有地图、所有存档以及任意长时间运行的表现。')
    long=merge(groups[6:8])
    para(f"长测稳定段共有 {long['samples']:,} 次合成记录，其中 {long['full']:.1f}% 的三维场景保持 1920 像素宽，另有 {long['steady']:,} 次场景更新因没有空闲画面而跳过。")
    whole=[h.continuous['ue']['total'] for h in groups[6:8]]
    para(f"两组共约 {sum(h['seconds'] for h in whole)/60:.1f} 分钟。去掉每段首秒，UE 每秒有效提交 {long['rate']:.2f} 帧。计入切换后为 {long['continuous']:.2f} 帧，超过 50 ms 共 {sum(h['over50']for h in whole)} 次，最长 {max(h['max']for h in whole):.2f} ms。长测进程在内存里积累逐帧记录，退出时统一写盘。这部分缓存不在普通游玩时启用。")
    if any(row.name=='endurance-hour' for row in groups):
        hour=load(R/'endurance-hour/quarters.json')
        overall=hour['overall']
        assert hour['route_seconds']==15 and abs(overall['seconds']-3600)<.5
        timing=hour['timing']
        para('### 单次启动累计运行一小时')
        if timing.get('event')=='system_sleep':
            pause=(timing['wake_after_launch_s']-timing['sleep_after_launch_s'])/60
            para(f"> **本轮包含休眠与唤醒**　从启动到退出约 {timing['wall_seconds']/60:.1f} 分钟。约第 {timing['sleep_after_launch_s']/60:.1f} 分钟电脑休眠，约 {pause:.1f} 分钟后恢复。下表显示游戏时钟，第三行跨过休眠。前两行在休眠前，最后一行在唤醒后。这里保留了恢复时的波动，不能据此判断持续一小时满载的表现。")
        elif timing['interrupted']:
            para('实际经过的时间比游戏时钟长，测试可能存在中断。下表列出游戏时钟上的四段记录。')
        para('另开一次正式应用，在 1920 × 1080 精细 60 档跑完 40 轮扩展路线。每轮依次经历夜间驾驶舱、沙地骑行、运河马车、店内环视、吉萨近景和夕照转桨。每段延长到 15 秒，因此移动距离和停止位置可能与九秒路线不同。排除开始计时前的 1.25 秒准备时间，保留全部换景间隔。')
        rows=[]
        for j,h in enumerate(hour['periods']):
            rows.append([f"{j*15} 至 {(j+1)*15} 分",short(h['rate']),short(h['low1']),short(h['p95_ms']),short(h['worst_ms']),short(h['full'],1)+'%',short(h['process_mib']/1024),short(h['metal_mib']/1024)])
        table(['运行时段','提交帧/秒','1% 低帧','间隔 P95','最长间隔','全宽帧','进程内存','Metal 分配'],rows,set(range(1,8)))
        para(f"一小时核实 {overall['intervals']:,} 个有效提交间隔，平均每秒提交 {overall['rate']:.2f} 帧，1% 低帧为 {overall['low1']:.2f}。最长间隔 {overall['worst_ms']:.2f} ms，超过 50 ms 共 {overall['over50']} 次。全宽帧占 {overall['full']:.1f}%，包含换景时暂时缩小内部画面的帧。")
        para('间隔单位为毫秒，内存和 Metal 分配量均按时段中位数列出，单位为 GiB。两项有重叠，不能相加。所有数字都按完成核验的 UE 提交统计，跨时段间隔计入后一个时段。[查看每轮数据](数据/一小时逐轮.csv)')
    pressure=review['pressure']
    para('## 交付版的恢复与复测')
    para('首轮长测在唤醒后出现过较长的跨时代停顿。原来的内存警告处理只会释放预载，直到退出程序都不会恢复。测试没有记录当时系统发出的每一次压力通知，无法确认唤醒后的停顿都由此引起。')
    para('交付版在收到警告或严重压力通知时释放资源预载与备用画幅。系统明确恢复正常至少 30 秒，游戏在前台且没有进行拍照时，才重新检查当前分配量与设备建议预算。条件不足就继续等待。')
    para(f"在独立测试进程内注入警告和恢复信号，实际绘制 {pressure['frames']:,} 帧，跨时代 {pressure['crossings']} 次。警告期间备用画幅全部释放。收到正常信号 {pressure['wait_s']:.2f} 秒后重新请求预载，随后有 {pressure['using_cache_again']:,} 帧检测到备用画幅。这个测试使用实际经过的时间，没有使系统耗尽内存，也没有再次合盖。")
    para(f"按每三秒一次在驾驶与骑马间交替切换。取前十次和后十次，各含五次进入现代和五次进入古代。切换首帧从发起动作到 GPU 绘制完成的耗时中位数，在预载暂停期间为 {pressure['median_before_ms']:.2f} ms，恢复后为 {pressure['median_after_ms']:.2f} ms。这里使用独立的 Metal 渲染测试，每帧等待 GPU 完成，不能直接与上文 UE 的提交间隔比较。22 个样本保存在汇总数据的 recovery.pressure 中。")
    para(f"最终签名应用另用离屏模式重跑 {review['count']} 个画面检查点，并验证五种输出设置。对照两版时复核了 {review['checked_sources']} 份运行源码与配置，只有资源预载的处理文件发生变化。")
    images=review['images']
    para(f"对照首轮整合版和交付版的开罗街道、渡口、集市人物与夜街四张 UE 最终画面。相机位置、朝向、视场角和内部尺寸相同。以原始的 1920 × 1080 画面比较 {sum(i['channels']for i in images):,} 个 RGB 通道值，有 {sum(i['different']for i in images):,} 个数值存在差异，最大相差 {max(i['maximum']for i in images)} 级。这里比较整张合成图，前文的中位图比较只取场景渲染器的输出。")
    pair=[x for x in groups if x.name in ['release-single','release-singleextra']]
    assert len(pair)==2 and all(len(x.ue['segments'])==6 for x in pair)
    rows=[]
    for item,title in zip(pair,['街道与河面','骑乘与近景']):
        u=item.ue['overall'];ct=item.continuous['ue']['total']
        covered=sum(v['visible']>=.955*v['trial'] and v['timestamps']>1 for v in item.coverage['segments'].values())
        rows.append([title,'离屏' if item.offscreen else '窗口',short(u['unique_per_s']),short(ct['rate']),short(ct['max']),short(u['full'],1)+'%',str(covered)+'/6',short(item.screen['overall']['unique_fps'])if item.screen else '—'])
    table(['交付版复测','输出','提交/秒','含换景提交/秒','最长间隔 ms','稳定段全宽','显示覆盖','实际 FPS'],rows,set(range(2,8)))
    model=merge(pair)
    para(f"交付版在精细 60 档各跑一轮，12 段操作的稳定段提交速率为 {model['rate']:.2f} 帧/秒，计入换景后为 {model['continuous']:.2f} 帧/秒。显示覆盖表示收到足够有效时间戳的片段数。只有六段均通过才列该组实际 FPS。")
    for run in (x for x in groups if x.name in ['release-hour','release-soakextra']):
        t=run.continuous['ue']['total']
        assert run.offscreen and not run.screen
        para(f"另在交付版用 UE 离屏重复 {len(run.ue['loops'])} 轮扩展路线，按游戏计时共 {t['seconds']/60:.1f} 分钟。计入切换后 UE 每秒提交 {t['rate']:.2f} 帧，间隔 P95 为 {t['p95']:.2f} ms，最长 {t['max']:.2f} ms，超过 50 ms 的间隔有 {t['over50']} 个。离屏记录不包含显示器刷新。")
        if run.name=='release-soakextra':
            monitor=load(R/'release-soakextra/quarters.json')
            parts=monitor['loops']
            para(f"首轮与末轮的进程内存中位数为 {parts[0]['process_mib']/1024:.2f} 和 {parts[-1]['process_mib']/1024:.2f} GiB。全程共 {monitor['overall']['intervals']:,} 个提交间隔，内部全宽占 {monitor['overall']['full']:.1f}%，1% 低帧为 {monitor['overall']['low1']:.2f} 帧/秒。[交付版八轮记录](数据/交付版逐轮.csv)")
            if monitor['timing']['interrupted']:
                para(f"该次启动到退出实际经过 {monitor['timing']['wall_seconds']/60:.1f} 分钟。实耗时间比游戏时钟长，记录可能包含系统暂停。")
        if run.name=='release-hour':
            note=load(R/'release-hour/quarters.json')
            para(f"这次从启动到退出实际经过 {note['timing']['wall_seconds']/60:.1f} 分钟。每 15 分钟的统计和 40 轮数据见汇总文件的 repeat_hour。")
    if any(x.name=='release-repeatextra'for x in groups):
        diagnostics=load(R/'pressure/replay.json')
        trial=diagnostics['trial'];again=diagnostics['replay']
        slow=trial['overall_max']
        assert slow['route']==6 and not slow['new_segment']
        end=load(R/'release-soakextra/quarters.json')['loops'][-2:]
        para('### 夜间驾驶的长间隔')
        para(f"八轮离屏测试的最大间隔是 {slow['ue_gap_ms']:.2f} ms，发生于第二轮夜间驾驶舱内，约在该段第 {slow['local_s']:.2f} 秒。前后两帧在同一场景。对应画面本身的场景 GPU 耗时为 {slow['scene_gpu_ms']:.2f} ms，从它绘制完成到 UE 最终合成提交又经过 {slow['gpu_end_to_finish_submit_ms']:.2f} ms。现有记录无法进一步确认等待发生在哪个系统或引擎环节。")
        para(f"本轮未注入模拟信号，记录到 {trial['pressure_resumes']} 次系统内存压力恢复后重新请求预载。最后两轮最长提交间隔为 {max(r['worst_ms']for r in end):.2f} ms，超过 50 ms 的间隔有 {sum(r['over50']for r in end)} 个。压力通知没有逐条精确时间，无法由此断定早先长间隔的原因。")
        rows=[]
        for label,sample in [('八轮中的前两轮',trial),('重新启动后两轮',again)]:
            rows.append([label,short(sample['first_two_rate']),short(sample['first_two_max_ms']),sample['first_two_over50'],short(sample['same_window_max']['ue_gap_ms'])])
        table(['测试范围','提交/秒','最长间隔 ms','超过 50 ms','同一位置附近最长间隔 ms'],rows,set(range(1,5)))
        para('重新启动交付版，用相同精细档、画幅、路线和每秒内存采样重跑前两轮。最后一列取第七段原异常时刻前后各一秒。两次结果都保留，不能据此保证后续游玩没有长停顿。[查看超过 50 ms 的全部间隔](数据/长间隔排查.csv)')
        para('明细末列是 UE 提交时刻减去该场景 GPU 完成时刻。负值表示合成指令入队时，显卡仍在执行同一队列中较早提交的场景绘制。最终合成是否完成另由 GPU 栅栏或退出排空复核。')
    para('## 同机位渲染对照')
    para('比较工作区的「光影试玩 01」与本版实时场景模块。按原版、新版、新版、原版的顺序运行，降低温度和显卡频率变化带来的顺序偏差。固定精细档、1920 × 1080、相同的模拟时刻和相机轨迹，关闭动态像素调整。每版共 6480 个机位样本，位置与方向逐帧核对一致。去除每段首秒后，两边各统计 5760 帧。此项不包括 HUD、UE 最终合成和显示器。')
    rows=[]
    for name,k in [('场景 GPU 均值','gpu_mean'),('场景 GPU P95','gpu_p95'),('场景 GPU P99','gpu_p99'),('CPU 准备均值','cpu_mean'),('每帧绘制调用','draws'),('每帧三角形','triangles')]:
        num=lambda x:f'{x:,}' if isinstance(x,int)else f'{x:.3f} ms'
        rows.append([name,num(before[k]),num(after[k]),delta(before[k],after[k])])
    b=max(compare['before']['peakResidentMiB']);a=max(compare['after']['peakResidentMiB'])
    rows.append(['渲染测试进程峰值',f'{b:,.0f} MiB',f'{a:,.0f} MiB',delta(b,a)])
    table(['指标','原试玩','新版','变化'],rows,{1,2,3})
    rows=[]
    for old,new in zip(compare['before']['scenes'],compare['after']['scenes']):
        assert old['name']==new['name']
        rows.append([old['label'],short(old['gpu_mean']),short(new['gpu_mean']),delta(old['gpu_mean'],new['gpu_mean']),short(old['gpu_p95'],3),short(new['gpu_p95'],3)])
    table(['路线','原均值','新均值','均值变化','原 P95','新 P95'],rows,set(range(1,6)))
    night=next(i for i,x in enumerate(compare['before']['scenes'])if x['name']=='night')
    n1,n2=[compare[v]['scenes'][night]['gpu_p95'] for v in ['before','after']]
    faster=sum(x['gpu_mean']>y['gpu_mean'] for x,y in zip(compare['before']['scenes'],compare['after']['scenes']))
    para(f'以上路线时间单位为 ms。六段中有 {faster} 段的平均耗时下降。夜街转头的 P95 从 {n1:.3f} 到 {n2:.3f} ms，差 {n2-n1:+.3f} ms。超过 16.67 ms 的场景帧从 {before["exceed16"]} 个变为 {after["exceed16"]} 个。渲染测试进程不加载完整 UE 窗口，内存结果只适合同类测试之间比较。')
    first=baseline('measured')
    old=first['before']['overall'];new=first['after']['overall']
    prev_night=[first[k]['scenes'][night]['gpu_p95'] for k in ('before','after')]
    para(f"上表采用修复码头镜头后重新编译的对照程序。修复前还用同一轨迹独立跑过一次，场景 GPU 平均耗时从 {old['gpu_mean']:.2f} 变为 {new['gpu_mean']:.2f} ms，变化 {first['percent']['gpu_mean']:+.1f}%。早一轮夜街的 P95 从 {prev_night[0]:.3f} 变为 {prev_night[1]:.3f} ms。两轮结果分开保留在 [本机记录](数据/本机记录.json) 的 paired 和 previous_paired 中。")
    para('同机位对照仅比较绘制成本，为对齐视线使用原试玩的镜头路径。操作测试、对照片段的右半屏与交付版的游玩画面均使用修正后的路径。')
    para('### 主要改动')
    para("""- **街道与河面**　按相机和光源的可见范围筛选物件。缓存两级静态日照阴影，行人和交通工具单独更新。对水面倒影提前裁剪，保留船桨涟漪、船尾水迹、树木和远岸倒影。
- **车辆与人物**　近处车漆、窗玻璃和后视镜分别处理。制动灯随状态变化。四位旅人在两个时代分别保留服装、发丝和表演，增加可绕拍的人像模式。
- **画面与界面**　压缩适合使用 16 位索引的网格。复用不变的界面局部，动态提示仍跟随移动。UE 最终合成调整明暗、颜色和细节，避免对文字与相册做过度锐化。
- **帧率控制**　使用独立时间基准控制 30、40、60 档，结合最近 24 个 GPU 完成间隔和实际绘制时间决定何时调整内部像素。目标是控制动作中的波动，持续满负载仍可能低于目标。""")
    para('## Blender 与相机')
    art=load(ROOT/'Art/Checks/output.json')
    seconds=float(art['render_seconds'])
    para(f"四个固定机位使用 Blender 5.3.1 Cycles 离线渲染，均为 3840 × 2160、每通道 16 位 PNG。四张总渲染时间约 {seconds/60:.1f} 分钟。原片和可编辑场景保存在 Blender 文件夹内，另有一份 29 组环境材质库。")
    checks=reopened()
    para(f"在交付目录重新打开了 {checks['blender']['count']} 份 .blend 文件，逐一确认图片已内嵌、没有外部链接库。八个场景还复核了分辨率、采样、相机位置、视场角及输出的相对路径。[打开材质库](Blender/开罗与西岸-29组材质.blend)")
    rows=[]
    for section in ('street','river','hero','night'):
        x=art['frames'][section];name=Path(x['master']).stem
        rows.append([name[3:],f'[原片](Blender/{name}.png)',f'[工程](Blender/{name}.blend)',f'[实时](画面/实机/{section}.png)',f'[原试玩](画面/原试玩/{section}.png)'])
    table(['固定机位','4K 原图','可编辑文件','新版实机','旧版重采样'],rows,set())
    para('另从正式应用使用四次 M 键拍照，重新载入每份工程，核对镜头、光圈、内嵌贴图、灯具、位深和画质设置。以下耗时由游戏相机的 Blender 脚本记录，包含场景准备时间。取景窗口为 16∶9。更宽或更高的窗口会改变图片高度。')
    rows=[]
    for key in ['draft','car','river','portrait']:
        shot=photos[key];where='游戏相册/'+shot['folder'];label=shot['folder'][3:]
        rows.append([label,' × '.join(map(str,shot['dimensions'])),shot['samples'],'CPU'if shot['device']=='CPU'else'Metal',
            short(shot['render_s'],1),shot['packed'],f'[原片]({where}/原片.png) · [工程]({where}/Nile.blend)'])
    table(['游戏相机','尺寸','最高采样','设备','秒','内嵌图像','文件'],rows,{1,2,4,5})
    car,portrait=photos['car'],photos['portrait']
    para(f"""夜车工程包含 {car['native_fixtures']} 盏关卡补光和 {car['vehicle_spots']} 盏行车灯。人像工程保留 {portrait['hair_curves']:,} 条发丝曲线、镜头对焦与三盏摄影灯。近景虹膜和织纹跟随角色的原始网格，细分修改器保留可编辑控制点。典藏档约束最低自适应采样为 {portrait['min_samples']}，噪声阈值为 {portrait['threshold']:.3f}，最高反弹次数 {portrait['bounces']}。实际采样数量取决于画面和噪声。

M 键成片由 Blender 根据实时姿势和镜头重建。两者在光照、景深、玻璃折射和水波上会有差异。需要和游戏窗口一致的画面时请用 F10。""")
    para('### 拍照时还能继续玩吗')
    load_test=load(R/'printload/photo-cost.json')
    shots=load_test['trials']
    assert [s['device'] for s in shots]==['CPU','Metal','Metal','CPU']
    para(f"在正式应用中用 M 键从同一个夜间停车机位拍摄。窗口设为 1080p 精细 60 档，照片设为 2560 × 1440、最高 48 采样，并同时保存工程。依次用 CPU、Metal、Metal、CPU 出图，CPU 在本机使用 {shots[0]['threads']} 个渲染线程。四次拍摄的镜头位置和视角相同，游戏里的行人与车流继续活动，姿态略有变化。")
    rows=[]
    for device,entry in load_test['summary'].items():
        rows.append([device,short(entry['blender_seconds'],1),short(entry['rate']),short(entry['p95']),short(entry['low1']),short(entry['full'],1)+'%'])
    table(['渲染设备','平均出片秒数','UE 提交/秒','间隔 P95 毫秒','提交 1% 低帧','全宽帧'],rows,set(range(1,6)))
    para('要边拍边玩，建议保留默认的 CPU 后台渲染。急需出图时可以选 Metal，渲染期间显卡同时承担游戏和 Cycles 任务。')
    para('从拍照前检查点之后的第六个新画面计至渲染结束检查点，包含准备和写盘。各设备的两次测量合并所有有效间隔后计算速率。出片秒数单独读取 Blender 日志。测试时车辆停在原处，未测边开车边渲染的操作延迟或屏幕实际帧率。[逐次记录](数据/拍照期间.csv)')
    para('### 人像衣料细节')
    seams=load(R/'panel-check.json')
    assert portrait['garment_seams']>0
    para(f"放大人像后可以看到，衣片单独细分时会在肩缝处裂开。新版先缝合重合的控制点，再平滑衣料。四名现代角色各检查 {seams['garments']['modern'][0]['frames']} 个动作关键帧，共核对 {seams['summary']['key_pairs']:,} 对点位。这些点在原动作中位置一致，合并后没有产生退化三角形，也没有出现三个或更多面共用同一条边的情况。")
    proof=load(R/'seam-evidence.json')
    assert proof['camera_match'] and proof['region']==[2036,835,507,393]
    assert proof['images'][1]['sha256']==load(R/'album-media.json')['游戏相册/04-街头人像/原片.png']['sha256']
    para("""<figure class="seams">
<div><a href="画面/肩部细节/细分初测.png"><img width="507" height="393" loading="lazy" alt="初测时，背带右侧的肩缝出现黑色裂口" src="画面/肩部细节/细分初测.png"></a><strong>初测 · 肩缝分开</strong></div>
<div><a href="画面/肩部细节/衣片缝合.png"><img width="507" height="393" loading="lazy" alt="正式版衣片重新缝合，肩部保持连续" src="画面/肩部细节/衣片缝合.png"></a><strong>交付版 · 衣片缝合</strong></div>
<figcaption>同一份游戏相机参数和人物姿态，两次 4K 渲染的同一区域。点击查看 507 × 393 像素的局部原图。</figcaption>
</figure>""")
    para('## 玩法与交付检查')
    count=sum(r['checkpoints']for r in checkpoint.values())
    assert count==90
    cam=load(R/'plates/camera-match.json')
    assert len(cam)==4 and all(t['eye_delta_m']<.00001 and t['aim_delta']<.00001 for t in cam)
    w=load(R/'pictures-windows.json')
    assert len(w)==5 and w['wide']['scene']==[1920,1080] and w['fixed']['scene']==[2560,1440]
    para(f"""- **正式应用**　{len(checkpoint)} 组实机回归，共 {count} 个画面检查点。覆盖标题、选人、换装、影集、主线进入、自由探索、两份存档重读、驾驶、骑乘、船桨、灯光、变焦和截图。检查通过视口模拟输入执行，另外验证五种窗口与画质组合。
- **剧情和交互**　用共用玩法模块自动走完 {api['story']['campaigns']} 种主线组合，每种 {api['story']['stages_per_campaign']} 个阶段。另测 7 条支线、4 种结局组合、20 组道路、36 个室内、81 个影集地点和 366 张图片索引。未逐条手动通关，也未对每一个室内逐一测帧。
- **旧版保护**　原试玩应用 {keep['original']['files']} 个文件、原有 {keep['profile']['files']} 份设置或存档的修改时间均早于本轮工作。未读取原存档内容，未代替玩家做进度迁移。
- **文件一致性**　核对本机应用深度签名、可执行文件 UUID、{config['assets']['files']} 个游戏资源、{config['blender']['files']} 个美术文件与 {config['workshop']['files']} 个 UE 工作坊资产。""")
    para('### 引擎和编辑范围')
    para('运行入口为 UE 5.9 的 TwoStars 关卡。UE 管理窗口、输入、相机、15 盏可控补光和最终合成。原作的 C++ 玩法与 Metal 场景管线保留在同一进程中，通过 4 个共享纹理槽交给 UE。实时渲染没有整体迁到 Lumen、Nanite 或蓝图。')
    para('另有现代和古代两张 UE 原生工作坊地图，可以查看网格、材质和机位。101 件指定陈设支持位置回传，普通网格修改和碰撞调整不会自动写回运行版。原生工作坊、实时游戏与离线 Cycles 场景的用途和光影模型各不相同。')
    maps=checks['unreal']['maps']
    entry=maps['/Game/NileGame/Maps/TwoStars']
    para(f"在 UE 编辑器后台重新打开三张地图。入口关卡读到 {entry['lights']} 盏补光、{entry['cameras']} 台相机和玩家起点。现代与古代工作坊关卡分别读到 {maps['/Game/NileWorkshop/Maps/NileModern']['meshes']} 和 {maps['/Game/NileWorkshop/Maps/NileAncient']['meshes']} 个网格。")
    menu=load(R/'native-menu.json')
    assert menu['verified'] and sum(len(m['views'])for m in menu['maps'])==7
    assert all(len(m['lights'])==3 for m in menu['maps'])
    para('在独立的后台编辑器会话中还调用了工作坊的七个机位和日光、黄昏、月夜三种光照命令。核对了相机选择、现代人物姿势、天幕和太阳强度，以及狮身人面像正面机位的构图参数。检查直接调用菜单命令，未用鼠标逐项点击。')
    if (R/'footage-edit/check.json').is_file():
        video=load(R/'footage-edit/check.json');cut=load(R/'footage-edit/edit.json')
        assert video['decoded_frames']==cut['frames']==cut['unique_sources']
        para(f"""### 实机漫游

[打开影片](实机漫游.mp4)　{cut['duration']:.1f} 秒，1920 × 1080。全片 {len(cut['edits'])} 个镜头、{cut['frames']:,} 帧均从 UE 画面导出，固定模拟步长为 1/60 秒。音轨按游戏事件记录从原作音频素材混合。已解码全片并在 {video['source_comparisons']} 个位置比对原始渲染帧。影片没有用来测量运行速度。""")
    para('## 如何复核数据')
    para('[同机位对照](数据/同机位对照.csv)　[分段记录](数据/分段记录.csv)　[连续运行](数据/连续运行.csv)　[游戏拍照](数据/游戏拍照.csv)　[汇总数据](数据/本机记录.json)')
    trial=load(R/'runner-test.json')
    assert trial['ok'] and trial['isolated'] and trial['report_checked']
    para(f"游玩包内的「一键测帧.command」已独立跑完 {trial['scenes']} 段标准动作，并生成本机帧率网页。复测说明见 [使用说明](使用说明.md#在自己的-Mac-复测)。")
    para('测试全程静音，游戏存档隔离。移动路线和截图、影片导出、Blender 渲染分开执行。另在停车机位单测拍照时的负载。结果适用于本机、本版本和这些路线。没有在其他芯片、Windows 或 Intel Mac 上做同样的验收。')
    para("""1. **同镜头场景渲染**　用两版相同动作输入和相机轨迹，读取场景渲染的 Metal GPU 起止时间。GPU 可重叠执行多帧，因此不能由单帧 GPU 用时推算显示帧率。
2. **场景完成**　按 MTLCommandBuffer 的 GPUEndTime 计算每秒完成了多少张场景和界面画面，计时点在 UE 的最后一次合成之前。
3. **UE 最终绘制**　记录渲染线程的最终提交时间，再检查 GPU 栅栏或退出前的完整排空。栅栏证明绘制已完成，轮询时刻不充当精确 GPU 时间戳。同一场景编号在一个片段内只计一次。
4. **屏幕实际呈现**　只统计有效的系统显示时间戳。最后一次回调、帧率上限、游戏进度和显示器标称刷新率均不代替呈现数据。""")
    para('逐帧原始记录保留在本机原工作目录 NileUE59/Reports 下，可按表中组名查找。engine.csv 记录游戏循环，metal.csv 记录场景 GPU 时间，finish.csv 记录 UE 最终合成，present.csv 记录显示回调。游玩包提供汇总和分段数据。工程包内的 README.md 说明如何重建和复测。')
    (DEL/'实测报告.md').write_text('\n'.join(text))
    for name in ('使用说明','实测报告'): reader(name)
    print('Report length',sum(map(len,text)))
if __name__=='__main__':
    publish()
    report()

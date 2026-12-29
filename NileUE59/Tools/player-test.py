"""One local reproducibility check. No networking, player saves, or automatic startup."""
import sys,os,subprocess,json,tempfile,datetime,html,shlex,platform,plistlib,argparse
from pathlib import Path
HERE=Path(__file__).resolve().parent
APP=HERE.parent/'尼罗河回声.app'
def read(folder,name):
    return json.loads((folder/(name+'.json')).read_text())
def trace(folder):
    for module in ('gpu','finish','display-coverage','evaluate','session','transitions'):
        if module=='evaluate' and not read(folder,'coverage')['complete']:continue
        call=[sys.executable,'-B','-s','-E',str(HERE/(module+'.py')),str(folder)]
        with (folder/(module+'.txt')).open('w')as stream:
            proc=subprocess.run(call,cwd=HERE,stdout=stream,stderr=subprocess.STDOUT)
        if module=='display-coverage' and proc.returncode==1 and not read(folder,'coverage')['complete']:continue
        if proc.returncode!=0:
            raise ValueError(f'未通过 {module} 的记录检查，详见 {module}.txt')
def run(folder,expanded):
    exe=APP/'Contents/MacOS/Nile-Mac-Shipping'
    assert exe.is_file() and os.access(exe,os.X_OK)
    plist=plistlib.loads((APP/'Contents/Info.plist').read_bytes())
    assert plist['CFBundleIdentifier']=='local.nile.echoes.ue59' and plist['CFBundleShortVersionString']=='4.0.0'
    args=[str(exe),'-windowed','-ResX=1920','-ResY=1080','-ForceRes','-culture=en','-noP4','-unattended',
          '-NoSplash','-NoSound','-NoScreenMessages','-NoLiveCoding','-NoAnalytics','-NoCrashDialog','-stdout',
          '-FullStdOutLogOutput','-NoLogTimes','-NoLoadingScreen','-NoMessageBus','-NoVerifyGC','-abslog='+str(folder/'UE.log'),
          '-NileReport='+str(folder),'-NileMeasure','-NileRouteSeconds=9','-NileLoops=1','-NileQuality=1']
    if expanded:args.append('-NileExtended')
    (folder/'launch.txt').write_text(shlex.join(args))
    with (folder/'console.log').open('wb')as stream:
        code=subprocess.run(args,cwd=HERE,stdout=stream,stderr=subprocess.STDOUT).returncode
    (folder/'exit.txt').write_text(str(code)+'\n')
    if code!=0:raise ValueError('游戏提前退出。请查看本轮临时目录的 console.log。')
    trace(folder)
def summary(folder):
    ue=read(folder,'verified');scene=read(folder,'gpu-summary')
    display=read(folder,'summary')if read(folder,'coverage')['complete'] else None
    steady=ue['overall'];cont=read(folder,'continuous')['ue']['total']
    assert len(ue['segments'])==len(scene['segments'])==6 and steady['targets']==['1920×1080']
    assert len(ue['scenes'])==len(scene['scenes'])==6
    when=datetime.datetime.now().astimezone().strftime('%Y-%m-%d  %H:%M %Z')
    labels=['动作','实际 FPS','显示 P95','UE 提交/秒','场景 GPU P95','全宽帧']
    table=[]
    for k,(v,g)in enumerate(zip(ue['scenes']+[steady],scene['scenes']+[scene['overall']])):
        d=(display['scenes'][k]if k<6 else display['overall'])if display else None
        table.append([v['label']if k<6 else '六段合计',f"{d['unique_fps']:.2f}"if d else '—',
           f"{d['unique_p95']:.2f} ms" if d else '—',f"{v['unique_per_s']:.2f}",f"{g['gpu_p95']:.2f} ms",f"{v['full']:.1f}%"])
    real=table[-1][1]
    if display:
        headline=f'屏幕实际呈现  {real} FPS'
        note='系统显示回调完整。以正值 CAMetalDrawable.presentedTime 核算，合并同一时刻的回调，重复画面编号只计一次。'
    else:
        headline='未取得完整的屏幕显示时间'
        note='未取得足够的显示回调。遮挡、锁屏或切换空间都可能导致部分帧没有显示时间。实际 FPS 已留空。'
    during=f"计入换景首秒后，UE 平均每秒有效提交 {cont['rate']:.2f} 帧。最长间隔 {cont['max']:.1f} ms，超过 50 ms 共 {cont['over50']} 次。"
    print('\n'+headline+'\n'+note+'\n')
    for row in [labels]+table:
        print('  '.join(cell+' '*max(1,16-len(cell)-sum(ord(x)>127 for x in cell)) for cell in row))
    print('\n'+during)
    print('UE 提交与屏幕呈现分开统计。稳定段每个动作取后 8 秒。')
    body=''.join('<tr>'+''.join('<td>'+html.escape(c)+'</td>'for c in row)+'</tr>'for row in table)
    head=''.join('<th>'+x+'</th>'for x in labels)
    style="""*{box-sizing:border-box}body{margin:0;padding:6vh 5vw 8vh;background:#082326;color:#f5f2e6;font:16px/1.65 -apple-system,BlinkMacSystemFont,sans-serif}main{max-width:940px;margin:auto}header{display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:.6em;padding-bottom:1em;border-bottom:1px solid #57716b;letter-spacing:.11em;color:#ebc48e}small{color:#bad0cc;letter-spacing:0}h1{font-size:clamp(25px,4.8vw,46px);font-weight:500;margin:.95em 0 .1em;font-family:Songti SC,serif}p{color:#c2d5cf;max-width:52em;margin:.6em 0 1.3em}section{overflow:auto}table{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}td,th{padding:.85em .6em;border-bottom:1px solid #2a4747}th{color:#9fc4bd;font-size:.86em;font-weight:500}td:first-child,th:first-child{text-align:left}td:nth-child(2),tr:last-child td{color:#f8d7a7}footer{padding-top:1.25em}strong{font-weight:500;color:#f7dbaf}@media(max-width:570px){td,th{font-size:13px;padding:.8em .4em}header{font-size:14px}}"""
    doc=f"""<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>两颗星 · 本机帧率</title><style>{style}</style>
    <main><header>尼罗河回声　/　两颗星　4.0.0<small>{when}</small></header>
    <h1>{headline}</h1><p>精细档　·　1920 × 1080　·　目标 60 FPS　·　macOS {html.escape(platform.mac_ver()[0])}</p>
    <section><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>
    <footer><p>{note}</p><p>{during}</p><p><strong>读表方法</strong>　每个动作持续 9 秒。表格统计后 8 秒，间隔 P95 表示其中 95% 的间隔不超过该数。UE 提交列对不同画面计数，并核对 GPU 完成。场景 GPU 列是合成前的绘制耗时。全宽帧指三维场景内部宽度为 1920 的帧。记录显示时间要求每段正值时间戳覆盖采样跨度的 95.5% 以上。</p></footer></main></html>"""
    (folder/'本机帧率.html').write_text(doc)
    print('\n本轮网页报告位于\n'+str(folder/'本机帧率.html'))
    print('测试使用系统临时目录，保留报告可将网页文件拷贝到其他位置。')
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--extended',action='store_true',help='骑乘、店内与近景路线')
    options=parser.parse_args()
    print('\n尼罗河回声 · 两颗星     1920 × 1080     精细档 60 FPS')
    print('即将打开约一分钟的无声测试，自动完成六段动作后退出。')
    print('为测量实际显示帧率，请保持游戏窗口可见。测试不会加载或保存旅程。\n',flush=True)
    folder=Path(tempfile.mkdtemp(prefix='NileEchoes-FPS.'))
    try:
        run(folder,options.extended)
        summary(folder)
    except Exception as e:
        print('本次测试中止，未生成完整结果。请确认游戏与工具仍放在同一个游玩包中。')
        print(str(e),'\n测试目录',folder)
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())


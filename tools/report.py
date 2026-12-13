"""Create a concise report from saved measurements. Does not need a connection or a running guest."""
from pathlib import Path
import json
from datetime import datetime,timedelta
from soak_check import audit
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'logs'/'evidence'
def read(name):
    return json.loads((DIR/name).read_text(encoding='utf-8-sig'))
def rows(name):
    return [json.loads(x) for x in (DIR/name).read_text(encoding='utf-8-sig').splitlines() if x.strip()]
def overview(lines):
    if not (DIR/'stability1080roi-intervals.jsonl').exists():return
    lines.extend(['## 本次续测结果','',
        '下表统计同一台模拟器上的 1080p 局部读取试验。数字表示自建窗口中通过双帧码校验并去重的有效帧率，无法用来推断 1080p 全帧传输性能。OCR 独立运行，每秒处理两张合成图。','',
        '|轮次|状态|取图秒数|有效新帧/秒|变色确认/发送|确认 P50 / P95 (ms)|OCR 秒数|OCR 正确/总数|',
        '|---|---|---:|---:|---:|---:|---:|---:|'])
    for key,label in [('1080roi','上午原始记录'),('1080retryroi','晚间重新计时'),('1080spreadroi','晚间分散点击')]:
        if not (DIR/('audit-'+key+'.json')).exists():continue
        record=audit(key)
        c=record['capture'];o=record['ocr']
        if 'blocks' not in c or 'count_at_last_checkpoint' not in o:continue
        state='中断' if not record['complete'] else ('完成' if record['clean_input'] and record.get('overlap_verified') else '需核对')
        latency=record.get('feedback',{}).get('send_to_ack_ms',[])
        timing=' / '.join(f'{x:.2f}' for x in latency[:2]) or '—'
        seconds=o.get('seconds',o['seconds_at_last_checkpoint'])
        hits=o.get('correct',o['correct_at_last_checkpoint'])
        n=o.get('total',o['count_at_last_checkpoint'])
        lines.append(f"|[{label}](evidence/audit-{key}.json)|{state}|{c['seconds']:.2f}|{c['distinct_fps']:.2f}|{c['acked']}/{c['sent']}|{timing}|{seconds:.2f}|{hits}/{n}|")
    lines.extend(['','中断轮的秒数是最后一次完整落盘时的累计时间。各轮独立，点击接收端还需核对有无多余输入。确认延迟从发出点击计到首次从截图确认变色，不包括网络或 OCR。',''])
def capture_table(lines):
    lines.extend(['## 同一 Wine 桌面内的跨进程截图','',
      '测试窗口由包内 PySide6 绘制。测量程序复用官方包中的捕获类，检查上下两处互补帧号。两处帧号不一致、没有帧号或空帧都计入无效采样。有效新帧按去重后的编号计数。局部匹配只在 170 像素高的横带内寻找 40×40 模板。全图匹配只找同一个模板。','',
      '|画面|模式|匹配范围|源绘制 FPS|截图次数/s|无效/总采样|有效新帧/s|截图 P50/P95 (ms)|匹配正确/有效采样|',
      '|---|---|---|---:|---:|---:|---:|---:|---:|'])
    for tag in ['bench720b','bench1080a','bench1080slow']:
        if not (DIR/(tag+'.json')).exists():continue
        data=read(tag+'.json')
        for r in data['tests']:
            size='×'.join(map(str,data['size']))+(' · 30 Hz' if tag.endswith('slow') else ' · 60 Hz')
            n=r['valid']+r['invalid']
            assert r['distinct']<=r['valid']<=n
            m={'none':'无','full':'全图','band':'局部'}[r['matching']]
            time='/'.join(map(str,r['capture_ms_p50_p95']))
            hits='—' if r['matched'] is None else f"{r['matched']}/{r['valid']}"
            lines.append(f"|{size}|{r['mode']}|{m}|{r['source_fps']:.2f}|{r['pulls_per_s']:.2f}|{r['invalid']}/{n}|{r['distinct_fps']:.2f}|{time}|{hits}|")
    lines.extend(['','60 Hz 和 30 Hz 指目标绘制频率。源绘制 FPS 是实际收到的 Qt 绘制事件速率。检测不到帧号时连续失败 21 次会提前结束该项。因而不能把前台截图的短时读数当成持续帧率。','',
        '720p 及 1080p 的 60 Hz 组单项时长分别为 16 秒和 12 秒，同时有低频 OCR 负载。1080p 的 30 Hz 组单项 12 秒，短测时没有并发 OCR。跨轮负载不同，不能把差异全部归因于刷新率。','',
        'ForegroundBitBlt 读到 Wine 壁纸。独立 PrintWindow 虽返回 1，却没有读出有效帧码。默认路径随后还有 BitBlt 操作，二者的结果不能等同。','',
        '自建帧码用于衡量本次实验，真实画面不会自带这种校验。上下帧码相同也不能保证每一行像素完全同步。上游任务不会自动丢弃这些画面。','',
        '## 键鼠收发短测','',
        '每种方法各尝试 10 次 J 键和 10 次点击。仅在自建窗口前台时发出输入。若鼠标实际坐标或命中窗口检查失败，跳过此方法余下的全部点击。','',
        '|样本|输入类|正确按键|抬键|按下鼠标|抬起鼠标|坐标正确|','|---|---|---:|---:|---:|---:|---:|'])
    for tag in ['bench720b','bench1080a','bench1080slow']:
        if not (DIR/(tag+'.json')).exists():continue
        for name,r in read(tag+'.json')['input'].items():
            lines.append('|'+tag+'|'+name.removesuffix('Interaction')+'|'+'|'.join(str(r[k]) for k in ('correct_key','up','press','release','exact_positions'))+'|')
    lines.append('')
def states_table(lines):
    if not (DIR/'screenstates.json').exists():return
    rows=read('screenstates.json')
    lines.extend(['## 窗口状态','',
      '每种模式各调用 40 次。下表记录可验证的不同帧号数量。最小化时同时检查源窗口是否仍在绘制。','',
      '|窗口状态|Qt 绘制事件|普通 BitBlt|BitBlt_RenderFull|ForegroundBitBlt|','|---|---:|---:|---:|---:|'])
    for s,cn in [('normal','可见'),('covered','遮挡帧码区域'),('minimized','最小化'),('restored','恢复')]:
        r=rows[s]
        lines.append('|'+cn+'|'+str(r['source_paints'])+'|'+'|'.join(str(r[k]['unique']) for k in ('BitBlt','BitBlt_RenderFull','ForegroundBitBlt'))+'|')
    lines.extend(['','覆盖时用 WindowFromPoint 验证上层窗口遮住了帧码处的一点。仅对这个 Qt 样本确认可遮挡，未验证其他渲染方式。最小化时仍有绘制事件，抓取的图却没有一张通过校验。建议保持源窗口展开。',''])
def region(lines):
    if not (DIR/'trialroi.json').exists():return
    runs=read('trialroi.json')
    assert [r['mode'] for r in runs]==['idle','full','roi','roi','full','idle']
    lines.extend(['## 只读需要的像素能节省多少时间','',
       '在 1920×1080 的同一类 Qt 测试窗口中重复两轮。每组独立建窗，采样约 12 秒，未并发 OCR。空载组只绘制。整窗组先读取整幅图再裁剪，横带组直接读取从 y=380 开始的 1920×320 像素。两组均使用原包 BitBltCaptureMethod.get_frame()，每秒最多取图 90 次，都在同一条 170 行区域内匹配同一个模板。','',
       '|顺序|方法|实际绘制帧/秒|读取耗时 P50 / P95 (ms)|无效/总读取|有效新帧/秒|定位正确/新帧|',
       '|---:|---|---:|---:|---:|---:|---:|'])
    for i,r in enumerate(runs,1):
        events=rows(r['tag']+'.jsonl')
        assert r['paints']==sum(x[1]=='paint' and r['start']<=x[0]<r['end'] for x in events)
        assert 0<=r['matched']<=r['distinct']<=r['pulls']-r['invalid']
        mode={'idle':'空载','full':'整窗后裁剪','roi':'直接读横带'}[r['mode']]
        detail='—|—|—|—'
        if r['pulls']:
            tm=' / '.join(map(str,r['capture_ms']))
            detail=f"{tm}|{r['invalid']}/{r['pulls']}|{r['distinct_fps']:.2f}|{r['matched']}/{r['distinct']}"
        lines.append(f"|{i}|{mode}|{r['source_fps']:.2f}|{detail}|")
    lines.extend(['','横带只包含整窗约 29.63% 的像素。此对照使用夹住识别区的两组帧码，不能检验该区域以外的像素。横带由外部测试对象提供窗口尺寸和偏移，正式 OK-WW 没有启用此改动。此组与前面的全屏上下帧码测试、远程解码画面均需区分。','',
      '[对照试验原始结果](evidence/trialroi.json) · [整窗裁剪样本](evidence/trialroi1.png) · [直接截取样本](evidence/trialroi2.png)',''])
def roi_progress(lines):
    if not (DIR/'stability1080roi-intervals.jsonl').exists():return
    old=audit('1080roi')
    c=old['capture'];o=old['ocr']
    lines.extend(['## 12 月 13 日中断轮与独立复测','',
       '两轮均用 v3.8.28，在 1080p、目标 60 Hz 的本地窗口中只读 1920×320 横带。模板匹配使用其中 170 行。另一进程以 2 Hz 处理五张重复使用的合成图。截图和 OCR 各自在其开始时计时。','',
       f"**上午中断轮**缺少两个最终 JSON 及正常退出记录。仅汇总 {c['blocks']} 个完整分段，共 {c['seconds']:.2f} 秒。{c['samples']:,} 次读取含 {c['invalid']:,} 次无效和 {c['duplicate']} 次重复，得到 {c['distinct']:,} 个不同有效帧，平均 {c['distinct_fps']:.2f} 帧/秒，模板正确 {c['matched']:,} 次。绘制事件最大间隔 {c['max_paint_gap_ms']:.2f} ms。",'',
       f"发送端已记录 {c['sent']} 次点击和 {c['acked']} 次变色确认。窗口原始记录有 {c['presses']} 次按下，{c['presses_on_button']} 次落在测试坐标，另有 {c['other_presses']} 次其他位置的按下和 {c['keydowns']} 组键盘输入。事件序列持续时间长于分段统计，额外事件来源未知。OCR 最后一个累计点为 {o['seconds_at_last_checkpoint']:.2f} 秒，正确 {o['correct_at_last_checkpoint']}/{o['count_at_last_checkpoint']}。两项都保留为部分结果，未与复测相加。",'',
       '[中断轮核对记录](evidence/audit-1080roi.json) · [截图分段](evidence/stability1080roi-intervals.jsonl) · [OCR 分段](evidence/ocr-1080roi-intervals.jsonl)',''])
    if not (DIR/'stability1080retryroi.json').exists() or not (DIR/'ocr-1080retryroi-final.json').exists():return
    result=audit('1080retryroi')
    assert result['complete'] and result['overlap_verified']
    c=result['capture'];f=result.get('feedback',{})
    desc=('点击顺序和坐标均核对通过' if result['clean_input'] else '存在额外或缺失事件，请查看核对记录')
    first,last=c['first_four'],c['last_four']
    rate=last['distinct_fps']/first['distinct_fps']-1
    lines.extend([f"**持续表现**按区间实际长度加权。前四段（{first['seconds']:.2f} 秒）平均 {first['distinct_fps']:.2f} 帧/秒，最后四段（{last['seconds']:.2f} 秒）平均 {last['distinct_fps']:.2f} 帧/秒，变化 {rate:+.1%}。这是一次本机测试的时间趋势，未测温度、功耗或 CPU 频率，无法归因于热降频。",''])
    lines.extend([f"**晚间复测**从零计时。正式 OCR 计时区间覆盖完整截图长测。{desc}，其中 {f.get('ordered_pairs',0)} 组可对应发送、按下、抬起及变色记录。点击集中在第 {f.get('first_click_s',0):.2f} 至 {f.get('last_click_s',0):.2f} 秒。自建窗口的绘制事件中，有 {c['paint_gaps_over_100ms']} 次间隔超过 100 ms，最大间隔 {c['max_paint_gap_ms']:.2f} ms，约在首帧后 {c['max_gap_after_first_paint_s']:.2f} 秒开始。仅凭这些时间不能判定停顿原因。",'',
        '[复测核对记录](evidence/audit-1080retryroi.json) · [截图汇总](evidence/stability1080retryroi.json) · [OCR 汇总](evidence/ocr-1080retryroi-final.json) · [逐次点击计时](evidence/stability1080retryroi-actions.json)',''])
    if (ROOT/'logs'/'长测趋势.png').exists():
        lines.extend(['![中断轮与复测的每段有效新帧及 OCR P95 用时](长测趋势.png)','',
            '图中晚间曲线是点击集中在开头的首轮完整复测。OCR 每 60 次绘制一个点，最后不足 60 次的样本只计入最终统计。各时段 P95 不能反映单次最慢情况。',''])
    soak(lines,'stability1080retryroi','ocr-1080retryroi')
    ocr(lines,'ocr-1080retryroi','与 1080p 60 Hz 横带取图并发')

def spread_results(lines):
    if not all((DIR/n).exists() for n in ('stability1080spreadroi.json','ocr-1080spreadroi-final.json')):return
    check=audit('1080spreadroi')
    if not check['complete'] or not check.get('overlap_verified'):
        lines.extend(['分散点击测试未通过文件完整性或并发时间检查，未纳入完整结果。',''])
        return
    c=check['capture'];o=check['ocr'];f=check['feedback']
    d=read('stability1080spreadroi.json')
    model=read('ocr-1080spreadroi-final.json')
    lines.extend(['## 补测 · 将点击分散到十分钟内','',
        '前一轮的点击集中在起始阶段。这次仍用同一窗口和同样的横带读取、定位、OCR 条件，计划第 3 秒开始，每 6 秒一次，直到第 597 秒。程序确认按钮颜色改变后才能发出下一次点击。','',
        f"- 取图 {d['duration']:.2f} 秒，源绘制 {d['source_fps']:.2f} 帧/秒。读取 {d['pulls']:,} 次，无效 {d['invalid']:,} 次（{d['invalid']/d['pulls']:.2%}），重复 {c['duplicate']:,} 次。有效新帧 {c['distinct']:,} 个，平均 {c['distinct_fps']:.2f} 帧/秒，模板定位正确 {c['matched']:,} 个。",
        f"- 并发 OCR 持续 {o['seconds']:.2f} 秒，正确 {o['correct']}/{o['total']}。推理 P50/P95 为 {model['latency_ms']['p50']}/{model['latency_ms']['p95']} ms，最大 {model['latency_ms']['max']} ms，未赶上预定时间 {model['late_samples']} 次。",
        f"- 点击发出 {c['sent']} 次，收到按下 {c['presses']} 次、释放 {c['releases']} 次，变色确认 {c['acked']} 次。自建窗口发生 {c['paint_gaps_over_100ms']} 次超过 100 ms 的绘制间隔，最长 {c['max_paint_gap_ms']} ms。"])
    if f.get('groups') and check['clean_input'] and f['all_intervals_covered']:
        lines.extend([f"- 首末点击分别在第 {f['first_click_s']:.2f} 秒和第 {f['last_click_s']:.2f} 秒，逐次复核发送、按下、抬起、坐标和反馈顺序通过。最长发送调度偏差 {f['max_schedule_lag_ms']:.2f} ms。",'',
          '|经过时间|样本数|发出至按下 P50 / P95 (ms)|发出至变色 P50 / P95 (ms)|最慢确认 (ms)|',
          '|---|---:|---:|---:|---:|'])
        def result(label,n,down,ack):
            lines.append(f'|{label}|{n}|{down[0]:.2f} / {down[1]:.2f}|{ack[0]:.2f} / {ack[1]:.2f}|{ack[2]:.2f}|')
        for g in f['groups']:
            m=g['start_s']//60
            result(f'{m}–{m+2} 分钟',g['count'],g['send_to_press_ms'],g['send_to_ack_ms'])
        result('全程',c['sent'],f['send_to_press_ms'],f['send_to_ack_ms'])
        lines.extend(['','表中 P95 取从小到大排列后第 ⌈0.95 × 样本数⌉ 项，全程结果根据所有点击重算。每个时段只有 20 个点击，不能单凭某一段的 P95 断定长期趋势。'])
    else:
        lines.append('- 检测到额外输入、遗漏或时间覆盖不足，不将其作为全程点击延迟的有效对照。')
    lines.extend(['','[分散点击核对](evidence/audit-1080spreadroi.json) · [截图与输入汇总](evidence/stability1080spreadroi.json) · [OCR 汇总](evidence/ocr-1080spreadroi-final.json) · [逐次动作](evidence/stability1080spreadroi-actions.json)',''])
def soak(lines,tag,ocr_prefix):
    d=read(tag+'.json')
    periods=rows(tag+'-intervals.jsonl')
    e=rows(tag+'.jsonl')
    ocrdata=read(ocr_prefix+'-final.json')
    begin=datetime.fromisoformat(d['start'])
    end=begin+timedelta(seconds=d['duration'])
    assert begin>=datetime.fromisoformat(ocrdata['start']) and end<=datetime.fromisoformat(ocrdata['finished'])
    width,height=d['size']
    presses=[x for x in e if x[1]=='press']
    ups=[x for x in e if x[1]=='release']
    assert d['duration']>=599 and sum(p['samples'] for p in periods)<=d['pulls']
    assert d['pulls']==d['invalid']+d['valid'] and d['matched']<=d['distinct']<=d['valid']
    button=d.get('button',[width-150,122])
    assert d['press']==len(presses) and d['release']==len(ups) and d['positions_ok']==sum(r[2:]==button for r in presses)
    assert d['visual_ack']<=d['sent']
    fps=[r['distinct_fps'] for r in periods]
    area=d.get('read_area',[0,0,width,height])
    mode=('整窗' if area[3]==height else f"只取 {area[2]}×{area[3]} 横带")
    lines.extend([f"## {width}×{height} · {d['source_target']} Hz · {mode}连续运行与本地闭环",'',
        f"持续 {d['duration']:.1f} 秒，目标每秒最多读取 {d.get('poll_max',60)} 次，实际绘制 {d['source_fps']:.2f} FPS。每个有效新帧做一次局部模板匹配。另一个 Windows Python 进程同时以 2 Hz 执行 OCR。",'',
        f"- 共读取 {d['pulls']:,} 次，无效 {d['invalid']:,} 次（{d['invalid']/d['pulls']:.2%}）。通过校验并去重后得到 {d['distinct']:,} 个不同帧，平均 **{d['distinct_fps']:.2f} 帧/秒**，其中 {d['matched']:,} 个模板位置正确。",
        f"- 前 {d['sent']} 次本地点击由 PostMessage 发送。窗口收到 {len(presses)} 次按下、{len(ups)} 次抬起，{d['positions_ok']} 次按下坐标正确，截图确认按钮变色 {d['visual_ack']} 次。",
        f"- 各约 30 秒区间有效新帧率在 {min(fps):.2f}–{max(fps):.2f} 之间。点击集中在开头，后续时间持续检测画面。",
        f"- 测试进程每 30 秒抽查的工作集为 {min(r['rss_mib'] for r in periods):.1f}–{max(r['rss_mib'] for r in periods):.1f} MiB。计时记录自身也占内存。Wine 的句柄统计返回 0，本次不能据此判断句柄泄漏。",'',
        '|阶段|P50 (ms)|P95 (ms)|最大值 (ms)|','|---|---:|---:|---:|'])
    for k,cn in [('capture_ms','取图'),('iteration_ms','单轮处理，含可能的输入'),('from_capture_start_to_press_ms','开始采集至收到按下'),('from_paint_to_press_ms','绘制记录至收到按下'),('from_send_to_visible_ack_ms','发出点击至下一次确认变色')]:
        lines.append('|'+cn+'|'+'|'.join(map(str,d[k]))+'|')
    lines.extend(['','时间均取自同一虚拟机的高精度计时器。绘制记录位于 Qt paintEvent 末尾，早于实际屏幕扫描显示。测试只对自建窗口发送输入，未经过网络、视频编解码、远程客户端或真实目标程序。',''])
def loops(lines):
    lines.extend(['## 识别数字后选择按钮','',
        '独立 Qt 进程随机生成八位数字。另一个进程用 OK-Script 的 HwndWindow 按标题、进程名和窗口类查找，校验返回的 HWND 和新建进程 ID，读 BitBlt_RenderFull 截图中 640×160 的局部并用 PP-OCRv6 识别。根据末位奇偶发送 PostMessage。目标只在选对按钮后换数字，读取下一组文字确认结果。动作结束后才用目标端日志核对。','',
        '目标和控制器属于本地测试程序。使用原包的窗口管理、捕获和交互类，外围的全局配置和 DeviceManager 为测试替身。时间包含局部 OCR，排除建窗、模型加载及等待首屏。','',
        '|版本与窗口|不同数字完全匹配|正确选择|确认变化|轮次/秒|点击发出至识别下一组数字 P50/P95 (ms)|',
        '|---|---:|---:|---:|---:|---:|'])
    for stem in ['loop720','loop1080','v3.8.30/loop720']:
        if not (DIR/(stem+'.json')).exists():continue
        d=read(stem+'.json')
        event=rows(stem+'.jsonl')
        reads=read(stem+'-reads.json')
        source=list(dict.fromkeys(v['code'] for v in event if v['kind']=='paint'))
        release=[v for v in event if v['kind']=='release']
        assert len(source)==d['distinct_source'] and len(reads['sends'])==d['sent']
        assert len(release)==d['releases'] and sum(r['correct'] for r in release)==d['correct_choices']
        if d['complete']:
            seen=list(dict.fromkeys(r['digits'] for r in reads['reads'] if len(r['digits'])==8 and r['digits'].isdigit()))
            assert seen==source and [r['code'] for r in release]==source[:-1]
            for r in release:
                assert r['x']==d['size'][0]//2-160+320*(int(r['code'][-1])%2) and r['y']==d['size'][1]//2+110
        title=('v3.8.30' if '/' in stem else 'v3.8.28')+' · '+'×'.join(map(str,d['size']))
        timing='/'.join(str(s) for s in d['send_to_confirmed_text_ms'][:2])
        lines.append(f"|{title}|{d['ocr_exact']}/{d['distinct_source']}|{d['correct_choices']}/{d['goal']}|{d['exact_transitions']}/{d['goal']}|{d['exact_transitions']/d['seconds']:.2f}|{timing}|")
    lines.extend(['','[720p 截图](evidence/loop720.png) · [1080p 截图](evidence/loop1080.png)。这些是白底黑字、固定位置、明确反馈的本地实验，不能外推到复杂画面。',''])
def candidate(lines):
    if not (DIR/'v3.8.30/bench720.json').exists():return
    a=read('release-check-v3.8.30-guest.json')
    d=read('v3.8.30/bench720.json')
    o=read('v3.8.30/ocr-trial-final.json')
    s=read('v3.8.30/screenstates.json')
    assert a['verified_guest_files']==a['candidate']['files']
    assert 'OK-WW v3.8.30' in (DIR/'v3.8.30/desktop-check.txt').read_text(encoding='utf8')
    speed=next(x for x in d['tests'] if x['matching']=='band')
    state=' / '.join(str(s[k]['BitBlt_RenderFull']['unique']) for k in ['normal','covered','minimized','restored'])
    pm=d['input']['PostMessageInteraction']
    pn=d['input']['PynputInteraction']
    lines.extend(['## v3.8.30 独立版本复测','',
       f"读取 GitHub 发布资产的 SHA-256 后，逐文件对比新旧中国版 ZIP。新增 {len(a['comparison']['added'])}，移除 {len(a['comparison']['removed'])}，改动 {len(a['comparison']['changed'])}。新版启动、测试并关闭后，复验原包文件 {a['verified_guest_files']}/{a['candidate']['files']} 个一致。基线版本与快捷方式保持 v3.8.28。",'',
       '- [中文界面截图](evidence/21-trial-3830.png) 和 [窗口记录](evidence/v3.8.30/desktop-check.txt) 确认新版可从独立目录启动。内置更新检查仍有 DNS 错误，WGC/HDR 仍被移除。',
       f"- OCR 连续 {o['burst_correct']}/100，30 秒定时 {sum(v[0] for v in o['accuracy'].values())}/{o['total']}。定时推理 P50/P95 为 {o['latency_ms']['p50']}/{o['latency_ms']['p95']} ms。",
       f"- 720p 短测中，局部模板匹配每秒取得 {speed['distinct_fps']:.2f} 个有效新帧，{speed['matched']}/{speed['valid']} 个有效采样匹配正确。可见、遮挡、最小化、恢复四种状态的有效不同帧依次为 {state}，各采 40 次。",
       f"- PostMessage 正确按键 {pm['correct_key']}/10，坐标正确 {pm['exact_positions']}/10。Pynput 正确按键 {pn['correct_key']}/10，鼠标定位未通过，点击次数 {pn['press']}。",
       '- 仅对新版做了短时回归。前述 10 分钟和 30 分钟长测数据来自 v3.8.28。[新版原始记录](evidence/v3.8.30/) · [版本差异与摘要](evidence/release-check-v3.8.30-guest.json)',''])
def ocr(lines,prefix,context):
    d=read(prefix+'-final.json')
    seq=rows(prefix+'-intervals.jsonl')
    assert sum(v[1] for v in d['accuracy'].values())==d['total'] and d['elapsed']>=d['duration_goal']-1
    n=sum(v[0] for v in d['accuracy'].values())
    lines.extend(['## OCR 稳定性 · '+context,'',
        '包内 Python 3.12.10、PP-OCRv6 与 OpenVINO CPU，复用上游默认参数。图像为 640×160 白底黑字。先预热，连续推理 100 次，再以 2 Hz 长测。准确率忽略普通空格。','',
        f"- 连续 100 次正确 {d['burst_correct']} 次，单次 P50/P95 为 {d['burst_100']['p50']}/{d['burst_100']['p95']} ms。",
        f"- 长测 {d['elapsed']:.1f} 秒，正确 {n}/{d['total']}，单次 P50/P95 为 {d['latency_ms']['p50']}/{d['latency_ms']['p95']} ms，最大 {d['latency_ms']['max']} ms，超过调度截止时间 {d['late_samples']} 次。",
        f"- OCR 进程首末工作集 {d['rss_first_mib']}/{d['rss_last_mib']} MiB，定期抽样最高 {d['rss_peak_sampled_mib']} MiB。记录 {len(seq)} 个时间点。",'',
        '|测试文本|正确数|总次数|','|---|---:|---:|'])
    for k,v in d['accuracy'].items():lines.append(f'|{k}|{v[0]}|{v[1]}|')
    lines.extend(['','这里只测了五张反复使用的清晰合成图片。不能将结果外推到压缩视频、游戏文字、全屏 OCR 或手机功耗。',''])
if __name__=='__main__':
    lines=['# Winlator 本地兼容性实测 · 2026-12-12 至 13 日','',
        'MuMu「开发」实例，Android 15 x86-64，Winlator 11.3，使用其 Wine 10.10 的本地 x86-64 适配副本。桌面 1920×1080，OK-WW v3.8.28 China。未连接游戏，未部署远程桌面。','']
    overview(lines)
    roi_progress(lines)
    spread_results(lines)
    region(lines)
    capture_table(lines)
    states_table(lines)
    loops(lines)
    soak(lines,'stability720','ocr')
    if (DIR/'stability1080slow.json').exists() and (DIR/'ocr-1080slow-final.json').exists():
        soak(lines,'stability1080slow','ocr-1080slow')
        ocr(lines,'ocr-1080slow','与 1080p 30 Hz 长测并发')
    ocr(lines,'ocr','含两种分辨率短测和 720p 长测')
    candidate(lines)
    lines+=['## 结论边界','',
        'PostMessage 的键盘和点击在自建窗口中通过。Pynput 出现少收按键，鼠标定位不可靠，坐标检查失败时停止点击。WGC 与 WGC_HDR 在当前环境由上游自行去除。下一步如恢复串流测试，先验证客户端像素和输入事件能否被这些接口读取与接收。','',
        '原始记录位于 [evidence](evidence/)，其中 bench720 为未加双帧码的排查样本，未纳入正式比较。']
    path=ROOT/'logs'/'验证报告.md'
    path.write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(path)

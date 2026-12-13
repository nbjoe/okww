"""Static, local chart for the Markdown report. Uses only recorded interval data."""
from pathlib import Path
from math import floor,ceil
import os,sys
from soak_check import DIR,rows
ROOT=DIR.parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'cache'/'mpl'))
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D

INK='#182E40'
MUTED='#425B6C'
GRID='#DCE5EA'
BASE='#9B542A'
RETEST='#006B76'
def font(pt,bold=False):
    filename=Path('C:/Windows/Fonts')/('msyhbd.ttc' if bold else 'msyh.ttc')
    if filename.is_file():return FontProperties(fname=str(filename),size=pt)
    return FontProperties(family='sans-serif',size=pt)
def samples(folder,key,ocr):
    name=('ocr-' if ocr else 'stability')+key+'-intervals.jsonl'
    source,cut=rows(folder/name)
    if cut:raise ValueError('Truncated final interval: '+name)
    if ocr:
        # The first OCR line represents just one sample, not a 60-sample block.
        data=[(r['elapsed']/60,r['ms_last60']['p95']) for r in source if r['count']%60==0]
    else:
        data=[(r['elapsed']/60,r['distinct_fps']) for r in source]
    if not data:raise ValueError('No complete intervals')
    return list(zip(*data))
def render(preview=False):
    current=DIR
    if preview:
        current=sorted((DIR/'checkpoints').glob('1080retryroi-*'))[-1]
    if not preview and not all((DIR/f).exists() for f in ['stability1080retryroi.json','ocr-1080retryroi-final.json']):
        raise RuntimeError('Collect both final results or use --preview for a saved checkpoint')
    fig,axes=plt.subplots(2,1,figsize=(11.2,7.4),dpi=130)
    fig.subplots_adjust(left=.085,right=.965,bottom=.16,top=.735,hspace=.50)
    fig.text(.044,.933,'1080p 局部取图与并发 OCR',color=INK,fontproperties=font(19,True))
    fig.text(.044,.884,'MuMu 开发实例    /    OK-WW v3.8.28    /    1920 × 320 取图区域    /    OCR 每秒 2 次',color=MUTED,fontproperties=font(11))
    labels=['上午中断轮','晚间复测'+('（中途快照）' if preview else '')]
    specs=[dict(color=BASE,marker='s',linestyle=(0,(3,2)),markersize=5,markerfacecolor='white',markeredgewidth=1.3),
           dict(color=RETEST,marker='o',linestyle='-',markersize=5,markerfacecolor=RETEST,markeredgewidth=1)]
    handles=[Line2D([0],[0],linewidth=2,**kw) for kw in specs]
    fig.legend(handles,labels,loc='upper right',bbox_to_anchor=(.972,.98),ncol=2,frameon=False,
               columnspacing=1.45,handlelength=2.4,prop=font(10.5),labelcolor=INK)
    for index,ax in enumerate(axes):
        points=[samples(DIR,'1080roi',index),samples(current,'1080retryroi',index)]
        vals=[v for x,y in points for v in y]
        unit=10 if index else 5
        lo=unit*floor((min(vals)-2)/unit)
        hi=unit*ceil((max(vals)+2)/unit)
        if index==0:hi=max(hi,60)
        if (hi-lo)/unit>7:unit*=2
        ax.set_xlim(-.05,11.25);ax.set_ylim(lo,hi)
        ax.set_xticks(range(12));ax.set_yticks(range(lo,hi+1,unit))
        ax.spines[:].set_visible(False)
        ax.tick_params(axis='both',length=0,pad=8,labelsize=10,colors=MUTED)
        ax.set_axisbelow(True);ax.grid(axis='y',linewidth=.8,color=GRID)
        ax.set_title(['每段有效新帧（帧 / 秒）','每 60 次 OCR 的 P95 用时（毫秒）'][index],x=0,loc='left',pad=14,color=INK,fontproperties=font(12,True))
        for (x,y),kw in zip(points,specs):
            ax.plot(x,y,linewidth=1.9,**kw)
        last=points[0]
        ax.scatter(last[0][-1],last[1][-1],s=78,marker='s',edgecolor=BASE,facecolor='white',linewidth=1.6,zorder=5)
        ax.axvline(last[0][-1],ymin=.02,ymax=.98,color=BASE,linewidth=.9,alpha=.42,linestyle=':')
        x,y=points[1]
        if not preview:
            ax.annotate(f'{y[-1]:.2f}',(x[-1],y[-1]),xytext=(7,0),textcoords='offset points',va='center',color=RETEST,fontsize=10.5)
        ax.text(.995,1.11,'各自开始后的时间（分钟）',fontproperties=font(9.8),transform=ax.transAxes,ha='right',color=MUTED)
    fig.text(.044,.056,'每个点对应一个约 30 秒的分段，按各自计时起点对齐。虚线竖标是上午最后一个完整分段，后续没有补值。',fontproperties=font(10),color=MUTED)
    path=ROOT/'cache'/'repro'/'trends-preview.png' if preview else ROOT/'logs'/'长测趋势.png'
    path.parent.mkdir(exist_ok=True,parents=True)
    fig.savefig(path,facecolor='white')
    plt.close(fig)
    print(path)
if __name__=='__main__':
    if sys.argv[1:] not in ([],['--preview']):raise SystemExit('trends.py [--preview]')
    render('--preview' in sys.argv)

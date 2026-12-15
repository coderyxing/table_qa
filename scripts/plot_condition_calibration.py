"""绘制已完成五策略离散工作点，合并同坐标标记但保留全部策略。"""
import argparse
from collections import defaultdict
import json
from pathlib import Path


def plot(root):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    points=json.loads((root/'report.json').read_text(encoding='utf-8'))['points']
    positions=defaultdict(list)
    for i,p in enumerate(points,1):
        positions[(100*p['false_reject_rate'],100*p['false_allow_rate'])].append(str(i))
    fig,ax=plt.subplots(figsize=(10,5))
    for (x,y),ids in positions.items():
        ax.scatter(x,y,s=65)
        ax.annotate(', '.join(ids),(x,y),xytext=(7,8),textcoords='offset points')
    ax.axvline(5,color='gray',linestyle='--')
    ax.set(xlabel='False rejection among legal candidates (%)',ylabel='False allowance among illegal candidates (%)',
           title='Five registered policies — historical AI labels',xlim=(-5,102),ylim=(-4,65))
    ax.grid(alpha=.2)
    fig.text(.64,.77,'Policies (coincident points retained):',fontsize=10)
    labels=['execution_only','conditions_if_resolved','input_if_resolved',
            'input_output_if_resolved','declaration_required']
    for i,label in enumerate(labels,1):fig.text(.64,.77-i*.075,f'{i}. {label}',fontsize=9)
    fig.text(.64,.12,'51 candidates: 20 legal / 31 illegal\n9 without candidates retained separately\nDashed line: 5% false rejection target\nNo interpolation; no new QA accuracy',fontsize=9,linespacing=1.5)
    fig.subplots_adjust(left=.09,right=.60,bottom=.15,top=.88)
    fig.savefig(root/'tradeoff.png',dpi=180);fig.savefig(root/'tradeoff.pdf');plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args();plot(args.root)

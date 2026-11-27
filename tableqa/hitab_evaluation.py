"""运行摘要绑定的HiTab官方判分函数，保持顺序、容差和归一化语义。

只提取判分所需五个函数；不执行原模块的其余代码或导入整个训练框架。
失败／空预测明确记零；无效参考答案报错，禁止静默剔除样本。
"""
import ast
import hashlib
import math
from pathlib import Path
import re
import unicodedata
import warnings


COMMIT='d179602662b490249baf068a76fbe4137029126e'
OFFICIAL_BLOBS={
    'qa/table/utils.py':'d64fb06e44b3f14f33a5f7dd288626f68c9b689f',
    'qa/datadump/utils.py':'e5452956091e3e7e687e71b9bed91529f4399c61',
}
FUNCTIONS={
    'qa/datadump/utils.py':{'normalize','naive_str_to_float'},
    'qa/table/utils.py':{'hmt_score','hmt_process_answer','hmt_equal'},
}


def git_blob(content):
    return hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()


def _nonempty_reference(value):
    """官方空列表会越界，需将无效gold作为数据错误而非模型零分处理。"""
    if isinstance(value,list):
        return bool(value) and all(_nonempty_reference(x) for x in value)
    return isinstance(value,(str,int,float)) and not isinstance(value,bool)


class OfficialHiTabScorer:
    """函数体原样编译，任何源字节变化都拒绝；对象可供整批判分复用。"""
    def __init__(self, raw_root):
        self.root=Path(raw_root)
        self.sources={}
        namespace={'re':re,'math':math,'unicodedata':unicodedata}
        for relative,names in FUNCTIONS.items():
            path=self.root/relative;content=path.read_bytes()
            if git_blob(content)!=OFFICIAL_BLOBS[relative]:
                raise ValueError('Official HiTab source Git blob differs: '+relative)
            self.sources[relative]=hashlib.sha256(content).hexdigest()
            # 已固定的旧官方正则字符串会在新版Python触发转义告警；仅静默
            # 解析这一已验签源码的告警，不改动正则、函数体或全局告警配置。
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',SyntaxWarning)
                tree=ast.parse(content.decode('utf8'),filename=str(path))
            selected=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names]
            if len(selected)!=len(names) or {node.name for node in selected}!=names:
                raise ValueError('Missing official scorer functions')
            # 保留函数AST原样，包括原正则、分支和阈值；模块级eval等辅助逻辑不加载。
            exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec'),namespace)
        self.raw_score=namespace['hmt_score']
        self.process_answer=namespace['hmt_process_answer']
        self.self_checks_passed=self._self_checks()

    def verify_sources(self):
        """批次前后可再次校验，避免对象缓存掩盖原文件被替换。"""
        for name,value in self.sources.items():
            if hashlib.sha256((self.root/name).read_bytes()).hexdigest()!=value:
                raise ValueError('Official HiTab source changed during evaluation')

    def score(self,prediction,answer,*,status='ok'):
        """合法输入完全沿用官方函数；失败及不可评分预测保留零分。"""
        if not _nonempty_reference(answer):
            raise ValueError('Invalid or empty official HiTab reference')
        if status not in {'ok','failed'}:
            raise ValueError('Unknown prediction status')
        if status=='failed':return 0.0
        try:
            return self.raw_score(prediction,answer)
        except (IndexError,TypeError,ValueError,AttributeError,OverflowError):
            return 0.0

    def _self_checks(self):
        """这些边界可区分官方列表匹配与WikiTQ集合匹配，不能省略。"""
        cases=[(['1,234'],[1234],1),(['12%'],[12],1),
               (['12%'],[.12],0),(['Café.'],['cafe'],1),
               ([1.000005],[1],1),([1.00002],[1],0),
               (['a','b'],['b','a'],0),(['a','a'],['a'],0),
               ([[1,2]],[1,2],1),([],[1],0)]
        for prediction,answer,expected in cases:
            if self.score(prediction,answer)!=expected:
                raise ValueError('Official HiTab scoring self-check failed')
        return len(cases)

    def protocol(self):
        return {'metric':'HiTab official hmt_score','repository_commit':COMMIT,
                'source_git_blobs':dict(OFFICIAL_BLOBS),'source_sha256':dict(self.sources),
                'extraction':'five function bodies unchanged; unrelated module code not executed',
                'self_checks_passed':self.self_checks_passed,
                'answer_order':'preserved','numeric_absolute_tolerance':'strictly < 1e-5',
                'failure_score':0,'invalid_reference_policy':'raise; never silently exclude'}

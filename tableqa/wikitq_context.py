"""显式补全WikiTQ官方页面标题；旧适配器及已冻结管线不变。

仅使用固定官方提交的 page/*/*.json 的 title 字段。SHA 注册表必须
来自独立核验的官方Git对象；本地计算哈希相等本身不是来源真实性证明。
不读取网页正文、答案、标注或当前模型输出，不把标题当作正确计划。
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

OFFICIAL_REPOSITORY = 'ppasupat/WikiTableQuestions'
OFFICIAL_COMMIT = '7d455a5a707b96341ef72aff9428749d443d8aa9'
CONTEXT_PROTOCOL = 'wikitq-official-page-title-v1'


def metadata_path(table_id):
    """按官方目录对应关系定位页面元数据，拒绝任意路径或上级跳转。"""
    if not isinstance(table_id, str):
        raise ValueError('Explicit official WikiTQ table ID required')
    match = re.fullmatch(r'csv/([0-9]+)-csv/([0-9]+)\.csv', table_id)
    if not match:
        raise ValueError('Unsupported official WikiTQ table path')
    return f'page/{match[1]}-page/{match[2]}.json'


def enrich_title(sample, raw, registry):
    """返回新样本；仅新增公开title及离线来源凭证，不改表/题/标签。

    缺失元数据或标题时显式报错，调用方必须保留失败来源，不能换题。
    调用方不得从参考答案或评分构造title，也不得自制SHA冒充官方注册表。
    """
    if not isinstance(sample, dict) or sample.get('dataset') != 'wikitq':
        raise ValueError('Official WikiTQ context supports WikiTQ only')
    if not isinstance(raw, bytes):
        raise ValueError('Exact original metadata bytes required')
    path = metadata_path(sample['table_id'])
    if (not isinstance(registry, dict) or not isinstance(registry.get('files'), dict)
            or registry.get('repository') != OFFICIAL_REPOSITORY
            or registry.get('commit') != OFFICIAL_COMMIT):
        raise ValueError('Unverified official repository or revision')
    expected = registry.get('files', {}).get(path)
    if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{40}', expected):
        raise ValueError('Missing independently verified official Git blob identity')
    actual = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()
    if actual != expected:
        raise ValueError('Official page metadata bytes differ')
    metadata = json.loads(raw.decode('utf-8'))
    if not isinstance(metadata, dict):
        raise ValueError('Official metadata must be an object')
    title = metadata.get('title')
    if not isinstance(title, str) or not title.strip():
        raise ValueError('Official page title is missing or invalid')
    index = metadata.get('tableIndex')
    if type(index) is not int or index < 0:
        raise ValueError('Official chosen-table index is invalid')
    if sample.get('title') not in (None, '', title):
        raise ValueError('Existing public title conflicts with official metadata')
    provenance = {'protocol': CONTEXT_PROTOCOL, 'repository': OFFICIAL_REPOSITORY,
                  'commit': OFFICIAL_COMMIT, 'path': path, 'git_blob_sha1': actual,
                  'sha256': hashlib.sha256(raw).hexdigest(), 'table_index': index}
    if sample.get('page_title_provenance') not in (None, provenance):
        raise ValueError('Existing page title provenance differs')
    result = deepcopy(sample)
    result.update(title=title, page_title_provenance=provenance)
    return result


def load_title(sample, official_root, registry):
    """从已核验缓存读精确原字节；不存在时不静默猜标题或联网补答案。"""
    root = Path(official_root).resolve()
    path = (root / metadata_path(sample['table_id'])).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Metadata path escapes official cache')
    return enrich_title(sample, path.read_bytes(), registry)


def method_spec(cfg):
    """标题是独立输入协议，禁止顺便混入相邻模式或旧链训练身份。"""
    from .accuracy_repair import spec
    from .operation_language import FOUR_TYPES
    if cfg.operation_protocol != FOUR_TYPES or cfg.mode != 'A4':
        raise ValueError('Page-title prototype requires original R2 A4 four-types-v2')
    return {'method': CONTEXT_PROTOCOL, 'base_method': spec('R2', cfg),
            'repository': OFFICIAL_REPOSITORY, 'commit': OFFICIAL_COMMIT,
            'forwarded_metadata_fields': ['title'], 'model_summaries': False}


def context_identity(enriched):
    """绑定公开问题/原表/标题与来源；参考答案不决定在线准备或QA身份。"""
    from .data import digest
    from .inference import public
    return digest({'public': public(enriched), 'provenance': enriched['page_title_provenance']})


def prepare(sample, model, cfg, raw, registry):
    """真实R2规划入口，只增加经核验标题，不用手写计划替代模型选择。"""
    from .accuracy_repair import prepare as original_prepare
    from .data import digest
    spec = method_spec(cfg)
    enriched = enrich_title(sample, raw, registry)
    result = original_prepare(enriched, model, cfg, 'R2')
    result.update(method=CONTEXT_PROTOCOL, method_hash=digest(spec),
                  public_context_identity=context_identity(enriched),
                  public_context_protocol=CONTEXT_PROTOCOL,
                  page_title_provenance=enriched['page_title_provenance'],
                  training_approved=False, teacher_chain_approved=False)
    return result


def answer(sample, preparation, model, cfg, raw, registry):
    """QA重用同一标题；拒绝旧/跨题/跨元数据的准备结果，共享原修复预算。"""
    from .accuracy_repair import answer as original_answer
    from .data import digest
    spec = method_spec(cfg)
    enriched = enrich_title(sample, raw, registry)
    if (preparation.get('method_hash') != digest(spec)
            or preparation.get('public_context_protocol') != CONTEXT_PROTOCOL
            or preparation.get('public_context_identity') != context_identity(enriched)):
        raise ValueError('Preparation belongs to another public title context or method')
    result = original_answer(enriched, preparation, model, cfg, 'R2')
    result.update(method=CONTEXT_PROTOCOL, method_hash=digest(spec),
                  public_context_identity=context_identity(enriched),
                  public_context_protocol=CONTEXT_PROTOCOL,
                  training_approved=False, teacher_chain_approved=False)
    return result

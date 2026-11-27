"""按固定官方Git blob下载HiTab train/dev及表包，不请求test题或答案。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.request


ALLOWED={'README.md','LICENSE','data/train_samples.jsonl','data/dev_samples.jsonl',
         'data/tables.zip','data/quality_check.md','qa/table/utils.py','qa/datadump/utils.py'}


def verify_bytes(content, entry):
    """Git blob包含长度前缀；不能把普通SHA1误当成Git对象身份。"""
    blob=hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()
    if len(content)!=entry['size'] or blob!=entry['git_blob']:
        raise ValueError('Official file size/Git blob mismatch: '+entry['path'])
    return {'path':entry['path'],'size':len(content),'git_blob':blob,
            'sha256':hashlib.sha256(content).hexdigest()}


def download(root):
    """仅缓存已批准清单；表包后续只打开train/dev引用的成员。"""
    root=Path(root).resolve();manifest=json.loads((root/'download-manifest.json').read_text())
    if manifest['repository']!='microsoft/HiTab' or not re.fullmatch('[0-9a-f]{40}',manifest['commit']):
        raise ValueError('Expected pinned official HiTab commit')
    paths=[entry['path'] for entry in manifest['files']]
    if set(paths)!=ALLOWED or len(paths)!=len(ALLOWED):
        raise ValueError('Download list must contain only the fixed train/dev/source files')
    checked=[]
    for entry in manifest['files']:
        target=(root/'raw'/entry['path']).resolve()
        if not target.is_relative_to(root/'raw'):
            raise ValueError('Unsafe repository path')
        if target.exists():
            content=target.read_bytes()
        else:
            url=f"https://raw.githubusercontent.com/microsoft/HiTab/{manifest['commit']}/{entry['path']}"
            content=urllib.request.urlopen(url,timeout=30).read()
        row=verify_bytes(content,entry)
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            temporary=target.with_suffix(target.suffix+'.part');temporary.write_bytes(content);temporary.replace(target)
        checked.append(row);print('verified',entry['path'],len(content),flush=True)
    report={'passed':True,'repository':manifest['repository'],'commit':manifest['commit'],
            'files':checked,'test_questions_or_answers_requested':False,
            'tables_archive_only':'no table member opened during download'}
    (root/'source-verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    download(parser.parse_args().root)


if __name__=='__main__':main()

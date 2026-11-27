"""交叉核验ModelScope镜像与固定HF官方快照，不执行仓库代码。"""
import argparse
import hashlib
import json
from pathlib import Path


def sha256(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8*1024*1024), b''):
            value.update(chunk)
    return value.hexdigest()


def verify(root, official, complete=False):
    """先核对权重元数据和小文件；完成后再流式核对全部权重字节。"""
    root = Path(root).resolve()
    manifest = {r['Path']:r for r in json.loads((root/'download-manifest.json').read_text())}
    checked = {}
    for entry in official['siblings']:
        name = entry['rfilename']
        if not (name.endswith(('.json','.safetensors','.jinja')) or name in {'merges.txt','tokenizer.model'}):
            continue
        path = (root/name).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Unsafe model repository path')
        if name not in manifest:
            raise ValueError('Official runtime file absent from mirror: '+name)
        expected = manifest[name]
        if expected['Size'] != entry['size']:
            raise ValueError('Official/mirror file size differs: '+name)
        lfs = entry.get('lfs')
        if lfs:
            if expected['Sha256'] != lfs['sha256']:
                raise ValueError('Official/mirror LFS SHA256 differs: '+name)
            if complete and (not path.exists() or path.stat().st_size != entry['size'] or sha256(path) != lfs['sha256']):
                raise ValueError('Downloaded weight digest differs: '+name)
            checked[name] = {'sha256':lfs['sha256'],'size':entry['size'],'bytes_verified':complete}
        else:
            content = path.read_bytes()
            blob = hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()
            if len(content) != entry['size'] or blob != entry['blobId']:
                raise ValueError('Official Git blob differs: '+name)
            checked[name] = {'git_blob':blob,'sha256':sha256(path),'size':len(content),'bytes_verified':True}
    if not any(n.endswith('.safetensors') for n in checked):
        raise ValueError('Official snapshot has no model weights')
    return {'passed':True,'complete':complete,'official_revision':official['sha'],'files':checked}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--official',type=Path,required=True)
    p.add_argument('--complete',action='store_true')
    p.add_argument('--output',type=Path,required=True)
    args = p.parse_args()
    report = verify(args.root,json.loads(args.official.read_text()),args.complete)
    args.output.write_text(json.dumps(report,indent=2))
    print(json.dumps({'passed':True,'complete':args.complete,'revision':report['official_revision'],
                      'files':len(report['files'])}),flush=True)


if __name__ == '__main__': main()

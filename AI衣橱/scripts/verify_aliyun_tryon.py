"""Explicit, budgeted real verification through our local API. No provider bypass."""
import argparse
import json
from pathlib import Path
from time import sleep
from uuid import uuid4

import httpx2


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',default='http://127.0.0.1:8024')
    p.add_argument('--person',type=Path)
    p.add_argument('--product',default='aliyun-demo-shirt')
    p.add_argument('--initialize-budget',action='store_true')
    p.add_argument('--execute',action='store_true')
    args=p.parse_args()
    from urllib.parse import urlsplit
    if urlsplit(args.base).hostname not in ('127.0.0.1','localhost'):
        raise SystemExit('验收仅支持本机API。')
    if args.initialize_budget:
        from app.db import initialize_tryon_budget
        from app.llm.client import tryon_configuration
        config=tryon_configuration('aliyun');initialize_tryon_budget(config['budget_path'])
    with httpx2.Client(base_url=args.base,headers={'X-Device-ID':str(uuid4())},timeout=25) as c:
        config=c.get('/api/tryons/config');config.raise_for_status();conf=config.json()
        print(json.dumps({'configuration':conf},ensure_ascii=False),flush=True)
        if not args.execute:
            return
        if conf['version']!='aliyun.wan2.7-image.tryon-v1':
            raise SystemExit('服务不是批准的阿里云试穿版本，未提交。')
        if not args.person or not conf['enabled'] or conf['remaining']<1:
            raise SystemExit('未提供人物照片或本轮额度已用完。')
        ticket=c.get('/api/tryons/ticket',params={'product_id':args.product});ticket.raise_for_status()
        r=c.post('/api/tryons',data={'product_id':args.product,'ticket':ticket.json()['ticket'],'consent':'true','consent_version':conf['version']},files={'photo':(args.person.name,args.person.read_bytes(),'image/png' if args.person.suffix=='.png' else 'image/jpeg')})
        r.raise_for_status();job=r.json();print(json.dumps(job,ensure_ascii=False),flush=True)
        for _ in range(30):
            if job['status'] in ('completed','failed','unknown','timed_out'):
                break
            sleep(4)
            r=c.get('/api/tryons/'+job['id']);r.raise_for_status();job=r.json()
            print(json.dumps(job,ensure_ascii=False),flush=True)
        if job['status']!='completed' or not job['has_result']:
            raise SystemExit('真实试穿尚未成功；不自动再次生成。')
        result=c.get('/api/tryons/'+job['id']+'/result');result.raise_for_status()
        target=args.person.parent/'tryon-result.png';target.write_bytes(result.content)
        print(json.dumps({'result_file':str(target),'bytes':len(result.content),'generation_submissions':1},ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except httpx2.HTTPError:
        raise SystemExit('验收连接中断或超时；提交可能已接收，请在App查询已有任务，不要重复生成。') from None

"""Frozen report-only historical-PR execution plan; labels are never review inputs."""
from pathlib import Path
import re
from core.review.artifacts import read_json_bounded,write_json_atomic,read_bytes_bounded
from core.review.jobs import digest
from core.review.preview import local_review,load_report

FIELDS={'id','repo','base','head','requirements','profile'}

def prepare(manifest,output):
    data=read_json_bounded(manifest)
    if set(data)!={'cases'} or not isinstance(data['cases'],list) or not 1<=len(data['cases'])<=20:raise ValueError('bounded cases manifest required')
    ids=set()
    for row in data['cases']:
        if not isinstance(row,dict) or set(row)-FIELDS or not {'id','repo','base','head'}<=set(row):raise ValueError('review manifest contains unsupported fields (labels belong outside it)')
        if not isinstance(row['id'],str) or not re.fullmatch('[a-zA-Z0-9_-]{1,60}',row['id']) or row['id'] in ids:raise ValueError('invalid/duplicate case id')
        ids.add(row['id'])
        if not all(re.fullmatch('[0-9a-fA-F]{40}',row[side]) for side in ('base','head')):raise ValueError('full pinned revisions required')
        from core.input.snapshot import GitSnapshotProvider
        provider=GitSnapshotProvider(row['repo']);snap=provider.resolve(row['base'],row['head'])
        row['repo']=provider.identity
        row['snapshot_id']=snap.id
        if row.get('requirements'):
            import hashlib
            row['requirements']=str(Path(row['requirements']).resolve())
            row['requirements_sha256']=hashlib.sha256(read_bytes_bounded(row['requirements'],limit=1000000)).hexdigest()
    from core.review.worker import review_config
    from core.review.checkpoints import reviewer_identity
    plan=dict(reviewer_identity=reviewer_identity(),protocol='historical-python-pr-report-only-v1',cases=data['cases'],provider_configuration=review_config(),limits=dict(calls=12,seconds=300),native_authorization=False,labels_included=False)
    plan['plan_id']=digest(plan);write_json_atomic(output,plan);return plan


def run_static(plan_path,output_dir):
    plan=read_json_bounded(plan_path);identity=plan.pop('plan_id')
    if digest(plan)!=identity or plan.get('native_authorization') is not False:raise ValueError('invalid frozen plan')
    if set(plan)!={'protocol','cases','provider_configuration','limits','native_authorization','labels_included','reviewer_identity'} or plan['protocol']!='historical-python-pr-report-only-v1' or plan['labels_included'] is not False or plan['limits']!={'calls':12,'seconds':300}:raise ValueError('unsupported plan contract')
    if not isinstance(plan['cases'],list) or not 1<=len(plan['cases'])<=20:raise ValueError('bounded cases required')
    ids=set()
    for case in plan['cases']:
        if not isinstance(case,dict) or set(case)-(FIELDS|{'snapshot_id','requirements_sha256'}) or not {'id','repo','base','head','snapshot_id'}<=set(case):raise ValueError('invalid frozen case')
        if not isinstance(case['id'],str) or not re.fullmatch('[a-zA-Z0-9_-]{1,60}',case['id']) or case['id'] in ids:raise ValueError('unsafe case identity')
        ids.add(case['id'])
        if not all(re.fullmatch('[0-9a-fA-F]{40}',case[s]) for s in ('base','head')) or case.get('profile','graph_assisted') not in {'lexical','graph_assisted'}:raise ValueError('unsupported frozen inputs')
    from core.review.checkpoints import reviewer_identity
    if plan['reviewer_identity']!=reviewer_identity():raise ValueError('reviewer implementation changed')
    from core.review.worker import review_config
    if plan['provider_configuration']!=review_config():raise ValueError('configuration differs from frozen plan')
    root=Path(output_dir);root.mkdir(parents=True,exist_ok=False)
    rows=[]
    for case in plan['cases']:
        path=root/(case['id']+'.json')
        row=dict(case_id=case['id'],status='unattempted')
        try:
            from core.input.snapshot import GitSnapshotProvider
            import hashlib
            if GitSnapshotProvider(case['repo']).resolve(case['base'],case['head']).id!=case['snapshot_id']:raise ValueError('snapshot identity changed')
            if case.get('requirements') and hashlib.sha256(read_bytes_bounded(case['requirements'],limit=1000000)).hexdigest()!=case['requirements_sha256']:raise ValueError('requirement bytes changed')
            result=local_review(case['repo'],case['base'],case['head'],path,model=False,profile=case.get('profile','graph_assisted'),requirements=case.get('requirements'))
            row.update(status='completed',artifact=path.name,disposition=result.policy_outcome.review_disposition,
                inspection=result.inspection.model_dump(mode='json'),findings=len(result.product_findings),budget=result.provenance.get('budget'),cost=None,artifact_sha256=hashlib.sha256(read_bytes_bounded(path)).hexdigest(),hypotheses=sum(len(r.get('hypotheses',[])) for r in result.agent_runs),unresolved=result.unresolved)
        except Exception as exc:row.update(status='invalid_or_unavailable',reason=type(exc).__name__)
        rows.append(row);write_json_atomic(root/'index.json',dict(plan_id=identity,mode='static-only-no-inference',planned=len(plan['cases']),results=rows,unattempted=[r['id'] for r in plan['cases'][len(rows):]]))
    return rows


def score(index_path,adjudication_path,output):
    """Offline independent adjudication only. Never passed to reviewer/gateway."""
    index=read_json_bounded(index_path);judgments=read_json_bounded(adjudication_path)
    if not isinstance(judgments,list):raise ValueError('adjudication rows required')
    if type(index.get('planned')) is not int or index['planned']<1 or not isinstance(index.get('results'),list) or len(index['results'])>index['planned']:raise ValueError('invalid index denominator')
    results={}
    import hashlib
    for row in index['results']:
        if not isinstance(row,dict) or row.get('case_id') in results:raise ValueError('duplicate case index')
        if row.get('status')=='completed':
            path=(Path(index_path).parent/row['artifact']).resolve()
            if not path.is_relative_to(Path(index_path).parent.resolve()) or hashlib.sha256(read_bytes_bounded(path)).hexdigest()!=row['artifact_sha256']:raise ValueError('artifact binding mismatch')
            result=load_report(path)
            if len(result.product_findings)!=row['findings']:raise ValueError('finding denominator mismatch')
        results[row['case_id']]=row
    seen=set();totals=dict(tp=0,fp=0,fn=0,unassessed=0)
    rows=[]
    for row in judgments:
        if set(row)!={'case_id','tp','fp','fn','assessed','notes'} or row['case_id'] not in results or row['case_id'] in seen:raise ValueError('invalid adjudication identity')
        seen.add(row['case_id'])
        if any(type(row[k]) is not int or row[k]<0 for k in ('tp','fp','fn')):raise ValueError('invalid denominator')
        if type(row['assessed']) is not bool:raise ValueError('assessment must be explicit')
        if row['assessed'] is not True:
            if row['tp'] or row['fp'] or row['fn']:raise ValueError('unassessed cannot become analytical misses')
            totals['unassessed']+=1
        else:
            if results[row['case_id']]['status']!='completed':raise ValueError('unattempted case cannot be assessed')
            if row['tp']+row['fp']!=results[row['case_id']]['findings']:raise ValueError('published finding denominator mismatch')
            for k in ('tp','fp','fn'):totals[k]+=row[k]
        rows.append(row)
    totals['unassessed']+=index['planned']-len(seen)
    precision=totals['tp']/(totals['tp']+totals['fp']) if totals['tp']+totals['fp'] else None
    recall=totals['tp']/(totals['tp']+totals['fn']) if totals['tp']+totals['fn'] else None
    result=dict(plan_id=index['plan_id'],planned=index['planned'],adjudicated=len(seen),totals=totals,precision=precision,recall=recall,
                f1=2*totals['tp']/(2*totals['tp']+totals['fp']+totals['fn']) if 2*totals['tp']+totals['fp']+totals['fn'] else None,
                operational=dict(completed=sum(r['status']=='completed' for r in results.values()),inconclusive=sum(r.get('disposition')=='INCONCLUSIVE' for r in results.values()),invalid_or_unavailable=sum(r['status']!='completed' for r in results.values()),unattempted=index['planned']-len(results)),
                adjudication=rows,claim='offline adjudicated report-only results; no native quality qualification')
    write_json_atomic(output,result);return result

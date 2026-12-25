"""Optional, local, advisory review of one immutable task revision. No dispatch or sign-off."""
from pathlib import Path
import json,sys,hashlib,re,datetime as dt,tempfile
sys.dont_write_bytecode=True
def must(x,field):
    if not x: raise ValueError(field)
def text(x):
    return isinstance(x,str) and x and x.strip()==x and x.isprintable()
def prose(x):
    return isinstance(x,str) and bool(x.strip()) and all(c.isprintable() or c in "\n\r\t" for c in x)
def names(x,nonempty=True):
    must(isinstance(x,list) and (not nonempty or x) and all(text(i) for i in x) and len(set(x))==len(x),'invalid list')
    return set(x)
def unique(items):
    d={}
    for k,v in items:
        must(k not in d,'duplicate JSON key')
        d[k]=v
    return d
def load(p):
    must(p.stat().st_size<=2**20,'input too large')
    return json.loads(p.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
def stamp(s):
    must(text(s),'timestamp')
    t=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
    must(t.tzinfo,'timezone required')
    return t
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(folder,project=None,pack=None):
    base=Path(folder).resolve(strict=True)
    def local(name):
        must(text(name) and not Path(name).drive and not Path(name).root and '..' not in Path(name).parts,'relative path')
        p=(base/name).resolve(strict=True)
        must(p.is_relative_to(base) and p.is_file(),'local file required')
        return p
    task=load(local('task.json'))
    key=('project','task_id','revision','attempt','build','environment','claim')
    must(all(text(task[k])for k in key),'scope')
    must(project is None or task['project']==project,'wrong project')
    lead=task['lead'];worker=task['worker']
    required=names(task['items'])
    must(text(lead) and text(worker) and text(task['source_sha256']),'owner')
    must(type(task['high_risk']) is bool and type(task['new_information']) is bool,'risk and information')
    high=task['high_risk'];dual=task['new_information']
    problems=[];notes=[]
    def expect(condition,code):
        if not condition:problems.append(code)
    def record(file):
        x=load(local(file))
        expect(all(x.get(k)==task[k] for k in key),file+':scope')
        expect(x.get('source_sha256')==task['source_sha256'],file+':revision')
        return x
    must(local('source.txt').stat().st_size>0,'empty source')
    expect(digest(local('source.txt'))==task['source_sha256'],'source_drift')
    expect(task['state']=='active','stopped_or_revoked')
    due=stamp(task['recheck_at'])
    if due<=dt.datetime.now(dt.timezone.utc):notes.append('check_current_attempt_no_retry')
    if high:expect(text(task.get('authority_ref')),'authorization_reference_required')
    route='F' if dual else 'C'
    def outcome(stage):
        return dict(route=route,lead=lead,stage=stage,status='REVIEW' if problems else 'READY_FOR_REVIEW',
                    issues=problems,notes=notes,dispatch=False,accepted=False)
    order=record('order.json')
    expect(order.get('issuer')==lead and order.get('recipient')==worker,'dispatch_owner')
    expect(all(chr(96) not in owner for owner in (lead,worker,order.get('recipient') or '')),'recipient_markup')
    expect(names(order['items'])==required,'order_coverage')
    expect(prose(order['action']),'action')
    expect(names(order['limits'],False)==names(task['limits'],False),'limits_changed')
    expect(not re.search(r'(?i)(?:派单|执行单|分派|assign|dispatch)[^\r\n]{0,120}\x60+@[^ \r\n\x60]+\x60+',order['action']),'recipient_markup')
    if pack:
        sys.path.insert(0,str(pack))
        try:
            from nevertwice import Guard
            g=Guard(packs=['lead-review'],record_ledger=False)
            decision=g.check_final(order['action'],cwd=str(base))
            if decision.kind=='warn':notes.append('check_recipient_markup')
        finally:sys.path.pop(0)
    if dual:
        a,b=record('first.json'),record('second.json')
        seats={a['seat'],b['seat']}
        expect(len(seats)==2 and lead in seats and (not task.get("opponent") or seats=={lead,task["opponent"]}) and all(text(s) for s in seats),'distinct_review_seats')
        for x in (a,b):
            expect(all(prose(x.get(k))for k in ('proposal','basis','counterexample')),'incomplete_first_answer')
        y=record('exchange.json')
        expect(stamp(y['at'])>=max(stamp(a['at']),stamp(b['at'])),'premature_exchange')
        expect(y['drafts']==[digest(local(n))for n in ('first.json','second.json')],'changed_drafts')
        expect(names([z['seat']for z in y['responses']])==seats,'missing_response')
        for z in y['responses']:
            expect(prose(z['challenge']) and prose(z['evidence']),'empty_challenge')
            expect(z['status'] in ('addressed','retained') and text(z['resolution']),'unresolved_objection')
            if z['status']=='retained':expect(z['resolution'] in task['limits'],'dissent_dropped')
        expect(y['decider']==lead and y['action']==order['action'] and prose(y['reason']),'decision_mismatch')
    must(isinstance(order['new_claims'],list),'new claims')
    for c in order['new_claims']:
        expect(text(c['claim']) and digest(local(c['evidence']))==c['sha256'],'new_claim_unverified')
    if task['stage']=='order':return outcome('order')
    must(task['stage']=='handoff','stage')
    r=record('receipt.json')
    import importlib.util
    spec=importlib.util.spec_from_file_location('workflow_local',Path(__file__).with_name('verify_workflow.py'))
    v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
    expect(not v.validate_evidence_json(local('receipt.json')),'receipt_format')
    expect(worker==r['worker'] and r['status']=='completed','execution_not_complete')
    expect(worker in names(r['delivered_to']),'delivery_unverified')
    expect(names(r['items'])==required and r['coverage']['compared']>=len(required) and r['coverage']['executed']>=len(required),'coverage')
    def evidence(row):
        p=local(row['path'])
        return p.stat().st_size>0 and digest(p)==row['sha256']
    expect(names([x['item'] for x in r['proof']])==required and all(evidence(x)for x in r['proof']),'evidence_mismatch')
    review=record('review.json')
    expect(text(review['reviewer'])and review['reviewer'] not in {worker,lead},'self_review')
    expect(review['receipt_sha256']==digest(local('receipt.json')),'receipt_changed')
    expect(names(review['verified'])==required and review['decision']=='verified','review_incomplete')
    expect(stamp(review['at'])>=stamp(r['timestamp']),'review_predates_result')
    must(type(task.get('counts_required',False)) is bool,'counts_required')
    if task.get('counts_required') or any(k in r or k in review for k in ['passed','total']):
        expect(all(type(x.get(f)) is int for x in [r,review] for f in ['passed','total']) and
               r['total']>0 and r['total']==r['passed']==review['total']==review['passed'],'count_conflict')
    return outcome('handoff')
def run(folder,project=None,pack=None):
    try:result=check(folder,project,pack)
    except Exception as exc:
        result=dict(status='REVIEW',issues=['input_error:'+type(exc).__name__+(':'+str(exc)[:80] if isinstance(exc,(KeyError,ValueError)) else '')],dispatch=False,accepted=False)
    print(json.dumps(result,ensure_ascii=False))
    return 0 if result['status']=='READY_FOR_REVIEW' else 2
def selftest():
    with tempfile.TemporaryDirectory()as t:
        d=Path(t);(d/'source.txt').write_bytes(b'check two')
        z=dict(project='sample',task_id='A',revision='1',attempt='1',build='B',environment='test',claim='verify',
            source_sha256=digest(d/'source.txt'),items=['one','two'],limits=['no release'])
        def save(f,x):(d/f).write_text(json.dumps(x),encoding='utf8')
        save('task.json',dict(z,lead='owner',worker='worker',state='active',high_risk=False,new_information=False,stage='order',recheck_at='2030-01-01T00:00:00Z'))
        order=dict(z,issuer='owner',recipient='worker',action='verify',new_claims=[])
        save('order.json',order)
        must(check(d)['status']=='READY_FOR_REVIEW','legitimate')
        must(prose('first\nsecond') and not prose(' \n ') and not text('a\nb'),'multiline prose only')
        save('order.json',dict(order,action='派单 '+chr(96)+'@worker'+chr(96)))
        must('recipient_markup' in check(d)['issues'],'recipient markup without rulepack')
        for bad in [dict(issuer='other'),dict(items=['one']),dict(revision='0'),dict(limits=[]),dict(recipient='')]:
            save('order.json',dict(order,**bad))
            must(check(d)['status']=='REVIEW','invalid order')
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('packet',type=Path);p.add_argument('--project');p.add_argument('--rules',type=Path)
    args=p.parse_args()
    sys.exit(run(args.packet,args.project,args.rules))


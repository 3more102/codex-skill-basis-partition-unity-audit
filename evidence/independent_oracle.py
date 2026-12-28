import json,sys,tempfile,subprocess,random
from fractions import Fraction
from pathlib import Path
script=Path(sys.argv[1]).resolve();rng=random.Random(34120);rows=[]
for i in range(40):
 n=rng.randrange(2,8);d=1+i%3
 weights=[Fraction(rng.randrange(-12,13),12) for _ in range(n-1)];weights.append(1-sum(weights));coords=[[Fraction(rng.randrange(-40,41),4) for _ in range(d)] for _ in range(n)];repro=[sum(w*x[j] for w,x in zip(weights,coords)) for j in range(d)]
 for mode in range(6):
  ws=weights[:];target=repro[:]; claims={"sum":"1","partition_pass":True,"reproduced_coordinate":list(map(str,repro)),"linear_pass":True}
  if mode==1: ws[-1]+=Fraction(1,12); claims['sum']=str(sum(ws));claims['partition_pass']=False;new=[sum(w*x[j] for w,x in zip(ws,coords)) for j in range(d)];claims['reproduced_coordinate']=list(map(str,new));claims['linear_pass']=new==target
  if mode==2:target[0]+=1;claims['linear_pass']=False
  if mode==3:claims.pop('sum')
  if mode==4:claims['reproduced_coordinate'][0]=str(repro[0]+1)
  if mode==5:claims['partition_pass']=False
  doc={'schema_version':1,'basis_count':n,'basis_coordinates':[[str(v) for v in x] for x in coords],'samples':[{'id':'p','weights':list(map(str,ws)),'coordinate':list(map(str,target)),'claims':claims}]}
  actual_sum=sum(ws);actual_repro=[sum(w*x[j] for w,x in zip(ws,coords)) for j in range(d)]; actual_partition=actual_sum==1;actual_linear=actual_repro==target
  expected='PASS' if mode==0 else 'REVIEW' if mode==3 else 'FAIL'; code={'PASS':0,'FAIL':1,'REVIEW':2}[expected]
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'fixture.json';p.write_text(json.dumps(doc));orig=p.read_bytes();cmd=[sys.executable,str(script),str(p)];a=subprocess.run(cmd,capture_output=True,text=True);b=subprocess.run(cmd,capture_output=True,text=True);assert (a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr);assert p.read_bytes()==orig;assert a.returncode==code,(i,mode,a.returncode,a.stderr,a.stdout);v=json.loads(a.stdout);s=v['samples'][0];assert Fraction(s['sum'])==actual_sum;assert s['partition_pass']==actual_partition;assert list(map(Fraction,s['reproduced_coordinate']))==actual_repro;assert s['linear_pass']==actual_linear;assert s['status']==expected,(i,mode,s);assert set(s['missing_claims'])==({'sum'} if mode==3 else set());assert set(x['field'] for x in s['contradictions'])==({'reproduced_coordinate'} if mode==4 else {'partition_pass'} if mode==5 else set());rows.append({'case':i,'mode':mode,'status':expected,'sum':str(actual_sum),'linear':actual_linear,'partition':actual_partition})
print(json.dumps({'cases':len(rows),'repeated':len(rows),'rows':rows},sort_keys=True,separators=(',',':')))

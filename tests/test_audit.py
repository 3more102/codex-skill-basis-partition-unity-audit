"""CLI regression tests; seeded exact oracle uses integer cross-products."""
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CLI = Path(__file__).resolve().parents[1]/".agents/skills/basis-partition-unity-audit/scripts/audit.py"
spec = importlib.util.spec_from_file_location("audit_helper",CLI)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


def document(weights=("1/2","0.5"), claims=True, coordinates=False):
    row={"id":"s","weights":list(weights)}
    out={"schema_version":1,"basis_count":len(weights),"samples":[row]}
    if claims:
        row["claims"]={"sum":"1","partition_pass":True}
    if coordinates:
        out["basis_coordinates"]=[["0"],["1"]]
        row["coordinate"]=["1/2"]
        if claims:
            row["claims"].update(reproduced_coordinate=["0.5"],linear_pass=True)
    return out


def exact_ratio(a,b):
    g=math.gcd(a,b)
    a,b=a//g,b//g
    return str(a) if b==1 else f"{a}/{b}"


class AuditTest(unittest.TestCase):
    def invoke(self,obj=None,raw=None):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"input.json"
            path.write_bytes(raw if raw is not None else json.dumps(obj).encode())
            run=subprocess.run([sys.executable,str(CLI),str(path)],capture_output=True,text=True,timeout=5)
            self.assertEqual(run.stderr,"")
            return run.returncode,json.loads(run.stdout)

    def invalid(self,obj=None,raw=None):
        code,out=self.invoke(obj,raw)
        self.assertEqual((code,out["status"]),(3,"INVALID"))

    def test_pass_without_coordinate(self):
        rc,out=self.invoke(document())
        self.assertEqual((rc,out["samples"][0]["sum"]),(0,"1"))

    def test_pass_coordinates(self):
        rc,out=self.invoke(document(coordinates=True))
        self.assertEqual((rc,out["samples"][0]["reproduced_coordinate"]),(0,["1/2"]))

    def test_exact_decimals(self):
        value=document(("0.1","0.2","0.7"))
        self.assertEqual(self.invoke(value)[0],0)

    def test_signed_weights(self):
        value=document(("-1/2","1.5"),coordinates=True)
        row=value["samples"][0]; row["coordinate"]=["3/2"]
        row["claims"]["reproduced_coordinate"]=["1.5"]
        self.assertEqual(self.invoke(value)[0],0)

    def test_rational_not_approximate(self):
        value=document(("0.333333333333","2/3"))
        rc,out=self.invoke(value)
        self.assertEqual(rc,1)
        self.assertEqual(out["samples"][0]["sum"],"2999999999999/3000000000000")

    def test_known_partition_failure_correct_claim(self):
        value=document(("1/3","1/3"))
        value["samples"][0]["claims"]={"sum":"2/3","partition_pass":False}
        rc,out=self.invoke(value)
        self.assertEqual((rc,out["samples"][0]["contradictions"]),(1,[]))

    def test_linear_failure_independent(self):
        value=document(coordinates=True)
        value["samples"][0]["coordinate"]=["0.25"]
        rc,out=self.invoke(value)
        self.assertEqual((rc,out["samples"][0]["partition_pass"],out["samples"][0]["linear_pass"]),(1,True,False))

    def test_claims_canonical_equality(self):
        value=document(coordinates=True)
        value["samples"][0]["claims"].update(sum="2/2",reproduced_coordinate=["2/4"])
        self.assertEqual(self.invoke(value)[0],0)

    def test_claim_contradiction(self):
        value=document()
        value["samples"][0]["claims"]["sum"]="2"
        rc,out=self.invoke(value)
        self.assertEqual((rc,out["samples"][0]["contradictions"]), (1,[{"field":"sum","claimed":"2","observed":"1"}]))

    def test_missing_claims(self):
        value=document(claims=False,coordinates=True)
        rc,out=self.invoke(value)
        self.assertEqual((rc,out["samples"][0]["missing_claims"]),(2,["sum","partition_pass","reproduced_coordinate","linear_pass"]))

    def test_fail_higher_priority(self):
        self.assertEqual(self.invoke(document(("0","0"),claims=False))[0],1)

    def test_seeded_exact_oracle(self):
        rng=random.Random(34)
        for dim in (1,2,3):
            n=7; basis=[[rng.randrange(-20,21) for d in range(dim)] for i in range(n)]
            den=35; cd=11
            raw={"schema_version":1,"basis_count":n,
                 "basis_coordinates":[[f"{x}/{cd}" for x in v] for v in basis],"samples":[]}
            expected=[]
            for trial in range(120):
                numer=[rng.randrange(-8,19) for i in range(n-1)]
                numer.append(den-sum(numer)+(trial%11==0))
                total=exact_ratio(sum(numer),den)
                coord=[exact_ratio(sum(numer[i]*basis[i][d] for i in range(n)),den*cd) for d in range(dim)]
                target=coord[:]
                linear=trial%13!=0
                if not linear:
                    target[0]="9999"
                partition=sum(numer)==den
                claims={"sum":total,"partition_pass":partition,"reproduced_coordinate":coord,"linear_pass":linear}
                if trial%17==0: claims["partition_pass"]=not partition
                if trial%19==0: claims.pop("sum")
                status="FAIL" if not partition or not linear or trial%17==0 else "REVIEW" if trial%19==0 else "PASS"
                raw["samples"].append({"id":f"p{trial}","weights":[f"{x}/{den}" for x in numer],
                                       "coordinate":target,"claims":claims})
                expected.append((total,partition,coord,linear,status))
            rc,out=self.invoke(raw)
            self.assertEqual(rc,1)
            self.assertEqual([(p["sum"],p["partition_pass"],p["reproduced_coordinate"],p["linear_pass"],p["status"]) for p in out["samples"]],expected)

    def test_aggregate_review(self):
        v=document(); other=document(claims=False)["samples"][0]; other["id"]="q"; v["samples"].append(other)
        self.assertEqual(self.invoke(v)[0],2)

    def test_aggregate_fail(self):
        v=document(claims=False); other=document(("0","0"),claims=False)["samples"][0]; other["id"]="q"; v["samples"].append(other)
        self.assertEqual(self.invoke(v)[0],1)

    def test_duplicate_keys(self):
        self.invalid(raw=b'{"schema_version":1,"basis_count":2,"basis_count":2,"samples":[]}')

    def test_duplicate_ids(self):
        v=document(); v["samples"]*=2; self.invalid(v)

    def test_bad_id(self):
        v=document(); v["samples"][0]["id"]="2bad"; self.invalid(v)

    def test_unknown_field(self):
        v=document(); v["typo"]=1; self.invalid(v)

    def test_bool_version(self):
        v=document(); v["schema_version"]=True; self.invalid(v)

    def test_bool_basis_count(self):
        v=document(); v["basis_count"]=True; self.invalid(v)

    def test_bad_weight_size(self):
        v=document(); v["samples"][0]["weights"].append("0"); self.invalid(v)

    def test_weight_bad_numeric_types(self):
        for value in (True,False,None,1,0.5):
            with self.subTest(value=value): self.invalid(document((value,"1")))

    def test_weight_bad_lexical_forms(self):
        for value in ("1e0","01","+1"," 1","1 ","1.","1/0","1/-2","0/00","1/0002","1234567890123","0.1234567890123","١"):
            with self.subTest(value=value): self.invalid(document((value,"1")))

    def test_missing_required_coordinate(self):
        v=document(coordinates=True); del v["samples"][0]["coordinate"]; self.invalid(v)

    def test_coordinate_without_basis(self):
        v=document(); v["samples"][0]["coordinate"]=["1"]; self.invalid(v)

    def test_basis_dimension_mismatch(self):
        v=document(coordinates=True); v["basis_coordinates"][1]=["1","0"]; self.invalid(v)

    def test_sample_dimension_mismatch(self):
        v=document(coordinates=True); v["samples"][0]["coordinate"]=["0","0"]; self.invalid(v)

    def test_claim_dimension_mismatch(self):
        v=document(coordinates=True); v["samples"][0]["claims"]["reproduced_coordinate"]=["0","0"]; self.invalid(v)

    def test_linear_claim_without_basis(self):
        v=document(); v["samples"][0]["claims"]["linear_pass"]=True; self.invalid(v)

    def test_pass_claim_wrong_type(self):
        v=document(); v["samples"][0]["claims"]["partition_pass"]=1; self.invalid(v)

    def test_claim_object_null(self):
        v=document(); v["samples"][0]["claims"]=None; self.invalid(v)

    def test_sample_bound(self):
        v=document(); v["samples"]=[dict(id=f"p{i}",weights=["0","1"]) for i in range(513)]; self.invalid(v)

    def test_basis_bound(self):
        v=document(); v["basis_count"]=129; self.invalid(v)

    def test_total_weight_bound(self):
        v={"schema_version":1,"basis_count":128,"samples":[dict(id=f"p{i}",weights=["0"]*128) for i in range(129)]}
        self.invalid(v)

    def test_empty_samples(self):
        v=document(); v["samples"]=[]; self.invalid(v)

    def test_nonstandard_float_nan(self):
        self.invalid(raw=b'{"schema_version":NaN,"basis_count":1,"samples":[]}')
        self.invalid(raw=b'{"schema_version":1.0,"basis_count":1,"samples":[]}')

    def test_invalid_utf8(self):
        self.invalid(raw=b'\xff')

    def test_deep_json(self):
        self.invalid(raw=b'['*2000+b']'*2000)

    def test_oversize(self):
        self.invalid(raw=b' '*((1<<20)+1))

    def test_symlink_fifo_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory); f=d/"input"; f.write_text("{}")
            s=d/"symlink"; s.symlink_to(f); q=d/"fifo"; os.mkfifo(q)
            for p in (s,q,d):
                with self.subTest(path=p):
                    run=subprocess.run([sys.executable,str(CLI),str(p)],capture_output=True,timeout=2)
                    self.assertEqual(run.returncode,3)

    def test_changed_pre_open(self):
        with tempfile.TemporaryDirectory() as directory:
            f=Path(directory)/"input"; f.write_text("{}")
            original=os.open
            def change(path,*args):
                f.write_text('{"x":1}')
                return original(path,*args)
            with patch.object(helper.os,"open",change):
                with self.assertRaisesRegex(helper.Invalid,"before open"): helper.read_stable(f)

    def test_changed_during_read(self):
        with tempfile.TemporaryDirectory() as directory:
            f=Path(directory)/"input"; f.write_text("{}")
            original=os.read; altered=False
            def change(fd,n):
                nonlocal altered
                if not altered:
                    altered=True; f.write_text('{"x":1}')
                return original(fd,n)
            with patch.object(helper.os,"read",change):
                with self.assertRaisesRegex(helper.Invalid,"during read"): helper.read_stable(f)

    def test_replaced_path_after_read(self):
        with tempfile.TemporaryDirectory() as directory:
            f=Path(directory)/"input"; f.write_text("{}"); g=Path(directory)/"new"; g.write_text("{}")
            original=os.read
            def change(fd,n):
                chunk=original(fd,n)
                if not chunk: os.replace(g,f)
                return chunk
            with patch.object(helper.os,"read",change):
                with self.assertRaisesRegex(helper.Invalid,"during read"): helper.read_stable(f)


if __name__=="__main__": unittest.main()

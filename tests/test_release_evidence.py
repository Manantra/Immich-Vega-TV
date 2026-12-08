# SPDX-License-Identifier: GPL-3.0-only
import copy
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location("evidence",Path(__file__).resolve().parents[1]/"scripts/check-release-evidence.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class EvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.record={"schema":1,"source_commit":None,"target_architectures":[],"artifacts":{},"gates":{g:{"status":"open"} for g in m.GATES}}
    def ref(self,name,data):
        (self.root/name).write_bytes(data)
        return {"path":name,"sha256":hashlib.sha256(data).hexdigest()}
    def candidate(self):
        self.record.update(source_commit="a"*40,target_architectures=["armv7"],artifacts={"armv7":self.ref("test.vpkg",b"synthetic package")})
        return m.evaluate(self.record,self.root)["scope"]
    def accept(self,scope):
        ref=self.ref("review.txt",b"synthetic evidence; not actual approval")
        for g in m.GATES:self.record["gates"][g]={"status":"accepted","scope":scope,"reviewed_by":"Fixture reviewer","reviewed_at":"2020-01-01T00:00:00+00:00","evidence":[ref]}
    def test_empty_template_is_blocked(self):
        r=m.evaluate(self.record,self.root)
        self.assertFalse(r["ready_for_manual_review"]);self.assertEqual(r["open_gates"],list(m.GATES))
    def test_candidate_with_open_gate_stays_blocked(self):
        scope=self.candidate();self.accept(scope)
        self.record["gates"]["R02"]={"status":"open"}
        self.assertFalse(m.evaluate(self.record,self.root)["ready_for_manual_review"])
    def test_complete_fixture_only_ready_for_manual_review(self):
        scope=self.candidate();self.accept(scope)
        self.assertTrue(m.evaluate(self.record,self.root)["ready_for_manual_review"])
    def test_stale_commit_or_artifact_invalidates_reviews(self):
        scope=self.candidate();self.accept(scope)
        self.record["source_commit"]="b"*40
        with self.assertRaises(ValueError):m.evaluate(self.record,self.root)
        self.record["source_commit"]="a"*40
        self.record["artifacts"]["armv7"]=self.ref("test.vpkg",b"changed")
        with self.assertRaises(ValueError):m.evaluate(self.record,self.root)
    def test_missing_architecture_and_gate_rejected(self):
        self.candidate();self.record["target_architectures"].append("aarch64")
        self.assertEqual(m.evaluate(self.record,self.root)["missing_architectures"],["aarch64"])
        del self.record["gates"]["R02"]
        with self.assertRaises(ValueError):m.evaluate(self.record,self.root)
    def test_modified_evidence_and_symlink_rejected(self):
        scope=self.candidate();self.accept(scope)
        ref=self.record["gates"]["R02"]["evidence"][0]
        (self.root/"review.txt").write_bytes(b"modified")
        with self.assertRaises(ValueError):m.evaluate(self.record,self.root)
        (self.root/"review.txt").unlink()
        (self.root/"review.txt").symlink_to(self.root/"test.vpkg")
        with self.assertRaises(ValueError):m.evaluate(self.record,self.root)
        ref["path"]="../outside"
        with self.assertRaises(ValueError):m.evaluate(self.record,self.root)
    def test_fake_review_timestamp_and_placeholder_reviewer_rejected(self):
        scope=self.candidate();self.accept(scope)
        entry=self.record["gates"]["R02"];original=copy.deepcopy(entry)
        for key,value in (("reviewed_at","2999-01-01T00:00:00+00:00"),("reviewed_at","2020-01-01"),("reviewed_by","TBD")):
            entry.update(original);entry[key]=value
            with self.assertRaises(ValueError):m.evaluate(self.record,self.root)
if __name__=="__main__":unittest.main()

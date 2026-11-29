import os,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from shamlan_ai.core import ShamlanCore
from shamlan_ai.memory import MemoryStore
from shamlan_ai.verification import assess_claim
from shamlan_ai.advisors import Advice,compare_advice,configured_advisors
from shamlan_ai.research import ResearchEngine
from shamlan_ai.evaluation import validate_candidate

class VerificationTests(unittest.TestCase):
 def test_no_sources_candidate(self):
  r=assess_claim("Claim",[]);self.assertEqual(r.status,"candidate");self.assertFalse(r.evidence_sufficient)
 def test_model_answer_alone_candidate(self):
  self.assertEqual(assess_claim("model answer",["model"],independent_sources=0).status,"candidate")
 def test_conflict_classification(self):
  r=assess_claim("X",["a","b"],independent_sources=2,contains_contradiction=True)
  self.assertEqual(r.status,"conflicted");self.assertLessEqual(r.confidence,.35)
 def test_two_sources_are_eligible_not_auto_saved(self):
  self.assertEqual(assess_claim("X",["a","b"],independent_sources=2).status,"verified")

class MemoryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.store=MemoryStore(Path(self.tmp.name)/"m.db")
 def tearDown(self):self.tmp.cleanup()
 def test_owner_review_required(self):
  i=self.store.add_candidate("T","Fact",["url"],.6,"useful")
  self.assertEqual(len(self.store.search()),0);self.store.review(i,True);self.assertEqual(len(self.store.search()),1)
 def test_conflicted_excluded(self):
  i=self.store.add_candidate("T","Fact",["url"],.3,"useful");self.store.set_conflicted(i)
  self.assertEqual(self.store.search(),[])
 def test_layers_and_sources(self):
  self.store.remember_short("s","user","hello");self.assertEqual(self.store.short_history("s")[0]["content"],"hello")
  self.store.add_experience("goal","done");self.store.add_error("oops","fixed")
  self.store.record_source("https://example.org","Example","web");self.store.add_owner_note("owner")
  stats=self.store.stats()
  self.assertEqual(stats["experiences"],1);self.assertEqual(stats["errors"],1);self.assertEqual(stats["sources"],1)
 def test_legacy_migration_preserves_rows_and_supports_conflict(self):
  legacy=Path(self.tmp.name)/"legacy.db"
  with sqlite3.connect(legacy) as db:
   db.execute("""CREATE TABLE knowledge(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,content TEXT NOT NULL,
    sources_json TEXT NOT NULL DEFAULT '[]',confidence REAL NOT NULL,usefulness TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('candidate','verified','rejected')),created_at TEXT NOT NULL,reviewed_at TEXT)""")
   db.execute("INSERT INTO knowledge(title,content,sources_json,confidence,usefulness,status,created_at) VALUES('old','kept','[]',.2,'x','candidate','now')")
   db.execute("CREATE TABLE owner_notes(id INTEGER PRIMARY KEY AUTOINCREMENT,note TEXT NOT NULL,created_at TEXT NOT NULL)")
  migrated=MemoryStore(legacy);self.assertEqual(migrated.pending()[0]["content"],"kept")
  migrated.set_conflicted(migrated.pending()[0]["id"]);self.assertEqual(migrated.stats()["knowledge"],1)

class CoreTests(unittest.TestCase):
 def test_owner_instruction_local(self):
  with tempfile.TemporaryDirectory() as d:
   c=ShamlanCore(MemoryStore(Path(d)/"m.db"));self.assertIn("لم يتم إرسال",c.owner_instruction("private"))
 def test_plan_ask_and_candidate(self):
  with tempfile.TemporaryDirectory() as d:
   c=ShamlanCore(MemoryStore(Path(d)/"m.db"));self.assertEqual(len(c.plan("goal")),5)
   self.assertEqual(c.ask("hello")["mode"],"offline-core")
   c.submit_knowledge("model","answer",["model"],0)
   self.assertEqual(c.memory.pending()[0]["status"],"candidate")

class AdvisorTests(unittest.TestCase):
 def test_empty_advisors(self):
  with patch.dict(os.environ,{},clear=True):self.assertEqual(configured_advisors(),[])
 def test_disagreement_and_warning(self):
  result=compare_advice([Advice("a","yes",[]),Advice("b","no",[])])
  self.assertTrue(result["disagreement_detected"]);self.assertIn("unverified",result["warning"])

class ResearchTests(unittest.TestCase):
 def test_offline_partial(self):
  with tempfile.TemporaryDirectory() as d:
   engine=ResearchEngine(MemoryStore(Path(d)/"m.db"))
   with patch.object(engine,"_get",side_effect=OSError("offline")):r=engine.search("x",["wikipedia"])
   self.assertTrue(r["offline_or_partial"]);self.assertEqual(r["results"],[])

class EvaluationTests(unittest.TestCase):
 def test_candidate_must_be_in_repo(self):
  with tempfile.TemporaryDirectory() as d,tempfile.NamedTemporaryFile(suffix=".py") as f:
   with self.assertRaises(ValueError):validate_candidate(f.name,d)

if __name__=="__main__":unittest.main()

from shamlan_ai.agent import AnswerEngine
from shamlan_ai.learning import LearningMemory

class AgentAndLearningTests(unittest.TestCase):
 def test_no_model_fallback_and_survival_memory(self):
  with tempfile.TemporaryDirectory() as d:
   store=MemoryStore(Path(d)/"memory.db")
   with patch("shamlan_ai.agent.configured_advisors",return_value=[]):
    result=AnswerEngine(store).answer("ما هي النواة؟","session")
   self.assertEqual(result["mode"],"offline-limited")
   recalled=LearningMemory(store.path).recall("question_answering")
   self.assertEqual(recalled["survival"][0]["outcome"],"no_model")
 def test_error_memory_deduplicates(self):
  with tempfile.TemporaryDirectory() as d:
   learning=LearningMemory(Path(d)/"memory.db")
   first=learning.record_error("network:timeout","Timeout")
   second=learning.record_error("network:timeout","Timeout again")
   self.assertEqual(first,second)
   self.assertEqual(learning.recall()["errors"][0]["occurrences"],2)
 def test_survival_memory_records_pass_and_failure(self):
  with tempfile.TemporaryDirectory() as d:
   learning=LearningMemory(Path(d)/"memory.db")
   learning.record_survival("deployment","passed",{"tests":12})
   learning.record_survival("deployment","rolled_back",{"reason":"regression"})
   self.assertEqual([x["outcome"] for x in learning.recall()["survival"]],["rolled_back","passed"])

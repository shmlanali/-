import os
import json
import threading
import urllib.request
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shamlan_ai.brain import AnswerEngine
from shamlan_ai.agent import AnswerEngine as IntegratedAnswerEngine
from shamlan_ai.advisors import Advice
from shamlan_ai.evolution import apply_candidate, restore_extension
from shamlan_ai.memory import MemoryStore
from shamlan_ai.core import ShamlanCore
from shamlan_ai.tools import safe_calculate
from shamlan_ai.workflows import WorkflowEngine, validate_workflow
from shamlan_ai.web import serve, create_server
from shamlan_ai.workspace import Workspace



class WorkflowChainingTests(unittest.TestCase):
    def test_later_step_receives_previous_result(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            workflow = {"name":"explain-calc","description":"calculate then explain","steps":[
                {"tool":"calculator.evaluate","input":"2+2"},
                {"tool":"language.generate","input":"Explain result {{step1}} in context of {{input}}"}
            ]}
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"fake"}), patch("shamlan_ai.workflows.LocalModel.generate", return_value="The answer is four") as generate:
                engine = WorkflowEngine(core)
                engine._dry_run(workflow)
                skill_id = core.memory.add_skill("explain-calc","calculate then explain",json.dumps(workflow))
                core.memory.review_skill(skill_id,True)
                result = engine.run("explain-calc","a simple addition")
            self.assertEqual(result["outputs"][0]["result"],4)
            self.assertIn("4",generate.call_args.args[0])
            self.assertIn("a simple addition",generate.call_args.args[0])

    def test_workflow_cannot_reference_future_or_current_steps(self):
        with self.assertRaises(ValueError):
            validate_workflow({"name":"bad","description":"forward ref","steps":[
                {"tool":"calculator.evaluate","input":"{{step2}}"},
                {"tool":"calculator.evaluate","input":"2+2"}
            ]})

class WorkspaceTests(unittest.TestCase):
    def test_create_read_and_list_within_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory) / "safe")
            result = workspace.create("notes/hello.txt\nHello SHAMLAN")
            self.assertTrue(result["created"])
            self.assertEqual(workspace.read("notes/hello.txt")["content"],"Hello SHAMLAN")
            self.assertEqual(workspace.list("notes")[0]["name"],"hello.txt")


    def test_workspace_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = Workspace(root / "workspace")
            outside = root / "outside"
            outside.mkdir()
            (outside / "secret.txt").write_text("secret",encoding="utf-8")
            (workspace.root / "link").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                workspace.read("link/secret.txt")

    def test_workspace_rejects_path_traversal_and_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory) / "safe")
            with self.assertRaises(ValueError):
                workspace.read("../secret.txt")
            workspace.create("existing.txt\nfirst")
            with self.assertRaises(FileExistsError):
                workspace.create("existing.txt\nsecond")

    def test_workflow_dry_run_does_not_create_files(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            with patch.dict(os.environ, {"SHAMLAN_WORKSPACE":str(Path(directory) / "workspace")}):
                workflow = {"name":"create-note","description":"create a note","steps":[{"tool":"workspace.create","input":"note.txt\n{{input}}"}]}
                WorkflowEngine(core)._dry_run(workflow)
                self.assertFalse((Path(directory) / "workspace" / "note.txt").exists())
                result = WorkflowEngine(core)
                sid = core.memory.add_skill("create-note","create a note",json.dumps(workflow))
                core.memory.review_skill(sid,True)
                executed = result.run("create-note","actual content")
                self.assertTrue(executed["outputs"][0]["result"]["created"])
                self.assertEqual((Path(directory) / "workspace" / "note.txt").read_text(), "actual content")

class ExtendedMemoryTests(unittest.TestCase):
    def test_semantic_memory_and_retrieval(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            memory.remember_semantic("preference", "language", "Arabic", .9)
            items = memory.retrieve_context("language")
            self.assertTrue(any("Arabic" in item["text"] for item in items))
            self.assertIn("semantic_memory", memory.stats())
            memory.add_experience("workflow deployment", "success", {"version":"v2"})
            self.assertTrue(any(item["kind"]=="past_experience" for item in memory.retrieve_context("workflow")))

    def test_survival_and_error_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            error_id = memory.add_error("server down")
            memory.resolve_error(error_id, "restart service")
            memory.record_survival("core", "0.3", "healthy")
            self.assertTrue(any("restart service" in item["text"] for item in memory.retrieve_context("server")))
            self.assertEqual(memory.stats()["survival_memory"], 1)
            memory.record_survival("evolution", "v4", "healthy")
            memory.record_source("https://example.org/paper", "Paper on evolution", "research")
            skill = memory.add_skill("recover", "recover failed changes", "restore backup")
            memory.review_skill(skill, True)
            recalled = memory.retrieve_context("evolution", limit=20)
            self.assertTrue(any(x["kind"] == "survival_memory" for x in recalled))
            self.assertTrue(any(x["kind"] == "source_reference" for x in memory.retrieve_context("paper", 20)))
            self.assertTrue(any(x["kind"] == "approved_skill" for x in memory.retrieve_context("recover", 20)))

class SkillMemoryTests(unittest.TestCase):

    def test_skill_requires_owner_review_before_reuse(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            skill_id = memory.add_skill("summarize", "Summarize a document", "Extract thesis then key points")
            self.assertEqual(memory.search_skills(active_only=True), [])
            memory.review_skill(skill_id, True)
            self.assertEqual(memory.search_skills(active_only=True)[0]["name"], "summarize")

class SkillVersionTests(unittest.TestCase):

    def test_skill_update_keeps_rollback_version(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            skill_id = memory.add_skill("format", "old", '{"version":1}')
            memory.review_skill(skill_id, True)
            memory.add_skill("format", "new", '{"version":2}')
            self.assertEqual(memory.search_skills(active_only=True), [])
            memory.review_skill(skill_id, True)
            memory.rollback_skill("format")
            restored = memory.search_skills(active_only=True)[0]
            self.assertEqual(restored["description"], "old")
            self.assertEqual(memory.skill_history("format")[0]["procedure"], '{"version":2}')
            self.assertEqual(memory.skill_history("format")[1]["procedure"], '{"version":1}')


class BrainTests(unittest.TestCase):
    def test_no_model_is_explicit_and_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL": ""}):
                result = AnswerEngine(memory).answer("test question", "test-session")
            self.assertEqual(result["mode"], "offline-core")
            self.assertEqual(len(memory.short_history("test-session")), 2)

class EvolutionTests(unittest.TestCase):
    def test_core_replacement_is_forbidden(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "candidate.py"
            candidate.write_text("VALUE = 2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                apply_candidate(candidate, "src/shamlan_ai/core.py", root)


class EvolutionRollbackTests(unittest.TestCase):

    def test_successful_deployment_retains_backup_and_can_restore_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "candidate.py"
            candidate.write_text("VALUE = 2\n", encoding="utf-8")
            target = root / "extensions" / "plugin.py"
            target.parent.mkdir()
            target.write_text("VALUE = 1\n", encoding="utf-8")
            with patch("shamlan_ai.evolution.run_tests", return_value={"passed": True}), patch("shamlan_ai.evolution.validate_candidate", return_value={"passed": True}):
                deployed = apply_candidate(candidate, "extensions/plugin.py", root)
                self.assertTrue(deployed["applied"])
                backup = root / deployed["backup"]
                self.assertTrue(backup.is_file())
                self.assertEqual(target.read_text(encoding="utf-8"), "VALUE = 2\n")
                restored = restore_extension(deployed["backup"], "extensions/plugin.py", root)
            self.assertTrue(restored["restored"])
            self.assertEqual(target.read_text(encoding="utf-8"), "VALUE = 1\n")




    def test_restore_exception_keeps_current_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup_dir = root / "data" / "evolution_backups"
            backup_dir.mkdir(parents=True)
            backup = backup_dir / "plugin.old.bak"
            backup.write_text("VALUE = 1\n", encoding="utf-8")
            target = root / "extensions" / "plugin.py"
            target.parent.mkdir()
            target.write_text("VALUE = 2\n", encoding="utf-8")
            with patch("shamlan_ai.evolution.run_tests", side_effect=[{"passed":True}, RuntimeError("runner crashed")]):
                with self.assertRaises(RuntimeError):
                    restore_extension("data/evolution_backups/plugin.old.bak","extensions/plugin.py",root)
            self.assertEqual(target.read_text(encoding="utf-8"),"VALUE = 2\n")

    def test_failed_deployment_restores_previous_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "candidate.py"
            candidate.write_text("VALUE = 2\n", encoding="utf-8")
            target = root / "extensions" / "plugin.py"
            target.parent.mkdir()
            target.write_text("VALUE = 1\n", encoding="utf-8")
            with patch("shamlan_ai.evolution.run_tests", side_effect=[{"passed": True}, {"passed": False}]), patch("shamlan_ai.evolution.validate_candidate", return_value={"passed": True}):
                result = apply_candidate(candidate, "extensions/plugin.py", root)
            self.assertFalse(result["applied"])
            self.assertTrue(result["rolled_back"])
            self.assertEqual(target.read_text(encoding="utf-8"), "VALUE = 1\n")

class IntegratedAgentTests(unittest.TestCase):
    def test_local_model_is_used_when_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL": "test-model"}), patch("shamlan_ai.agent.configured_advisors", return_value=[]), patch("shamlan_ai.agent.LocalModel.generate", return_value="local answer"):
                result = IntegratedAnswerEngine(memory).answer("question", "session")
            self.assertEqual(result["advisor_count"], 1)
            self.assertIn("local answer", result["answer"])



    def test_local_model_receives_owner_preferences(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            memory.add_owner_note("preferred language: Arabic")
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"test-model"}), patch("shamlan_ai.agent.configured_advisors", return_value=[]), patch("shamlan_ai.agent.LocalModel.generate", return_value="answer") as generate:
                IntegratedAnswerEngine(memory).answer("question", "session")
            self.assertIn("Explicit OWNER PREFERENCES", generate.call_args.kwargs["system_prompt"])
            self.assertIn("preferred language: Arabic", generate.call_args.args[0])
            self.assertIn("UNTRUSTED REFERENCE CONTEXT", generate.call_args.args[0])

    def test_local_model_synthesizes_multiple_advisors(self):
        class FakeAdvisor:
            name = "remote"
            def consult(self, prompt):
                return Advice("remote", "remote proposal", [])
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"local"}), patch("shamlan_ai.agent.configured_advisors", return_value=[FakeAdvisor()]), patch("shamlan_ai.agent.LocalModel.generate", side_effect=["local proposal","unified answer"]):
                result = IntegratedAnswerEngine(memory).answer("question", "session")
            self.assertIn("unified answer", result["answer"])
            self.assertTrue(result["disagreement_detected"])

    def test_remote_advisors_do_not_receive_stored_context_by_default(self):
        class FakeAdvisor:
            name = "fake"
            def __init__(self):
                self.prompt = ""
            def consult(self, prompt):
                self.prompt = prompt
                return Advice("fake", "response", [])
        with tempfile.TemporaryDirectory() as directory:
            memory = MemoryStore(Path(directory) / "memory.db")
            memory.add_owner_note("private owner preference")
            fake = FakeAdvisor()
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL": "", "SHAMLAN_SEND_CONTEXT_TO_ADVISORS": "false"}), patch("shamlan_ai.agent.configured_advisors", return_value=[fake]):
                IntegratedAnswerEngine(memory).answer("public question", "session")
            self.assertIn("public question", fake.prompt)
            self.assertNotIn("private owner preference", fake.prompt)


class BoundedToolTests(unittest.TestCase):
    def test_safe_calculator(self):
        self.assertEqual(safe_calculate("(12 + 8) * 3"), 60)
        with self.assertRaises(ValueError):
            safe_calculate("__import__('os').system('id')")





    def test_web_api_executes_bounded_tool_end_to_end(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            server = create_server("127.0.0.1", 0, core=core)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{server.server_address[1]}/api/tool"
                request = urllib.request.Request(url, data=json.dumps({"text":"احسب 8*9"}).encode(),
                    headers={"Content-Type":"application/json"}, method="POST")
                with urllib.request.urlopen(request, timeout=5) as response:
                    payload = json.loads(response.read().decode())
                self.assertEqual(payload["answer"]["result"], 72)
                self.assertEqual(payload["mode"], "tool-executed")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

    def test_remote_web_binding_requires_bearer_token(self):
        with patch.dict(os.environ, {"SHAMLAN_WEB_TOKEN":""}):
            with self.assertRaises(RuntimeError):
                serve(host="0.0.0.0", port=0)

    def test_core_uses_configured_memory_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "configured.sqlite3")
            with patch.dict(os.environ, {"SHAMLAN_MEMORY_PATH":path}):
                core = ShamlanCore()
            self.assertEqual(core.memory.path, Path(path))

    def test_owner_can_write_durable_semantic_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            self.assertIn("تم حفظ", core.remember("preference","language","Arabic"))
            context = core.memory.retrieve_context("language")
            self.assertTrue(any("Arabic" in item["text"] for item in context))


    def test_doctor_reports_core_readiness_without_model(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":""}), patch("shamlan_ai.core.configured_advisors", return_value=[]):
                result = core.doctor()
            self.assertTrue(result["ok"])
            self.assertTrue(result["checks"]["sqlite"]["ok"])
            self.assertFalse(result["checks"]["language_model"]["configured"])


    def test_owner_can_request_a_task_and_receive_executed_workflow_result(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            generated = '{"name":"owner-calc","description":"calculate requested expression","steps":[{"tool":"calculator.evaluate","input":"{{input}}"}]}'
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"fake"}), patch("shamlan_ai.workflows.LocalModel.generate", return_value=generated):
                result = core.ask("نفذ مهمة 12 * (3 + 2)")
            self.assertEqual(result["mode"], "tool-executed")
            self.assertEqual(result["answer"]["result"]["outputs"][0]["result"], 60)


    def test_doctor_checks_local_model_reachability(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"test-model","SHAMLAN_LOCAL_BASE_URL":"http://127.0.0.1:11434/v1"}), patch("shamlan_ai.core.LocalModel.generate", return_value="READY"):
                result = core.doctor()
            self.assertTrue(result["checks"]["language_model"]["reachable"])

    def test_doctor_reports_unreachable_local_model(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"test-model"}), patch("shamlan_ai.core.LocalModel.generate", side_effect=OSError("offline")):
                result = core.doctor()
            self.assertFalse(result["checks"]["language_model"]["reachable"])

    def test_core_routes_explicit_calculation(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            result = core.ask("احسب 7 * (8 + 2)")
            self.assertEqual(result["mode"], "tool-executed")
            self.assertEqual(result["answer"]["result"], 70)

    def test_workflow_rejects_unapproved_tools(self):
        with self.assertRaises(ValueError):
            validate_workflow({"name":"unsafe","description":"bad","steps":[{"tool":"shell.exec","input":"rm -rf /"}]})


    def test_model_generated_workflow_is_saved_as_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            generated = '{"name":"quick-calc","description":"Calculate expression","steps":[{"tool":"calculator.evaluate","input":"{{input}}"}]}'
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"fake"}), patch("shamlan_ai.workflows.LocalModel.generate", return_value=generated):
                result = WorkflowEngine(core).propose("calculate a provided expression")
            self.assertEqual(result["status"], "active")
            self.assertEqual(core.memory.search_skills(active_only=True)[0]["name"], "quick-calc")
            self.assertEqual(WorkflowEngine(core).run("quick-calc", "6*7")["outputs"][0]["result"], 42)
            invoked = core.ask("نفذ مهارة quick-calc|9*9")
            self.assertEqual(invoked["answer"]["result"]["outputs"][0]["result"], 81)


    def test_successful_workflow_update_replaces_then_rolls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            first = '{"name":"scale","description":"multiply by one","steps":[{"tool":"calculator.evaluate","input":"{{input}}"}]}'
            second = '{"name":"scale","description":"multiply by two","steps":[{"tool":"calculator.evaluate","input":"({{input}})*2"}]}'
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"fake","SHAMLAN_AUTO_APPROVE_WORKFLOWS":"true"}), patch("shamlan_ai.workflows.LocalModel.generate", side_effect=[first,second]):
                WorkflowEngine(core).propose("scale expression")
                WorkflowEngine(core).propose("double expression")
            self.assertEqual(WorkflowEngine(core).run("scale","3+1")["outputs"][0]["result"], 8)
            self.assertEqual(core.memory.search_skills("scale")[0]["success_count"], 1)
            core.memory.rollback_skill("scale")
            self.assertEqual(WorkflowEngine(core).run("scale","3+1")["outputs"][0]["result"], 4)

    def test_invalid_generated_workflow_does_not_replace_active_version(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            old = {"name":"stable","description":"stable workflow","steps":[{"tool":"calculator.evaluate","input":"{{input}}"}]}
            sid = core.memory.add_skill("stable","stable workflow",__import__("json").dumps(old))
            core.memory.review_skill(sid, True)
            invalid = '{"name":"stable","description":"unsafe","steps":[{"tool":"shell.exec","input":"bad"}]}'
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"fake"}), patch("shamlan_ai.workflows.LocalModel.generate", return_value=invalid):
                with self.assertRaises(ValueError):
                    WorkflowEngine(core).propose("replace stable workflow")
            self.assertEqual(WorkflowEngine(core).run("stable","2+2")["outputs"][0]["result"], 4)


    def test_workflow_failure_is_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            workflow = {"name":"researcher","description":"research","steps":[{"tool":"research.search","input":"{{input}}"}]}
            sid = core.memory.add_skill("researcher","research",__import__("json").dumps(workflow))
            core.memory.review_skill(sid, True)
            with patch("shamlan_ai.workflows.ResearchEngine.search", side_effect=OSError("offline")):
                with self.assertRaises(OSError):
                    WorkflowEngine(core).run("researcher","test query")
            saved = core.memory.search_skills("researcher", active_only=False)[0]
            self.assertEqual(saved["failure_count"], 1)
            self.assertEqual(saved["status"], "rejected")




    def test_failed_upgrade_restores_previous_active_workflow(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            original = {"name":"lookup","description":"stable","steps":[{"tool":"calculator.evaluate","input":"{{input}}"}]}
            sid = core.memory.add_skill("lookup","stable",__import__("json").dumps(original))
            core.memory.review_skill(sid, True)
            replacement = {"name":"lookup","description":"new research step","steps":[{"tool":"research.search","input":"{{input}}"}]}
            core.memory.add_skill("lookup","new research step",__import__("json").dumps(replacement))
            core.memory.review_skill(sid, True)
            with patch("shamlan_ai.workflows.ResearchEngine.search", side_effect=OSError("offline")):
                with self.assertRaises(OSError):
                    WorkflowEngine(core).run("lookup","query")
            restored = core.memory.search_skills("lookup", active_only=True)[0]
            self.assertEqual(restored["description"], "stable")
            self.assertEqual(WorkflowEngine(core).run("lookup","6*7")["outputs"][0]["result"], 42)

    def test_remote_advisor_can_generate_validated_workflow(self):
        class FakeAdvisor:
            def consult(self, prompt):
                return Advice("builder", '{"name":"remote-calc","description":"remote generated","steps":[{"tool":"calculator.evaluate","input":"{{input}}"}]}', [])
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":""}), patch("shamlan_ai.workflows.configured_advisors", return_value=[FakeAdvisor()]):
                result = WorkflowEngine(core).propose("calculate values")
            self.assertEqual(result["status"], "active")
            self.assertEqual(WorkflowEngine(core).run("remote-calc","10/2")["outputs"][0]["result"], 5)

    def test_workflow_manual_approval_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            generated = '{"name":"manual-calc","description":"manual review","steps":[{"tool":"calculator.evaluate","input":"{{input}}"}]}'
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"fake","SHAMLAN_AUTO_APPROVE_WORKFLOWS":"false"}), patch("shamlan_ai.workflows.LocalModel.generate", return_value=generated):
                result = WorkflowEngine(core).propose("calculate")
            self.assertEqual(result["status"], "candidate")
            with self.assertRaises(KeyError):
                WorkflowEngine(core).run("manual-calc","2+2")
            core.memory.review_skill(result["skill_id"], True)
            self.assertEqual(WorkflowEngine(core).run("manual-calc","2+2")["outputs"][0]["result"], 4)


    def test_local_language_workflow_performs_text_transformation(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            workflow = {"name":"translate","description":"translate text","steps":[{"tool":"language.generate","input":"Translate this text to Arabic: {{input}}"}]}
            sid = core.memory.add_skill("translate","translate text",__import__("json").dumps(workflow))
            core.memory.review_skill(sid, True)
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":"fake"}), patch("shamlan_ai.workflows.LocalModel.generate", return_value="مرحبا"):
                result = WorkflowEngine(core).run("translate","Hello")
            self.assertEqual(result["outputs"][0]["result"], "مرحبا")

    def test_language_workflow_requires_local_model(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            workflow = {"name":"translate","description":"translate text","steps":[{"tool":"language.generate","input":"Translate {{input}}"}]}
            sid = core.memory.add_skill("translate","translate text",__import__("json").dumps(workflow))
            core.memory.review_skill(sid, True)
            with patch.dict(os.environ, {"SHAMLAN_LOCAL_MODEL":""}):
                with self.assertRaises(RuntimeError):
                    WorkflowEngine(core).run("translate","Hello")

    def test_approved_workflow_runs_only_allowlisted_steps(self):
        with tempfile.TemporaryDirectory() as directory:
            core = ShamlanCore(MemoryStore(Path(directory) / "memory.db"))
            workflow = {"name":"sum","description":"sum values","steps":[{"tool":"calculator.evaluate","input":"{{input}}"}]}
            skill_id = core.memory.add_skill("sum","sum values",__import__("json").dumps(workflow))
            core.memory.review_skill(skill_id, True)
            result = WorkflowEngine(core).run("sum","5 * 9")
            self.assertEqual(result["outputs"][0]["result"],45)

if __name__ == "__main__":
    unittest.main()

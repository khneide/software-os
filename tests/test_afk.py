import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

from installation_fixtures import project_installation
from installation import MANAGED_PATH, read_installation


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs" / "fixtures"
BASE_SHA = "04ddd5d901c44c436d2c614ab8f49b1f75b7e275"
DEFAULT_MODEL = {"model": "gpt-6.2-sol", "reasoning_effort": "medium"}


class AfkPreflightTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "equipment"
        subprocess.run(["git", "init", "-q", "--object-format=sha1", "-b", "main", self.repo], check=True)
        self.git(
            "-c", "user.name=Software OS Pilot", "-c", "user.email=software-os-pilot@example.invalid",
            "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "am",
            "--committer-date-is-author-date", FIXTURES / "v3-equipment-baseline.patch",
        )
        self.assertEqual(self.git("rev-parse", "HEAD").strip(), BASE_SHA)
        self.home = self.root / "home"
        self.home.mkdir()
        self.environment = {**os.environ, "HOME": str(self.home), "CODEX_HOME": str(self.home / ".codex")}
        subprocess.run(
            [sys.executable, ROOT / "scripts/install_codex.py"], cwd=self.repo, check=True, capture_output=True,
            env=self.environment,
        )
        self.installation = project_installation(self.repo)
        self.package = self.installation.skill_dir
        self.fixture = self.repo / ".scratch/v3-equipment"
        shutil.copytree(FIXTURES / "v3-equipment", self.fixture)
        self.run_dir = self.root / "run"
        self.plan_file = self.root / "plan.json"
        self.plan = {
            "checkout": str(self.repo),
            "base_ref": "refs/heads/main",
            "base_sha": BASE_SHA,
            "spec": ".scratch/v3-equipment/spec.md",
            "tickets": [str(path.relative_to(self.repo)) for path in sorted(self.fixture.glob("issues/*.md"))],
            "checks": [["sh", "./ci/check.sh"]],
            "integration_ref": "refs/heads/v3-pilot/integration",
            "ticket_ref_prefix": "refs/heads/v3-pilot/tickets",
            "run_dir": str(self.run_dir),
            "limits": {"attempts_per_ticket": 2, "runtime_seconds": 1800},
            **DEFAULT_MODEL,
        }
        self.refs = self.git("show-ref")
        self.worktrees = self.git("worktree", "list", "--porcelain")

    def git(self, *arguments):
        return subprocess.check_output(["git", "-C", self.repo, *arguments], text=True)

    def use_upstream_tickets(self, fixture_name="upstream-equipment"):
        fixture = self.repo / ".scratch" / fixture_name
        shutil.copytree(FIXTURES / fixture_name, fixture)
        self.plan["spec"] = str((fixture / "spec.md").relative_to(self.repo))
        tickets = sorted(fixture.glob("issues/*.md"))
        self.plan["tickets"] = [str(path.relative_to(self.repo)) for path in tickets]
        return tickets

    def use_project_model(self):
        for field in DEFAULT_MODEL:
            self.plan.pop(field, None)
        config = self.repo / ".software-os/config.json"
        config.parent.mkdir()
        config.write_text(json.dumps({"afk": DEFAULT_MODEL}), encoding="utf-8")
        return config

    def invoke(self, action, *arguments, checkout=None, skill_dir=None, error=None):
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, (skill_dir or self.package) / "scripts/afk.py", action, "--checkout",
             checkout or self.repo, "--plan", self.plan_file, *arguments],
            cwd=self.repo, env=self.environment, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(self.git("show-ref"), self.refs)
        self.assertEqual(self.git("worktree", "list", "--porcelain"), self.worktrees)
        self.assertFalse(self.run_dir.exists())
        if error is not None:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(error, result.stderr)
            self.assertEqual(result.stdout, "")
            return None
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_installed_preflight_pins_the_exact_pilot_and_is_read_only(self):
        draft = self.invoke("prepare")
        self.assertEqual(draft["status"], "approval_required")
        approved = self.invoke("preflight", "--approval", draft["approval_sha256"])
        self.assertEqual(approved["definition"], draft["definition"])
        self.assertEqual(approved["status"], "preflight_passed")
        self.assertIn("only read the inputs", approved["message"])
        self.assertEqual(self.invoke("preflight", "--approval", draft["approval_sha256"]), approved)
        definition = approved["definition"]
        for field in ("checkout", "base_ref", "base_sha", "integration_ref", "ticket_ref_prefix", "limits"):
            self.assertEqual(definition[field], self.plan[field])
        self.assertEqual(definition["checks"], [[shutil.which("sh"), "./ci/check.sh"]])
        self.assertEqual(definition["artifact_dir"], str(self.run_dir / "artifacts"))
        self.assertEqual(definition["worktree_root"], str(self.run_dir / "worktrees"))
        self.assertFalse(definition["permissions"]["remote_writes"])
        self.assertFalse(definition["permissions"]["deployments"])
        self.assertEqual(definition["schema_version"], 3)
        self.assertEqual({field: definition[field] for field in DEFAULT_MODEL}, DEFAULT_MODEL)
        self.assertEqual(definition["model_source"], {"kind": "run_plan"})
        files = definition["execution"]["files"]
        for relative, source in (
            ("software-os/scripts/afk.py", self.package / "scripts/afk.py"),
            ("software-os/references/afk.md", self.package / "references/afk.md"),
            ("upstream/tdd/SKILL.md", self.installation.upstream_paths["tdd"] / "SKILL.md"),
        ):
            self.assertEqual(files[relative]["sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
        a, b, c = definition["tickets"]
        self.assertEqual([a["depends_on"], b["depends_on"], c["depends_on"]], [[], [a["id"]], []])
        for artifact in [definition["spec"], a, b, c]:
            raw = (self.repo / artifact["path"]).read_bytes()
            self.assertEqual(artifact["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(artifact["markdown"].encode(), raw)
        self.assertIn("prints `1` and exits 0", b["acceptance"])

    def test_project_model_is_bound_to_approval_until_launch(self):
        config = self.use_project_model()
        proposal = self.invoke("prepare")
        definition = proposal["definition"]
        digest = proposal["approval_sha256"]
        self.assertEqual({field: definition[field] for field in DEFAULT_MODEL}, DEFAULT_MODEL)
        self.assertEqual(definition["model_source"], {"kind": "project_config", "path": str(config)})
        config.write_text(json.dumps({"afk": DEFAULT_MODEL}, indent=2), encoding="utf-8")
        self.assertEqual(self.invoke("prepare"), proposal)
        for field, value in (("model", "gpt-6.2-astra"), ("reasoning_effort", "high")):
            with self.subTest(field=field):
                config.write_text(json.dumps({"afk": {**DEFAULT_MODEL, field: value}}), encoding="utf-8")
                self.assertNotEqual(self.invoke("prepare")["approval_sha256"], digest)
                self.invoke("launch", "--approval", digest, error="Stale or mismatched approval")
        config.unlink()
        self.invoke("launch", "--approval", digest, error="model and reasoning_effort")

    def test_explicit_model_pair_overrides_project_config_and_binds_both_values(self):
        config = self.use_project_model()
        project_proposal = self.invoke("prepare")
        self.plan.update(DEFAULT_MODEL)
        proposal = self.invoke("prepare")
        self.assertNotEqual(proposal["approval_sha256"], project_proposal["approval_sha256"])
        self.assertEqual(proposal["definition"]["model_source"], {"kind": "run_plan"})
        config.write_text("invalid config", encoding="utf-8")
        self.assertEqual(self.invoke("prepare"), proposal)
        for field, value in (("model", "gpt-6.2-astra"), ("reasoning_effort", "high")):
            with self.subTest(field=field):
                self.plan[field] = value
                self.invoke("launch", "--approval", proposal["approval_sha256"], error="Stale or mismatched approval")
                self.plan[field] = DEFAULT_MODEL[field]

    def test_model_selection_errors_identify_the_selected_input(self):
        config = self.use_project_model()
        self.plan["model"] = DEFAULT_MODEL["model"]
        self.invoke("prepare", error="Run plan has missing reasoning_effort")
        del self.plan["model"]
        for content, error in (
            ("{}", "missing afk"),
            ('{"afk":{"reasoning_effort":"medium"}}', "missing model"),
            ('{"afk":{"model":"a","model":"b","reasoning_effort":"medium"}}', "Duplicate JSON field 'model'"),
            ('{"afk":{"model":"-other-flag","reasoning_effort":"medium"}}', "model must be a model ID"),
            ('{"afk":{"model":"codex-auto-fast","reasoning_effort":"medium"}}', "Choose a specific model ID"),
            ('{"afk":{"model":"gpt-6.2-sol","reasoning_effort":"ultra"}}', "Invalid reasoning_effort"),
            ('{"afk":{"model":"gpt-6.2-sol","reasoning_effort":"persistent"}}', "Invalid reasoning_effort"),
            ('{"afk":{"model":"gpt-6.2-sol","reasoning_effort":1}}', "Invalid reasoning_effort"),
        ):
            with self.subTest(content=content):
                config.write_text(content, encoding="utf-8")
                self.invoke("prepare", error=error)
        config.unlink()
        self.invoke("prepare", error="model and reasoning_effort")

    def test_project_model_requires_an_ordinary_file_in_the_target_checkout(self):
        config = self.use_project_model()
        outside = self.root / "config.json"
        config.rename(outside)
        config.symlink_to(outside)
        self.invoke("prepare", error=f"Could not read AFK project config {config}")
        config.unlink()
        os.mkfifo(config)
        self.invoke("prepare", error=f"Could not read AFK project config {config}: Expected an ordinary file")
        config.unlink()
        config.mkdir()
        self.invoke("prepare", error=f"Could not read AFK project config {config}: Expected an ordinary file")
        config.rmdir()
        config.parent.rmdir()
        config.parent.symlink_to(outside.parent, target_is_directory=True)
        self.invoke("prepare", error=f"Could not read AFK project config {config}")

    def test_prepare_does_not_infer_account_availability(self):
        self.plan.update(model="software-os-unavailable-model", reasoning_effort="minimal")
        definition = self.invoke("prepare")["definition"]
        self.assertEqual(definition["model"], self.plan["model"])
        self.assertEqual(definition["reasoning_effort"], self.plan["reasoning_effort"])

    def test_launcher_and_unattended_capture_keep_the_same_effective_bundle(self):
        outside = self.root / "outside"
        outside.mkdir()
        nested = self.repo / "nested"
        nested.mkdir()
        project_launcher = self.installation.root / "launcher/resolve.py"

        def select(launcher, directory):
            process = subprocess.run(
                [sys.executable, "-B", launcher], cwd=directory, env=self.environment,
                capture_output=True, text=True,
            )
            self.assertEqual(process.returncode, 0, process.stderr)
            return json.loads(process.stdout)

        def check_capture(selection, scope):
            self.assertEqual(selection["scope"], scope)
            prepared = self.invoke("prepare", skill_dir=Path(selection["skill_dir"]))
            execution = prepared["definition"]["execution"]
            self.assertEqual(execution["upstream_revision"], selection["upstream_revision"])
            for label, path in (
                ("software-os/SKILL.md", Path(selection["entry"])),
                ("upstream/tdd/SKILL.md", Path(selection["upstream_paths"]["tdd"]) / "SKILL.md"),
            ):
                self.assertEqual(execution["files"][label]["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())

        project = select(project_launcher, nested)
        check_capture(project, "project")

        alternate_source = self.root / "global-source"
        alternate_source.mkdir()
        for name in ("scripts", "skills", "vendor"):
            shutil.copytree(ROOT / name, alternate_source / name, ignore=shutil.ignore_patterns("__pycache__"))
        global_entry = alternate_source / "skills/software-os/SKILL.md"
        global_entry.write_text(global_entry.read_text() + "\nGlobal fixture entry.\n")
        lock_path = alternate_source / "vendor/mattpocock-skills.lock.json"
        lock = json.loads(lock_path.read_text())
        lock["revision"] = "a" * 40
        tdd = alternate_source / "vendor/mattpocock-skills" / lock["skills"]["tdd"]["path"]
        tdd_entry = tdd / "SKILL.md"
        tdd_entry.write_text(tdd_entry.read_text() + "\nGlobal fixture TDD stage.\n")
        checksums = {path.relative_to(tdd).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in tdd.rglob("*") if path.is_file()}
        lock["skills"]["tdd"]["sha256"] = hashlib.sha256(json.dumps(checksums, sort_keys=True).encode()).hexdigest()
        lock_path.write_text(json.dumps(lock))
        subprocess.run(
            [sys.executable, "-B", alternate_source / "scripts/install_codex.py", "install", "--global"],
            cwd=outside, env=self.environment, check=True, capture_output=True,
        )
        global_installation = read_installation(self.home / MANAGED_PATH, "global")
        global_launcher = global_installation.root / "launcher/resolve.py"

        effective_global = select(global_launcher, outside)
        self.assertEqual(effective_global["upstream_revision"], lock["revision"])
        grill_me = Path(effective_global["upstream_paths"]["grill-me"]) / "SKILL.md"
        self.assertIn("name: grill-me", grill_me.read_text())
        # A session launched outside Git keeps its bundle when execution moves to the project.
        check_capture(effective_global, "global")
        self.assertEqual(select(global_launcher, nested), project)
        self.assertEqual(select(project_launcher, nested), project)
        check_capture(project, "project")

        installed_tdd = Path(effective_global["upstream_paths"]["tdd"]) / "SKILL.md"
        installed_tdd.write_text(installed_tdd.read_text() + "\nChanged after installation.\n")
        refusal = "Pinned upstream skill 'tdd' differs"
        self.invoke("prepare", skill_dir=Path(effective_global["skill_dir"]), error=refusal)
        refused = subprocess.run(
            [sys.executable, "-B", global_launcher], cwd=outside, env=self.environment,
            capture_output=True, text=True,
        )
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn(refusal, refused.stderr)

    def test_v3_definition_and_digest_match_pre_import_approval(self):
        baseline = json.loads((FIXTURES / "v3-equipment-approval.json").read_text(encoding="utf-8"))
        self.use_project_model()
        self.invoke("prepare")
        approval_fields = {
            "checkout": str(self.repo),
            "run_dir": str(self.run_dir),
            "artifact_dir": str(self.run_dir / "artifacts"),
            "worktree_root": str(self.run_dir / "worktrees"),
            "checks": [[shutil.which("sh"), "./ci/check.sh"]],
        }
        expected = {**baseline["definition"], **approval_fields}
        afk = runpy.run_path(str(self.package / "scripts/afk.py"))
        actual = afk["resolve_definition"](self.repo, self.plan_file, schema_version=1)
        self.assertEqual(actual, expected)
        self.assertEqual(afk["definition_digest"](baseline["definition"]), baseline["approval_sha256"])
        self.assertEqual(afk["definition_digest"](actual), afk["definition_digest"](expected))

    def test_prepare_unchanged_upstream_output_and_recheck_source_bytes(self):
        _, blocked, _ = self.use_upstream_tickets()
        draft = self.invoke("prepare")
        definition = draft["definition"]
        a, b, c = definition["tickets"]
        self.assertEqual([a["depends_on"], b["depends_on"], c["depends_on"]], [[], [a["id"]], []])
        self.assertIn("strictly earlier than the supplied date", b["acceptance"])
        self.assertIn("- [ ] An empty database prints zero.", a["acceptance"])
        for artifact in [definition["spec"], a, b, c]:
            raw = (self.repo / artifact["path"]).read_bytes()
            self.assertEqual(artifact["markdown"].encode("utf-8"), raw)
            self.assertEqual(artifact["sha256"], hashlib.sha256(raw).hexdigest())
        approval = draft["approval_sha256"]
        self.assertEqual(self.invoke("preflight", "--approval", approval)["definition"], definition)
        blocked.write_bytes(blocked.read_bytes().replace(b"\n", b"\r\n"))
        self.invoke("preflight", "--approval", approval, error="Stale or mismatched approval")

    def test_upstream_multiple_blockers_by_number_and_title(self):
        _, blocked, _ = self.use_upstream_tickets()
        blocked.write_text(
            blocked.read_text(encoding="utf-8")
            .replace("**Blocked by:** 01: Count all loans", "Blocked by: #1, Document the database location")
            .replace("**Status:**", "Status:"),
            encoding="utf-8",
        )
        a, b, c = self.invoke("prepare")["definition"]["tickets"]
        self.assertEqual(b["depends_on"], [a["id"], c["id"]])

    def test_prepare_unchanged_supervised_pilot_with_punctuated_blockers(self):
        paths = self.use_upstream_tickets("sop-delivery-equipment")
        a, b, c = self.invoke("prepare")["definition"]["tickets"]
        self.assertEqual([a["depends_on"], b["depends_on"], c["depends_on"]], [[], [a["id"]], []])
        for path, artifact in zip(paths, (a, b, c)):
            contents = path.read_bytes()
            self.assertEqual(artifact["markdown"].encode("utf-8"), contents)
            self.assertEqual(artifact["sha256"], hashlib.sha256(contents).hexdigest())

    def test_upstream_refuses_invalid_blockers_before_dispatch(self):
        a, b, c = self.use_upstream_tickets()
        original = b.read_text(encoding="utf-8")
        for reference, error in (
            ("99", "Unknown dependency"),
            ("01: Wrong title", "Unknown dependency"),
            ("01, Count all loans", "Duplicate dependency"),
            ("02", "Dependency cycle"),
        ):
            with self.subTest(reference=reference):
                b.write_text(original.replace("01: Count all loans", reference), encoding="utf-8")
                self.invoke("launch", "--approval", "0" * 64, error=error)
        b.write_text(original.replace("01: Count all loans", "Count all loans"), encoding="utf-8")
        c.write_text(
            c.read_text(encoding="utf-8").replace("# 03: Document the database location", "# 03: Count all loans"),
            encoding="utf-8",
        )
        self.invoke("prepare", error="Ambiguous dependency")
        b.write_text(original, encoding="utf-8")
        self.assertEqual(self.invoke("prepare")["definition"]["tickets"][1]["depends_on"], [a.stem])

    def test_upstream_rejects_duplicate_issue_numbers_and_cross_feature_input(self):
        a, _, c = self.use_upstream_tickets()
        duplicate = c.with_name("001-other-ticket.md")
        duplicate.write_text(
            c.read_text(encoding="utf-8").replace("# 03: ", "# 001: "), encoding="utf-8",
        )
        self.plan["tickets"][2] = str(duplicate.relative_to(self.repo))
        self.invoke("prepare", error="Duplicate issue number")
        other = a.parent.parent.with_name("another-feature") / "issues" / a.name
        other.parent.mkdir(parents=True)
        shutil.copyfile(a, other)
        self.plan["tickets"][2] = str(other.relative_to(self.repo))
        self.plan["tickets"].pop(0)
        self.invoke("prepare", error="selected feature's issues directory")

    def test_upstream_ineligible_or_missing_status_requires_scope_correction(self):
        a, _, _ = self.use_upstream_tickets()
        original = a.read_text(encoding="utf-8")
        for status in ("resolved", "closed", "needs-info", "ready-for-human", "claimed"):
            with self.subTest(status=status):
                a.write_text(original.replace("ready-for-agent", status), encoding="utf-8")
                self.invoke("prepare", error=f"has status {status!r}")
        a.write_text(original.replace("**Status:** ready-for-agent\n", ""), encoding="utf-8")
        self.invoke("prepare", error="needs a nonempty 'status' field")
        a.write_text(
            original.replace("ready-for-agent", "resolved")
            + "\n## Comments\n\n## Acceptance criteria\n\n- [ ] An old requirement\n\n## Blocked by\n\nNone.\n",
            encoding="utf-8",
        )
        self.invoke("prepare", error="has status 'resolved'")

    def test_numbered_v3_title_with_legacy_sections_still_uses_relative_links(self):
        a, b, _ = (self.repo / name for name in self.plan["tickets"])
        b.write_text(
            b.read_text(encoding="utf-8").replace("# B. ", "# 02: "), encoding="utf-8",
        )
        self.assertEqual(self.invoke("prepare")["definition"]["tickets"][1]["depends_on"], [a.stem])

    def test_upstream_ignores_unrelated_checkboxes_and_fields(self):
        a, _, _ = self.use_upstream_tickets()
        original = a.read_text(encoding="utf-8")
        template = (
            "- [ ] This is part of the description.\n\n"
            "```md\n**Status:** resolved\n- [ ] This is an example.\n```\n\n"
            "<!-- **Blocked by:** 99\n- [ ] This is a hidden comment. -->\n\n"
            "**Blocked by:**"
        )
        annotated = (
            original.replace("**Blocked by:**", template)
            + "\n## Comments\n\n**Status:** closed\n- [ ] This is a conversation.\n"
        )
        a.write_text(annotated, encoding="utf-8")
        acceptance = self.invoke("prepare")["definition"]["tickets"][0]["acceptance"]
        self.assertEqual(acceptance, original.split("\n\n")[-1].strip())
        a.write_text(annotated.replace(acceptance, ""), encoding="utf-8")
        self.invoke("prepare", error="needs acceptance checkboxes")

    def test_missing_or_stale_approval_fails_before_any_write(self):
        self.invoke("preflight", error="Missing owner approval")
        digest = self.invoke("prepare")["approval_sha256"]
        for name in [self.plan["spec"], *self.plan["tickets"]]:
            with self.subTest(name=name):
                path = self.repo / name
                original = path.read_bytes()
                # Change exact source bytes without altering the dependency graph.
                path.write_bytes(b"\n" + original)
                self.invoke("preflight", "--approval", digest, error="Stale or mismatched approval")
                path.write_bytes(original)
        self.plan["limits"]["attempts_per_ticket"] += 1
        self.invoke("preflight", "--approval", digest, error="Stale or mismatched approval")

    def test_public_launch_and_resume_reject_missing_or_stale_approval(self):
        for action in ("launch", "resume"):
            with self.subTest(action=action):
                self.invoke(action, error="Missing owner approval")
                self.invoke(action, "--approval", "0" * 64, error="Stale or mismatched approval")

    def test_checkout_and_starting_revision_must_match(self):
        digest = self.invoke("prepare")["approval_sha256"]
        self.invoke("preflight", "--approval", digest, checkout=self.root, error="Target checkout mismatch")
        self.plan["base_sha"] = "0" * 40
        self.invoke("preflight", "--approval", digest, error="Starting revision")

    def test_destinations_cannot_overlap_existing_worktrees_or_protected_refs(self):
        self.plan["integration_ref"] = "refs/heads/MAIN"
        self.invoke("prepare", error="overlap the approved base branch")
        self.plan["integration_ref"] = self.plan["ticket_ref_prefix"] + "/nested"
        self.invoke("prepare", error="Integration branch and ticket ref prefix overlap")
        self.plan["integration_ref"] = "refs/heads/v3-pilot/integration"
        self.git("branch", "--", "v3-pilot/integration")
        self.refs = self.git("show-ref")
        self.invoke("prepare", error="overlaps existing branch")
        self.git("branch", "-d", "--", "v3-pilot/integration")
        self.refs = self.git("show-ref")
        self.plan["run_dir"] = str(self.repo / "untracked")
        self.invoke("prepare", error="separate from registered worktrees")
        self.assertFalse((self.repo / "untracked").exists())

    def test_unknown_prerequisites_and_dependency_cycles_fail(self):
        a, b, _ = (self.repo / name for name in self.plan["tickets"])
        original = a.read_text(encoding="utf-8")
        a.write_text(original.replace("None.", "[Missing](04-missing.md)"), encoding="utf-8")
        self.invoke("prepare", error="Unknown dependency")
        a.write_text(original.replace("None.", f"[B]({b.name})"), encoding="utf-8")
        self.invoke("prepare", error="Dependency cycle")

    def test_symlinked_input_is_rejected(self):
        outside = self.root / "spec.md"
        spec = self.repo / self.plan["spec"]
        spec.rename(outside)
        spec.symlink_to(outside)
        self.invoke("prepare", error="ordinary file within the checkout")

    def test_preflight_binds_a_check_but_does_not_execute_it(self):
        sentinel = self.root / "ran-check"
        self.plan["checks"] = [["sh", "-c", 'touch "$1"', "check", str(sentinel)]]
        digest = self.invoke("prepare")["approval_sha256"]
        self.invoke("preflight", "--approval", digest)
        self.assertFalse(sentinel.exists())
        self.plan["checks"][0][-1] += "-other"
        self.invoke("preflight", "--approval", digest, error="Stale or mismatched approval")

    def test_definition_can_be_resolved_after_run_destinations_exist(self):
        draft = self.invoke("prepare")
        self.run_dir.mkdir()
        self.git("branch", "--", "v3-pilot/integration")
        self.git("worktree", "add", "--quiet", "--detach", self.run_dir / "worktrees/attempt", BASE_SHA)
        program = """
import json
import sys
import afk
checkout, plan, approval = sys.argv[1:]
definition = afk.resolve_definition(checkout, plan)
afk.verify_approval(definition, approval)
try:
    afk.prepare(checkout, plan)
except afk.PreflightError:
    print(json.dumps(definition))
else:
    raise AssertionError("Prepare should still reject existing destinations")
"""
        resolved = subprocess.check_output(
            [sys.executable, "-c", program, self.repo, self.plan_file, draft["approval_sha256"]],
            cwd=self.package / "scripts",
        )
        self.assertEqual(json.loads(resolved), draft["definition"])

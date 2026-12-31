import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import unittest

PK = Path(__file__).with_name("pk")


class Registry(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / "notes"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("remote", "add", "origin", "git@github.com:example/notes.git")
        self.registry = self.root / "projects.json"
        self.args = ["add", "notes", "--path", str(self.repo), "--purpose", "plain notes",
                     "--alias", "quick memo", "--remote", "example/notes", "--board", "--bb"]

    def git(self, *args):
        sp.run(["git", "-C", self.repo, *args], check=True)

    def cli(self, *args, error=False):
        result = sp.run([PK, "--registry", self.registry, *args, "--json"],
                        env=dict(os.environ, HOME=str(self.root), PATH=str(self.root)+":"+os.environ["PATH"]),
                        capture_output=True, text=True)
        self.assertEqual(result.returncode, 2 if error else 0, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_preview_apply_repeat_move_archive(self):
        self.assertTrue(self.cli(*self.args)["changes"])
        self.assertFalse(self.registry.exists())
        self.cli(*self.args, "--apply")
        self.assertEqual(self.cli(*self.args)["changes"], [])
        for query in ("quick memo", "example/notes", str(self.repo / "file"), "notes"):
            self.assertEqual(self.cli("find", query)["project"]["id"], "notes")
        target = self.repo.rename(self.root / "new")
        self.cli("move", "notes", target, "--apply")
        self.assertEqual(self.cli("find", target)["project"]["path"], str(target))
        self.cli("archive", "notes", "--apply")
        self.assertEqual(self.cli("show", "notes")["state"], "archived")
        self.assertTrue(target.is_dir())
        self.assertFalse(self.cli("sync")["changes"])

    def test_apply_cannot_be_abbreviated(self):
        for flag in ("--a", "--ap", "--app"):
            result = sp.run([PK, "--registry", self.registry, *self.args, flag], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(self.registry.exists())

    def test_replaced_worktree(self):
        self.git("-c", "user.name=Test", "-c", "user.email=t@example.org", "commit", "-qm", "start", "--allow-empty")
        self.cli(*self.args, "--apply")
        tree = self.root / "branch"
        self.git("worktree", "add", "-q", "-b", "trial", str(tree))
        tree.rename(self.root / "saved")
        self.git("init", "-q", str(tree))
        self.cli("find", tree, error=True)

    def test_wrong_repository_at_primary_path(self):
        self.cli(*self.args, "--apply")
        self.git("remote", "set-url", "origin", "git@github.com:someone/other.git")
        self.cli("find", self.repo / "file", error=True)

    def test_wrong_existing_link_is_preserved(self):
        self.cli(*self.args, "--dev", "--apply")
        link = self.repo / ".claude/skills"
        link.parent.mkdir()
        link.symlink_to("../other")
        self.cli("sync", "notes", "--connect", "links", "--apply", error=True)
        self.assertEqual(os.readlink(link), "../other")

    def test_untrusted_git_url(self):
        self.cli(*self.args, "--apply")
        self.git("config", "url.https://elsewhere.invalid/.insteadOf", "git@github.com:")
        self.cli("doctor", error=True)
        self.git("remote", "set-url", "origin", "https://githubXcom/example/notes")
        self.cli("doctor", error=True)

    def test_links_and_redirected_root(self):
        self.cli(*self.args, "--dev", "--apply")
        self.cli("sync", "notes", "--connect", "links", "--apply")
        self.assertEqual(os.readlink(self.repo/".claude/skills"), "../.agents/skills")
        self.assertFalse(self.cli("sync", "notes", "--connect", "links")["changes"])
        alias = self.root / "alias"
        alias.symlink_to(self.repo)
        self.assertEqual(self.cli("find", alias)["project"]["id"], "notes")
        real = self.repo.rename(self.root/"closed")
        self.repo.symlink_to(real)
        self.cli("sync", error=True)
        self.cli("find", self.root/"unknown", error=True)

    def test_local_directory_does_not_inherit_git(self):
        nested = self.repo / "book"
        nested.mkdir()
        self.cli("add", "book", "--path", nested, "--purpose", "text", "--apply")
        fake = self.root / "bb"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        live = self.cli("show", "book", "--live")["live"]
        self.assertEqual(live["checkout"], "local")
        self.assertNotIn("revision", live)

    def test_worktree(self):
        self.git("-c", "user.name=Test", "-c", "user.email=t@example.org", "commit", "-qm", "start", "--allow-empty")
        self.cli(*self.args, "--apply")
        tree = self.root / "branch"
        self.git("worktree", "add", "-q", "-b", "trial", str(tree))
        self.assertEqual(self.cli("find", tree)["reason"], "worktree")

    def test_collision_and_wrong_origin(self):
        self.cli(*self.args, "--apply")
        before = self.registry.read_bytes()
        self.cli("add", "other", "--path", self.repo, "--purpose", "different", "--apply", error=True)
        self.git("remote", "set-url", "origin", "https://github.com/example/wrong")
        self.cli("doctor", error=True)
        self.assertEqual(before, self.registry.read_bytes())

    def test_preserve_manual_edits(self):
        self.cli(*self.args, "--apply")
        tasks = self.root / "tasks.json"
        tasks.write_text("changed")
        self.cli("sync", "--apply", error=True)
        self.assertEqual(tasks.read_text(), "changed")

    def test_move_bb_after_interrupted_apply(self):
        self.cli(*self.args, "--apply")
        fake = self.root / "bb"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        sync = ["sync", "notes", "--connect", "bb", "--host", "test"]
        self.assertIn("create", self.cli(*sync)["changes"])
        self.assertFalse((self.root / "bb.json").exists())
        self.cli(*sync, "--apply", error=True)
        self.assertFalse(self.cli(*sync, "--apply")["changes"])
        target = self.root / "moved"
        target.mkdir()
        self.repo.rename(target / "notes")
        self.cli("move", "notes", target / "notes", "--apply")
        self.cli(*sync, "--apply", error=True)
        move = self.cli(*sync, "--previous", self.repo, "--apply")
        self.assertIn("update", move["changes"])
        self.assertFalse(self.cli(*sync)["changes"])
        self.assertEqual(len(json.loads((self.root / "bb.json").read_text())), 1)

    def test_concurrent_writer(self):
        import fcntl
        handle = os.open(self.root, os.O_RDONLY)
        self.addCleanup(os.close, handle)
        fcntl.flock(handle, fcntl.LOCK_EX)
        self.cli(*self.args, "--apply", error=True)
        self.assertFalse(self.registry.exists())

    def test_private_and_ambiguous_routes(self):
        self.cli(*self.args, "--apply")
        private = self.root / "private"
        private.mkdir()
        self.cli("add", "secret", "--path", private, "--purpose", "plain notes", "--apply")
        data = json.loads(self.registry.read_text())
        data["projects"][1]["restricted"] = True
        self.registry.write_text(json.dumps(data))
        self.cli("sync", "--apply")
        self.cli("find", "plain notes", error=True)
        self.assertTrue(self.cli("find", private)["project"]["restricted"])
        self.cli("show", "secret", "--live", error=True)
        (private / "child").mkdir()
        self.cli("add", "other", "--path", private / "child", "--purpose", "subfolder", "--apply", error=True)

    def test_no_implicit_trust_in_local_move(self):
        old = self.root / "notebook"
        old.mkdir()
        self.cli("add", "book", "--path", old, "--purpose", "notes", "--apply")
        unrelated = self.root / "other"
        unrelated.mkdir()
        self.cli("move", "book", unrelated, "--apply", error=True)
        self.assertEqual(self.cli("show", "book")["path"], str(old))

    def test_existing_library_with_short_path_and_no_remote(self):
        self.cli(*self.args, "--dev", "--apply")
        (self.root / "skills.json").write_text(json.dumps({"projects":{"notes":{"skills":["pack:dev"]}}}))
        fake = self.root / "skl"
        fake.write_text("""#!/usr/bin/env python3
from pathlib import Path
import json,sys
assert sys.argv[1] == "status"
print(json.dumps({"targets":[{"id":"notes","path":"~/notes","root":str(Path.home()/"notes")}]}))
""")
        fake.chmod(0o755)
        result = self.cli("sync", "notes", "--connect", "skills", "--library", self.root)
        self.assertFalse(result["changes"])

    def test_conflicting_bb_source_origin(self):
        self.cli(*self.args, "--apply")
        fake = self.root / "bb"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        sync = ["sync", "notes", "--connect", "bb", "--host", "test"]
        self.cli(*sync, "--apply", error=True)
        file = self.root / "bb.json"
        data = json.loads(file.read_text())
        data[0]["sources"][0]["gitRemoteUrl"] = "git@github.com:someone/other.git"
        file.write_text(json.dumps(data))
        self.cli(*sync, error=True)

    def test_bb_alias_blocks_second_local_connection(self):
        self.git("remote", "remove", "origin")
        self.cli("add", "notes", "--path", self.repo, "--purpose", "Text", "--bb", "--apply")
        fake = self.root / "bb"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        alias = self.root / "moved"
        alias.symlink_to(self.repo)
        source = dict(type="local_path", id="s", hostId="test", path=str(alias))
        data = [dict(name="different", id="p", sources=[source])]
        (self.root/"bb.json").write_text(json.dumps(data))
        self.cli("sync", "notes", "--connect", "bb", "--host", "test", error=True)

    def test_indirect_git_config_is_rejected(self):
        self.cli(*self.args, "--apply")
        config = self.repo/".git/config"
        config.symlink_to(config.rename(self.root/"elsewhere"))
        self.cli("doctor", error=True)
        self.cli("find", self.root/"missing", error=True)

    def test_shared_and_overridden_paths_are_reserved(self):
        self.cli(*self.args, "--apply")
        data = json.loads(self.registry.read_text())
        data["projects"].append(dict(id="hidden", name="closed", path=str(self.root/"closed"),
            paths=dict(mac=str(self.root/"other")), restricted=True, board=False, state="active", purpose="closed"))
        data["projects"][0]["paths"] = dict(mac=str(self.root/"closed"/"sub"))
        self.registry.write_text(json.dumps(data))
        self.cli("sync", "--apply", error=True)

    def test_views_follow_primary_machine(self):
        self.cli(*self.args, "--apply")
        data = json.loads(self.registry.read_text())
        data["projects"][0].update(path="~/shared", paths=dict(mac=str(self.repo)))
        self.registry.write_text(json.dumps(data))
        self.cli("sync", "--apply")
        self.assertEqual(json.loads((self.root/"tasks.json").read_text())["projects"][0]["path"], str(self.repo))
        self.assertIn(str(self.repo), (self.root/"index.md").read_text())

    def test_indirect_setup_inputs(self):
        self.cli(*self.args, "--dev", "--apply")
        closed = self.root / "private"
        (closed / "agents").mkdir(parents=True)
        (closed / "agents/issue-tracker.md").write_text("closed")
        (closed / "SKILL.md").write_text("closed")
        (self.repo / "docs").symlink_to(closed)
        skills = self.repo / ".agents/skills"
        skills.mkdir(parents=True)
        (skills / "setup-project").symlink_to(closed)
        self.cli("sync", "notes", "--connect", "harness", "--apply", error=True)
        self.assertFalse((self.repo / "AGENTS.md").exists())

    def test_conflicting_local_bb_path(self):
        self.cli(*self.args, "--apply")
        fake = self.root / "bb"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        sync = ["sync", "notes", "--connect", "bb", "--host", "test"]
        self.cli(*sync, "--apply", error=True)
        file = self.root / "bb.json"
        data = json.loads(file.read_text())
        data[0]["name"] = "stranger"
        data[0]["gitRemoteUrl"] = "git@github.com:other/repo.git"
        file.write_text(json.dumps(data))
        self.cli(*sync, "--apply", error=True)
        self.assertEqual(json.loads(file.read_text()), data)

    def test_unavailable_adapter_does_not_change_board(self):
        self.cli(*self.args, "--apply")
        fake = self.root / "bb"
        fake.write_text("#!/bin/sh\necho PRIVATE >&2\nexit 1\n")
        fake.chmod(0o755)
        before = self.registry.read_bytes()
        result = self.cli("sync", "notes", "--connect", "bb", "--host", "test", "--apply", error=True)
        self.assertNotIn("PRIVATE", result["error"])
        self.assertEqual(before, self.registry.read_bytes())


FAKE = """#!/usr/bin/env python3
from pathlib import Path
import json, sys
f = Path.home() / "bb.json"
rows = json.loads(f.read_text()) if f.exists() else []
args = sys.argv[1:]
if args == ["project", "list", "--json"]:
    print(json.dumps(rows))
elif args[:2] == ["project", "create"]:
    rows.append(dict(name=args[3], id="p", gitRemoteUrl="git@github.com:example/"+args[3]+".git",
                     sources=[dict(type="local_path", id="s", hostId=args[7], path=args[5])]))
    f.write_text(json.dumps(rows))
    sys.exit(1)
elif args[:5] == ["project", "source", "update", "p", "s"]:
    rows[0]["sources"][0]["path"] = args[6]
    f.write_text(json.dumps(rows))
    print("{}")
else:
    sys.exit(2)
"""

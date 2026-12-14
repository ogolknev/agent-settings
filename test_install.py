import hashlib
import os
import shutil
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import install


class WrapperMigrationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.root = install.agent_dir("opencode")
        self.source = Path(tmp.name) / "upstream"
        self.source.mkdir()
        (self.source / "SKILL.md").write_text("upstream")
        fetch = patch.object(install, "fetch_skill", return_value=self.source)
        fetch.start()
        self.addCleanup(fetch.stop)
        for name in install.UPSTREAM:
            legacy = self.root / "skills" / name
            legacy.mkdir(parents=True)
            (legacy / "SKILL.md").write_text("upstream")
        self.args = Namespace(agents=["opencode"], wrappers_only=True,
                              dry_run=False, replace=False)

    def test_only_wrappers_remain_discoverable_after_reinstall(self):
        self.args.dry_run = True
        install.run(self.args)
        self.assertFalse((self.root / "skill-bases").exists())
        self.args.dry_run = False
        for _ in range(2):
            install.run(self.args)
            self.assertEqual({str(p.relative_to(self.root)) for p in self.root.glob("skills/*/SKILL.md")},
                             {f"skills/{name}/SKILL.md" for name in install.WRAPPERS})
            for name in install.UPSTREAM:
                self.assertEqual((self.root / "skill-bases" / name / "SKILL.md").read_text(), "upstream")
            self.assertFalse((self.root / "AGENTS.md").exists())

    def test_modified_legacy_base_is_not_removed(self):
        modified = self.root / "skills/skill-creator/SKILL.md"
        modified.write_text("local edit")
        with self.assertRaisesRegex(ValueError, "modified legacy base"):
            install.run(self.args)
        self.assertEqual(modified.read_text(), "local edit")
        self.assertTrue((self.root / "skills/playwright-cli/SKILL.md").is_file())
        self.assertFalse((self.root / "skill-bases").exists())


class SharedSkillsTest(unittest.TestCase):
    def test_only_the_known_design_skill_is_retired_and_backups_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / "skills/code-design/SKILL.md"
            entry.parent.mkdir(parents=True)
            backup = root / "retired-skills/code-design/SKILL.md"
            entry.write_text("custom")
            install.retire_skills(root, dry_run=False)
            self.assertEqual(entry.read_text(), "custom")
            digest = hashlib.sha256(b"previous").hexdigest()
            with patch.dict(install.RETIRED_SKILLS, {"code-design": {digest}}):
                entry.write_text("previous")
                (entry.parent / "notes.md").write_text("local notes")
                install.retire_skills(root, dry_run=True)
                self.assertFalse(backup.parent.exists())
                install.retire_skills(root, dry_run=False)
                self.assertFalse(entry.parent.exists())
                self.assertEqual(backup.read_text(), "previous")
                self.assertEqual((backup.parent / "notes.md").read_text(), "local notes")
                entry.parent.mkdir()
                entry.write_text("previous")
                install.retire_skills(root, dry_run=False)
                self.assertTrue(entry.exists())
                self.assertEqual((backup.parent / "notes.md").read_text(), "local notes")

    def test_retiring_feedback_preserves_the_local_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "skills/workstyle-feedback/SKILL.md"
            source.parent.mkdir(parents=True)
            source.write_text("previous")
            journal = root / "workstyle-feedback/journal.sqlite3"
            journal.parent.mkdir()
            journal.write_bytes(b"private")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            with patch.dict(install.RETIRED_SKILLS, {"workstyle-feedback": {digest}}):
                install.retire_skills(root, dry_run=False)
                install.retire_skills(root, dry_run=False)
            self.assertFalse(source.parent.exists())
            self.assertEqual((root / "retired-skills/workstyle-feedback/SKILL.md").read_text(), "previous")
            self.assertEqual(journal.read_bytes(), b"private")
            self.assertNotIn("workstyle-feedback", install.SKILLS)

    def test_skills_and_instructions_install_for_all_agents(self):
        with tempfile.TemporaryDirectory() as tmp:
            upstream = Path(tmp) / "upstream"
            upstream.mkdir()
            (upstream / "SKILL.md").write_text("upstream")
            env = dict(XDG_CONFIG_HOME=tmp, CODEX_HOME=str(Path(tmp) / "codex"),
                       CLAUDE_CONFIG_DIR=str(Path(tmp) / "custom-claude"))
            with patch.dict(os.environ, env), patch.object(install, "fetch_skill", return_value=upstream):
                args = Namespace(agents=["codex", "opencode", "claude"], wrappers_only=False,
                                 dry_run=False, replace=False)
                install.run(args)
                self.assertEqual(install.plan_links(args.agents, False, False), [])
                for agent in args.agents:
                    installed = install.agent_dir(agent) / "skills"
                    instructions = installed.parent / ("CLAUDE.md" if agent == "claude" else "AGENTS.md")
                    self.assertTrue(instructions.is_symlink())
                    self.assertTrue(instructions.samefile(install.ROOT / "AGENTS.md"))
                    self.assertFalse((installed / "code-design").exists())
                    for skill in install.SKILLS:
                        self.assertTrue((installed / skill).is_symlink())
                        self.assertTrue((installed / skill).samefile(install.ROOT / "skills" / skill))
                    for name in ("code-quality", "code-architecture", "naming", "technical-writing"):
                        with self.subTest(agent=agent, skill=name):
                            expected = install.contents(install.ROOT / "skills" / name)
                            self.assertIn(Path("SKILL.md"), expected)
                            self.assertEqual(install.contents(installed / name), expected)

    def test_claude_wrappers_keep_bases_outside_skills_and_preserve_local_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "custom-claude"
            root.mkdir()
            settings = root / "settings.json"
            settings.write_text('{"hooks": {}}')
            upstream = Path(tmp) / "upstream"
            upstream.mkdir()
            (upstream / "SKILL.md").write_text("upstream")
            args = Namespace(agents=["claude"], wrappers_only=True, dry_run=False, replace=False)
            env = dict(CLAUDE_CONFIG_DIR=str(root), HOME=tmp)
            with patch.dict(os.environ, env), patch.object(install, "fetch_skill", return_value=upstream):
                install.run(args)
                install.run(args)
            self.assertEqual({p.name for p in (root / "skills").iterdir()}, set(install.WRAPPERS))
            for name in install.UPSTREAM:
                self.assertEqual((root / "skill-bases" / name / "SKILL.md").read_text(), "upstream")
            self.assertEqual(settings.read_text(), '{"hooks": {}}')
            self.assertFalse((root / "CLAUDE.md").exists())
            self.assertFalse((root / "AGENTS.md").exists())
            self.assertFalse((root / "config.toml").exists())


class ProfileLinksTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.repo = home / "repo"
        self.repo.mkdir()
        (self.repo / "AGENTS.md").write_text("shared")
        shutil.copytree(install.ROOT / "skills", self.repo / "skills")
        self.codex = home / "codex"
        self.opencode = home / "opencode"
        self.claude = home / ".claude"
        self.args = Namespace(agents=["codex", "opencode"], wrappers_only=False, dry_run=False, replace=False)
        patches = (
            patch.object(install, "ROOT", self.repo),
            patch.dict(os.environ, HOME=str(home), CODEX_HOME=str(self.codex),
                       XDG_CONFIG_HOME=str(home), CLAUDE_CONFIG_DIR=""),
            patch.object(install, "install_external", return_value=[]),
        )
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_existing_copies_become_links_and_edits_reach_both_profiles(self):
        self.codex.mkdir()
        shutil.copyfile(self.repo / "AGENTS.md", self.codex / "AGENTS.md")
        shutil.copytree(self.repo / "skills/naming", self.codex / "skills/naming")
        install.run(self.args)
        (self.codex / "AGENTS.md").write_text("updated")
        self.assertEqual((self.repo / "AGENTS.md").read_text(), "updated")
        self.assertEqual((self.opencode / "AGENTS.md").read_text(), "updated")
        path = "skills/naming/references/added.md"
        (self.repo / path).write_text("new")
        self.assertEqual((self.codex / path).read_text(), "new")
        self.assertEqual((self.opencode / path).read_text(), "new")
        self.assertEqual(install.plan_links(self.args.agents, False, False), [])

    def test_conflict_detected_before_writes_and_replace_leaves_no_backup(self):
        self.opencode.mkdir()
        instructions = self.opencode / "AGENTS.md"
        instructions.write_text("local")
        with self.assertRaisesRegex(ValueError, "Local changes"):
            install.run(self.args)
        self.assertFalse(self.codex.exists())
        self.args.replace = True
        self.args.dry_run = True
        install.run(self.args)
        self.assertFalse(self.codex.exists())
        self.assertEqual(instructions.read_text(), "local")
        self.args.dry_run = False
        install.run(self.args)
        self.assertTrue(instructions.is_symlink())
        self.assertEqual(instructions.read_text(), "shared")
        self.assertEqual({p.name for p in self.opencode.iterdir()}, {"AGENTS.md", "skills"})

    def test_replace_keeps_extra_files_and_unrelated_skills(self):
        skill = self.codex / "skills/mise"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("old")
        note = skill / "note.md"
        note.write_text("mine")
        self.args.replace = True
        with self.assertRaisesRegex(ValueError, "extra files"):
            install.run(self.args)
        self.assertEqual(note.read_text(), "mine")
        note.rename(skill.parent / "other.md")
        install.run(self.args)
        self.assertTrue(skill.is_symlink())
        self.assertEqual((skill.parent / "other.md").read_text(), "mine")

    def test_claude_checks_the_local_claude_md_before_replacing_it(self):
        self.args.agents = ["claude"]
        self.claude.mkdir()
        instructions = self.claude / "CLAUDE.md"
        instructions.write_text("local")
        with self.assertRaisesRegex(ValueError, "Local changes at .*CLAUDE.md"):
            install.run(self.args)
        self.assertEqual(instructions.read_text(), "local")
        self.assertFalse((self.claude / "skills").exists())
        self.args.replace = True
        install.run(self.args)
        self.assertTrue(instructions.is_symlink())
        self.assertTrue(instructions.samefile(self.repo / "AGENTS.md"))
        self.assertFalse((self.claude / "AGENTS.md").exists())
        self.assertFalse(self.opencode.exists())
        self.assertFalse(self.codex.exists())

    def test_claude_leaves_skills_from_other_agents_migrations_in_place(self):
        self.args.agents = ["claude"]
        existing = self.claude / "skills/code-design/SKILL.md"
        existing.parent.mkdir(parents=True)
        existing.write_text("previous")
        digest = hashlib.sha256(existing.read_bytes()).hexdigest()
        with patch.dict(install.RETIRED_SKILLS, {"code-design": {digest}}):
            install.run(self.args)
        self.assertEqual(existing.read_text(), "previous")

    def test_foreign_links_are_not_followed_even_with_replace(self):
        self.codex.mkdir()
        other = self.codex / "other"
        other.write_text("local")
        (self.codex / "AGENTS.md").symlink_to(other)
        self.args.replace = True
        with self.assertRaisesRegex(ValueError, "Unexpected symlink"):
            install.run(self.args)
        self.assertEqual(other.read_text(), "local")
        (self.codex / "skills").symlink_to(self.repo / "skills")
        with self.assertRaisesRegex(ValueError, "Symlink in managed path"):
            install.run(self.args)

    def test_refuses_to_replace_source_with_a_link_to_itself(self):
        with patch.dict(os.environ, CODEX_HOME=str(self.repo)):
            with self.assertRaisesRegex(ValueError, "overlaps"):
                install.run(self.args)
        self.assertTrue((self.repo / "AGENTS.md").is_file())

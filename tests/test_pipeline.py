"""python -m unittest discover -s tests"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(HERE / "src/game_pipeline/kit/owned/tools/pipeline"))
sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
for name in ("ALLOW_EXPORT", "ALLOW_PUBLISH", "ALLOW_LIVE_SEND"):
    os.environ.pop(name, None)
from game_pipeline.cli import main
from pre_tool_guard import check


def cli(*arguments) -> tuple[int, str]:
    out = io.StringIO()
    out.reconfigure = lambda **_: None
    with contextlib.redirect_stdout(out):
        code = main([str(a) for a in arguments])
    return code, out.getvalue()


def tool(root: Path, script: str, *arguments, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(root / "tools/pipeline" / script), *arguments], input=stdin, cwd=tempfile.gettempdir(),
                          capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))


class Guard(unittest.TestCase):
    def test_blocked(self):
        for command in (
            "godot --path . res://tests/T.tscn",
            "godot --no-window --audio-driver Dummy --path .",
            "godot --headless --path .",
            r'& "E:\Programme\Godot.exe" --path .',
            r'& "C:\Program Files\Godot 4\Godot_v4.7.2-stable_win64.exe" --path .',
            "$out = & 'E:/x/Godot.exe' --path .",
            '"$GODOT" --path game',
            "& $env:GODOT --path game",
            "cd game && timeout 60 godot --path .",
            "FOO=1 ./tools/godot4 -e",
            "godot --headless --audio-driver Dummy --path a; godot --path b",
            "sleep 1 & godot --path .",
            "Start-Process godot -ArgumentList '--path .'",
            '"C:/Program Files/Unity/Hub/Editor/6000.7.1f1/Editor/Unity.exe" -projectPath .',
            "godot --headless --audio-driver Dummy --export-release Web x.html",
            '"$UNITY" -batchmode -executeMethod Builder.BuildWindows',
            "butler push build me/game:win",
            "python -c 'import smtplib; smtplib.SMTP(1)'",
        ):
            self.assertIsNotNone(check(command), command)

    def test_allowed(self):
        for command in (
            "", "git status", "grep -r godot .", "cat godot.log", "ls /d/godot/project", "cd /d/godot && ls",
            r"python D:\godot\project\tool.py", "godot --version", "git commit -m 'fix godot tests'",
            "godot --headless --audio-driver Dummy --path . res://t.tscn 2>&1 | tail -5",
            '"$GODOT" --headless --audio-driver=Dummy --path game',
            "godot --headless \\\n  --audio-driver Dummy --path .",
            "$env:ALLOW_EXPORT=\"1\"; godot --headless --audio-driver Dummy --export-release Web x.html",
            "ALLOW_EXPORT=1 godot --headless --audio-driver Dummy --export-release Web x.html",
            "powershell -File tools/pipeline/hidden_desktop.ps1 -Exe E:/Godot.exe -CmdArgs '--path .'",
            "ALLOW_PUBLISH=1 butler push build me/game:win", "unity --help",
        ):
            self.assertIsNone(check(command), command)


class Project(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "Mon jeu"
        self.root.mkdir()

    def new(self, *arguments):
        code, out = cli("init", self.root, *(arguments or ("--engine", "other")))
        self.assertEqual(code, 0, out)
        return out

    def test_engine_needed(self):
        self.assertEqual(cli("init", self.root)[0], 2)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_dry_run_writes_nothing(self):
        self.new("--engine", "godot", "--dry-run")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_every_engine_gives_a_valid_project(self):
        for engine in ("godot", "unity", "other"):
            root = self.root / engine
            root.mkdir()
            self.assertEqual(cli("init", root, "--engine", engine, "--name", 'L\'été "21" \\ fin', "--studio", "Spinal")[0], 0)
            config = tomllib.loads((root / "pipeline.toml").read_text(encoding="utf-8"))
            self.assertEqual(config["project"]["name"], 'L\'été "21" \\ fin')
            for file in root.rglob("*"):
                if file.is_file():
                    self.assertNotIn("{{", file.read_text(encoding="utf-8"), file)
            self.assertLessEqual(len((root / "AGENTS.md").read_text(encoding="utf-8").splitlines()), 60)
            done = tool(root, "guard.py")
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_godot_project_is_detected(self):
        (self.root / "project.godot").write_text('[application]\nconfig/name="Nom du jeu"\n', encoding="utf-8")
        self.assertIn("Nom du jeu (Godot", self.new("--studio", "S"))
        self.assertTrue((self.root / "tests/MonkeyTest.tscn").is_file())
        self.assertTrue((self.root / "tools/pipeline/.gdignore").is_file())

    def test_existing_files_survive(self):
        (self.root / "AGENTS.md").write_text("à moi", encoding="utf-8")
        (self.root / ".gitignore").write_text("build/", encoding="utf-8")
        (self.root / ".claude").mkdir()
        (self.root / ".claude/settings.json").write_text('{"model": "opus", "hooks": {"PreToolUse": [{"matcher": "Edit", "hooks": []}]}}')
        self.assertIn("Y ajouter", self.new())
        self.assertEqual((self.root / "AGENTS.md").read_text(encoding="utf-8"), "à moi")
        self.assertEqual((self.root / ".gitignore").read_text().splitlines()[0], "build/")
        settings = json.loads((self.root / ".claude/settings.json").read_text())
        self.assertEqual(settings["model"], "opus")
        self.assertEqual(len(settings["hooks"]["PreToolUse"]), 2)

    def test_update(self):
        self.new()
        self.assertEqual(cli("init", self.root)[0], 1)
        self.assertIn("Déjà à jour", cli("update", self.root)[1])
        skill, tool_file = self.root / ".agents/skills/testing-qa/SKILL.md", self.root / "tools/pipeline/guard.py"
        original = tool_file.read_bytes()
        tool_file.write_bytes(original.replace(b"\n", b"\r\n"))  # Fins de ligne changées par Git : pas une modification.
        self.assertIn("Déjà à jour", cli("update", self.root)[1])
        # Une ancienne version, non retouchée, est remplacée ; une skill modifiée dans le projet est gardée.
        import hashlib
        tool_file.write_bytes(b"ancien")
        manifest = self.root / "tools/pipeline/.manifest.json"
        data = json.loads(manifest.read_text())
        data["files"]["tools/pipeline/guard.py"] = hashlib.sha256(b"ancien").hexdigest()
        data["files"]["tools/pipeline/retired.py"] = hashlib.sha256(b"vieux").hexdigest()
        manifest.write_text(json.dumps(data))
        (self.root / "tools/pipeline/retired.py").write_bytes(b"vieux")
        skill.write_text("ma version", encoding="utf-8")
        cli("update", self.root)
        self.assertEqual(tool_file.read_bytes(), original)
        self.assertFalse((self.root / "tools/pipeline/retired.py").exists())
        self.assertEqual(skill.read_text(encoding="utf-8"), "ma version")
        cli("update", self.root)
        self.assertEqual(skill.read_text(encoding="utf-8"), "ma version")
        cli("update", self.root, "--force")
        self.assertNotEqual(skill.read_text(encoding="utf-8"), "ma version")

    def test_hook_answers(self):
        self.new()
        bad = "godot --path ."
        claude = tool(self.root, "pre_tool_guard.py", stdin=json.dumps({"tool_name": "Bash", "tool_input": {"command": bad}}))
        self.assertEqual(json.loads(claude.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        quiet = tool(self.root, "pre_tool_guard.py", stdin=json.dumps({"tool_input": {"command": "ls"}}))
        self.assertEqual((quiet.stdout, quiet.returncode), ("", 0))
        other = tool(self.root, "pre_tool_guard.py", stdin=json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": bad}}}))
        self.assertEqual(json.loads(other.stdout)["decision"], "deny")

    def test_counts_and_tests(self):
        self.new()
        config = self.root / "pipeline.toml"
        base = config.read_text(encoding="utf-8")
        for i in range(3):
            (self.root / f"items/{i}.json").parent.mkdir(exist_ok=True)
            (self.root / f"items/{i}.json").write_text("{}")
        rule = base + "\n[[counts]]\nname = \"Objets\"\nglob = \"items/*.json\"\npattern = '(\\d+) objets'\nfiles = [\"promo/PAGE.md\"]\n"
        page = self.root / "promo/PAGE.md"
        config.write_text(rule, encoding="utf-8")
        page.write_text("Avec 3 objets", encoding="utf-8")
        self.assertEqual(tool(self.root, "guard.py").returncode, 0)
        page.write_text("Avec 4 objets", encoding="utf-8")
        done = tool(self.root, "guard.py")
        self.assertEqual(done.returncode, 1)
        self.assertIn("le jeu en a 3", done.stdout)
        page.unlink()
        self.assertEqual(tool(self.root, "guard.py").returncode, 1)

        def run(line: str) -> subprocess.CompletedProcess:
            config.write_text(base + "\n[[tests]]\nname = \"T\"\n" + line, encoding="utf-8")
            return tool(self.root, "guard.py", "--tests")
        self.assertEqual(run("run = '{python} -c \"print(1)\"'\nexpect = \"1\"").returncode, 0)
        self.assertEqual(run("run = '{python} -c \"print(1)\"'\nexpect = \"2\"").returncode, 1)
        self.assertEqual(run("run = '{python} -c \"print(1)\"'\nfail_on = [\"1\"]").returncode, 1)
        self.assertEqual(run("run = '{python} -c \"exit(3)\"'").returncode, 1)
        self.assertIn("pas fini", run("run = '{python} -c \"import time; time.sleep(9)\"'\ntimeout = 1").stdout)

    def test_outreach(self):
        self.new()
        self.assertEqual(tool(self.root, "verify_outreach.py").returncode, 0)
        folder = self.root / "promo/outreach"
        queue = folder / "creators_queue.csv"
        header = queue.read_text(encoding="utf-8")
        queue.write_text(header + "A,YouTube,FR,https://x/a,1,,,email,a@b.c,,,SCOUTED,\n", encoding="utf-8")
        self.assertIn("sans page publique", tool(self.root, "verify_outreach.py").stdout)
        queue.write_text(header, encoding="utf-8")
        (folder / "drafts_2027-01-01.md").write_text("```text\n" + "mot " * 91 + "\n```", encoding="utf-8")
        self.assertIn("91 mots", tool(self.root, "verify_outreach.py").stdout)


if __name__ == "__main__":
    unittest.main()

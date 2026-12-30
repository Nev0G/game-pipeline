"""python -m unittest discover -s tests"""
import contextlib
import io
import json
import os
import shutil
import struct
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
from game_pipeline import cli as installer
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
            "unity build --target WebGL", 'C:/Tools/unity.exe build', "python tools/pipeline/unity_run.py build WebGL out",
            r'"Z:\Unreal Engine\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" MyGame.uproject',
            r'"Z:\Unreal Engine\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" MyGame.uproject -NullRHI',
            "& $env:UNREAL MyGame.uproject",
            r'& "Z:\Unreal Engine\UE_5.9\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project=MyGame.uproject',
            "python tools/pipeline/unreal_run.py build Win64 out",
            "python tools/pipeline/web_demo.py build",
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
            "ALLOW_PUBLISH=1 butler push build me/game:win", "unity --help", "unity test", "cd unity && make build",
            "python tools/pipeline/unity_run.py test EditMode", "ALLOW_EXPORT=1 python tools/pipeline/unity_run.py build WebGL out",
            r'"Z:\Unreal Engine\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" MyGame.uproject -NullRHI -NoSound -Unattended',
            "python tools/pipeline/unreal_run.py test --filter Project",
            "python tools/pipeline/unreal_run.py compile",
            "ALLOW_EXPORT=1 python tools/pipeline/unreal_run.py build Win64 out",
            r'ALLOW_EXPORT=1 "Z:\Unreal Engine\UE_5.9\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project=MyGame.uproject',
            "python tools/pipeline/web_demo.py check",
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
        for engine in ("godot", "unity", "unreal", "other"):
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

    def test_blender_addon(self):
        self.new()
        servers = self.root / ".mcp.json"
        servers.write_text('{"mcpServers": {"autre": {"command": "x"}}}', encoding="utf-8")
        self.assertEqual(cli("add", "blender", self.root)[0], 0)
        settings = json.loads(servers.read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(settings["autre"], {"command": "x"})
        self.assertEqual(settings["blender"]["env"]["BLENDER_MCP_SAFE_MODE"], "1")
        self.assertTrue((self.root / ".agents/mcp_config.json").is_file())
        rules = json.loads((self.root / ".claude/settings.json").read_text(encoding="utf-8"))
        self.assertIn("mcp__blender__generate_3d", rules["permissions"]["ask"])
        self.assertIn("hooks", rules)
        self.assertIn("Déjà à jour", cli("update", self.root)[1])
        # Une version plus ancienne suit la mise à jour, les réglages du projet restent.
        settings["blender"] |= {"args": ["mcp-for-blender==1.0.0"], "env": {"BLENDER_PORT": "9999"}}
        servers.write_text(json.dumps({"mcpServers": settings}), encoding="utf-8")
        cli("update", self.root)
        entry = json.loads(servers.read_text(encoding="utf-8"))["mcpServers"]["blender"]
        self.assertEqual((entry["args"], entry["env"]), ([f"mcp-for-blender=={installer.ADDONS['blender']['version']}"], {"BLENDER_PORT": "9999"}))

    def test_skill_addon(self):
        self.new()
        original, commit = installer.download, installer.ADDONS["threejs"]["commit"]
        self.addCleanup(setattr, installer, "download", original)
        self.addCleanup(installer.ADDONS["threejs"].__setitem__, "commit", commit)
        path = self.root / ".agents/skills/threejs-audio/SKILL.md"
        installer.download = lambda addon: {".agents/skills/threejs-audio/SKILL.md": b"un"}
        cli("add", "threejs", self.root)
        self.assertEqual(path.read_bytes(), b"un")
        installer.download = lambda addon: self.fail("version déjà posée, rien à télécharger")
        self.assertIn("Déjà à jour", cli("update", self.root)[1])
        installer.ADDONS["threejs"]["commit"] = "suivant"
        installer.download = lambda addon: {".agents/skills/threejs-audio/SKILL.md": b"deux"}
        cli("update", self.root)
        self.assertEqual(path.read_bytes(), b"deux")

    def test_unreal_and_assets_addons(self):
        self.new("--engine", "unreal")
        for name in ("unreal-api", "unreal-mcp", "game-assets"):
            self.assertEqual(cli("add", name, self.root)[0], 0)
        servers = json.loads((self.root / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(servers["unreal-api"]["args"], [f"unreal-api-mcp=={installer.ADDONS['unreal-api']['version']}"])
        self.assertEqual(servers["game-assets"]["env"]["GAME_ASSETS_NO_UPDATE_CHECK"], "1")
        self.assertEqual(servers["unreal-mcp"]["args"], ["--from", installer.ADDONS["unreal-mcp"]["from"], "unrealmcp"])
        self.assertIn("Déjà à jour", cli("update", self.root)[1])

    def test_model_budgets(self):
        self.new()
        def model(name: str, height: float, scale: tuple = (1, 1, 1)) -> None:
            document = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "scale": scale}],
                        "materials": [{}], "accessors": [{"count": 24, "min": [0, 0, 0], "max": [1, height, 1]}, {"count": 36}],
                        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 0}, "indices": 1, "material": 0}]}]}
            text = json.dumps(document).encode()
            text += b" " * (-len(text) % 4)
            (self.root / name).write_bytes(struct.pack("<4sIIII", b"glTF", 2, 20 + len(text), len(text), 0x4E4F534A) + text)
        config = self.root / "pipeline.toml"
        base = config.read_text(encoding="utf-8") + '\n[[models3d]]\nglob = "*.glb"\nmax_size = 3.0\ntriangles = '
        model("a.glb", 2)
        config.write_text(base + "12\n", encoding="utf-8")
        done = tool(self.root, "guard.py")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("12 triangles", done.stdout)
        config.write_text(base + "11\n", encoding="utf-8")
        self.assertIn("12 triangles, 11 au plus", tool(self.root, "guard.py").stdout)
        config.write_text(base + "12\n", encoding="utf-8")
        model("a.glb", 200)
        self.assertIn("unité ou échelle", tool(self.root, "guard.py").stdout)
        model("a.glb", 1, (1, 2, 1))
        self.assertIn("échelle inégale", tool(self.root, "guard.py").stdout)
        (self.root / "a.glb").write_bytes((self.root / "a.glb").read_bytes()[:100])
        self.assertIn("illisible", tool(self.root, "guard.py").stdout)


# Remplace l'éditeur : vérifie la copie du projet, puis répond comme Unity selon FAKE_UNITY.
FAKE_UNITY = """
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
value = lambda name: a[a.index(name) + 1]
copy, mode = Path(value("-projectPath")), os.environ.get("FAKE_UNITY", "ok")
log = Path(value("-logFile"))
assert "-batchmode" in a and "-quit" not in a
assert (copy / "Assets/GamePipeline/PlayMode/MonkeyTest.cs").is_file()
if mode == "licence":
    log.write_text("No valid Unity Editor license found. Please activate your license.")
    sys.exit(198)
log.write_text("Assets/A.cs(1,2): error CS1002: ; expected" if mode == "compile" else "")
if mode == "compile":
    sys.exit(1)
(copy / "Assets/Rules.cs.meta").write_text("guid")
name = (copy / "ProjectSettings/ProjectSettings.asset").read_text(encoding="utf-8")
if "-runTests" in a:
    assert "productName: Pipeline Tests" in name
    failed = mode == "fail"
    Path(value("-testResults")).write_text('<test-run total="2" failed="%d"><test-case fullname="Rules.Pair" result="%s"><failure>'
        '<message>attendu 1</message></failure></test-case></test-run>' % (failed, "Failed" if failed else "Passed"))
    sys.exit(2 if failed else 0)
if value("-executeMethod").endswith("Shots"):
    shot = {"scene": value("-pipelineScenes"), "camera": "Main", "image": "a.png", "error": "", "triangles": 10, "draw_calls": 3,
            "shadow_lights": 1, "materials": 2, "problems": ["Roue : script manquant"] if mode == "fail" else []}
    Path(value("-pipelineReport")).write_text(json.dumps([shot]))
else:
    assert "productName: Mon jeu" in name
    out = Path(value("-pipelineOutput"))
    (out / "Build").mkdir(parents=True)
    (out / "index.html").write_text("ok")
    (out / "Build/web.loader.js").write_text("ok")
"""


class Unity(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "Mon jeu"
        for name, text in {"ProjectSettings/ProjectVersion.txt": "m_EditorVersion: 6000.7.1f1\n",
                           "ProjectSettings/ProjectSettings.asset": "%YAML 1.1\nPlayerSettings:\n  productName: Mon jeu\n",
                           "Packages/manifest.json": '{"dependencies": {"com.moi.outil": "file:../outil"}}',
                           "Assets/Rules.cs": "class Rules {}", "Assets/Old/A.cs": "class A {}"}.items():
            (self.root / "game" / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / "game" / name).write_text(text, encoding="utf-8")
        self.assertEqual(cli("init", self.root)[0], 0)
        script = Path(folder.name, "fake.py")
        script.write_text(FAKE_UNITY, encoding="utf-8")
        self.editor = Path(folder.name, "unity.cmd" if sys.platform == "win32" else "unity.sh")
        self.editor.write_text(f'@"{sys.executable}" "{script}" %*\n' if sys.platform == "win32"
                               else f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
        self.editor.chmod(0o755)

    def run_tool(self, script: str, *arguments, mode: str = "ok", **env) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(self.root / "tools/pipeline" / script), *arguments], capture_output=True, text=True,
                              encoding="utf-8", env=dict(os.environ, UNITY=str(self.editor), FAKE_UNITY=mode, **env))

    def test_starter_waits_for_the_project(self):
        self.assertTrue((self.root / "game/Assets/Tests/EditMode/RulesTest.cs").is_file())
        empty = self.root.parent / "vide"
        empty.mkdir()
        self.assertIn("n'existe pas encore", cli("init", empty, "--engine", "unity")[1])
        self.assertFalse((empty / "game").exists())
        (empty / "game/Assets").mkdir(parents=True)
        cli("update", empty)
        starter = empty / "game/Assets/Tests/EditMode"
        self.assertTrue((starter / "RulesTest.cs").is_file())
        shutil.rmtree(starter)
        cli("update", empty)
        self.assertFalse(starter.exists())  # Supprimés par le projet : ils ne reviennent pas.

    def test_modes(self):
        done = self.run_tool("unity_run.py", "test", "EditMode")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("2 test(s), 0 échec(s)", done.stdout)
        failed = self.run_tool("unity_run.py", "test", "PlayMode", mode="fail")
        self.assertEqual(failed.returncode, 1)
        self.assertIn("ÉCHEC : Rules.Pair\n    attendu 1", failed.stdout)
        self.assertIn("CS1002", self.run_tool("unity_run.py", "test", "EditMode", mode="compile").stdout)
        licence = self.run_tool("unity_run.py", "test", "EditMode", mode="licence")
        self.assertEqual(licence.returncode, 1)
        self.assertIn("licence Unity", licence.stderr)
        self.assertEqual(self.run_tool("guard.py", "--tests").returncode, 0)

    def test_mirror(self):
        self.run_tool("unity_run.py", "test", "EditMode")
        copy = self.root / ".pipeline/unity"
        packages = json.loads((copy / "Packages/manifest.json").read_text())["dependencies"]
        self.assertIn("com.unity.test-framework", packages)
        self.assertEqual(packages["com.moi.outil"], "file:" + (self.root / "game/outil").as_posix())
        (copy / "Assets/GamePipeline/Editor.meta").write_text("guid")
        shutil.rmtree(self.root / "game/Assets/Old")
        (self.root / "game/Assets/Rules.cs").write_text("class Rules { int a; }")
        self.run_tool("unity_run.py", "test", "EditMode")
        self.assertFalse((copy / "Assets/Old").exists())
        self.assertIn("int a", (copy / "Assets/Rules.cs").read_text())
        self.assertTrue((copy / "Assets/Rules.cs.meta").is_file())
        self.assertTrue((copy / "Assets/GamePipeline/Editor.meta").is_file())
        # Rien n'est jamais écrit dans le vrai projet.
        self.assertFalse((self.root / "game/Assets/GamePipeline").exists())
        self.assertFalse((self.root / "game/Assets/Rules.cs.meta").exists())
        self.assertIn("productName: Mon jeu", (self.root / "game/ProjectSettings/ProjectSettings.asset").read_text())

    def test_shots_and_web(self):
        done = self.run_tool("scene_shots.py", "Assets/A.unity")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("10 triangles, 3 appels", done.stdout)
        self.assertIn("script manquant", self.run_tool("scene_shots.py", "Assets/A.unity", mode="fail").stdout)
        config = self.root / "pipeline.toml"
        config.write_text(config.read_text(encoding="utf-8") + '\n[web]\nzip = "demo.zip"\n', encoding="utf-8")
        self.assertIn("Export refusé", self.run_tool("web_demo.py", "build").stderr)
        done = self.run_tool("web_demo.py", "build", ALLOW_EXPORT="1")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        import zipfile
        with zipfile.ZipFile(self.root / "demo.zip") as archive:
            self.assertEqual(sorted(archive.namelist()), ["Build/web.loader.js", "index.html"])


# Remplace UnrealEditor-Cmd, Build.bat et RunUAT.bat selon FAKE_UNREAL.
FAKE_UNREAL = """
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
mode = os.environ.get("FAKE_UNREAL", "ok")
if a and a[0] == "BuildCookRun":
    out = next(Path(x.split("=", 1)[1]) for x in a if x.startswith("-archivedirectory="))
    out.mkdir(parents=True, exist_ok=True)
    (out / "Game.exe").write_text("ok")
    sys.exit(0)
if any(x.startswith("-Project=") for x in a):
    if mode == "compile":
        print("MyActor.cpp(4): error C2065: undeclared identifier")
        sys.exit(1)
    sys.exit(0)
assert "-NoSound" in a and "-Unattended" in a and any(x.startswith("-UserDir=") for x in a)
if any(x.startswith("-ReportExportPath=") for x in a):
    assert "-NullRHI" in a
    if mode == "missing":
        print("Fatal error: shader crash")
        sys.exit(1)
    report_dir = Path(next(x.split("=", 1)[1] for x in a if x.startswith("-ReportExportPath=")))
    report_dir.mkdir(parents=True, exist_ok=True)
    failed = 1 if mode == "fail" else 0
    report = {
        "passed": 2 - failed, "failed": failed, "succeededWithWarnings": 0,
        "tests": [{"fullTestPath": "Project.Rules.Pair", "state": "Fail" if failed else "Success",
                   "entries": [{"event": {"type": "Error", "message": "attendu 1"}}] if failed else []}],
    }
    (report_dir / "index.json").write_text(json.dumps(report), encoding="utf-8")
    sys.exit(1 if failed else 0)
if any(x.startswith("-ExecutePythonScript=") for x in a):
    assert "-NullRHI" not in a
    shot = {"scene": os.environ["PIPELINE_SCENES"], "camera": "MainCam", "image": "a.png", "error": "",
            "triangles": 12, "draw_calls": 4, "shadow_lights": 1, "materials": 2,
            "problems": ["Mur : StaticMesh manquant"] if mode == "fail" else []}
    Path(os.environ["PIPELINE_REPORT"]).write_text(json.dumps([shot]), encoding="utf-8")
    sys.exit(0)
"""


class Unreal(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "Mon jeu"
        (self.root / "game").mkdir(parents=True)
        (self.root / "game/MonJeu.uproject").write_text(json.dumps({"FileVersion": 3, "EngineAssociation": "5.9"}), encoding="utf-8")
        out = cli("init", self.root)
        self.assertEqual(out[0], 0, out[1])
        self.assertIn("MonJeu (Unreal Engine", out[1])
        script = Path(folder.name, "fake_unreal.py")
        script.write_text(FAKE_UNREAL, encoding="utf-8")
        self.editor = Path(folder.name, "unreal.cmd" if sys.platform == "win32" else "unreal.sh")
        self.editor.write_text(f'@"{sys.executable}" "{script}" %*\n' if sys.platform == "win32"
                               else f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
        self.editor.chmod(0o755)

    def run_tool(self, script: str, *arguments, mode: str = "ok", **env) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(self.root / "tools/pipeline" / script), *arguments], capture_output=True, text=True,
                              encoding="utf-8", env=dict(os.environ, UNREAL=str(self.editor), FAKE_UNREAL=mode, **env))

    def test_tests_and_guard(self):
        done = self.run_tool("unreal_run.py", "test", "--filter", "Project")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("2 test(s), 0 échec(s)", done.stdout)
        failed = self.run_tool("unreal_run.py", "test", mode="fail")
        self.assertEqual(failed.returncode, 1)
        self.assertIn("ÉCHEC : Project.Rules.Pair\n    attendu 1", failed.stdout)
        missing = self.run_tool("unreal_run.py", "test", mode="missing")
        self.assertEqual(missing.returncode, 1)
        self.assertIn("Fatal error", missing.stdout)
        self.assertEqual(self.run_tool("guard.py", "--tests").returncode, 0)

    def test_compile_build_and_shots(self):
        # Blueprint-only : rien à compiler.
        bp = self.run_tool("unreal_run.py", "compile")
        self.assertEqual(bp.returncode, 0, bp.stdout)
        self.assertIn("Blueprint", bp.stdout)
        # Projet C++ : Build.bat appelé.
        (self.root / "game/Source").mkdir()
        (self.root / "game/Source/MonJeuEditor.Target.cs").write_text("class MonJeuEditorTarget {}", encoding="utf-8")
        self.assertEqual(self.run_tool("unreal_run.py", "compile").returncode, 0)
        bad = self.run_tool("unreal_run.py", "compile", mode="compile")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("C2065", bad.stdout)
        # Export bloqué sans ALLOW_EXPORT=1, autorisé avec.
        out_dir = self.root / "dist"
        self.assertIn("Export refusé", self.run_tool("unreal_run.py", "build", "Win64", str(out_dir)).stderr)
        built = self.run_tool("unreal_run.py", "build", "Win64", str(out_dir), ALLOW_EXPORT="1")
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        self.assertTrue((out_dir / "Game.exe").is_file())
        # Captures de scènes.
        shots = self.run_tool("scene_shots.py", "/Game/Maps/Level1")
        self.assertEqual(shots.returncode, 0, shots.stdout + shots.stderr)
        self.assertIn("12 triangles, 4 appels", shots.stdout)
        self.assertIn("StaticMesh manquant", self.run_tool("scene_shots.py", "/Game/Maps/Level1", mode="fail").stdout)


if __name__ == "__main__":
    unittest.main()

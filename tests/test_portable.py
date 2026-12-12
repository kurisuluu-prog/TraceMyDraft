import json
import subprocess
import zipfile
from support import *
from common import safe
from migrate_legacy import migrate
from export_bundle import export, contents


class Portable(Case):
    def legacy_file(self):
        cfg=self.base/"legacy"/"config.json"
        cfg.parent.mkdir()
        cfg.write_text(json.dumps(dict(project_format_version=4,story=dict(
            title="样本",type="幻想",target_words_per_chapter=5000,writing_style="口语",writing_pov="交替",
            ignored="不应复制"),prompts={f.stem:f.read_bytes().decode() for f in (ROOT/"prompts").glob("*.md")
                                           if f.stem!="INDEX"}),ensure_ascii=False),encoding="utf8")
        return cfg

    def test_E_import_twice_and_preserve_edits(self):
        cfg=self.legacy_file()
        original=cfg.read_bytes()
        books=self.base/"projects"
        self.assertEqual(migrate(cfg,projects=books)["action"],"dry-run")
        self.assertFalse(books.exists())
        self.assertEqual(migrate(cfg,apply=True,projects=books)["action"],"created")
        b=books/"s001"
        submit(b,dict(kind="note",id="save",expected=1,next="后续意见"))
        output=migrate(cfg,"another",apply=True,projects=books)
        self.assertEqual(output["action"],"existing")
        self.assertEqual(output["project"],"s001")
        self.assertEqual(read(b)["next"],"后续意见")
        self.assertEqual(cfg.read_bytes(),original)
        self.assertEqual(len(list(books.glob("*/project.json"))),1)
        self.assertNotIn("ignored",datafile(edition(b,"r000")/"story.json"))
        cfg.write_text(original.decode().replace("样本","别名"),encoding="utf8")
        with self.assertRaisesRegex(Invalid,"已变化"):
            migrate(cfg,apply=True,projects=books)
        self.assertEqual(read(b)["title"],"样本")

    def test_reader_isolated(self):
        with self.assertRaisesRegex(Invalid,"没有已定稿"):
            contents(self.book,"reader")
        self.first()
        self.send("idea","other",text="不可见的创意")
        self.grant("two",2,2,"试写下一章")
        self.write(2,"wood",CH2)
        files=contents(self.book,"reader")
        self.assertEqual(set(files),{"目录.txt","chapters/0001.md"})
        self.assertEqual(files["chapters/0001.md"].decode().strip(),CH1)

    def test_handoff_zip_reopens(self):
        self.first()
        self.send("idea","later",text="候选")
        for name in ["api.json","app.log","sessions/private.json","unused.md",".inbox/notes.json"]:
            f=self.book/name
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(b"excluded_marker")
        file=self.base/"pass.zip"
        export(self.book,"handoff",file)
        with self.assertRaises(Invalid):
            export(self.book,"handoff",file)
        out=self.base/"other"
        with zipfile.ZipFile(file) as z:
            for name in z.namelist():
                self.assertNotIn(b"excluded_marker",z.read(name))
                self.assertFalse(name.startswith(("tests/","/","../")))
            z.extractall(out)
        result=subprocess.run([sys.executable,"-B","tools/check_state.py","demo","--full"],
                              capture_output=True,cwd=out,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["last_final"],1)

    def test_toolkit_no_project(self):
        files=contents(self.book,"toolkit")
        self.assertFalse(any(name.startswith("projects/") for name in files))
        self.assertIn("tools/commit_revision.py",files)

    def test_rejected_paths(self):
        for path in ("api.json","Api.JSON","app.log","sessions/history","book/file:stream"):
            with self.assertRaises(Invalid):
                safe(self.base/path)

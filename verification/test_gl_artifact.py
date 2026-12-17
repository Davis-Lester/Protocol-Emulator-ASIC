"""Artifact reuse must reject physical changes and unexpected PDKs."""
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
SCRIPT=Path(__file__).resolve().parents[1]/'scripts/check_gl_artifact.py'
class ArtifactGuard(unittest.TestCase):
 def test_reuse_and_rejections(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)
   def git(*args):return subprocess.check_output(['git',*args],cwd=root,stderr=subprocess.STDOUT,text=True).strip()
   git('init');git('config','user.name','Guard test');git('config','user.email','guard@example.invalid')
   (root/'src').mkdir();(root/'src/test.v').write_text('module a; endmodule\n');(root/'info.yaml').write_text('tiles: 8x4\n')
   git('add','.');git('commit','-m','fixture');commit=git('rev-parse','HEAD')
   a=root/'tt_submission';a.mkdir();(a/'design.v').write_text('module a; endmodule\n')
   (a/'commit_id.json').write_text(json.dumps({'commit':commit}))
   pdk={'PDK':'ihp-sg13cmos5l','PDK_VERSION':'e73adb4045731ddec21634146d536380057f6a26'}
   (a/'pdk.json').write_text(json.dumps(pdk))
   def run():return subprocess.run([sys.executable,str(SCRIPT),str(root)],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE).returncode
   self.assertEqual(run(),0)
   (root/'src/test.v').write_text('module changed; endmodule\n');self.assertNotEqual(run(),0)
   (root/'src/test.v').write_text('module a; endmodule\n')
   (root/'src/new.v').write_text('module new; endmodule\n');self.assertNotEqual(run(),0);(root/'src/new.v').unlink()
   pdk['PDK_VERSION']='wrong';(a/'pdk.json').write_text(json.dumps(pdk));self.assertNotEqual(run(),0)
if __name__=='__main__':unittest.main()

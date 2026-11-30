"""Connection guidance must distinguish encryption, provider and prototype limits."""
import json,shutil,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
@unittest.skipUnless(shutil.which('node'),'Node is needed for website rule checks')
class ConnectionGuide(unittest.TestCase):
 def guide(self,sender,receiver):
  script="const {plan}=require(process.argv[1]);process.stdout.write(JSON.stringify(plan(JSON.parse(process.argv[2]),JSON.parse(process.argv[3]))));"
  result=subprocess.check_output(['node','-e',script,str(ROOT/'public-web/assets/connection-guide.js'),json.dumps(sender),json.dumps(receiver)],text=True)
  return '\n'.join(json.loads(result))
 def test_modern_pair_requires_comparing_full_identity_codes(self):
  p={'name':'Modern','names':'Unicode','tls':True};text=self.guide(p,p)
  self.assertIn('compare the full verification codes',text);self.assertNotIn('This pair uses plaintext',text);self.assertIn('does not cross',text)
 def test_retro_receiver_cannot_be_promised_encryption_or_metadata(self):
  text=self.guide({'name':'Mac','tls':True,'names':'Unicode'},{'name':'DOS','names':'ASCII 8.3'})
  self.assertIn('This pair uses plaintext',text);self.assertIn('Require encryption will reject',text);self.assertIn('ASCII 8.3',text);self.assertIn('unconfirmed receiver',text)
 def test_mobile_and_classic_prototype_limits_are_explicit(self):
  text=self.guide({'name':'iPhone','mobile':True,'tls':True,'development':True,'names':'Unicode'},{'name':'Classic Mac','development':True,'names':'HFS 31 bytes'})
  self.assertIn('cloud providers',text);self.assertIn('does not imply a published binary',text);self.assertIn('one data-fork file',text);self.assertIn('resource forks',text)
 def test_missing_selection_has_useful_fallback(self):
  self.assertIn('Choose both systems',self.guide(None,None))

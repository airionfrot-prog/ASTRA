"""Pure packaging-fixture checks; never assert Windows installer or real executable was built."""
import hashlib,json,tempfile,unittest,zipfile,sys,subprocess
from pathlib import Path
from scripts.release import release as r
class ReleasePackaging(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
 def fixture_payload(self):
  p=self.root/'payload';(p/'runtime').mkdir(parents=True);(p/'app/core/api').mkdir(parents=True)
  for n,b in [('ASTRID.exe',b'MZ synthetic fixture only'),('runtime/python.exe',b'MZ explicitly synthetic fixture'),('app/core/api/desktop.py',b'# test fixture\n')]: (p/n).write_bytes(b)
  m=r.write_manifest(p,'0.1.0',{'fixture':'not-real'},'a'*40);return p,m,r.digest(p/'ASTRID_RELEASE.json')
 def test_deterministic_zip_and_changed_file(self):
  p,m,h=self.fixture_payload();self.assertEqual(r.validate_payload(p,h)['version'],'0.1.0');self.assertFalse(m['nativeAcceptance']);one=self.root/'one.zip';two=self.root/'two.zip';self.assertEqual(r.zip_payload(p,one),r.zip_payload(p,two));self.assertEqual(one.read_bytes(),two.read_bytes());(p/'ASTRID.exe').write_bytes(b'changed')
  with self.assertRaisesRegex(r.Error,'payload_integrity'):r.validate_payload(p,h)
  with self.assertRaises(r.Error):r.zip_payload(p,one)
 def test_installed_hash_verification_uses_literal_paths_and_exact_extras(self):
  p,m,h=self.fixture_payload();(p/'app/[literal].py').write_bytes(b'# bracketed filename')
  m=r.write_manifest(p,'0.1.0',{'fixture':'not-real'},'a'*40);h=r.digest(p/'ASTRID_RELEASE.json')
  with self.assertRaisesRegex(r.Error,'installed_uninstaller_missing'):r.validate_payload(p,h,installed=True)
  for n in ('unins000.exe','unins000.dat'):(p/n).write_bytes(b'synthetic Inno record')
  self.assertEqual(r.validate_payload(p,h,installed=True)['files'],m['files'])
  with self.assertRaisesRegex(r.Error,'payload_integrity_mismatch'):r.validate_payload(p,h)
  (p/'unexpected.exe').write_bytes(b'injected payload')
  with self.assertRaisesRegex(r.Error,'payload_integrity_mismatch'):r.validate_payload(p,h,installed=True)
  (p/'unexpected.exe').unlink();(p/'app/[literal].py').write_bytes(b'tampered')
  with self.assertRaisesRegex(r.Error,'payload_integrity_mismatch'):r.validate_payload(p,h,installed=True)
 def test_zip_path_safety(self):
  for name in ('../outside','C:/outside','x/CON.txt','nested/../escape','x/a.','x\\b','x/secret:stream','x//a'):
   with self.subTest(name=name):
    z=self.root/'malicious.zip'
    with zipfile.ZipFile(z,'w') as f:f.writestr(name,b'a')
    with zipfile.ZipFile(z) as f:
     with self.assertRaises(r.Error):r.archive_entries(f)
  z=self.root/'case.zip'
  with zipfile.ZipFile(z,'w') as f:f.writestr('X/a',b'a');f.writestr('x/A',b'b')
  with zipfile.ZipFile(z) as f:
   with self.assertRaises(r.Error):r.archive_entries(f)
 def test_reviewed_input_hash_and_wheel_pth(self):
  z=self.root/'fixture.whl'
  with zipfile.ZipFile(z,'w') as f:f.writestr('fixture-1.0.dist-info/METADATA','Metadata-Version: 2.1\nName: fixture\nVersion: 1.0\n');f.writestr('arbitrary.pth','import unwanted\n')
  with self.assertRaises(r.Error):r.approved(self.root,{'file':z.name,'sha256':'0'*64},'.whl')
  self.assertEqual(r.approved(self.root,{'file':z.name,'sha256':r.digest(z)},'.whl'),z)
  with self.assertRaisesRegex(r.Error,'wheel_pth_forbidden'):r.package_meta(z)
 def test_source_bundle_copies_exact_git_blobs_excludes_untracked(self):
  p=self.root/'checkout';p.mkdir();(p/'core/api').mkdir(parents=True)
  def git(*args):return subprocess.check_output(['git','-C',str(p),*args],stderr=subprocess.DEVNULL)
  git('init','-q');f=p/'core/api/desktop.py';f.write_bytes(b'# reviewed source\n');git('add','core/api/desktop.py');git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture')
  f.write_bytes(b'# unreviewed content\n');(p/'core/private.py').write_bytes(b'# untracked fixture\n');out=self.root/'bundle';out.mkdir();r.copy_app(p,out)
  self.assertEqual((out/'core/api/desktop.py').read_bytes(),b'# reviewed source\n');self.assertFalse((out/'core/private.py').exists())
 def test_installer_is_versioned_local_no_physical_profile_or_autorun(self):
  p,_m,h=self.fixture_payload();s=r.installer_script(p,'0.1.0',self.root/'out',h)
  self.assertIn('PrivilegesRequired=lowest',s);self.assertIn('ASTRID-release-0.1.0-'+h[:12],s);self.assertIn('releases\\0.1.0-'+h[:12],s);self.assertNotIn('[Run]',s);self.assertNotIn('[Registry]',s);self.assertNotIn('[UninstallDelete]',s);self.assertNotIn('profiles',s);self.assertNotIn('ASTRID_DATA_DIR',s)
 def test_installer_real_directory_page_and_optional_versioned_desktop_link(self):
  p,_m,h=self.fixture_payload();s=r.installer_script(p,'0.1.0',self.root/'out with spaces',h);release_id='0.1.0-'+h[:12]
  self.assertIn('DisableDirPage=no',s);self.assertNotIn('DisableDirPage=yes',s);self.assertIn('AppendDefaultDirName=no',s);self.assertIn('UsePreviousAppDir=yes',s);self.assertIn('UsePreviousTasks=yes',s);self.assertIn('AllowRootDirectory=no',s);self.assertIn('AlwaysShowDirOnReadyPage=yes',s)
  task=s.split('[Tasks]\n',1)[1].split('\n[',1)[0];self.assertIn('Name: "desktopicon"',task);self.assertNotIn('unchecked',task)
  icons=s.split('[Icons]\n',1)[1].split('\n[',1)[0].splitlines();self.assertEqual(len(icons),2)
  self.assertIn('{userprograms}\\ASTRID '+release_id,icons[0]);self.assertNotIn('Tasks:',icons[0]);self.assertIn('{userdesktop}\\ASTRID '+release_id,icons[1]);self.assertIn('Tasks: desktopicon',icons[1])
  for line in icons:
   self.assertIn('Filename: "{app}\\ASTRID.exe"',line);self.assertIn('WorkingDir: "{app}"',line);self.assertIn('IconFilename: "{app}\\ASTRID.exe"; IconIndex: 0',line)
  deletion=s.split('[InstallDelete]\n',1)[1].split('\n[',1)[0];self.assertIn('{userdesktop}\\ASTRID '+release_id+'.lnk',deletion);self.assertIn('Tasks: not desktopicon; Check: SameReleaseAtDestination',deletion);self.assertNotIn('*',deletion)
  self.assertIn('CompareText(GetSHA256OfFile(Marker), '+repr(h)+') = 0',s);self.assertIn('DirectoryHasEntries(Dir) and not IsSameReleaseDir(Dir)',s);self.assertIn('function PrepareToInstall',s);self.assertIn("GetPreviousData('InstalledReleaseDirectory', '')",s);self.assertIn('OutputDir='+str((self.root/'out with spaces').resolve()),s)
if __name__=='__main__':unittest.main()

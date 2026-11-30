import ctypes as C,os,unittest
import test_core as core
Peer=core.Peer
import test_batch as batch

class Progress(C.Structure):
 _fields_=[(n,C.c_ulong) for n in ('total','checked','renamed','existing','skipped','possible_collisions','unicode_names','blocked')]+[('complete',C.c_int)]
class Item(C.Structure):
 _fields_=[('source',C.c_char*256),('destination',C.c_char*256),('bytes',C.c_ulong),('flags',C.c_uint)]
class DestinationPreview(unittest.TestCase):
 setUpClass=classmethod(core.CoreTests.setUpClass.__func__)
 client=core.CoreTests.client;until=core.CoreTests.until;status=core.CoreTests.status
 tearDown=core.CoreTests.tearDown;queue=batch.BatchTests.queue
 def setUp(self):
  core.CoreTests.setUp(self);l=self.lib
  for name,args in {'bs_preflight_begin':[C.c_void_p,C.c_char_p,C.c_int],'bs_preflight_progress':[C.c_void_p,C.POINTER(Progress)],'bs_preflight_item':[C.c_void_p,C.c_int,C.POINTER(Item)],'bs_accept_batch':[C.c_void_p,C.c_char_p],'bs_batch_enable':[C.c_void_p,C.c_int],'bs_queue_address':[C.c_void_p,C.c_char_p,C.c_ushort,C.c_char_p],'bs_conflict_policy':[C.c_void_p,C.c_int],'bs_favorites_configure':[C.c_void_p,C.c_char_p],'bs_favorite_put':[C.c_void_p,C.POINTER(Peer)],'bs_favorite_item':[C.c_void_p,C.c_int,C.POINTER(Peer)],'bs_favorite_count':[C.c_void_p],'bs_favorite_remove':[C.c_void_p,C.c_int],'bs_queue_favorite':[C.c_void_p,C.c_int,C.c_char_p]}.items():getattr(l,name).argtypes=args
  l.bs_batch_enable(self.b,1)
 def preview(self,folder):
  self.assertEqual(self.lib.bs_preflight_begin(self.b,os.fsencode(folder),0),1)
  p=Progress();self.until(lambda:self.lib.bs_preflight_progress(self.b,C.byref(p)) and p.complete);return p
 def test_preview_is_read_only_and_reports_existing_skip_and_case_collisions(self):
  self.queue(['same.txt','same.txt','SAME.txt','café.txt']);folder=self.root/'received';folder.mkdir();(folder/'same.txt').write_bytes(b'keep')
  self.lib.bs_conflict_policy(self.b,1);p=self.preview(folder)
  self.assertEqual(p.total,4);self.assertEqual(p.existing,2+int((folder/"SAME.txt").exists()));self.assertEqual(p.skipped,p.existing);self.assertGreaterEqual(p.possible_collisions,2);self.assertEqual(p.unicode_names,1)
  self.assertEqual([x.name for x in folder.iterdir()],['same.txt']);self.assertEqual((folder/'same.txt').read_bytes(),b'keep')
 def test_incomplete_or_changed_policy_preview_cannot_approve(self):
  self.queue([str(i)+'.txt' for i in range(70)]);folder=self.root/'received';folder.mkdir()
  self.assertEqual(self.lib.bs_preflight_begin(self.b,os.fsencode(folder),0),1)
  self.assertEqual(self.lib.bs_accept_batch(self.b,os.fsencode(folder)),0)
  self.preview(folder);self.lib.bs_conflict_policy(self.b,2)
  self.assertEqual(self.lib.bs_accept_batch(self.b,os.fsencode(folder)),0);self.assertEqual(list(folder.iterdir()),[])
 def test_link_conflict_blocks_approval_and_keeps_link_target(self):
  self.queue(['one.txt','two.txt']);folder=self.root/'received';folder.mkdir();target=self.root/'precious';target.write_bytes(b'keep');(folder/'one.txt').symlink_to(target)
  p=self.preview(folder);self.assertEqual(p.blocked,1);self.assertEqual(self.lib.bs_accept_batch(self.b,os.fsencode(folder)),0);self.assertEqual(target.read_bytes(),b'keep')
 def test_favorites_persist_without_discovery_and_enforce_saved_identity(self):
  store=self.root/'favorites.dat';self.assertEqual(self.lib.bs_favorites_configure(self.a,os.fsencode(store)),1)
  p=Peer(b'b'*32,b'My receiver',b'Test',b'127.0.0.1',self.pb,0)
  self.assertEqual(self.lib.bs_favorite_put(self.a,C.byref(p)),1)
  self.assertEqual(self.lib.bs_favorites_configure(self.a,os.fsencode(store)),1);self.assertEqual(self.lib.bs_favorite_count(self.a),1)
  file=self.root/'payload';file.write_bytes(b'favorite transfer');self.assertEqual(self.lib.bs_queue_favorite(self.a,0,os.fsencode(file)),1)
  self.until(lambda:self.status(self.b).awaiting_decision)
  self.lib.bs_decline(self.b);self.until(lambda:not self.status(self.a).active)
  self.lib.bs_queue_clear.argtypes=[C.c_void_p];self.lib.bs_queue_clear(self.a)
  p.id=b'c'*32;self.assertEqual(self.lib.bs_favorite_put(self.a,C.byref(p)),1);self.assertEqual(self.lib.bs_queue_favorite(self.a,0,os.fsencode(file)),1)
  self.until(lambda:self.status(self.a).active==0 and self.lib.bs_transfer_result(self.a)==2)
  self.assertFalse(self.status(self.b).awaiting_decision)
 def test_invalid_and_damaged_favorites_are_preserved_and_rejected(self):
  store=self.root/'favorites.dat';store.write_bytes(b'unrecognized user data');self.assertEqual(self.lib.bs_favorites_configure(self.a,os.fsencode(store)),0);self.assertEqual(store.read_bytes(),b'unrecognized user data')
  store.unlink();self.assertEqual(self.lib.bs_favorites_configure(self.a,os.fsencode(store)),1)
  for address in (b'127.1',b'0177.0.0.1',b'224.0.0.1',b'0.0.0.0'):
   p=Peer(b'',b'Address',b'',address,46440,0);self.assertEqual(self.lib.bs_favorite_put(self.a,C.byref(p)),0)

 def test_replaced_address_book_is_not_overwritten_by_a_stale_client(self):
  store=self.root/'favorites.dat';self.assertEqual(self.lib.bs_favorites_configure(self.a,os.fsencode(store)),1)
  p=Peer(b'',b'First',b'',b'127.0.0.1',46440,0);self.assertEqual(self.lib.bs_favorite_put(self.a,C.byref(p)),1)
  store.write_bytes(b'replaced outside the application')
  p.name=b'Second';self.assertEqual(self.lib.bs_favorite_put(self.a,C.byref(p)),0)
  self.assertEqual(store.read_bytes(),b'replaced outside the application');self.assertEqual(self.lib.bs_favorite_count(self.a),1)
  saved=Peer();self.assertEqual(self.lib.bs_favorite_item(self.a,0,C.byref(saved)),1);self.assertEqual(saved.name,b'First')

"""Allowlisted report privacy and live, payload-free connection probes."""
import ctypes as C
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from test_core import Config

ROOT = Path(__file__).resolve().parents[1]

class SupportReports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory()
        source = Path(cls.build.name) / 'support.c'
        source.write_text('#include "' + str(ROOT / 'core/bitskim.c') + '''"
void bs_test_private_fields(BSClient *c){
 strcpy(c->config.name,"HOST_SECRET\\nforged line");strcpy(c->config.platform,"PLATFORM_SECRET");
 strcpy(c->status.peer_name,"PEER_SECRET");strcpy(c->status.peer_address,"192.0.2.123");
 strcpy(c->source,"/private/PATH_SECRET.txt");strcpy(c->status.filename,"FILE_SECRET.txt");
 strcpy(c->error,"RAW_ERROR_SECRET: XXXX-XXXX-XXXX");strcpy(c->status.message,"RAW_STATUS_SECRET");
 strcpy(c->remote_id,"abcdefabcdefabcdefabcdefabcdefab");
 c->history_count=1;c->history_next=1;
 strcpy(c->history[0].peer,"HISTORY_HOST_SECRET");strcpy(c->history[0].path,"/private/HISTORY_PATH_SECRET");
 strcpy(c->history[0].message,"RAW_HISTORY_SECRET");strcpy(c->history[0].address,"192.0.2.124");
}
''')
        library = Path(cls.build.name) / 'support.so'
        subprocess.run(['cc','-shared','-fPIC','-std=c89','-Wall','-Wextra','-Werror',str(source),str(ROOT/'core/platform.c'),'-o',str(library)],check=True)
        cls.lib = C.CDLL(str(library))
        cls.lib.bs_platform_init()
        cls.lib.bs_create.argtypes=[C.POINTER(Config),C.c_void_p,C.c_void_p]
        cls.lib.bs_create.restype=C.c_void_p
        for name in ['bs_destroy','bs_tick','bs_test_private_fields']:
            getattr(cls.lib,name).argtypes=[C.c_void_p]
        cls.lib.bs_support_report.argtypes=[C.c_void_p,C.c_uint,C.c_void_p,C.c_size_t]
        cls.lib.bs_network_test_from.argtypes=[C.c_void_p,C.c_char_p,C.c_ushort,C.c_char_p]
        cls.lib.bs_connection_guide.argtypes=[C.c_void_p,C.c_void_p,C.c_size_t]

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def setUp(self):
        for _ in range(20):
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
            config=Config(b'QA',b'Test',b'b'*32,b'127.0.0.1',port,0,1,port)
            self.client=self.lib.bs_create(C.byref(config),None,None)
            if self.client:break
        self.assertTrue(self.client)

    def tearDown(self):
        self.lib.bs_destroy(self.client)

    def report(self,flags=0):
        result=C.create_string_buffer(16384)
        self.assertEqual(self.lib.bs_support_report(self.client,flags,result,len(result)),1)
        return result.value.decode()

    def test_default_report_excludes_identifying_fields_and_raw_text(self):
        self.lib.bs_test_private_fields(self.client)
        result=self.report()
        for secret in ['HOST_SECRET','PEER_SECRET','PATH_SECRET','FILE_SECRET','HISTORY_HOST_SECRET','HISTORY_PATH_SECRET','192.0.2.','RAW_','abcdefabcdef','PLATFORM_SECRET']:
            self.assertNotIn(secret,result)
        self.assertIn('Hostnames: redacted',result)

    def test_each_choice_is_independent_and_never_includes_raw_errors(self):
        self.lib.bs_test_private_fields(self.client)
        for flags,yes,no in [(1,'HOST_SECRET','192.0.2.'),(2,'192.0.2.123','PATH_SECRET'),(4,'PATH_SECRET','HOST_SECRET')]:
            result=self.report(flags);self.assertIn(yes,result);self.assertNotIn(no,result)
        result=self.report(7)
        for secret in ['RAW_ERROR_SECRET','RAW_STATUS_SECRET','RAW_HISTORY_SECRET','XXXX-XXXX-XXXX','abcdefabcdef']:
            self.assertNotIn(secret,result)
        self.assertNotIn('\nforged line',result)

    def test_small_buffer_and_unknown_choices_fail_closed(self):
        result=C.create_string_buffer(8)
        self.assertEqual(self.lib.bs_support_report(self.client,0,result,len(result)),0)
        self.assertEqual(result.value,b'')
        self.assertEqual(self.lib.bs_support_report(self.client,8,result,len(result)),0)

    def test_probe_selects_local_route_without_sending_a_payload(self):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0));listener.listen(1);listener.settimeout(2)
            self.assertEqual(self.lib.bs_network_test_from(self.client,b'127.0.0.1',listener.getsockname()[1],b'127.0.0.1'),1)
            peer,_=listener.accept()
            with peer:
                peer.settimeout(2)
                for _ in range(100):
                    self.lib.bs_tick(self.client)
                    result=C.create_string_buffer(2048)
                    self.lib.bs_connection_guide(self.client,result,len(result))
                    if b'reachable; no file sent' in result.value:break
                    time.sleep(.001)
                self.assertIn(b'Local route used: 127.0.0.1',result.value)
                self.assertIn(b'reachable; no file sent',result.value)
                self.assertEqual(peer.recv(4096),b'')

    def test_ambiguous_addresses_and_signed_or_padded_ports_are_rejected(self):
        for address in [b'127.1',b'0177.0.0.1',b'127.0.0.1:+80',b'127.0.0.1: 80',b'127.0.0.999',b'224.0.0.1']:
            self.assertEqual(self.lib.bs_network_test_from(self.client,address,0,None),0,address)

if __name__ == '__main__':
    unittest.main()

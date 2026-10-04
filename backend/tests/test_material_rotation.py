"""Offline safety ordering tests for the live one-time tool; no network/writes."""
import copy
import hashlib
import unittest
from unittest.mock import patch
from scripts import rotate_legacy_materials as tool
from test_phase16_security import USER, OTHER, MATERIAL

PDF=b'%PDF-fixture source bytes'


class RotationTests(unittest.TestCase):
    def setUp(self):
        self.row={'id':MATERIAL,'class_id':OTHER,'added_by':USER,'file_url':'legacy.pdf'}
        self.entry={**self.row,'old_path':'legacy.pdf','new_path':f'{OTHER}/{USER}/{MATERIAL}.pdf','retired':False}
        self.rows=[copy.deepcopy(self.row)]
        self.events=[]
        self.download=patch.object(tool,'supabase_download_object',side_effect=lambda *args:PDF).start()
        self.upload=patch.object(tool,'supabase_upload_object',side_effect=lambda *args:self.events.append('upload')).start()
        self.remove=patch.object(tool,'supabase_delete_object',side_effect=lambda *args:self.events.append('delete')).start()
        self.anon=patch.object(tool,'anonymous_get',side_effect=lambda path:self.events.append('anonymousGET') or 400).start()
        self.inventory=patch.object(tool,'material_rows',side_effect=lambda:copy.deepcopy(self.rows)).start()
        def update(*args):
            self.events.append('update')
            self.rows[0]['file_url']=self.entry['new_path']
            return copy.deepcopy(self.rows[0])
        self.update=patch.object(tool,'supabase_update_one',side_effect=update).start()
        self.addCleanup(patch.stopall)

    def run_rotation(self):
        return tool.rotate(self.entry,copy.deepcopy(self.rows),lambda:self.events.append('journal'))

    def test_copy_verify_anonymous_get_update_readback_then_retire(self):
        self.run_rotation()
        self.assertTrue(self.entry['retired'])
        self.assertLess(self.events.index('upload'),self.events.index('anonymousGET'))
        self.assertLess(self.events.index('anonymousGET'),self.events.index('update'))
        self.assertLess(self.events.index('update'),self.events.index('delete'))
        self.assertEqual(self.entry['sha256'],hashlib.sha256(PDF).hexdigest())

    def test_bad_private_copy_preserves_source_and_locator(self):
        self.download.side_effect=[PDF,b'%PDF-wrong copy']
        with self.assertRaises(RuntimeError): self.run_rotation()
        self.remove.assert_not_called(); self.update.assert_not_called()

    def test_anonymous_new_get_200_prevents_update_and_retirement(self):
        self.anon.side_effect=None; self.anon.return_value=200
        with self.assertRaises(RuntimeError): self.run_rotation()
        self.remove.assert_not_called(); self.update.assert_not_called()

    def test_zero_row_update_retains_source(self):
        self.update.side_effect=None; self.update.return_value=None
        with self.assertRaises(RuntimeError): self.run_rotation()
        self.remove.assert_not_called()

    def test_remaining_reference_defers_retirement(self):
        self.rows.append({**self.row,'id':USER})
        self.assertIn('deferred',self.run_rotation())
        self.remove.assert_not_called()

    def test_interruption_after_update_resumes_without_upload_or_second_update(self):
        self.entry.update({'sha256':hashlib.sha256(PDF).hexdigest(),'uploaded':True})
        self.rows[0]['file_url']=self.entry['new_path']
        self.run_rotation()
        self.upload.assert_not_called(); self.update.assert_not_called()
        self.remove.assert_called_once()

    def test_wrong_owner_journal_denied_before_any_mutation(self):
        self.entry['new_path']=f'{OTHER}/{OTHER}/{MATERIAL}.pdf'
        with self.assertRaises(RuntimeError): self.run_rotation()
        self.upload.assert_not_called(); self.update.assert_not_called(); self.remove.assert_not_called()

    def test_default_dry_run_never_mutates_or_writes_journal(self):
        with patch.object(tool,'_validate_config'), patch.object(tool.sys,'argv',['rotate']), patch.object(tool.Path,'exists',return_value=False), patch.object(tool,'save_journal') as journal, patch('builtins.print'):
            tool.main()
        self.upload.assert_not_called(); self.update.assert_not_called(); self.remove.assert_not_called(); journal.assert_not_called()

    def test_apply_public_bucket_denied_before_journal_or_mutation(self):
        with patch.object(tool,'_validate_config'), patch.object(tool.sys,'argv',['rotate','--apply']), patch.object(tool.httpx,'Client') as factory, patch.object(tool,'save_journal') as journal:
            response=factory.return_value.__enter__.return_value.get.return_value
            response.status_code=200; response.json.return_value={'public':True}
            with self.assertRaises(RuntimeError): tool.main()
        self.upload.assert_not_called(); self.update.assert_not_called(); self.remove.assert_not_called(); journal.assert_not_called()


if __name__=='__main__': unittest.main()

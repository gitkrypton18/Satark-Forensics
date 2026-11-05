from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest,csv,hashlib
from src.evidence_signals import extract_indicators,offline_reputation,enrich_result


class EvidenceSignalTests(unittest.TestCase):
    def fixture(self,root,content='https://example.test/Case?ID=A\n'):
        path=root/'threat_intel/openphish/feed.txt'; path.parent.mkdir(parents=True)
        path.write_text(content,encoding='utf-8')
        manifest=root/'manifests/resource_manifest_latest.csv'; manifest.parent.mkdir()
        row={'local_path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'source_url':'https://example.test/fixture-feed','license_or_usage':'Fictional unit fixture'}
        with manifest.open('w',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(row)); writer.writeheader(); writer.writerow(row)
        return path

    def test_candidates_have_exact_source_spans_without_claiming_identity(self):
        text='ગુજરાતી test: pay demo@okaxis, contact ops@example.test or +91 98765 43210. https://example.test/Case?ID=A.'
        items=extract_indicators(text)
        self.assertEqual({v['type'] for v in items},{'upi_candidate','email_candidate','phone_candidate','url'})
        for item in items: self.assertEqual(text[item['start']:item['end']],item['value'])
        self.assertEqual(items[-1]['normalized'],'https://example.test/Case?ID=A')

    def test_snapshot_uses_exact_url_not_shared_domain_and_never_claims_safe(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); self.fixture(root)
            with patch('socket.socket.connect',side_effect=AssertionError('Network forbidden')):
                result=offline_reputation(root,['https://example.test/Case?ID=A','https://example.test/Case?ID=B'])
            self.assertEqual([v['status'] for v in result['results']],['listed_in_snapshot','not_listed_in_snapshot'])
            self.assertTrue(all(not v['safe_verdict'] for v in result['results']))
            self.assertEqual(result['sources']['openphish']['freshness'],'unknown')

    def test_the_same_phone_number_gets_one_key_with_or_without_country_code(self):
        keys={v['normalized'] for v in extract_indicators('call 9876543210 or +91 98765 43210 or +91-98765-43210') if v['type']=='phone_candidate'}
        self.assertEqual(keys,{'9876543210'})

    def test_manifest_written_on_windows_still_matches_on_another_machine(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); path=self.fixture(root)
            manifest=root/'manifests/resource_manifest_latest.csv'
            text=manifest.read_text(encoding='utf-8').replace(str(path),'F:\\HACKHATHONS\\Resources\\threat_intel\\openphish\\feed.txt')
            manifest.write_text(text,encoding='utf-8')
            result=offline_reputation(root,['https://example.test/Case?ID=A'])
            self.assertEqual(result['sources']['openphish']['status'],'available_snapshot')
            self.assertEqual(result['results'][0]['status'],'listed_in_snapshot')

    def test_a_different_file_with_a_matching_hash_row_is_not_accepted(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); path=self.fixture(root)
            manifest=root/'manifests/resource_manifest_latest.csv'
            manifest.write_text(manifest.read_text(encoding='utf-8').replace(str(path),'F:\\HACKHATHONS\\Resources\\threat_intel\\other\\feed.txt'),encoding='utf-8')
            result=offline_reputation(root,['https://example.test/Case?ID=A'])
            self.assertEqual(result['sources']['openphish']['status'],'unavailable')

    def test_tampered_feed_is_explicit_failure_not_a_safety_result(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); path=self.fixture(root); path.write_text('https://other.test',encoding='utf-8')
            result=offline_reputation(root,['https://example.test/Case?ID=A'])
            self.assertEqual(result['sources']['openphish']['status'],'integrity_failed')
            self.assertEqual(result['results'],[])

    def test_missing_feed_stays_unavailable(self):
        with TemporaryDirectory() as directory:
            result=offline_reputation(Path(directory),['https://example.test/'])
            self.assertEqual(result['sources']['openphish']['status'],'unavailable')
            self.assertEqual(result['results'],[])

    def test_feed_evidence_requires_review_without_rewriting_model_verdict(self):
        with TemporaryDirectory() as directory:
            root=Path(directory); self.fixture(root)
            prediction={'label':'benign','scores':{'benign':.7,'phishing':.3}}
            output={'review_required':False,'warnings':[],'components':{'urls':{'predictions':[prediction]}}}
            result=enrich_result({'kind':'url','text':'https://example.test/Case?ID=A'},output,root)
            self.assertTrue(result['review_required'])
            self.assertEqual(result['components']['urls']['predictions'][0],prediction)
            self.assertEqual(result['reputation']['results'][0]['status'],'listed_in_snapshot')

    def test_media_offsets_reference_extracted_text(self):
        with TemporaryDirectory() as directory:
            text='Contact help@example.test'
            result=enrich_result({'kind':'image','path':'unused.png'},
                {'media':{'text':text},'review_required':False,'warnings':[]},Path(directory))
            item=result['observed_indicators'][0]
            self.assertEqual(text[item['start']:item['end']],'help@example.test')

    def test_payment_handle_at_sentence_end_is_not_confused_with_email_domain(self):
        items=extract_indicators('Pay demo@okaxis. Email demo@upi.example instead.')
        self.assertEqual([v['value'] for v in items if v['type']=='upi_candidate'],['demo@okaxis'])
        self.assertIn('demo@upi.example',[v['value'] for v in items if v['type']=='email_candidate'])


if __name__=='__main__': unittest.main()

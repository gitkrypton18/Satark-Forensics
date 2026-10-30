import unittest
import pandas as pd
from src.data_audit import (INTENTS, SOCIAL, canonical_url, normalized_text, template_text,
                            fold_for_group, group_text_records, assign_text_partitions,
                            assert_group_disjoint, clean_task)


def row(identifier, text, *, task='message', label='benign', split='train', source='sample'):
    return dict(record_id=identifier, text=text, task=task, label=label, original_split=split,
                source=source, intent=INTENTS[0], **{'social_'+key:0 for key in SOCIAL})


class DataAuditUnitTests(unittest.TestCase):
    def test_normalization_handles_unicode_without_removing_negation(self):
        self.assertEqual(normalized_text('  HELLO\nWORLD '), 'hello world')
        self.assertNotEqual(template_text('share OTP'), template_text('do not share OTP'))
        self.assertIn('ગુજરાતી', normalized_text('ગુજરાતી'))

    def test_templates_group_changed_numbers_and_urls(self):
        self.assertEqual(template_text('Your code 1234 visit https://one.example/a'),
                         template_text('Your code 5678 visit https://two.example/b'))

    def test_url_canonicalization_preserves_case_sensitive_paths_and_queries(self):
        self.assertEqual(canonical_url('HTTPS://EXAMPLE.COM:443/Ab?Q=A#fragment'),
                         'https://example.com/Ab?Q=A')
        self.assertNotEqual(canonical_url('https://example.com/A'), canonical_url('https://example.com/a'))
        self.assertEqual(canonical_url('example.com'), 'http://example.com/')
        with self.assertRaises(ValueError):
            canonical_url('javascript://example.com')

    def test_hash_partition_is_deterministic_and_has_all_roles(self):
        a = [fold_for_group(str(n)) for n in range(1000)]
        self.assertEqual(a, [fold_for_group(str(n)) for n in range(1000)])
        self.assertEqual(set(a), {'train','val','test'})

    def test_published_holdout_wins_across_tasks_and_template_variants(self):
        frame = pd.DataFrame([row('a', 'Use code 1234 to check your account', split='test'),
                              row('b', 'Use code 5678 to check your account', task='transcript', split=''),
                              row('c', 'Another completely unrelated greeting')])
        grouped, report = group_text_records(frame)
        assigned = assign_text_partitions(grouped)
        self.assertEqual(assigned.iloc[0].group_id, assigned.iloc[1].group_id)
        self.assertEqual(assigned.iloc[1].partition, 'test')
        assert_group_disjoint(assigned)

    def test_external_email_holdout_protects_same_content_in_other_tasks(self):
        frame = pd.DataFrame([row('a','same actual message',split='train'),
                              row('b','same actual message',task='email',source='SpamAssasin',split='')])
        grouped,_ = group_text_records(frame)
        assigned = assign_text_partitions(grouped)
        self.assertEqual(set(assigned.partition), {'external'})

    def test_conflicting_annotations_are_removed_not_arbitrarily_chosen(self):
        a,b,c = row('a','identical'),row('b','identical'),row('c','different')
        b['social_urgency'] = 1
        frame = pd.DataFrame([a,b,c])
        frame['exact_hash'] = ['same','same','other']
        clean,report = clean_task(frame)
        self.assertEqual(list(clean.record_id), ['c'])
        self.assertEqual(report['conflicting_rows_removed'], 2)

    def test_cross_partition_leakage_is_rejected(self):
        frame = pd.DataFrame({'group_id':['same','same'],'exact_hash':['a','b'],'partition':['train','test']})
        with self.assertRaises(AssertionError):
            assert_group_disjoint(frame)


if __name__ == '__main__':
    unittest.main(verbosity=2)

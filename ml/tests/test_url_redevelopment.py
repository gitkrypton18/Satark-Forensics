import unittest
import pandas as pd
from src.url_redevelopment import normalize_benchmark_batch, retain_candidates


class URLRedevelopmentUnitTests(unittest.TestCase):
    def test_duplicate_urls_do_not_fill_hash_reservoir(self):
        incoming=pd.DataFrame({'url':['a','a','a','b','c'],'selection_hash':[1,1,1,2,3]})
        selected=retain_candidates(pd.DataFrame(),incoming,2)
        self.assertEqual(selected.url.tolist(),['a','b'])

    def test_arrow_categorical_labels_accept_missing_label_diagnostics(self):
        raw=pd.DataFrame({'url':['https://a.example','https://b.example','https://c.example'],
                          'label':pd.Categorical(['benign',None,'malware']),
                          'first_seen':pd.to_datetime(['2020-01-01']*3)})
        batch=normalize_benchmark_batch(raw,100)
        self.assertEqual(batch.label.fillna('<missing>').tolist(),['benign','<missing>','malware'])
        self.assertEqual(batch.source_row.tolist(),[101,102,103])
        self.assertEqual(str(raw.label.dtype),'category')
        self.assertEqual(batch[batch.label.isin(['benign','phishing'])].url.tolist(),['https://a.example'])


if __name__=='__main__':unittest.main(verbosity=2)

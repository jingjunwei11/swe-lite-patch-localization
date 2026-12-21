import gzip
import json
import unittest
from locate import ancestors, symbols, positions, score, score_search
from run import ROOT, reference_count, ALL
from search_output import terminal


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.tree = [[1, 20, 'Box', 'C', [[2, 7, 'f', 'F', []], [10, 17, 'g', 'F', []]]]]

    def test_position(self):
        self.assertEqual(positions([[4, 5], [8, 7]]), {('line', 4), ('line', 5), ('gap', 7)})
        self.assertNotEqual(positions([[8, 7]]), positions([[7, 7]]))

    def test_projection(self):
        edits = [(5, 5, False, False)]
        self.assertEqual(symbols(self.tree, edits), {'Box.f'})
        self.assertEqual(symbols(self.tree, edits, True), {'Box', 'Box.f'})
        self.assertEqual(symbols(self.tree, [(6, 14, False, False)]), {'Box'})
        self.assertEqual(symbols(self.tree, [(7, 7, True, False)]), {'Box'})
        self.assertEqual(ancestors(self.tree, (21, 21, False, False)), [])

    def test_search(self):
        example = "bug_locations=[BugLocations(file_path='x.py', class_name='B', method_name='h')]"
        self.assertEqual(terminal(example)[0]['class_name'], 'B')
        with self.assertRaises(ValueError):
            terminal('bug_locations=[unknown()]')
        self.assertEqual(terminal('bug_locations=[]'), [])

    def test_rounded(self):
        self.assertEqual(reference_count('79.8', 89), 71)
        self.assertEqual(reference_count('70.33', 300), 211)
        with self.assertRaises(ValueError):
            reference_count('71.2', 300)


class InputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ts = json.loads(gzip.decompress((ROOT/'cases.json.gz').read_bytes()))

    def test_inputs(self):
        self.assertEqual(len({t['id'] for t in self.ts}), 300)
        self.assertEqual(len({t['repo'] for t in self.ts}), 12)
        self.assertEqual(sum(len(t['gold']['orca']) for t in self.ts), 616)
        self.assertEqual(sum(bool(t['gold']['mismatch']) for t in self.ts), 8)
        for t in self.ts:
            self.assertEqual(t['gold']['paths'], [t['file']])
            self.assertEqual(set(t['models']), set(ALL))
            self.assertNotIn(None, t['gold']['offsets'])

    def test_self_match(self):
        for t in self.ts:
            copy = {**t, 'models':{'self':dict(t['gold'],resolved=True,recorded=True,
                                                 nonempty=True,no_generation=False)}}
            r = score(copy,'self')
            self.assertEqual((r['file'],r['function'],r['line']), (1,1,1))

    def test_full_denominator(self):
        for tag in ALL:
            rows = [score(t,tag) for t in self.ts]
            self.assertEqual(len(rows), 300)
            self.assertTrue(all(r['file'] >= r['function'] >= r['line'] for r in rows))
            self.assertTrue(all(r['nonempty'] or not r['file'] for r in rows))

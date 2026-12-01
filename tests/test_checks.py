import unittest

from helpers import make_samples
from process_map_extractor.checks import check_graph
from process_map_extractor.graph import load_graph


class CheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, path = make_samples()
        cls.good = check_graph(load_graph(path / "good_flow.vsdx"))
        cls.flawed = check_graph(load_graph(path / "flawed_flow.vsdx"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def assert_planted(self, code, page, item_id):
        hits = [f for f in self.flawed if f.message.startswith(code)]
        self.assertEqual([(f.page, f.id) for f in hits], [(page, item_id)])
        self.assertFalse([f for f in self.good if f.message.startswith(code)])

    def test_map001_empty_text(self):
        self.assert_planted("MAP001", "Flawed", "7")

    def test_map002_dangling_connector(self):
        self.assert_planted("MAP002", "Flawed", "18")

    def test_map003_duplicate_text(self):
        self.assert_planted("MAP003", "Flawed", "4")

    def test_map004_decision_one_exit(self):
        self.assert_planted("MAP004", "Flawed", "6")

    def test_map005_orphan_node(self):
        self.assert_planted("MAP005", "Flawed", "9")

    def test_map006_no_terminator(self):
        self.assert_planted("MAP006", "No ends", "-")

    def test_map007_unlabeled_exit(self):
        self.assert_planted("MAP007", "Flawed", "13")

    def test_totals(self):
        self.assertEqual(len(self.good), 0)
        self.assertEqual(len(self.flawed), 7)


if __name__ == "__main__":
    unittest.main()

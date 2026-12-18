import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import svikarr_demand as sd  # noqa: E402


class Helpers(unittest.TestCase):
    def test_title_to_question(self):
        self.assertEqual(sd.title_to_question("Kitchen cabinets direct from China - Houzz"),
                         None)
        self.assertEqual(sd.title_to_question("Has anyone imported tiles from China | Whirlpool Forums"),
                         "Has anyone imported tiles from China?")
        self.assertIsNone(sd.title_to_question("Hi"))

    def test_dedupe(self):
        existing = [{"question": "Should I use a buyers' agent in China?"}]
        rows = [{"question": "Should I use a buyers agent in China?"},
                {"question": "How much is LCL shipping?"},
                {"question": "How much is LCL shipping (2024)?"}]
        self.assertEqual([r["question"] for r in sd.dedupe(rows, existing)], ["How much is LCL shipping?"])

    def test_classify(self):
        self.assertEqual(sd.classify("Has anyone ordered kitchen cabinets from China?")[0],
                         "category-kitchen-stone-tile")
        self.assertEqual(sd.classify("How do I pay a deposit safely?")[1], "ready-to-buy")

    def test_svikarr_flags(self):
        cited, named, urls = sd.svikarr_flags("Source Foshan is popular.",
                                              ["https://www.svikarr.com/tools/x/", "https://a.com"])
        self.assertTrue(cited)
        self.assertFalse(named)
        self.assertEqual(urls, ["https://www.svikarr.com/tools/x/"])
        self.assertTrue(sd.svikarr_flags("Try SVIKARR.", [])[1])

    def test_budget(self):
        b = sd.Budget(2)
        self.assertEqual([b.take(), b.take(), b.take()], [True, True, False])

    def test_brief(self):
        d = tempfile.mkdtemp()
        q = os.path.join(d, "q.csv")
        c = os.path.join(d, "c.csv")
        s = os.path.join(d, "s.csv")
        sd.write_csv(q, sd.QUESTION_FIELDS, [{"question": "Is it worth it?", "cluster": "cost-worth-it",
                                              "market": "AU", "source_type": "ozbargain", "source_url": "u"}])
        sd.write_csv(c, sd.CITATION_FIELDS, [{"prompt": "p", "domain": "sourcefoshan.com"}])
        sd.write_csv(s, sd.SUMMARY_FIELDS, [{"prompt": "p", "svikarr_cited": "no", "svikarr_named": "no"}])
        out = os.path.join(d, "brief.md")
        sd.main(["brief", "--questions", q, "--citations", c, "--summary", s, "--out", out, "--date", "2026-12-18"])
        text = open(out).read()
        self.assertIn("Is it worth it?", text)
        self.assertIn("sourcefoshan.com", text)
        self.assertIn("cited in 0 of 1", text)


if __name__ == "__main__":
    unittest.main()

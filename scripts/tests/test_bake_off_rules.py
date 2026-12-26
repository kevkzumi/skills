"""Worked examples from the voting contract."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bake_off import voting


class VoteTests(unittest.TestCase):
    def test_every_local_label_needs_one_rank_and_a_nonempty_critique(self):
        valid = dict(ranking=["2", "1"], reviews={"1": "Reliable", "2": "Cheap"})
        for update in [dict(ranking=["1", "1"]), dict(ranking=["1"]), dict(ranking=["1", "3"]),
                       dict(ranking=None), dict(reviews={"1": "ok"}), dict(reviews={"1": "", "2": "ok"}),
                       dict(reviews={"1": "ok", "3": "bad"}), dict(reviews=["1", "2"])]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                voting.validate(dict(valid, **update), ["1", "2"])
        voting.validate(valid, ["1", "2"])

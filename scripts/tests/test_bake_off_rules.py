"""Worked examples from the voting contract."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bake_off import voting


class VoteTests(unittest.TestCase):
    def test_balanced_positions_for_even_odd_and_double_digit_rosters(self):
        for size in (2, 3, 4, 7, 12):
            with self.subTest(size=size):
                authors = {f"E{i}": f"model{i}" for i in range(size)}
                slots = voting.schedule(authors)
                self.assertCountEqual([slot["judge"] for slot in slots], authors.values())
                orders = [list(slot["labels"].values()) for slot in slots]
                for order in orders:
                    self.assertCountEqual(order, authors)
                for position in zip(*orders):
                    self.assertCountEqual(position, authors)

    def ballot(self, ranking):
        return {"ranking": list(ranking),
                "reviews": {key: {"critique": {"Cost": "Cheap to operate."},
                                  "borrow": "None"} for key in ranking},
                "nominations": {"Cost": {"choice": ranking[0], "reason": "Lowest compute."}}}

    def test_every_choice_and_critique_is_required(self):
        for path, value in [
                (["ranking"], list("112")), (["ranking"], list("12")), (["ranking"], list("124")),
                (["ranking"], None), (["reviews"], ["1", "2", "3"]),
                (["reviews", "1", "borrow"], " "), (["reviews", "3", "critique", "Cost"], ""),
                (["reviews", "2", "critique"], {}),
                (["nominations", "Cost", "choice"], "4"), (["nominations", "Cost", "reason"], " "),
                (["nominations", "Cost", "choice"], ["1", "2"]),
                (["nominations", "other"], {"choice": "1", "reason": "fast"}),
                (["nominations"], {}), (["reviews"], {})]:
            with self.subTest(path=path, value=value):
                ballot = self.ballot("123")
                node = ballot
                for part in path[:-1]:
                    node = node[part]
                node[path[-1]] = value
                with self.assertRaises(ValueError):
                    voting.validate(ballot, ["1", "2", "3"], ["Cost"])
        voting.validate(self.ballot("231"), ["1", "2", "3"], ["Cost"])

    def test_labels_do_not_change_the_joint_winners_or_nomination_counts(self):
        authors = dict(A="one", B="two", C="three")
        for order, rankings in [("ABC", ["123", "231", "123"]), ("CBA", ["321", "213", "321"])]:
            slots = [dict(labels=dict(zip("123", order)), judge=judge, ballot=self.ballot(ranking))
                     for judge, ranking in zip(["one", "two", "replacement"], rankings)]
            slots[1]["ballot"]["reviews"][rankings[1][2]]["borrow"] = "Use the local cache."
            vote = voting.tally(authors, slots, ["Cost"])
            self.assertEqual(vote["points"], dict(A=4, B=4, C=1))
            self.assertEqual(vote["first_choices"], dict(A=2, B=1, C=0))
            self.assertEqual(vote["winners"], ["A", "B"])
            self.assertEqual(vote["criteria"]["Cost"], {
                "counts": dict(A=2, B=1, C=0), "leaders": ["A"], "unanimous": False})
            self.assertEqual([b["self_rank"] for b in vote["ballots"]], [1, 1, None])
            self.assertEqual(vote["ballots"][1]["ranking"], list("BCA"))
            self.assertEqual(vote["ballots"][1]["reviews"]["A"]["borrow"], "Use the local cache.")
            self.assertEqual(vote["ballots"][1]["nominations"]["Cost"],
                             {"choice": "B", "reason": "Lowest compute."})
            with self.assertRaises(ValueError):
                voting.tally(authors, slots[1:], ["Cost"])

    def test_two_self_votes_tie(self):
        slots = [dict(judge=judge, labels={"1": judge, "2": other}, ballot=self.ballot("12"))
                 for judge, other in ("AB", "BA")]
        result = voting.tally({"A": "A", "B": "B"}, slots, ["Cost"])
        self.assertEqual(result["winners"], ["A", "B"])
        self.assertEqual([b["self_rank"] for b in result["ballots"]], [1, 1])
        self.assertEqual(result["first_choices"], dict(A=1, B=1))
        self.assertEqual(result["criteria"]["Cost"]["leaders"], ["A", "B"])

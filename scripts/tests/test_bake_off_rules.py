"""Worked examples from the voting contract."""
from pathlib import Path
import importlib.util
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


@unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright Chromium")
class RenderTests(unittest.TestCase):
    identity = dict(requested_model="first", resolved_models=[])

    def test_static_capture_cannot_run_scripts_or_reach_a_local_server(self):
        import socket
        from bake_off.visual import capture
        brief = dict(viewport=[400, 300], appearance="light")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(.1)
            port = listener.getsockname()[1]
            html = f"""<html><body>Oak
                <script>document.body.textContent='replaced'</script>
                <style>body {{ background-image:url(http://127.0.0.1:{port}/probe) }}</style>
                </body></html>"""
            feedback, png = capture(html, brief, self.identity)
            self.assertRaises(socket.timeout, listener.accept)
        self.assertIsNotNone(png)
        self.assertEqual(png, capture("<html><body>Oak</body></html>", brief, self.identity)[1])
        self.assertRegex(str(feedback["errors"]).lower(), "script")
        self.assertRegex(str(feedback["errors"]).lower(), "external")

    def test_external_css_and_svg_assets_are_reported_even_when_chromium_blocks_them(self):
        from bake_off.visual import capture, check
        brief = dict(viewport=[400, 300], appearance="light")
        for asset in ('<style>body {background: image-set("https://example.invalid/a.png" 1x)}</style>',
                      '<svg><rect fill="url(https://example.invalid/fill.svg#g)"/></svg>'):
            with self.subTest(asset=asset):
                self.assertIn("Remove external or missing CSS assets.", check(f"<html>{asset}</html>")["errors"])
        source = r'<html><body style="background:u\72l(https://example.invalid/a.png)">Oak</body></html>'
        self.assertIn("Blocked external request.", capture(source, brief, self.identity)[0]["errors"])

    def test_approved_provider_fields_are_allowed_but_other_credits_still_block(self):
        from bake_off.visual import capture
        brief = dict(viewport=[400, 300], appearance="light",
                     dataset=[dict(host="oak", provider="Google Cloud", author="Ana", note="Created by Ana"),
                              dict(created_by="Ben"), dict(createdBy="Cam")])
        for suffix in ("", " · Provider: Claude", " · Generated by Google", " · Provider: Google"):
            with self.subTest(suffix=suffix):
                html = ("<html><body>Author: Ana<br>Created by Ana<br>Created by Ben<br>Created by Cam<br>"
                        f"oak · Provider: Google Cloud{suffix}</body></html>")
                feedback, png = capture(html, brief, self.identity)
                self.assertIsNotNone(png)
                self.assertEqual(feedback["errors"], ["Remove visible author attribution."] if suffix else [])

    def test_fences_commentary_and_visible_author_signatures_cannot_reach_judges(self):
        from bake_off.visual import capture
        brief = dict(viewport=[400, 300], appearance="light")
        for source in ("Here is my design <html><body>Hosts</body></html>",
                       "<html><body>Hosts</body></html> Why this works",
                       "<html><body>Hosts<footer>Prepared by Codex</footer></body></html>",
                       "<html><body>Hosts<footer>Generated by Claude</footer></body></html>"):
            with self.subTest(source=source):
                self.assertTrue(capture(source, brief, self.identity)[0]["errors"])

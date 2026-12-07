import datetime as dt
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from library_stats import merge, run
from library_stats.parse import PageError, Row, parse

from . import fake_pages as fake

NOW = dt.datetime(2026, 12, 7, 6, 0, tzinfo=dt.timezone.utc)


class ParseTest(unittest.TestCase):
    def test_reads_topic_seeds_and_leeches(self):
        rows = parse(fake.page(fake.row("6512345", 41, 3), fake.row("6400001", 0, 12)))
        self.assertEqual(rows, [Row("6512345", 41, 3), Row("6400001", 0, 12)])

    def test_no_seeders_cell_counts_zero(self):
        # With no seeders the cell shows days without a seeder, and sorts by a negative number.
        cell = '<td class="row4 nowrap" data-ts_text="-3"><span class="seedmed">-</span></td>'
        self.assertEqual(parse(fake.page(fake.row("7", 0, 2, seed_cell=cell))), [Row("7", 0, 2)])

    def test_seeders_found_beside_leechers(self):
        cell = '<td class="row4 nowrap"><b>9</b></td>'
        self.assertEqual(parse(fake.page(fake.row("8", 9, 1, seed_cell=cell))), [Row("8", 9, 1)])

    def test_topic_from_link_without_data_attribute(self):
        html = fake.page(fake.row("55", 1, 1)).replace('data-topic_id="55" ', "")
        self.assertEqual(parse(html), [Row("55", 1, 1)])

    def test_empty_result_page(self):
        self.assertEqual(parse(fake.EMPTY), [])

    def test_bad_pages_fail_with_their_kind(self):
        for html, status, kind in ((fake.CLOUDFLARE, 403, "cloudflare"), (fake.LOGIN, 200, "login"),
                                   (fake.CHANGED, 200, "unexpected"), (fake.page(), 500, "unexpected")):
            with self.subTest(kind=kind, status=status):
                with self.assertRaises(PageError) as caught:
                    parse(html, status)
                self.assertEqual(caught.exception.kind, kind)

    def test_rows_that_no_longer_read_fail(self):
        broken = '<tr id="trs-tr-1" class="hl-tr"><td>Game</td><td>?</td></tr>'
        with self.assertRaises(PageError) as caught:
            parse(fake.page(broken))
        self.assertEqual(caught.exception.kind, "unexpected")


class MergeTest(unittest.TestCase):
    def test_seen_updates_unseen_keeps_old_expires(self):
        old = {
            "1": {"seeds": 5, "leeches": 1, "updated_at": "2026-12-06T06:00:00Z"},
            "2": {"seeds": 7, "leeches": 0, "updated_at": "2026-11-20T06:00:00Z"},
            "3": {"seeds": 2, "leeches": 2, "updated_at": "2026-11-06T05:59:59Z"},
        }
        stats = merge.merge(old, [Row("1", 9, 4), Row("4", 1, 0)], NOW)
        self.assertEqual(stats, {
            "1": {"seeds": 9, "leeches": 4, "updated_at": "2026-12-07T06:00:00Z"},
            "2": {"seeds": 7, "leeches": 0, "updated_at": "2026-11-20T06:00:00Z"},
            "4": {"seeds": 1, "leeches": 0, "updated_at": "2026-12-07T06:00:00Z"},
        })

    def test_last_read_wins(self):
        stats = merge.merge({}, [Row("1", 3, 0), Row("1", 4, 1)], NOW)
        self.assertEqual(stats["1"]["seeds"], 4)

    def test_load_skips_bad_entries_and_dump_round_trips(self):
        text = json.dumps({"10": {"seeds": 1, "leeches": 2, "updated_at": "2026-12-01T00:00:00Z", "x": 1},
                           "abc": {"seeds": 1, "leeches": 1, "updated_at": "2026-12-01T00:00:00Z"},
                           "11": {"seeds": "1", "leeches": 1, "updated_at": "2026-12-01T00:00:00Z"},
                           "12": {"seeds": 1, "leeches": 1}})
        loaded = merge.load(text)
        self.assertEqual(list(loaded), ["10"])
        self.assertEqual(json.loads(merge.dump(loaded)), loaded)
        self.assertEqual(merge.dump({}), "{\n}\n")


class RunTest(unittest.TestCase):
    def test_plan_is_about_ten_pages_of_forum_1605(self):
        urls = [url for _, url in run.plan()]
        self.assertLessEqual(len(urls), 10)
        self.assertTrue(all("tracker.php?f=1605&" in url for url in urls))
        self.assertTrue(run.plan()[-1][0].startswith("fresh-"))

    def test_cookies_need_a_session(self):
        self.assertEqual(run.cookies(" bb_session=a ; bb_guid=b"), {"bb_session": "a", "bb_guid": "b"})
        with self.assertRaises(SystemExit) as caught:
            run.cookies("bb_guid=b")
        self.assertNotIn("b", str(caught.exception).replace("bb_", ""))

    def test_short_page_ends_its_slice(self):
        asked = []

        def fetch(key, url):
            asked.append(key)
            return 200, fake.page(fake.row(key.split("-")[1], 1, 0))

        with redirect_stdout(io.StringIO()):
            run.collect(fetch, [("a-1", ""), ("a-2", ""), ("b-1", "")], log=lambda _: None)
        self.assertEqual(asked, ["a-1", "b-1"])

    def _write_pages(self, folder, pages):
        for key, html in pages.items():
            (folder / f"{key}.html").write_text(html, encoding="utf-8")

    def test_offline_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self._write_pages(folder, {"seeds-1": fake.page(fake.row("1", 3, 1))})
            output = folder / "library_stats.json"
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(run.main(["--offline", tmp, "--dry-run", "--output", str(output)]), 0)
            self.assertFalse(output.exists())
            self.assertIn("dry run", out.getvalue())

    def test_offline_run_writes_and_a_bad_page_keeps_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            output = folder / "library_stats.json"
            self._write_pages(folder, {"seeds-1": fake.page(fake.row("1", 3, 1)),
                                       "fresh-1": fake.page(fake.row("2", 5, 0))})
            with redirect_stdout(io.StringIO()):
                run.main(["--offline", tmp, "--output", str(output)])
            good = output.read_text(encoding="utf-8")
            self.assertEqual(set(json.loads(good)), {"1", "2"})

            self._write_pages(folder, {"downloads-1": fake.LOGIN})
            with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as caught:
                run.main(["--offline", tmp, "--output", str(output)])
            self.assertIn("login", str(caught.exception))
            self.assertEqual(output.read_text(encoding="utf-8"), good)


if __name__ == "__main__":
    unittest.main()

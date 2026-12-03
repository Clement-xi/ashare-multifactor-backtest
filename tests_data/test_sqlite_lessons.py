"""验收第01–07课已迁移到 SQLite 统一读取层。"""
import json
from pathlib import Path
import unittest

import pandas as pd

from ashare_data import load_prices, trading_days
from ashare_data.config import DATA_VERSION, DATABASE_PATH

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs" / "sqlite_lessons"


class SQLiteLessonMigrationTests(unittest.TestCase):
    def test_all_course_scripts_use_the_shared_loader_not_excel(self):
        scripts = [
            "my_first_read.py", "my_daily_returns", "my_cumulative_returns.py",
            "my_drawdown.py", "my_momentum_factor.py",
            "my_cross_section_ranking.py", "my_forward_returns_rank_ic.py",
        ]
        for name in scripts:
            with self.subTest(script=name):
                source = (ROOT / name).read_text(encoding="utf-8")
                self.assertIn("from ashare_data import", source)
                self.assertNotIn("read_excel(", source)
                self.assertNotIn("sqlite3.connect(", source)

    def test_date_based_lessons_use_the_independent_calendar_without_zero_fill(self):
        for name in [
            "my_daily_returns", "my_cumulative_returns.py", "my_drawdown.py",
            "my_momentum_factor.py", "my_cross_section_ranking.py",
            "my_forward_returns_rank_ic.py",
        ]:
            with self.subTest(script=name):
                source = (ROOT / name).read_text(encoding="utf-8")
                self.assertIn("trading_days()", source)
                self.assertNotIn("fillna(0", source)

    def test_original_excel_scripts_are_preserved(self):
        for name in [
            "my_first_read.py", "my_daily_returns", "my_cumulative_returns.py",
            "my_drawdown.py", "my_momentum_factor.py",
            "my_cross_section_ranking.py", "my_forward_returns_rank_ic.py",
        ]:
            with self.subTest(script=name):
                legacy = ROOT / "legacy_excel" / name
                self.assertTrue(legacy.is_file())
                self.assertGreater(legacy.stat().st_size, 0)

    def test_each_course_has_nonempty_results_and_sqlite_provenance(self):
        expected = {
            "lesson01": ["stock_000001.csv"],
            "lesson02": ["daily_returns.csv"],
            "lesson03": ["cumulative_returns.csv"],
            "lesson04": ["drawdown.csv", "drawdown.png"],
            "lesson05": ["momentum_factor.csv"],
            "lesson06": ["momentum_history.csv", "cross_section_ranking.csv"],
            "lesson07": ["forward_returns_rank_ic.csv"],
        }
        for lesson, files in expected.items():
            with self.subTest(lesson=lesson):
                directory = RUNS / lesson
                meta = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
                self.assertEqual(meta["data_source"], "SQLite")
                self.assertEqual(Path(meta["database_path"]), DATABASE_PATH)
                self.assertEqual(meta["official_data_version"], DATA_VERSION)
                self.assertTrue(meta["research_dates"])
                for filename in files:
                    self.assertGreater((directory / filename).stat().st_size, 0)

    def test_leading_zero_codes_survive_course_outputs(self):
        lesson1 = pd.read_csv(RUNS / "lesson01" / "stock_000001.csv", dtype={"symbol": str})
        lesson6 = pd.read_csv(RUNS / "lesson06" / "cross_section_ranking.csv", dtype={"symbol": str})
        lesson7 = pd.read_csv(RUNS / "lesson07" / "forward_returns_rank_ic.csv", dtype={"symbol": str})
        self.assertEqual(lesson1.loc[0, "symbol"], "000001")
        self.assertIn("000001", set(lesson6.symbol))
        self.assertIn("000001", set(lesson7.symbol))

    def test_lesson05_requires_21_valid_prices_and_does_not_fill(self):
        frame = pd.read_csv(RUNS / "lesson05" / "momentum_factor.csv")
        self.assertTrue(frame.momentum_20.iloc[:20].isna().all())
        self.assertTrue(frame.momentum_20.iloc[20:].notna().all())

    def test_lesson06_uses_independent_calendar_and_universe_match(self):
        meta = json.loads((RUNS / "lesson06" / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["calendar_alignment"], "independent trading_calendar")
        self.assertIn("one-to-one", meta["universe_join"])
        ranking = pd.read_csv(RUNS / "lesson06" / "cross_section_ranking.csv", dtype={"symbol": str})
        self.assertEqual(ranking.date.nunique(), 1)
        self.assertEqual(int(meta["eligible_ranked_rows"]), len(ranking))

    def test_lesson07_dates_are_calendar_ordered_and_match_next_sessions(self):
        meta = json.loads((RUNS / "lesson07" / "metadata.json").read_text(encoding="utf-8"))
        days = trading_days()
        signal = pd.Timestamp(meta["signal_date"])
        entry = pd.Timestamp(meta["entry_date"])
        next_signal = pd.Timestamp(meta["next_signal_date"])
        exit_date = pd.Timestamp(meta["exit_date"])
        self.assertEqual(days[days.get_loc(signal) + 1], entry)
        self.assertEqual(days[days.get_loc(next_signal) + 1], exit_date)
        self.assertLess(signal, entry)
        self.assertLess(entry, next_signal)
        self.assertLess(next_signal, exit_date)
        paired = pd.read_csv(RUNS / "lesson07" / "forward_returns_rank_ic.csv", dtype={"symbol": str})
        self.assertEqual(len(paired), 30)
        self.assertTrue((paired.entry_open > 0).all())
        self.assertTrue((paired.exit_open > 0).all())

    def test_lesson02_does_not_turn_missing_previous_price_into_zero_return(self):
        frame = pd.read_csv(RUNS / "lesson02" / "daily_returns.csv")
        self.assertTrue(pd.isna(frame.loc[0, "prev_adj_close"]))
        self.assertTrue(pd.isna(frame.loc[0, "daily_return"]))
        missing_previous = frame.prev_adj_close.isna()
        self.assertTrue(frame.loc[missing_previous, "daily_return"].isna().all())


if __name__ == "__main__":
    unittest.main()

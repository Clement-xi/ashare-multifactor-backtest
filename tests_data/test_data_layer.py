"""Unified SQLite data access tests; fixtures use only temporary databases."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from ashare_data import (
    calendar_contains, compare_csv_database, get_eligibility, load_calendar,
    load_prices, load_universe, trading_days, validate_database,
)
from ashare_data.config import CSV_DIR, DATABASE_PATH
from ashare_data.database import connect_database


class DataLayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="ashare-data-tests-")
        cls.fixture = Path(cls.tmp.name) / "fixture.sqlite"
        con = sqlite3.connect(cls.fixture)
        con.executescript("""
            CREATE TABLE trading_calendar(date TEXT PRIMARY KEY NOT NULL);
            CREATE TABLE stock_prices(
              date TEXT NOT NULL, symbol TEXT NOT NULL,
              open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL,
              adj_open REAL NOT NULL, adj_close REAL NOT NULL, volume REAL NOT NULL,
              turnover REAL, can_buy INTEGER NOT NULL, can_sell INTEGER NOT NULL,
              status_known INTEGER NOT NULL, PRIMARY KEY(date,symbol),
              FOREIGN KEY(date) REFERENCES trading_calendar(date));
            CREATE TABLE stock_universe(
              date TEXT NOT NULL, symbol TEXT NOT NULL, eligible INTEGER NOT NULL,
              PRIMARY KEY(date,symbol), FOREIGN KEY(date) REFERENCES trading_calendar(date));
            INSERT INTO trading_calendar VALUES ('2020-01-02'),('2020-01-03');
            INSERT INTO stock_prices VALUES
              ('2020-01-02','000001',1,1,1,1,1,1,0,NULL,1,1,0),
              ('2020-01-03','000001',1,1,1,1,1,1,10,0.1,1,1,0);
            INSERT INTO stock_universe VALUES
              ('2020-01-02','000001',1),('2020-01-03','000001',0);
        """)
        con.close()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_readonly_database_connection_and_close(self):
        with connect_database(self.fixture) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM stock_prices").fetchone()[0], 2)
            with self.assertRaises(sqlite3.OperationalError):
                con.execute("DELETE FROM stock_prices")
        with self.assertRaises(sqlite3.ProgrammingError):
            con.execute("SELECT 1")

    def test_read_three_official_tables(self):
        self.assertEqual(len(load_prices(start="2019-01-02", end="2019-01-02")), 29)
        self.assertEqual(len(load_calendar(start="2019-01-02", end="2019-01-02")), 1)
        self.assertEqual(len(load_universe(date_value="2019-01-02")), 30)

    def test_price_date_range_filter(self):
        out = load_prices(start="2020-01-02", end="2020-01-03", symbol="000001", path=self.fixture)
        self.assertEqual(out["date"].dt.strftime("%Y-%m-%d").tolist(), ["2020-01-02", "2020-01-03"])

    def test_symbol_filter_and_leading_zero(self):
        out = load_prices(symbol="000001", path=self.fixture)
        self.assertEqual(out["symbol"].tolist(), ["000001", "000001"])
        self.assertEqual(str(out["symbol"].dtype), "string")

    def test_independent_calendar_reader_and_range(self):
        self.assertEqual(trading_days(start="2020-01-03", path=self.fixture).strftime("%Y-%m-%d").tolist(), ["2020-01-03"])
        self.assertTrue(calendar_contains("2020-01-02", path=self.fixture))
        self.assertFalse(calendar_contains("2020-01-04", path=self.fixture))

    def test_calendar_unique_sorted_and_valid_official(self):
        report = validate_database()
        self.assertTrue(report["calendar"]["unique"])
        self.assertTrue(report["calendar"]["sorted"])
        self.assertEqual(report["calendar"]["invalid_dates"], [])
        self.assertEqual(report["calendar"]["null_or_empty"], 0)

    def test_price_composite_key_unique(self):
        report = validate_database()
        self.assertEqual(report["tables"]["stock_prices"]["duplicate_key_groups"], 0)
        self.assertEqual(report["tables"]["stock_prices"]["primary_key"], ["date", "symbol"])

    def test_universe_composite_key_unique(self):
        report = validate_database()
        self.assertEqual(report["tables"]["stock_universe"]["duplicate_key_groups"], 0)
        self.assertEqual(report["tables"]["stock_universe"]["primary_key"], ["date", "symbol"])

    def test_official_symbols_keep_zero_prefix(self):
        out = load_prices(symbol="000001")
        self.assertGreater(len(out), 0)
        self.assertEqual(set(out["symbol"].astype(str)), {"000001"})

    def test_null_is_distinct_from_zero(self):
        with connect_database(self.fixture) as con:
            row = con.execute("SELECT volume, turnover FROM stock_prices WHERE date='2020-01-02'").fetchone()
            self.assertEqual(row["volume"], 0)
            self.assertIsNone(row["turnover"])
            zeros = con.execute("SELECT COUNT(*) FROM stock_prices WHERE volume=0").fetchone()[0]
            nulls = con.execute("SELECT COUNT(*) FROM stock_prices WHERE turnover IS NULL").fetchone()[0]
            self.assertEqual(zeros, 1)
            self.assertEqual(nulls, 1)

    def test_price_and_universe_dates_match_calendar(self):
        report = validate_database()
        self.assertEqual(report["cross_checks"]["stock_prices_dates_outside_calendar"], 0)
        self.assertEqual(report["cross_checks"]["stock_universe_dates_outside_calendar"], 0)

    def test_price_universe_key_match_diagnostics(self):
        report = validate_database()
        self.assertEqual(report["cross_checks"]["prices_without_universe_key"], 0)
        self.assertEqual(report["cross_checks"]["universe_without_price_key"], 43)

    def test_lookup_eligibility(self):
        self.assertIs(get_eligibility("2020-01-02", "000001", path=self.fixture), True)
        self.assertIs(get_eligibility("2020-01-03", "000001", path=self.fixture), False)
        self.assertIsNone(get_eligibility("2020-01-04", "000001", path=self.fixture))

    def test_csv_and_sqlite_full_row_content_match(self):
        report = compare_csv_database(CSV_DIR, DATABASE_PATH)
        self.assertTrue(all(item["all_match"] for item in report.values()), report)
        self.assertEqual(report["prices.csv"]["csv_rows"], 50927)
        self.assertEqual(report["universe.csv"]["csv_rows"], 50970)
        self.assertEqual(report["calendar.csv"]["csv_rows"], 1699)


if __name__ == "__main__":
    unittest.main()

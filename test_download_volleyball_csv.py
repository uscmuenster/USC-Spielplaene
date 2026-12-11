import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

import download_volleyball_csv as downloader

HEADER = "Datum und Uhrzeit;Mannschaft 1;Mannschaft 2;Schiedsgericht;Gastgeber;Austragungsort;Spielrunde\n"
VALID = (HEADER + "12.12.2026, 15:00:00;USC Münster;Gegner;-;USC Münster;Halle;Liga\n").encode("cp1252")
SOURCES = [
    {"team": "USC1", "wettbewerb": "VBL", "link": "https://example.test/a", "datei": "a.csv"},
    {"team": "USC3", "wettbewerb": "WVV", "link": "https://example.test/b", "datei": "b.csv"},
]


class DownloadTest(unittest.TestCase):
    def test_valid_csv_and_bad_response(self):
        downloader.validate_csv(VALID)
        with self.assertRaises(ValueError):
            downloader.validate_csv(b"<html>Forbidden</html>")
        with self.assertRaises(ValueError):
            downloader.validate_csv(HEADER.encode())

    def test_failed_download_keeps_existing_file(self):
        with TemporaryDirectory() as temp:
            target = Path(temp) / "a.csv"
            target.write_bytes(VALID)
            with patch.object(downloader, "urlopen") as request:
                request.return_value.__enter__.return_value.read.return_value = b"<html>403</html>"
                with self.assertRaises(ValueError):
                    downloader.download_file("https://example.test/a", target)
            self.assertEqual(target.read_bytes(), VALID)

    def test_independent_sources_and_manual_file(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            csvdir = root / "csvdata"
            csvdir.mkdir()
            (csvdir / "b.csv").write_bytes(VALID)
            (csvdir / "manual.csv").write_bytes(VALID)
            status = root / "status.json"

            def fetch(url, target):
                if url.endswith("/b"):
                    raise HTTPError(url, 403, "Forbidden", {}, None)
                target.write_bytes(VALID)

            with patch.multiple(downloader, CSV_DIR=csvdir, STATUS_PATH=status), \
                 patch.object(downloader, "get_download_sources", return_value=SOURCES), \
                 patch.object(downloader, "download_file", side_effect=fetch):
                downloader.main()

            report = json.loads(status.read_text(encoding="utf-8"))
            self.assertFalse(report["complete"])
            self.assertEqual(report["sources"]["a.csv"]["status"], "current")
            self.assertEqual(report["sources"]["b.csv"]["status"], "cached")
            self.assertEqual((csvdir / "b.csv").read_bytes(), VALID)
            self.assertEqual((csvdir / "manual.csv").read_bytes(), VALID)

    def test_missing_source_aborts_publication(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.multiple(downloader, CSV_DIR=root / "csvdata", STATUS_PATH=root / "status.json"), \
                 patch.object(downloader, "get_download_sources", return_value=SOURCES), \
                 patch.object(downloader, "download_file", side_effect=HTTPError("https://example.test", 403, "Forbidden", {}, None)):
                with self.assertRaises(SystemExit):
                    downloader.main()


if __name__ == "__main__":
    unittest.main()

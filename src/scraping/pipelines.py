import datetime
import os
import sqlite3

import scrapy

import paneles.panel_repository
from paneles.constants import DB_PATH
from paneles.io import read_panel_from_pdf


class BioRadDbPipeline:
    """
    A Scrapy pipeline that:
    1) Waits for FilesPipeline to download each PDF.
    2) Calls read_panel_from_pdf(...) on the local path.
    3) Appends the resulting DataFrame (with name & expiration_date) into a SQLite table.
    """

    @classmethod
    def from_crawler(cls, crawler):
        # Pull settings from crawler.settings
        db_path = DB_PATH
        files_store = crawler.settings.get("FILES_STORE")
        return cls(db_path, files_store)

    def __init__(self, db_path: str, files_store: str):
        self.db_path = db_path
        self.files_store = files_store

    def open_spider(self, spider):
        self.conn = sqlite3.connect(self.db_path)
        self.cur = self.conn.cursor()

    def close_spider(self, spider):
        self.conn.commit()
        self.conn.close()

    def process_item(self, item: scrapy.Item, spider):
        """
        Called for each item after FilesPipeline finishes downloading:
        item['files'] will be a list of dicts like [{'path': 'full/<hash>.pdf', ...}, ...]
        We loop over each downloaded file (usually just one), parse it, and insert into DB.
        """
        files_info = item.get("files")
        if not files_info:
            return item

        for fdict in files_info:
            rel_path = fdict.get("path")
            if not rel_path:
                continue

            local_pdf_path = os.path.join(self.files_store, rel_path)

            try:
                df = read_panel_from_pdf(local_pdf_path)
            except Exception as e:
                spider.logger.error(f"Failed to parse PDF {local_pdf_path}: {e}")
                continue

            lot = item["name"]
            exp_str = item["expiration_date"]
            expiration_date = _parse_expiration_date(exp_str)
            paneles.panel_repository.save_panel(
                lot, expiration_date=expiration_date, df=df, manufacturer="BioRad"
            )

        return item


def _parse_expiration_date(exp_str: str):
    """
    Accept either "YYYY.MM.DD" or "DD.MM.YYYY" and return a datetime.date.
    Returns None if neither format matches.
    """
    for fmt in ("%Y.%m.%d", "%d.%m.%Y"):
        try:
            return datetime.datetime.strptime(exp_str, fmt).date()
        except ValueError:
            continue
    return None

#!/usr/bin/env python3
import os

from scrapy.crawler import CrawlerProcess
from scrapy.utils.log import configure_logging

from database.database import init_db
from scraping.download import BioRadPanelScraper

if __name__ == "__main__":
    init_db()
    configure_logging({"LOG_LEVEL": "INFO"})

    custom_settings = {
        "ITEM_PIPELINES": {
            "scrapy.pipelines.files.FilesPipeline": 1,
            "scraping.pipelines.BioRadDbPipeline": 100,
        },
        "FILES_STORE": os.path.join("/tmp", "downloads/ID-DiaPanels"),
        "SPIDER_MODULES": ["scraping"],
        "NEWSPIDER_MODULE": "scraping",
        "LOG_LEVEL": "INFO",
        "USER_AGENT": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
    }
    process = CrawlerProcess(settings=custom_settings)
    process.crawl(BioRadPanelScraper)
    process.start()

import re
from urllib.parse import urljoin

import scrapy
from scrapy.crawler import CrawlerProcess

from scraping.items import BioRadPanel


class BioRadPanelScraper(scrapy.Spider):
    name = "dia_panel"
    allowed_domains = ["ih-area.bio-rad.com"]
    start_urls = ["https://ih-area.bio-rad.com/document?category=4&p=1"]

    heading_pattern = re.compile(r"ID-DiaPanel(?!\s*Plus)", re.IGNORECASE)
    exp_date_pattern = re.compile(r"Exp\. date:\s*([\d\.]+)")

    def parse(self, response):
        """
        1. Extract all “ID-DiaPanel” headings + their PDF links.
        2. Populate item["file_urls"] = [pdf_url] so FilesPipeline can download.
        3. Find the next page number (p=X) among the pagination links and follow it.
        """
        for heading in response.xpath("//h2|//h3|//h4"):
            text = heading.xpath("string(.)").get().strip()
            if not self.heading_pattern.search(text):
                continue

            exp_match = self.exp_date_pattern.search(text)
            exp_date = exp_match.group(1) if exp_match else None
            lot_code = heading.xpath(
                "following::div[div/text()='LOT'][1]/div[2]/text()"
            ).get()

            pdf_link = heading.xpath('following::a[re:test(@href, "\\.pdf$", "i")][1]')
            if not pdf_link:
                continue

            pdf_rel = pdf_link.xpath("@href").get()
            pdf_url = urljoin(response.url, pdf_rel)
            if not pdf_url:
                continue

            item = BioRadPanel(name=lot_code, expiration_date=exp_date, pdf_url=pdf_url)
            item["file_urls"] = [pdf_url]
            yield item

        m = re.search(r"[?&]p=(\d+)", response.url)
        current_p = int(m.group(1)) if m else 1

        hrefs = response.xpath('//a[contains(@href, "category=4&p=")]/@href').getall()
        page_numbers = set()
        for href in hrefs:
            mm = re.search(r"[?&]p=(\d+)", href)
            if mm:
                page_numbers.add(int(mm.group(1)))

        higher = [p for p in page_numbers if p > current_p]
        if higher:
            next_page_num = min(higher)
            next_url = (
                f"https://ih-area.bio-rad.com/document?category=4&p={next_page_num}"
            )
            yield scrapy.Request(next_url, callback=self.parse)


def main():
    custom_settings = {
        "ITEM_PIPELINES": {
            "scrapy.pipelines.files.FilesPipeline": 1,
        },
        "FILES_STORE": os.path.join("/tmp", "downloads/ID-DiaPanels"),
        "SPIDER_MODULES": ["scraping"],
        "NEWSPIDER_MODULE": "scraping",
        "LOG_LEVEL": "INFO",
    }

    process = CrawlerProcess(custom_settings)

    process.crawl(BioRadPanelScraper)
    process.start()


if __name__ == "__main__":
    main()

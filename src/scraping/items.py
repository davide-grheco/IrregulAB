import scrapy


class BioRadPanel(scrapy.Item):
    name = scrapy.Field()
    expiration_date = scrapy.Field()
    pdf_url = scrapy.Field()
    # We’ll attach the downloaded file to `file_urls` so Scrapy’s built-in
    # FilesPipeline can save it for us.
    file_urls = scrapy.Field()
    files = scrapy.Field()  # auto-populated by FilesPipeline

from firecrawl import FirecrawlApp
import os

# Firecrawl setup
app = FirecrawlApp(api_key="fc-bd625cdb4251423fb32a1f3389df8c5b")

# Scrape Product School blog page
scrape_result = app.scrape_url(
    url="https://productschool.com/blog/job-search/the-ultimate-list-product-manager-interview-questions",
    formats=["markdown", "html"]
)

# Destination folder & file path
save_folder = r"D:\webscrappper"
os.makedirs(save_folder, exist_ok=True)  # make sure folder exists
file_path = os.path.join(save_folder, "scraped_page.md")

# Save markdown to file
with open(file_path, "w", encoding="utf-8") as f:
    f.write(scrape_result.markdown or "[NO CONTENT]")

print(f"\n✅ Scraped and saved to: {file_path}")

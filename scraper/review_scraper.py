
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time


def get_driver():
    options = Options()

    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")

    return webdriver.Chrome(options=options)


def scrape_reviews(product_url: str) -> list:
    driver = get_driver()
    reviews = []

    reviews_url = product_url.replace("/p/", "/product-reviews/")

    if "pid=" in reviews_url:
        base = reviews_url.split("?")[0]
        pid = reviews_url.split("pid=")[1].split("&")[0]
        reviews_url = f"{base}?pid={pid}&marketplace=FLIPKART"

    print(f"Reviews URL: {reviews_url}")

    try:
        driver.get(reviews_url)

        time.sleep(3)

        # Wait for the page body to load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )

        # Scroll to load review content
        for _ in range(5):
            driver.execute_script(
                "window.scrollBy(0, 700);"
            )
            time.sleep(1)

        # Try to expand READ MORE buttons
        try:
            buttons = driver.find_elements(
                By.XPATH,
                "//span[contains(text(),'READ MORE')]"
            )

            for button in buttons[:20]:
                try:
                    driver.execute_script(
                        "arguments[0].click();", button
                    )
                    time.sleep(0.2)
                except Exception:
                    pass

        except Exception:
            pass

        # Flipkart review text selectors
        review_selectors = [
            "div.ZmyHeo",
            "div.t-ZTKy",
            "div._6K-7Co",
            "div._2-N8zT"
        ]

        for selector in review_selectors:
            elements = driver.find_elements(
                By.CSS_SELECTOR, selector
            )

            for element in elements:
                try:
                    text = element.text.strip()

                    if len(text) >= 20:
                        reviews.append(text)

                except Exception:
                    continue

        # Remove duplicate reviews
        reviews = list(dict.fromkeys(reviews))

        # Fallback: inspect page text if selectors found nothing
        if not reviews:
            print("Review selectors found nothing. Trying fallback...")

            page_text = driver.find_element(
                By.TAG_NAME, "body"
            ).text

            skip_keywords = [
                "Review for:", "READ MORE", "Helpful",
                "Report Abuse", "Certified Buyer",
                "Ratings", "Filter", "Sort",
                "NEXT", "PREV", "Login", "Signup"
            ]

            for line in page_text.split("\n"):
                line = line.strip()

                if (
                    len(line) > 60
                    and not any(
                        word.lower() in line.lower()
                        for word in skip_keywords
                    )
                ):
                    reviews.append(line)

            reviews = list(dict.fromkeys(reviews))

        print(f"Reviews extracted: {len(reviews)}")

        for index, review in enumerate(reviews[:3], 1):
            print(f"\nReview {index}: {review}")

        return reviews[:30]

    except Exception as e:
        print(f"Error in Review Scraper: {e}")
        return []

    finally:
        driver.quit()


if __name__ == "__main__":
    import sys
    import os

    sys.path.append(
        os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..")
        )
    )

    from nlp.sentiment import analyze_sentiment

    url = "https://www.flipkart.com/panasonic-2026-model-1-5-ton-3-star-split-inverter-wi-fi-smart-dustbuster-tech-matter-enabled-ai-higher-airflow-2-way-swing-cools-55-deg-c-copper-condenser-8in1-convertible-pm0-1-filter-ac/p/itmc394322d7a27f?pid=ACNHJZN5MZNMBWZS"

    reviews = scrape_reviews(url)

    print(f"\nTotal Reviews: {len(reviews)}")

    if reviews:
        print("\nTesting sentiment analysis...")
        result = analyze_sentiment(reviews)
        print(result)
    else:
        print("\nNo reviews extracted. Check the Flipkart review page.")


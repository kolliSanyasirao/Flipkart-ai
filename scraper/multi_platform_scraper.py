
import re
import time
from urllib.parse import quote_plus, urljoin

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


# =====================================================
# PLATFORM SEARCH URLS
# =====================================================

PLATFORMS = {
    "Flipkart": "https://www.flipkart.com/search?q={query}",
    "Amazon": "https://www.amazon.in/s?k={query}",
    "Myntra": "https://www.myntra.com/{query}",
    "Meesho": "https://www.meesho.com/search?q={query}",
    "AJIO": "https://www.ajio.com/search/?text={query}",
}


# =====================================================
# SELENIUM DRIVER
# =====================================================

def get_driver():
    options = Options()

    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-notifications")

    options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    )

    return webdriver.Chrome(options=options)


# =====================================================
# PRICE EXTRACTION
# =====================================================

def extract_price(text):
    if not text:
        return None

    match = re.search(
        r"(?:₹|Rs\.?|INR)\s*([\d,]+(?:\.\d{1,2})?)",
        text,
        re.IGNORECASE
    )

    if not match:
        return None

    try:
        return float(match.group(1).replace(",", ""))
    except ValueError:
        return None


# =====================================================
# RATING EXTRACTION
# =====================================================

def extract_rating(text):
    if not text:
        return None

    patterns = [
        r"([0-5]\.\d)\s*(?:out of 5|/5|★|stars?)",
        r"([0-5]\.\d)(?=\s|$)"
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            try:
                rating = float(match.group(1))

                if 0 <= rating <= 5:
                    return rating
            except ValueError:
                pass

    return None


# =====================================================
# REVIEW / RATING COUNT EXTRACTION
# =====================================================

def extract_review_count(text):
    if not text:
        return None

    patterns = [
        r"([\d,]+)\s+(?:ratings|reviews|rating|review)",
        r"\(([\d,]+)\)"
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            try:
                return int(match.group(1).replace(",", ""))
            except ValueError:
                pass

    return None


# =====================================================
# PLATFORM PRODUCT LINK VALIDATION
# =====================================================

def is_product_link(platform, url):
    if not url:
        return False

    url = url.lower()

    if platform == "Amazon":
        return "/dp/" in url or "/gp/product/" in url

    if platform == "Flipkart":
        return "/p/" in url

    if platform == "Myntra":
        return "-catalog-" in url

    if platform == "Meesho":
        return "/p/" in url

    if platform == "AJIO":
        return "/p/" in url

    return False


# =====================================================
# EXTRACT PRODUCT DETAILS FROM RESULT CARD
# =====================================================

def extract_product_from_anchor(anchor, platform):
    try:
        href = anchor.get_attribute("href")

        if not href:
            return None

        href = urljoin(
            PLATFORMS[platform].split("{")[0],
            href
        )

        if not is_product_link(platform, href):
            return None

        # Find a nearby product container
        card = anchor

        for _ in range(5):
            try:
                parent = card.find_element(By.XPATH, "..")
                card = parent

                text = card.text.strip()

                if text and len(text) > 15:
                    break

            except Exception:
                break

        card_text = card.text.strip()

        # Product name
        name = anchor.text.strip()

        if not name:
            try:
                images = anchor.find_elements(By.TAG_NAME, "img")

                for image in images:
                    name = (
                        image.get_attribute("alt") or ""
                    ).strip()

                    if name:
                        break

            except Exception:
                pass

        if not name:
            name = card_text.split("\n")[0] if card_text else ""

        if not name or len(name) < 3:
            return None

        # Price
        price = extract_price(card_text)

        # Rating
        rating = extract_rating(card_text)

        # Rating/review count
        review_count = extract_review_count(card_text)

        # Image
        image_url = None

        try:
            images = card.find_elements(By.TAG_NAME, "img")

            for image in images:
                image_url = (
                    image.get_attribute("src")
                    or image.get_attribute("data-src")
                    or image.get_attribute("data-original")
                )

                if image_url and image_url.startswith("http"):
                    break

        except Exception:
            pass

        return {
            "platform": platform,
            "name": name[:250],
            "price": price,
            "currency": "INR" if price is not None else None,
            "rating": rating,
            "review_count": review_count,
            "image": image_url,
            "url": href,
            "price_status": (
                "scraped_unverified"
                if price is not None
                else "unavailable"
            ),
            "rating_status": (
                "scraped_unverified"
                if rating is not None
                else "unavailable"
            ),
            "review_status": (
                "count_available"
                if review_count is not None
                else "unavailable"
            ),
            "reviews": []
        }

    except Exception as error:
        print(f"{platform} product extraction error: {error}")
        return None


# =====================================================
# FLIPKART ADAPTER
# PRESERVES YOUR EXISTING SCRAPER
# =====================================================

def scrape_flipkart(query):
    from scraper.search_scraper import search_products

    products = search_products(query)
    results = []

    for product in products:
        price = extract_price(str(product.get("price", "")))

        results.append({
            "platform": "Flipkart",
            "name": product.get("name"),
            "price": price,
            "currency": "INR" if price is not None else None,
            "rating": None,
            "review_count": None,
            "image": product.get("image"),
            "url": product.get("url"),
            "price_status": (
                "scraped_unverified"
                if price is not None
                else "unavailable"
            ),
            "rating_status": "unavailable",
            "review_status": "unavailable",
            "reviews": []
        })

    return results


# =====================================================
# SCRAPE ONE PLATFORM
# =====================================================

def scrape_platform(platform, query, limit=10):

    if platform not in PLATFORMS:
        return {
            "platform": platform,
            "status": "unsupported",
            "products": []
        }

    search_url = PLATFORMS[platform].format(
        query=quote_plus(query)
    )

    print(f"\nSearching {platform}: {search_url}")

    if platform == "Flipkart":
        try:
            products = scrape_flipkart(query)

            return {
                "platform": platform,
                "status": "success" if products else "no_results",
                "search_url": search_url,
                "products": products[:limit]
            }

        except Exception as error:
            print("Flipkart error:", error)

            return {
                "platform": platform,
                "status": "error",
                "search_url": search_url,
                "products": [],
                "error": str(error)
            }

    driver = None

    try:
        driver = get_driver()

        driver.set_page_load_timeout(35)
        driver.get(search_url)

        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.TAG_NAME, "body")
            )
        )

        time.sleep(4)

        # Scroll to allow lazy-loaded products to appear
        driver.execute_script(
            "window.scrollTo(0, document.body.scrollHeight / 2);"
        )

        time.sleep(2)

        anchors = driver.find_elements(
            By.TAG_NAME,
            "a"
        )

        products = []
        seen_urls = set()

        for anchor in anchors:

            if len(products) >= limit:
                break

            product = extract_product_from_anchor(
                anchor,
                platform
            )

            if not product:
                continue

            url = product.get("url")

            if url in seen_urls:
                continue

            seen_urls.add(url)
            products.append(product)

        return {
            "platform": platform,
            "status": "success" if products else "no_results",
            "search_url": search_url,
            "products": products
        }

    except Exception as error:

        print(f"{platform} scraping error: {error}")

        return {
            "platform": platform,
            "status": "blocked_or_error",
            "search_url": search_url,
            "products": [],
            "error": str(error)
        }

    finally:
        if driver:
            driver.quit()


# =====================================================
# SEARCH ALL PLATFORMS
# =====================================================

def search_all_platforms(query, limit=10):

    query = query.strip()

    if not query:
        return {
            "status": "error",
            "message": "Search query is required.",
            "query": query,
            "platforms": []
        }

    platforms = []

    for platform in PLATFORMS:

        result = scrape_platform(
            platform,
            query,
            limit
        )

        platforms.append(result)

    all_products = []

    for platform_result in platforms:
        all_products.extend(
            platform_result.get("products", [])
        )

    # Only compare prices when numeric prices are available.
    priced_products = [
        product
        for product in all_products
        if isinstance(product.get("price"), (int, float))
        and product["price"] > 0
    ]

    lowest_product = (
        min(priced_products, key=lambda item: item["price"])
        if priced_products
        else None
    )

    return {
        "status": "success",
        "query": query,
        "platforms": platforms,
        "total_products": len(all_products),
        "lowest_price": (
            lowest_product["price"]
            if lowest_product
            else None
        ),
        "lowest_price_platform": (
            lowest_product["platform"]
            if lowest_product
            else None
        ),
        "comparison_note": (
            "Prices are scraped and unverified. "
            "Confirm the final price on the seller website. "
            "Only products with numeric prices are included "
            "in the lowest-price calculation. "
            "Product identity is not yet verified across platforms."
        )
    }


# =====================================================
# TEST
# =====================================================

if __name__ == "__main__":

    search_query = input(
        "Enter product to search: "
    ).strip()

    result = search_all_platforms(search_query)

    print("\n========== MULTI-PLATFORM RESULTS ==========")

    print("Query:", result["query"])
    print("Total products:", result["total_products"])

    for platform in result["platforms"]:

        print("\nPlatform:", platform["platform"])
        print("Status:", platform["status"])

        for product in platform["products"]:

            print("\nProduct:", product["name"])
            print("Price:", product["price"])
            print("Rating:", product["rating"])
            print("Review count:", product["review_count"])
            print("URL:", product["url"])

    print("\nLowest price:", result["lowest_price"])
    print("Platform:", result["lowest_price_platform"])

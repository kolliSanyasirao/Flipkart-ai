
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
import time
import re


def get_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")

    return webdriver.Chrome(options=options)


def get_meta_content(driver, selectors):
    for selector in selectors:
        try:
            element = driver.find_element(By.CSS_SELECTOR, selector)
            value = element.get_attribute("content")

            if value and value.strip():
                return value.strip()
        except Exception:
            continue

    return None


def get_element_text(driver, selectors):
    for selector in selectors:
        try:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)

            for element in elements:
                value = element.text.strip()

                if value:
                    return value
        except Exception:
            continue

    return None


def clean_name(name):
    if not name:
        return None

    name = re.sub(r"\s*\|\s*Flipkart\.com.*$", "", name, flags=re.I)
    name = re.sub(r"\s*-\s*Buy.*$", "", name, flags=re.I)
    name = name.replace("...more", "").strip()

    return name or None


def scrape_product(product_url: str) -> dict:

    driver = None

    product = {
        "name": None,
        "rating": None,
        "review_count": None,
        "current_price": None,
        "original_price": None,
        "image_url": None,
        "description": "N/A",
        "url": product_url
    }

    try:
        driver = get_driver()
        driver.get(product_url)

        WebDriverWait(driver, 20).until(
            lambda d: d.execute_script(
                "return document.readyState"
            ) == "complete"
        )

        time.sleep(3)

        # 1. PRODUCT NAME

        name = get_element_text(
            driver,
            [
                "span.VU-ZEz",
                "h1 span",
                "h1.yhB1nd",
                "span.B_NuCI",
                "h1"
            ]
        )

        if not name:
            name = get_meta_content(
                driver,
                [
                    'meta[property="og:title"]',
                    'meta[name="twitter:title"]'
                ]
            )

        if not name:
            try:
                name = driver.title
            except Exception:
                pass

        # 2. DESCRIPTION

        description = get_element_text(
            driver,
            [
                "div._1mXcCf",
                "div._1AN87F",
                "div._2cM9lP",
                "div.xFVion"
            ]
        )

        if not description:
            description = get_meta_content(
                driver,
                [
                    'meta[property="og:description"]',
                    'meta[name="description"]'
                ]
            )

        if not description:
            description = "N/A"

        # Try extracting product name from description
        if not name and description != "N/A":
            match = re.search(
                r"Buy\s+(.+?)\s+for\s+Rs\.?",
                description,
                re.IGNORECASE
            )

            if match:
                name = match.group(1)

        product["name"] = clean_name(name)
        product["description"] = description

        # 3. CURRENT PRICE

        price_text = get_element_text(
            driver,
            [
                "div.Nx9bqj.CxhGGd",
                "div.Nx9bqj",
                "div._30jeq3._16Jk6d",
                "div._30jeq3"
            ]
        )

        if not price_text:
            price_text = get_meta_content(
                driver,
                [
                    'meta[property="product:price:amount"]',
                    'meta[itemprop="price"]'
                ]
            )

        if price_text:
            match = re.search(
                r"[\d,]+(?:\.\d+)?",
                price_text.replace(",", "")
            )

            if match:
                product["current_price"] = float(match.group())

        # 4. PRODUCT IMAGE

        image_url = get_meta_content(
            driver,
            [
                'meta[property="og:image"]',
                'meta[name="twitter:image"]'
            ]
        )

        if not image_url:
            try:
                image = driver.find_element(
                    By.CSS_SELECTOR,
                    "img.DByuf4, img._396cs4, img._2r_T1I"
                )
                image_url = image.get_attribute("src")
            except Exception:
                pass

        product["image_url"] = image_url

        # 5. RATING

        rating_text = get_element_text(
            driver,
            [
                "div.XQDdHH",
                "div._3LWZlK"
            ]
        )

        if rating_text:
            match = re.search(
                r"\b([0-5](?:\.\d+)?)\b",
                rating_text
            )

            if match:
                product["rating"] = float(match.group(1))

        # 6. REVIEW COUNT

        body_text = driver.find_element(
            By.TAG_NAME, "body"
        ).text

        review_match = re.search(
            r"([\d,]+)\s*(?:Ratings|Reviews)",
            body_text,
            re.IGNORECASE
        )

        if review_match:
            product["review_count"] = int(
                review_match.group(1).replace(",", "")
            )

        # 7. ORIGINAL PRICE

        original_price_text = get_element_text(
            driver,
            [
                "div.yRaY8j",
                "div._3I9_wc",
                "div._2p6lqe"
            ]
        )

        if original_price_text:
            match = re.search(
                r"[\d,]+",
                original_price_text
            )

            if match:
                product["original_price"] = int(
                    match.group().replace(",", "")
                )

        print("\nProduct extraction completed")
        print("Name:", product["name"])
        print("Current Price:", product["current_price"])
        print("Original Price:", product["original_price"])
        print("Rating:", product["rating"])
        print("Review Count:", product["review_count"])
        print("Image:", product["image_url"])
        print("Description:", product["description"])

    except Exception as e:
        print("Error in Product Scraper:", e)

    finally:
        if driver:
            driver.quit()

    return product


def scrape_description_and_details(product_url: str) -> dict:

    product = scrape_product(product_url)

    price = product.get("current_price")

    formatted_price = (
        f"₹{price:,.0f}" if price is not None else "N/A"
    )

    return {
        "name": product.get("name") or "",
        "price": formatted_price,
        "image_url": product.get("image_url") or "",
        "description": product.get("description") or "N/A",
        "rating": product.get("rating"),
        "review_count": product.get("review_count"),
        "original_price": product.get("original_price")
    }


if __name__ == "__main__":

    url = (
        "https://www.flipkart.com/fastaker-travel-bag-men-waterproof-75-l-backpack/"
        "p/itm26a31b5b572d4?pid=BKPHK4YSPZZGRVFF"
    )

    product = scrape_product(url)

    print("\n========== PRODUCT DETAILS ==========")
    print(product)

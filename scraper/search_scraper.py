
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from urllib.parse import urlparse, unquote
import time


def get_driver():
    options = Options()

    # Chrome configuration
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")

    # Selenium Manager automatically finds ChromeDriver
    driver = webdriver.Chrome(options=options)

    return driver


def search_products(query: str) -> list:
    driver = get_driver()
    products = []

    try:
        url = f"https://www.flipkart.com/search?q={query.replace(' ', '+')}"
        driver.get(url)
        time.sleep(3)

        # Close login popup if present
        try:
            driver.find_element(
                By.XPATH, "//button[contains(text(),'✕')]"
            ).click()
        except:
            pass

        # Find product containers
        items = driver.find_elements(By.CSS_SELECTOR, "div[data-id]")

        if len(items) == 0:
            items = driver.find_elements(By.CSS_SELECTOR, "div._1AtVbE")

        print(f"Search Scraper found {len(items)} containers.")

        # Extract top 10 products
        for item in items:
            if len(products) >= 10:
                break

            try:
                # Product link
                link = None

                try:
                    if item.tag_name == "a":
                        href_val = item.get_attribute("href")
                        if href_val and "/p/" in href_val:
                            link = href_val

                    if not link:
                        link_elem = item.find_element(
                            By.CSS_SELECTOR, "a[href*='/p/']"
                        )
                        link = link_elem.get_attribute("href")

                except:
                    continue

                if not link or "/p/" not in link:
                    continue

                # Product name
                name = None

                # Method 1: Image alt text
                try:
                    img_elem = item.find_element(By.TAG_NAME, "img")
                    alt_text = img_elem.get_attribute("alt")

                    if alt_text and len(alt_text.strip()) > 5:
                        name = alt_text.strip()
                except:
                    pass

                # Method 2: Product link title or visible text
                if not name:
                    try:
                        links = item.find_elements(
                            By.CSS_SELECTOR, "a[href*='/p/']"
                        )

                        for link_elem in links:
                            title = link_elem.get_attribute("title")
                            text = link_elem.text.strip()

                            if title and len(title.strip()) > 5:
                                name = title.strip()
                                break

                            if text and len(text) > 5:
                                name = text
                                break
                    except:
                        pass

                # Method 3: Flipkart product title selectors
                if not name:
                    name_selectors = [
                        ".RG5Slk",
                        ".KzDlHZ",
                        ".wubgfb",
                        ".WKTcLC",
                        "a.IRpwTa",
                        "div._4rR01T",
                        "a.s1Q9rs",
                        ".wjcEIp"
                    ]

                    for sel in name_selectors:
                        try:
                            name_elem = item.find_element(
                                By.CSS_SELECTOR, sel
                            )

                            text = name_elem.text.strip()

                            if len(text) > 5:
                                name = text
                                break
                        except:
                            continue

                # Method 4: Extract name from product URL
                if not name:
                    try:
                        path = urlparse(link).path
                        slug = path.split("/p/")[0].split("/")[-1]

                        name = unquote(slug)
                        name = name.replace("-", " ").replace("_", " ").title()

                    except:
                        name = None

                if not name:
                    name = "Flipkart Product"

                # Clean product name
                name = " ".join(name.split())

                # Product price
                price = "N/A"

                price_selectors = [
                    ".hZ3P6w",
                    ".Nx9bqj",
                    "._30jeq3",
                    "div._30jeq3",
                    "div._25b18c",
                    "div.Nx9bqj"
                ]

                for sel in price_selectors:
                    try:
                        price_elem = item.find_element(
                            By.CSS_SELECTOR, sel
                        )

                        price_text = price_elem.text.strip()

                        if price_text and "₹" in price_text:
                            price = price_text
                            break
                    except:
                        continue

                # Product image
                image = None

                try:
                    img_elem = item.find_element(By.TAG_NAME, "img")

                    image = (
                        img_elem.get_attribute("src")
                        or img_elem.get_attribute("data-src")
                        or img_elem.get_attribute("data-lazy-src")
                    )
                except:
                    pass

                products.append({
                    "name": name,
                    "price": price,
                    "image": image,
                    "url": link
                })

            except Exception as e:
                print(f"Product extraction error: {e}")
                continue

    except Exception as e:
        print(f"Error in Search Scraper: {e}")

    finally:
        driver.quit()

    return products

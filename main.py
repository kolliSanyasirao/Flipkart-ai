
import time
import json
import re
import os

from io import BytesIO
from typing import List, Optional

import pytesseract

from PIL import Image, ImageEnhance
from pydantic import BaseModel

from fastapi import (
    FastAPI,
    Query,
    HTTPException,
    UploadFile,
    File,
    Form
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse


# =====================================================
# TESSERACT OCR CONFIGURATION
# =====================================================

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


# =====================================================
# INITIALIZE FASTAPI
# =====================================================

app = FastAPI(
    title="E-Commerce AI Platform API",
    version="3.0.0",
    description="AI-powered multi-platform e-commerce product analysis"
)


# =====================================================
# CORS
# =====================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =====================================================
# PROJECT MODULES
# =====================================================

from scraper.search_scraper import search_products
from scraper.review_scraper import scrape_reviews

from scraper.multi_platform_scraper import search_all_platforms

from nlp.sentiment import analyze_sentiment
from nlp.fake_detector import detect_fake_reviews
from nlp.summarizer import summarize_reviews

from cv.image_quality import (
    analyze_image_quality,
    analyze_uploaded_image
)

from cv.visual_match import rank_products_by_image

from timeseries.price_forecast import forecast_product_price
from recsys.recommender import get_recommendations


# =====================================================
# REQUEST MODEL
# =====================================================

class AnalysisRequest(BaseModel):

    product_url: str

    products_list: Optional[List[dict]] = None


# =====================================================
# OCR STOP WORDS
# =====================================================

OCR_STOP_WORDS = {
    "the", "and", "with", "for", "from",
    "this", "that", "bag", "backpack",
    "laptop", "school", "college", "travel",
    "waterproof", "bottle", "pocket",
    "zipper", "large", "small", "medium",
    "black", "blue", "green", "red",
    "grey", "gray", "white", "premium",
    "fashion", "style", "product", "quality",
    "men", "women", "unisex", "kids",
    "new", "original", "brand", "made",
    "india", "size", "pack"
}


# =====================================================
# OCR: EXTRACT TEXT FROM PRODUCT IMAGE
# =====================================================

def extract_text_from_product_image(image_bytes: bytes) -> dict:

    try:

        image = Image.open(
            BytesIO(image_bytes)
        ).convert("RGB")

        width, height = image.size

        # Enlarge image
        image = image.resize(
            (width * 2, height * 2)
        )

        # Improve contrast and sharpness
        image = ImageEnhance.Contrast(
            image
        ).enhance(1.5)

        image = ImageEnhance.Sharpness(
            image
        ).enhance(2.0)

        gray_image = image.convert("L")

        ocr_data = pytesseract.image_to_data(
            gray_image,
            config="--oem 3 --psm 11",
            output_type=pytesseract.Output.DICT
        )

        detected_words = []

        for index, word in enumerate(ocr_data["text"]):

            word = word.strip()

            try:

                confidence = float(
                    ocr_data["conf"][index]
                )

            except (ValueError, TypeError):

                confidence = 0

            if (
                len(word) >= 3
                and confidence >= 35
                and any(char.isalpha() for char in word)
            ):

                detected_words.append({
                    "word": word,
                    "confidence": confidence
                })

        # Remove duplicate words
        unique_words = []
        seen = set()

        for item in detected_words:

            normalized = re.sub(
                r"[^a-zA-Z0-9]",
                "",
                item["word"]
            ).lower()

            if normalized and normalized not in seen:

                seen.add(normalized)
                unique_words.append(item)

        full_text = " ".join(
            item["word"]
            for item in unique_words
        )

        # Possible brand/text candidates
        brand_candidates = []

        for item in sorted(
            unique_words,
            key=lambda x: x["confidence"],
            reverse=True
        ):

            normalized = re.sub(
                r"[^a-zA-Z0-9]",
                "",
                item["word"]
            ).lower()

            if (
                len(normalized) >= 3
                and normalized not in OCR_STOP_WORDS
                and normalized not in brand_candidates
            ):

                brand_candidates.append(normalized)

        brand_candidates = brand_candidates[:5]

        print("[OCR] Detected text:", full_text)

        print(
            "[OCR] Possible text candidates:",
            brand_candidates
        )

        return {
            "ocr_text": full_text,
            "brand_candidates": brand_candidates,
            "ocr_error": None
        }

    except Exception as error:

        print("[OCR ERROR]", error)

        return {
            "ocr_text": "",
            "brand_candidates": [],
            "ocr_error": str(error)
        }


# =====================================================
# DETECT PRODUCT CATEGORY
# =====================================================

def detect_product_category(caption: str) -> str:

    caption = (caption or "").lower()

    categories = [

        ("cargo pants", ["cargo pants"]),

        ("track pants", ["track pants", "joggers"]),

        ("trousers", [
            "trousers",
            "formal pants",
            "wide leg pants",
            "wide-leg pants"
        ]),

        ("jeans", [
            "jeans",
            "denim pants"
        ]),

        ("pants", [
            "pants",
            "pant"
        ]),

        ("shorts", ["shorts"]),

        ("sweatshirt", ["sweatshirt"]),

        ("hoodie", ["hoodie"]),

        ("t-shirt", [
            "t-shirt",
            "t shirt"
        ]),

        ("shirt", ["shirt"]),

        ("laptop bag", ["laptop bag"]),

        ("school bag", ["school bag"]),

        ("backpack", ["backpack"]),

        ("handbag", ["handbag"]),

        ("travel bag", ["travel bag"]),

        ("bag", ["bag"]),

        ("shoes", [
            "shoes",
            "sneakers"
        ]),

        ("watch", ["watch"]),

        ("headphones", ["headphones"]),

        ("earphones", ["earphones"]),

        ("mobile phone", ["mobile phone"]),

        ("phone", ["phone"]),

        ("wallet", ["wallet"]),

        ("bottle", ["bottle"]),

        ("sunglasses", ["sunglasses"]),

        ("jacket", ["jacket"])
    ]

    for category, keywords in categories:

        for keyword in keywords:

            if re.search(
                r"\b" + re.escape(keyword) + r"\b",
                caption
            ):

                return category

    if any(
        word in caption
        for word in [
            "wearing",
            "clothing",
            "outfit",
            "person"
        ]
    ):

        return "clothing"

    return caption.strip()


# =====================================================
# POSSIBLE BRAND/TEXT MATCH
# =====================================================

def product_has_brand(product: dict, brand_candidates: list) -> bool:

    name = str(
        product.get("name", "")
    ).lower()

    normalized_name = re.sub(
        r"[^a-zA-Z0-9 ]",
        " ",
        name
    )

    name_words = set(
        normalized_name.split()
    )

    return any(
        candidate.lower() in name_words
        for candidate in brand_candidates
    )


# =====================================================
# NORMALIZE PRODUCT DATA
# =====================================================

def normalize_product(product: dict) -> dict:

    product = dict(product)

    if not product.get("image"):

        product["image"] = (
            product.get("image_url")
            or product.get("img")
        )

    if not product.get("image_url"):

        product["image_url"] = product.get("image")

    if not product.get("url"):

        product["url"] = (
            product.get("product_url")
            or product.get("link")
        )

    if not product.get("name"):

        product["name"] = (
            product.get("title")
            or "Product name unavailable"
        )

    if not product.get("platform"):

        product["platform"] = "Unknown"

    return product


# =====================================================
# EXTRACT PRODUCTS FROM MULTI-PLATFORM RESPONSE
# =====================================================

def extract_products_from_platform_result(result: dict) -> list:

    all_products = []

    if not isinstance(result, dict):

        return all_products

    # IMPORTANT:
    # multi_platform_scraper returns:
    #
    # {
    #   "platforms": [
    #       {
    #           "platform": "Flipkart",
    #           "products": [...]
    #       }
    #   ]
    # }

    platform_results = result.get(
        "platforms",
        []
    )

    for platform_result in platform_results:

        if not isinstance(platform_result, dict):
            continue

        platform_name = platform_result.get(
            "platform",
            "Unknown"
        )

        products = platform_result.get(
            "products",
            []
        )

        if not isinstance(products, list):
            continue

        for product in products:

            if not isinstance(product, dict):
                continue

            product = normalize_product(product)

            product["platform"] = (
                product.get("platform")
                or platform_name
            )

            all_products.append(product)

    return all_products


# =====================================================
# GROUP PRODUCTS BY PLATFORM
# =====================================================

def group_products_by_platform(products: list) -> dict:

    grouped = {
        "Flipkart": [],
        "Amazon": [],
        "Myntra": [],
        "Meesho": [],
        "AJIO": []
    }

    for product in products:

        platform = product.get(
            "platform",
            "Unknown"
        )

        if platform not in grouped:

            grouped[platform] = []

        grouped[platform].append(product)

    return grouped


# =====================================================
# FLIPKART PRODUCT DETAILS SCRAPER
# =====================================================

def scrape_description_and_details(product_url: str) -> dict:

    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options

    options = Options()

    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")

    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
    )

    driver = webdriver.Chrome(options=options)

    details = {
        "name": "Flipkart Product",
        "price": "N/A",
        "image_url": None,
        "description": ""
    }

    try:

        driver.get(product_url)

        time.sleep(3)

        # Product name
        try:

            name_elem = driver.find_element(
                By.CSS_SELECTOR,
                "span.VU-Z7G, span.B_NuCI, h1"
            )

            if name_elem.text.strip():

                details["name"] = name_elem.text.strip()

        except Exception:
            pass

        # Product price
        price_selectors = [
            "div.Nx9bqj.CxhGGd",
            "div._30jeq3._16Jk6d",
            "div.Nx9bqj",
            "div._30jeq3",
            "span.Nx9bqj",
            "div.CxhGGd"
        ]

        for selector in price_selectors:

            try:

                price_elem = driver.find_element(
                    By.CSS_SELECTOR,
                    selector
                )

                price_text = price_elem.text.strip()

                if price_text and (
                    "₹" in price_text
                    or "Rs" in price_text
                ):

                    details["price"] = price_text

                    break

            except Exception:
                continue

        # Price fallback
        if details["price"] == "N/A":

            try:

                body_text = driver.find_element(
                    By.TAG_NAME,
                    "body"
                ).text

                matches = re.findall(
                    r"(?:₹|Rs\.?\s*)[0-9,]+",
                    body_text
                )

                valid_prices = []

                for match in matches:

                    value = int(
                        re.sub(r"[^0-9]", "", match)
                    )

                    if value > 150:

                        valid_prices.append(match)

                if valid_prices:

                    details["price"] = valid_prices[0]

            except Exception as error:

                print("[PRICE WARNING]", error)

        # Product image
        try:

            img_elem = driver.find_element(
                By.CSS_SELECTOR,
                "img.DByo7b, img._396cs4, "
                "div._3exPp9 img, img[src*='rukminim']"
            )

            details["image_url"] = (
                img_elem.get_attribute("src")
            )

        except Exception:
            pass

        # Scroll to specifications
        for scroll in [800, 1600, 2400]:

            driver.execute_script(
                f"window.scrollTo(0, {scroll});"
            )

            time.sleep(0.8)

        # Expand specification sections
        try:

            expand_buttons = driver.find_elements(
                By.XPATH,
                "//button[contains(text(), 'View all') "
                "or contains(text(), 'All details') "
                "or contains(text(), 'Read More') "
                "or contains(text(), 'Specifications')]"
            )

            for button in expand_buttons:

                try:

                    driver.execute_script(
                        "arguments[0].click();",
                        button
                    )

                    time.sleep(1)

                except Exception:
                    continue

        except Exception:
            pass

        # Extract specifications
        spec_text = ""

        spec_selectors = [
            "div._3k-BhJ",
            "div._14_KAd",
            "table",
            "div.x8YvA2"
        ]

        for selector in spec_selectors:

            try:

                element = driver.find_element(
                    By.CSS_SELECTOR,
                    selector
                )

                if (
                    element.text
                    and len(element.text.strip()) > 30
                ):

                    spec_text = element.text

                    break

            except Exception:
                continue

        specs_summary = ""

        if spec_text:

            lines = [
                line.strip()
                for line in spec_text.split("\n")
                if line.strip()
            ]

            formatted_specs = []

            headers = [
                "in the box",
                "general",
                "dimensions",
                "important note",
                "specifications",
                "manufacturer info",
                "warranty",
                "product details",
                "all details"
            ]

            index = 0

            while index < len(lines) - 1:

                key = lines[index]
                value = lines[index + 1]

                if (
                    key.lower() in headers
                    or value.lower() in headers
                ):

                    index += 1

                    continue

                if len(key) < 30 and len(value) < 100:

                    formatted_specs.append(
                        f"{key}: {value}"
                    )

                    index += 2

                else:

                    formatted_specs.append(key)

                    index += 1

            specs_summary = ". ".join(
                formatted_specs
            )

        # JSON-LD description fallback
        description_text = ""

        if not specs_summary:

            try:

                scripts = driver.find_elements(
                    By.CSS_SELECTOR,
                    "script[type='application/ld+json']"
                )

                for script in scripts:

                    try:

                        schema_data = json.loads(
                            script.get_attribute("innerHTML")
                        )

                        if isinstance(schema_data, list):

                            schema_data = (
                                schema_data[0]
                                if schema_data
                                else {}
                            )

                        if (
                            isinstance(schema_data, dict)
                            and schema_data.get("description")
                        ):

                            description_text = (
                                schema_data["description"]
                            )

                            break

                    except Exception:
                        continue

            except Exception:
                pass

        final_description = (
            specs_summary
            if specs_summary
            else description_text
        )

        details["description"] = (
            final_description.strip()
            if final_description
            else "N/A"
        )

    except Exception as error:

        print(
            "[PRODUCT SCRAPING ERROR]",
            error
        )

    finally:

        driver.quit()

    return details


# =====================================================
# 1. TEST API
# =====================================================

@app.get("/api/test")
def test_api():

    return {
        "status": "success",
        "message": "FastAPI backend connected successfully!",
        "multi_platform_scraper": "enabled",
        "platforms": [
            "Flipkart",
            "Amazon",
            "Myntra",
            "Meesho",
            "AJIO"
        ]
    }


# =====================================================
# 2. FLIPKART PRODUCT SEARCH API
# =====================================================

@app.get("/api/search")
def search(
    q: str = Query(
        ...,
        description="Product name to search on Flipkart"
    )
):

    if not q.strip():

        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty."
        )

    try:

        results = search_products(q.strip())

        return {
            "status": "success",
            "platform": "Flipkart",
            "results": results
        }

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"Search failed: {str(error)}"
        )


# =====================================================
# 3. MULTI-PLATFORM PRODUCT SEARCH API
# =====================================================

@app.get("/api/compare-prices")
def compare_prices(
    q: str = Query(
        ...,
        min_length=1,
        description="Product name to search across shopping platforms"
    )
):

    if not q.strip():

        raise HTTPException(
            status_code=400,
            detail="Product search query cannot be empty."
        )

    try:

        result = search_all_platforms(
            q.strip(),
            limit=10
        )

        if not isinstance(result, dict):

            raise HTTPException(
                status_code=500,
                detail="Multi-platform scraper returned an invalid response."
            )

        return result

    except HTTPException:
        raise

    except Exception as error:

        print("[MULTI-PLATFORM ERROR]", error)

        raise HTTPException(
            status_code=500,
            detail=(
                "Multi-platform product search failed: "
                + str(error)
            )
        )


# =====================================================
# 4. CONSOLIDATED PRODUCT ANALYSIS API
# =====================================================

@app.post("/api/analyze")
def analyze_product(req: AnalysisRequest):

    url = req.product_url

    if not url.strip() or "/p/" not in url:

        raise HTTPException(
            status_code=400,
            detail="Invalid Flipkart Product URL. Must contain '/p/'."
        )

    try:

        details = scrape_description_and_details(url)

        current_product = {
            "name": details["name"],
            "price": details["price"],
            "image": details["image_url"],
            "url": url
        }

        # Computer vision analysis
        cv_results = {}

        if details["image_url"]:

            text_to_match = (
                details["description"]
                if details["description"] != "N/A"
                else details["name"]
            )

            try:

                cv_results = analyze_image_quality(
                    details["image_url"],
                    text_to_match
                )

            except Exception as error:

                cv_results = {
                    "error": str(error)
                }

        # Price forecasting
        timeseries_results = {
            "indicators": {},
            "history": [],
            "forecast": [],
            "message": "Price forecast unavailable."
        }

        if details["price"] != "N/A":

            try:

                df_history, df_forecast, indicators = (
                    forecast_product_price(details["price"])
                )

                timeseries_results = {
                    "indicators": indicators,
                    "history": df_history.to_dict(
                        orient="records"
                    ),
                    "forecast": df_forecast.to_dict(
                        orient="records"
                    ),
                    "message": "Forecast generated."
                }

            except Exception as error:

                print("[FORECAST ERROR]", error)

                timeseries_results["message"] = str(error)

        # Flipkart reviews
        reviews = []

        try:

            reviews = scrape_reviews(url)

        except Exception as error:

            print("[REVIEW SCRAPING ERROR]", error)

        sentiment_results = {}
        fake_results = {}
        summary_results = {}

        if reviews:

            try:

                sentiment_results = analyze_sentiment(
                    reviews
                )

            except Exception as error:

                sentiment_results = {
                    "error": str(error)
                }

            try:

                fake_results = detect_fake_reviews(
                    reviews
                )

            except Exception as error:

                fake_results = {
                    "error": str(error)
                }

            try:

                summary_results = summarize_reviews(
                    reviews
                )

            except Exception as error:

                summary_results = {
                    "error": str(error)
                }

        # Recommendations
        recommendations = []

        if req.products_list:

            try:

                recommendations = get_recommendations(
                    current_product,
                    req.products_list
                )

            except Exception as error:

                print("[RECOMMENDATION ERROR]", error)

        return {

            "status": "success",

            "product_details": current_product,

            "description": details["description"],

            "cv_analysis": cv_results,

            "timeseries_analysis": timeseries_results,

            "nlp_analysis": {
                "overall_sentiment": sentiment_results,
                "fake_analysis": fake_results,
                "ai_summary": (
                    summary_results.get("summary", "")
                    if isinstance(summary_results, dict)
                    else ""
                ),
                "top_themes": (
                    summary_results.get("keywords", [])
                    if isinstance(summary_results, dict)
                    else []
                )
            },

            "recommendations": recommendations,

            "raw_reviews_count": len(reviews),

            "raw_reviews": reviews

        }

    except HTTPException:
        raise

    except Exception as error:

        print("[ANALYSIS ERROR]", error)

        raise HTTPException(
            status_code=500,
            detail=f"Analysis pipeline crashed: {str(error)}"
        )


# =====================================================
# 5. IMAGE UPLOAD + OCR + MULTI-PLATFORM MATCHING
# =====================================================

@app.post("/api/analyze-image")
async def analyze_uploaded_product_image(
    image: UploadFile = File(...),
    product_title: str = Form(default="")
):

    allowed_types = [
        "image/jpeg",
        "image/png",
        "image/webp"
    ]

    if image.content_type not in allowed_types:

        raise HTTPException(
            status_code=400,
            detail="Only JPG, PNG and WEBP images are allowed."
        )

    try:

        # STEP 1: READ IMAGE
        image_bytes = await image.read()

        if not image_bytes:

            raise HTTPException(
                status_code=400,
                detail="Uploaded image is empty."
            )

        if len(image_bytes) > 10 * 1024 * 1024:

            raise HTTPException(
                status_code=413,
                detail="Image size must be less than 10 MB."
            )

        # STEP 2: AI IMAGE IDENTIFICATION
        results = analyze_uploaded_image(
            image_bytes,
            product_title.strip() or None
        )

        if "error" in results:

            raise HTTPException(
                status_code=400,
                detail=results["error"]
            )

        identified_product = results.get(
            "identified_product",
            ""
        )

        # STEP 3: OCR
        ocr_results = extract_text_from_product_image(
            image_bytes
        )

        brand_candidates = ocr_results.get(
            "brand_candidates",
            []
        )

        ocr_text = ocr_results.get(
            "ocr_text",
            ""
        )

        # STEP 4: PRODUCT CATEGORY
        category = detect_product_category(
            identified_product
        )

        # STEP 5: BUILD SEARCH QUERY
        #
        # User-entered title has priority.
        # Otherwise use detected category.
        # Avoid searching an entire caption describing a person.

        if product_title.strip():

            search_query = product_title.strip()

        elif category and category != "clothing":

            search_query = category

        elif brand_candidates:

            search_query = brand_candidates[0]

        else:

            search_query = "clothing"

        print("[IMAGE IDENTIFICATION]", identified_product)
        print("[DETECTED CATEGORY]", category)
        print("[SEARCH QUERY]", search_query)

        # STEP 6: SEARCH ALL FIVE PLATFORMS
        platform_search_result = {}
        search_error = None

        try:

            platform_search_result = search_all_platforms(
                search_query,
                limit=10
            )

            if not isinstance(platform_search_result, dict):

                platform_search_result = {}

                search_error = (
                    "Multi-platform scraper returned an invalid response."
                )

        except Exception as error:

            search_error = str(error)

            print(
                "[MULTI-PLATFORM SEARCH ERROR]",
                error
            )

        # STEP 7: EXTRACT NESTED PLATFORM PRODUCTS
        all_products = extract_products_from_platform_result(
            platform_search_result
        )

        print(
            "[SUCCESS] Extracted multi-platform products:",
            len(all_products)
        )

        # STEP 8: NORMALIZE PRODUCTS
        normalized_products = []

        for product in all_products:

            if not isinstance(product, dict):
                continue

            normalized_products.append(
                normalize_product(product)
            )

        # STEP 9: REMOVE DUPLICATES
        unique_products = []
        seen_urls = set()

        for product in normalized_products:

            product_url = product.get("url")

            if not product_url:
                continue

            normalized_url = (
                product_url.split("?")[0].rstrip("/")
            )

            if normalized_url in seen_urls:
                continue

            seen_urls.add(normalized_url)

            unique_products.append(product)

        # STEP 10: CLIP VISUAL MATCHING
        visually_ranked = []
        matching_error = None

        if unique_products:

            try:

                visually_ranked = rank_products_by_image(
                    image_bytes,
                    unique_products,
                    max_products=20
                )

                print(
                    "[SUCCESS] CLIP visual matching completed."
                )

            except Exception as error:

                matching_error = str(error)

                print(
                    "[VISUAL MATCH ERROR]",
                    matching_error
                )

                visually_ranked = unique_products

        # STEP 11: GROUP POSSIBLE TEXT MATCHES
        possible_text_matches = []
        visually_similar_products = []

        for product in visually_ranked:

            product = normalize_product(product)

            if product_has_brand(
                product,
                brand_candidates
            ):

                product["match_group"] = (
                    "possible_text_match"
                )

                product["match_label"] = (
                    "Possible text/brand match - unverified"
                )

                possible_text_matches.append(product)

            else:

                product["match_group"] = (
                    "visually_similar"
                )

                product["match_label"] = (
                    "Visually similar product"
                )

                visually_similar_products.append(product)

        # STEP 12: ORDER RESULTS
        ordered_products = (
            possible_text_matches
            + visually_similar_products
        )

        # STEP 13: GROUP RESULTS BY PLATFORM
        grouped_products = group_products_by_platform(
            ordered_products
        )

        # STEP 14: PLATFORM STATUS SUMMARY
        platform_status = []

        for platform_result in platform_search_result.get(
            "platforms",
            []
        ):

            if not isinstance(platform_result, dict):
                continue

            platform_status.append({
                "platform": platform_result.get("platform"),
                "status": platform_result.get("status"),
                "product_count": len(
                    platform_result.get("products", [])
                ),
                "error": platform_result.get("error")
            })

        # STEP 15: RETURN RESPONSE
        return {

            "status": "success",

            "message": (
                "Image analysis and multi-platform product search completed."
            ),

            "product_title": product_title,

            "identified_product": identified_product,

            "product_category": category,

            "ocr_text": ocr_text,

            "brand_candidates": brand_candidates,

            "detected_brand": (
                brand_candidates[0]
                if brand_candidates
                else None
            ),

            "brand_identification_note": (
                "OCR extracts possible text from the uploaded image. "
                "These words are not independently verified brands."
            ),

            "search_query": search_query,

            "image_analysis": results,

            # Full original platform response
            "platform_search": platform_search_result,

            # Platform-specific products
            "platform_products": grouped_products,

            "platform_status": platform_status,

            "platforms_searched": [
                "Flipkart",
                "Amazon",
                "Myntra",
                "Meesho",
                "AJIO"
            ],

            # Product matching groups
            "same_brand_products": possible_text_matches,

            "similar_products": visually_similar_products,

            "related_products": ordered_products,

            "related_products_count": len(
                ordered_products
            ),

            "matching_method": (
                "OCR text matching + CLIP visual image similarity"
            ),

            "exact_product_verification": (
                "Not guaranteed. Visual similarity or matching text "
                "does not prove an exact product or model."
            ),

            "matching_error": matching_error,

            "search_error": search_error

        }

    except HTTPException:
        raise

    except Exception as error:

        print(
            "[IMAGE ANALYSIS ERROR]",
            error
        )

        raise HTTPException(
            status_code=500,
            detail=f"Image analysis failed: {str(error)}"
        )

    finally:

        await image.close()


# =====================================================
# 6. FRONTEND STATIC FILES
# =====================================================

try:

    if os.path.isdir("frontend_dist/assets"):

        app.mount(
            "/assets",
            StaticFiles(directory="frontend_dist/assets"),
            name="assets"
        )

except Exception as error:

    print(
        "[WARNING] Assets directory mounting skipped:",
        error
    )


# =====================================================
# 7. FRONTEND ROUTER
# =====================================================

@app.get("/{catchall:path}")
def serve_spa(catchall: str):

    index_path = os.path.join(
        "frontend_dist",
        "index.html"
    )

    if os.path.exists(index_path):

        return FileResponse(
            index_path,
            headers={
                "Cache-Control": (
                    "no-store, no-cache, must-revalidate, max-age=0"
                )
            }
        )

    return {
        "detail": (
            "Frontend assets not compiled or missing. "
            "Please run the frontend build."
        )
    }


from io import BytesIO
from urllib.parse import urlsplit, urlunsplit

import requests
import torch
import torch.nn.functional as F

from PIL import Image, UnidentifiedImageError

# Reuse the existing CLIP model.
from cv.image_quality import model, processor, device


# ==================================================
# CONFIGURATION
# ==================================================

MAX_PRODUCTS_TO_COMPARE = 30
IMAGE_TIMEOUT = 10
MIN_IMAGE_SIMILARITY = 0.0

SPONSORED_KEYWORDS = [
    "sponsored",
    "advertisement",
    "promoted listing"
]


# ==================================================
# PRODUCT CLEANING
# ==================================================

def normalize_product_url(url):
    """Remove URL fragments and tracking parameters for deduplication."""

    if not url:
        return ""

    try:
        parsed = urlsplit(url.strip())

        return urlunsplit((
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path.rstrip("/"),
            "",
            ""
        ))

    except Exception:
        return url.strip()


def is_valid_product(product):
    """Reject sponsored and malformed product entries."""

    if not isinstance(product, dict):
        return False

    name = str(product.get("name") or "").strip()

    if not name:
        return False

    if name.lower() in ["sponsored", "ad", "advertisement"]:
        return False

    if any(
        keyword in name.lower()
        for keyword in SPONSORED_KEYWORDS
    ):
        return False

    # Reject entries that are just ratings or review counts.
    if len(name) < 4:
        return False

    if name.startswith("(") and name.endswith(")"):
        return False

    image = product.get("image")
    url = product.get("url")

    # A usable product should have at least an image or product URL.
    if not image and not url:
        return False

    return True


def remove_duplicate_products(products):
    """Remove duplicates using normalized URL and product name."""

    unique_products = []
    seen_urls = set()
    seen_names = set()

    for product in products:

        if not is_valid_product(product):
            continue

        url = normalize_product_url(
            product.get("url")
        )

        name = " ".join(
            str(product.get("name", "")).lower().split()
        )

        if url and url in seen_urls:
            continue

        if name and name in seen_names:
            continue

        if url:
            seen_urls.add(url)

        if name:
            seen_names.add(name)

        unique_products.append(product)

    return unique_products


# ==================================================
# IMAGE EMBEDDING
# ==================================================

def get_image_embedding(pil_image):
    """Convert an image into a normalized CLIP embedding."""

    pil_image = pil_image.convert("RGB")

    inputs = processor(
        images=pil_image,
        return_tensors="pt"
    ).to(device)

    with torch.no_grad():

        features = model.get_image_features(
            pixel_values=inputs["pixel_values"]
        )

    return F.normalize(
        features,
        p=2,
        dim=-1
    )


# ==================================================
# DOWNLOAD PRODUCT IMAGE
# ==================================================

def download_product_image(image_url):
    """Download a product image safely."""

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
        ),
        "Referer": "https://www.flipkart.com/"
    }

    response = requests.get(
        image_url,
        headers=headers,
        timeout=IMAGE_TIMEOUT
    )

    response.raise_for_status()

    image = Image.open(
        BytesIO(response.content)
    )

    image.verify()

    image = Image.open(
        BytesIO(response.content)
    ).convert("RGB")

    return image


# ==================================================
# VISUAL PRODUCT RANKING
# ==================================================

def rank_products_by_image(
    uploaded_image_bytes,
    products,
    max_products=MAX_PRODUCTS_TO_COMPARE
):
    """
    Rank products by CLIP visual similarity.

    Important:
    Visual similarity is not proof of an exact product,
    same brand, or same model.
    """

    if not isinstance(products, list):
        return []

    if not products:
        return []

    # ----------------------------------------------
    # 1. OPEN UPLOADED IMAGE
    # ----------------------------------------------

    try:

        uploaded_image = Image.open(
            BytesIO(uploaded_image_bytes)
        ).convert("RGB")

        uploaded_embedding = get_image_embedding(
            uploaded_image
        )

    except Exception as error:

        print("Uploaded image embedding error:", error)

        return remove_duplicate_products(products)

    # ----------------------------------------------
    # 2. CLEAN PRODUCTS
    # ----------------------------------------------

    cleaned_products = remove_duplicate_products(
        products
    )

    # ----------------------------------------------
    # 3. COMPARE PRODUCT IMAGES
    # ----------------------------------------------

    scored_products = []
    unscored_products = []

    comparison_limit = max(
        1,
        int(max_products)
    )

    products_to_compare = cleaned_products[
        :comparison_limit
    ]

    remaining_products = cleaned_products[
        comparison_limit:
    ]

    for product in products_to_compare:

        image_url = product.get("image")

        if not image_url:
            continue

        try:

            product_image = download_product_image(
                image_url
            )

            product_embedding = get_image_embedding(
                product_image
            )

            similarity = F.cosine_similarity(
                uploaded_embedding,
                product_embedding,
                dim=1
            ).item()

            updated_product = dict(product)

            updated_product["visual_similarity"] = round(
                float(similarity),
                4
            )

            updated_product["match_type"] = (
                "visual_similarity"
            )

            updated_product["visual_match_status"] = (
                "compared"
            )

            scored_products.append(updated_product)

        except (
            requests.RequestException,
            UnidentifiedImageError,
            OSError,
            ValueError,
            RuntimeError
        ) as error:

            print(
                "Could not compare product:",
                product.get("name", "Unknown"),
                error
            )

            # Do not mix unscored products into the
            # visually ranked results.

            unscored_products.append(product)

        except Exception as error:

            print(
                "Unexpected image comparison error:",
                error
            )

            unscored_products.append(product)

    # ----------------------------------------------
    # 4. SORT BY VISUAL SIMILARITY
    # ----------------------------------------------

    scored_products.sort(
        key=lambda item: item.get(
            "visual_similarity",
            0
        ),
        reverse=True
    )

    # ----------------------------------------------
    # 5. ADD RANKING INFORMATION
    # ----------------------------------------------

    for index, product in enumerate(
        scored_products,
        start=1
    ):

        product["visual_match_rank"] = index

        product["match_type"] = "visual_similarity"

        product["match_note"] = (
            "Visually similar product. "
            "Exact product identity is not verified."
        )

    # ----------------------------------------------
    # 6. RETURN RESULTS
    # ----------------------------------------------

    # Only products with successfully compared images
    # are returned as visually ranked matches.
    #
    # Unscored products are deliberately excluded so
    # they cannot appear to have a visual similarity rank.

    print(
        f"Visual comparison completed: "
        f"{len(scored_products)} compared, "
        f"{len(unscored_products)} could not be compared."
    )

    return scored_products


from urllib.parse import quote_plus

from scraper.search_scraper import search_products


# Platforms without an authorized live-price data source
PLATFORMS = {
    "Amazon": "https://www.amazon.in/s?k={query}",
    "Myntra": "https://www.myntra.com/{query}",
    "Meesho": "https://www.meesho.com/search?q={query}",
    "AJIO": "https://www.ajio.com/search/?text={query}",
}


def get_search_url(template: str, query: str) -> str:
    """Build a platform search URL."""
    return template.format(query=quote_plus(query))


def compare_product_prices(query: str) -> dict:
    """
    Compare products across shopping platforms.

    Flipkart:
        Uses the existing project scraper.
        Results are marked as scraped prices, not API-verified prices.

    Other platforms:
        Provide search links until authorized live-price
        access is configured.
    """

    query = query.strip()

    if not query:
        return {
            "status": "error",
            "message": "Product search query is required.",
            "query": query,
            "platforms": []
        }

    platforms = []

    # --------------------------------------------------
    # 1. FLIPKART PRICE RESULTS
    # --------------------------------------------------

    try:
        flipkart_products = search_products(query)

        flipkart_items = []

        for product in flipkart_products:
            flipkart_items.append({
                "name": product.get("name", "Unknown product"),
                "price": product.get("price", "Price unavailable"),
                "image": product.get("image"),
                "url": product.get("url"),
                "price_status": (
                    "scraped_unverified"
                    if product.get("price")
                    and product.get("price") != "N/A"
                    else "unavailable"
                ),
                "match_type": "search_result"
            })

        platforms.append({
            "platform": "Flipkart",
            "price_access": "scraped",
            "status": "success" if flipkart_items else "no_results",
            "products": flipkart_items,
            "search_url": get_search_url(
                "https://www.flipkart.com/search?q={query}",
                query
            )
        })

    except Exception as error:
        print("Flipkart comparison error:", error)

        platforms.append({
            "platform": "Flipkart",
            "price_access": "unavailable",
            "status": "error",
            "products": [],
            "search_url": get_search_url(
                "https://www.flipkart.com/search?q={query}",
                query
            )
        })

    # --------------------------------------------------
    # 2. OTHER SHOPPING PLATFORMS
    # --------------------------------------------------

    for platform_name, template in PLATFORMS.items():

        platforms.append({
            "platform": platform_name,
            "price_access": "not_configured",
            "status": "search_link_only",
            "price": None,
            "price_label": "Price unavailable",
            "products": [],
            "search_url": get_search_url(template, query)
        })

    # --------------------------------------------------
    # 3. LOWEST AVAILABLE FLIPKART SCRAPED PRICE
    # --------------------------------------------------

    # We do not calculate a lowest price from text values.
    # A future authorized API integration can provide
    # comparable numeric prices across platforms.

    return {
        "status": "success",
        "query": query,
        "platforms": platforms,
        "lowest_price": None,
        "lowest_price_platform": None,
        "comparison_note": (
            "Flipkart results are scraped and unverified. "
            "Other platforms provide search links only. "
            "No cross-platform lowest price is claimed."
        )
    }

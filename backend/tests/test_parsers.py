from datetime import date

from app.scraper.parsers import parse_autocomplete, parse_bestsellers, parse_bsr, parse_price, parse_product, parse_search


def test_autocomplete_dedupes_and_orders():
    payload = {"suggestions": [{"value": "gardening for beginners"}, {"value": "Gardening for Beginners"},
                               {"value": "gardening books"}, {"value": ""}]}
    assert parse_autocomplete(payload) == ["gardening for beginners", "gardening books"]


def test_search_page(fixture_text):
    out = parse_search(fixture_text("search.html"))
    assert out["total_results"] == 3000
    assert [r["asin"] for r in out["results"]] == ["B0SPONSOR1", "1641526270", "B08XYZ1234"]
    assert out["results"][0]["sponsored"] is True
    second = out["results"][1]
    assert second == {"position": 2, "asin": "1641526270",
                      "title": "Vegetable Gardening for Beginners: A Simple Guide to Growing Vegetables at Home",
                      "price": 11.19, "rating": 4.6, "review_count": 12847, "sponsored": False}
    assert out["results"][2]["review_count"] == 1200


def test_product_page(fixture_text):
    p = parse_product(fixture_text("product.html"), "1641526270")
    assert p["title"].startswith("Vegetable Gardening for Beginners")
    assert p["authors"] == ["Jill McSheehy"]
    assert p["book_format"] == "Paperback"
    assert p["publisher"] == "Rockridge Press"
    assert p["publication_date"] == date(2020, 3, 3)
    assert p["page_count"] == 176
    assert p["price"] == 11.19
    assert p["rating"] == 4.6
    assert p["review_count"] == 12847
    assert p["bsr"] == 1234
    assert p["bsr_category"] == "Books"
    assert p["category_ranks"] == [{"rank": 3, "category": "Vegetable Gardening", "node_id": "2971"},
                                   {"rank": 15, "category": "Organic Gardening & Horticulture", "node_id": "2973"}]


def test_bestsellers_page(fixture_text):
    out = parse_bestsellers(fixture_text("bestsellers.html"))
    assert [r["asin"] for r in out["results"]] == ["1641526270", "B08XYZ1234", "B09ABCDEFG"]
    first = out["results"][0]
    assert first == {"rank": 1, "asin": "1641526270", "title": "Vegetable Gardening for Beginners",
                     "price": 11.19, "rating": 4.6, "review_count": 12847}
    assert out["results"][2]["review_count"] == 212


def test_bsr_absent():
    assert parse_bsr("no rank here") == (None, None, [])


def test_prices():
    assert parse_price("$1,299.50") == 1299.5
    assert parse_price("£9.99") == 9.99
    assert parse_price("₹ 399") == 399.0
    assert parse_price("") is None


def test_format_from_selected_swatch():
    html = ('<div id="tmm-grid-swatch-KINDLE" class="swatchElement unselected"></div>'
            '<div id="tmm-grid-swatch-SPIRAL_BOUND" class="swatchElement selected"></div>')
    assert parse_product(html, "X")["book_format"] == "Spiral Bound"

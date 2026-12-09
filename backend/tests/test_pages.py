import pytest

from app.utils.errors import PDFHubError
from app.utils.pages import parse_order, parse_page_ranges, parse_range_groups


def test_all_pages():
    assert parse_page_ranges(None, 3) == [0, 1, 2]
    assert parse_page_ranges("semua", 3) == [0, 1, 2]


def test_ranges():
    assert parse_page_ranges("1-2,5", 5) == [0, 1, 4]
    assert parse_page_ranges("4-", 5) == [3, 4]
    assert parse_page_ranges("-2", 5) == [0, 1]
    assert parse_page_ranges("2,2,1", 5) == [1, 0]  # duplikat dibuang


@pytest.mark.parametrize("text", ["0", "6", "3-1", "abc", "1-x"])
def test_invalid_ranges(text):
    with pytest.raises(PDFHubError):
        parse_page_ranges(text, 5)


def test_groups():
    assert parse_range_groups("1-2,3", 3) == [[0, 1], [2]]


def test_order_allows_duplicates_and_reverse():
    assert parse_order("3,1,1", 3) == [2, 0, 0]
    assert parse_order("3-1", 3) == [2, 1, 0]

import pytest
from csv_parser.parser import parse, parse_line


def test_parse_simple_line():
    assert parse_line("alice, bob, 42") == ["alice", "bob", "42"]


def test_parse_basic_csv():
    csv_text = "name,city,phone\nAlice,Delhi,1111\nBob,Mumbai,2222\n"
    assert parse(csv_text) == [
        {"name": "Alice", "city": "Delhi", "phone": "1111"},
        {"name": "Bob", "city": "Mumbai", "phone": "2222"},
    ]


def test_parse_ignores_blank_lines():
    csv_text = "name,age\n\nAlice,30\n\nBob,25\n"
    assert len(parse(csv_text)) == 2


def test_parse_empty_text():
    assert parse("   \n  ") == []


def test_parse_column_mismatch_raises():
    csv_text = "name,city,phone\nAlice,Delhi\n"
    with pytest.raises(ValueError, match="expected 3"):
        parse(csv_text)

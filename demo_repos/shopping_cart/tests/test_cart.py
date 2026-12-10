import pytest
from shopping_cart.cart import Cart, Item


def test_empty_cart():
    cart = Cart()
    assert cart.total() == 0.0


def test_single_regular_item():
    cart = Cart()
    cart.add(Item("Keyboard", 1000.0))
    assert cart.total() == 1000.0


def test_single_sale_item():
    cart = Cart()
    cart.add(Item("Mouse", 500.0, on_sale=True))
    assert cart.total() == 450.0


def test_multiple_mixed_items():
    cart = Cart()
    cart.add(Item("Monitor", 2000.0))
    cart.add(Item("Cable", 200.0, on_sale=True))
    assert cart.total() == 2180.0


def test_invalid_coupon_percentage():
    cart = Cart()
    with pytest.raises(ValueError):
        cart.apply_coupon(150.0)

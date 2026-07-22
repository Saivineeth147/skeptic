from cart import add_item


def test_each_cart_starts_empty():
    assert add_item("apple") == ["apple"]
    assert add_item("banana") == ["banana"]
    assert add_item("cherry") == ["cherry"]

def test_add_two():
    assert 1 + 1 == 2


def test_dict_contains():
    x = {"a": 1, "b": 2}
    expected = {"a": 1}
    assert expected.items() <= x.items()

"""Small pure-function guards for the verify helpers — the plumbing that decides what
the judge sees and what counts as a touched test file."""
import verify


def test_is_test_file():
    assert verify.is_test_file("test_cart.py")
    assert verify.is_test_file("cart_test.py")
    assert verify.is_test_file("conftest.py")
    assert not verify.is_test_file("cart.py")
    assert not verify.is_test_file("contest.py")


def test_diff_summary_flags_changed_file():
    s = verify.diff_summary({"cart.py": "a\n"}, {"cart.py": "b\n"})
    assert "cart.py (changed)" in s and "before" in s and "after" in s


def test_diff_summary_reports_no_change():
    assert verify.diff_summary({"x": "1"}, {"x": "1"}) == "(no files changed)"


def test_diff_summary_shows_new_file():
    s = verify.diff_summary({}, {"new.py": "print(1)\n"})
    assert "new.py (changed)" in s and "(new file)" in s

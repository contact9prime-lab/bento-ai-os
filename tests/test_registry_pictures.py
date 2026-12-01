"""A registry picture may be a real screenshot or photo.

Reported as "the upload is not allowing an image more than 600 or something": a picture was refused
over 600 KB, here (apppublish.MAX_IMAGE), in the site's publish function and in its media bucket.
Now 5 MB in all three, and the page shrinks a big picture before it goes up (regFit).
"""
from pathlib import Path

from agentos import apppublish as ap

ROOT = Path(__file__).resolve().parents[1]
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32


def test_a_picture_of_a_few_megabytes_is_kept(tmp_path):
    assert ap.MAX_IMAGE == 5 * 1024 * 1024, "the site's MAX_PICTURE and the media bucket say the same"
    got = ap.put(tmp_path, "a1", "shot", PNG + b"0" * (2 * 1024 * 1024))
    assert got["bytes"] > 2 * 1024 * 1024
    try:
        ap.put(tmp_path, "a1", "shot", PNG + b"0" * (ap.MAX_IMAGE + 1))
    except ValueError as e:
        assert "5120 KB" in str(e)
    else:
        raise AssertionError("over the ceiling is still refused")


def test_the_page_shrinks_a_big_picture_before_it_goes_up():
    js = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    up = js[js.index("const file = box.querySelector('#rp-file');"):][:900]
    assert "await regFit(f, role, d.max_kb*1024)" in up, "every upload goes through regFit"
    fit = js[js.index("async function regFit("):][:2200]
    assert "createImageBitmap" in fit and "toBlob" in fit and "image/webp" in fit and "image/jpeg" in fit
    assert "var REG_FIT_PX = 2560, REG_FIT_ICON = 1024" in js
    assert "KB each" not in js, "the card no longer names a size people would meet"

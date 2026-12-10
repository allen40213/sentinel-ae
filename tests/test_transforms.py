import pytest

from sentinel_ae.contracts import CoordinateSpace, Rect
from sentinel_ae.transforms import (
    CaptureRegion, Display, StreamTransform, TransformRegistry, TransformUnavailable, Viewport,
    css_to_logical, global_to_logical, logical_to_css, logical_to_global, logical_to_screenshot,
    screenshot_to_logical, screenshot_to_vision, vision_to_screenshot,
)

LEFT = Display("left", origin_x=-1920, origin_y=-200, width=1920, height=1080, scale=1.0)
RETINA = Display("retina", origin_x=0, origin_y=0, width=1512, height=982, scale=2.0)


def test_negative_origin_secondary_display_roundtrip():
    gx, gy = logical_to_global(100, 50, LEFT)
    assert (gx, gy) == (-1820, -150)
    assert global_to_logical(gx, gy, LEFT) == (100, 50)


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_screenshot_roundtrip_all_rotations_and_hidpi(rotation):
    d = Display("r", 0, 0, 800, 600, scale=2.0, rotation=rotation)
    cap = CaptureRegion(display=d, x=100, y=50, width=400, height=300)
    for pt in [(100, 50), (250.5, 175.25), (499, 349)]:
        px = logical_to_screenshot(*pt, cap)
        back = screenshot_to_logical(*px, cap)
        assert back == pytest.approx(pt)


def test_hidpi_scale_doubles_pixels():
    cap = CaptureRegion(display=RETINA, x=0, y=0, width=1512, height=982)
    assert logical_to_screenshot(10, 20, cap) == (20, 40)


def test_browser_zoom_and_scroll():
    vp = Viewport(display=RETINA, content_x=0, content_y=88, zoom=1.25, scroll_x=0, scroll_y=400)
    assert css_to_logical(100, 100, vp) == (125, 213)
    assert css_to_logical(100, 500, vp, page=True) == (125, 213)
    assert logical_to_css(125, 213, vp, page=True) == pytest.approx((100, 500))


def test_vision_normalized_bottom_left_origin():
    assert vision_to_screenshot(0.0, 1.0, 1000, 500) == (0, 0)
    assert vision_to_screenshot(0.5, 0.0, 1000, 500) == (500, 500)
    assert screenshot_to_vision(*vision_to_screenshot(0.3, 0.7, 640, 480), 640, 480) == pytest.approx((0.3, 0.7))


def test_unknown_wayland_stream_mapping_is_refused():
    st = StreamTransform("pw-42", known=False)
    with pytest.raises(TransformUnavailable):
        st.stream_to_logical(10, 10)
    reg = TransformRegistry()
    reg.set_stream(st)
    with pytest.raises(TransformUnavailable):
        reg.rect_to_global(Rect(x=1, y=1, w=2, h=2, space=CoordinateSpace.STREAM_LOCAL, stream_id="pw-42"))


def test_known_stream_mapping_and_revision_bumps():
    reg = TransformRegistry()
    reg.set_displays([LEFT])
    r0 = reg.revision
    reg.set_displays([LEFT])
    assert reg.revision == r0  # unchanged config does not bump
    reg.set_stream(StreamTransform("pw-1", known=True, display=LEFT, offset_x=0, offset_y=0, scale=2.0, evidence="test"))
    assert reg.revision == r0 + 1
    g = reg.rect_to_global(Rect(x=200, y=100, w=20, h=10, space=CoordinateSpace.STREAM_LOCAL, stream_id="pw-1"))
    assert (g.x, g.y, g.w, g.h) == (-1820, -150, 10, 5)


def test_unregistered_display_is_refused():
    with pytest.raises(TransformUnavailable):
        TransformRegistry().rect_to_global(Rect(x=0, y=0, w=1, h=1, display_id="ghost"))

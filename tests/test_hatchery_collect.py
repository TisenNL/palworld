from __future__ import annotations

import time
import unittest
from unittest import mock

from PIL import Image

from server.hatchery_collect import (
    CLOSE_LABEL,
    COLLECT_LABEL,
    COMPLETE_LABEL,
    HATCHERY_TITLE,
    READY_COUNT,
    close_button_gray_ratio,
    close_point,
    complete_count,
    hatchery_decision,
    has_hatchery_title,
    hatched_result_visible,
    HatcheryCollect,
)


def item(text: str, score: float = 0.95) -> tuple[str, float, float, float]:
    return (text, score, 10.0, 20.0)


class HatcheryCollectGateTests(unittest.TestCase):
    def test_counts_ten_complete_labels(self) -> None:
        items = [item(HATCHERY_TITLE), *[item(COMPLETE_LABEL) for _ in range(READY_COUNT)], item(COLLECT_LABEL)]
        self.assertEqual(complete_count(items), READY_COUNT)
        decision = hatchery_decision(items)
        self.assertTrue(decision["hatchery"])
        self.assertTrue(decision["ready"])
        self.assertEqual(decision["complete"], READY_COUNT)

    def test_merged_ocr_line_counts_each_copy(self) -> None:
        items = [item(f"{COMPLETE_LABEL} {COMPLETE_LABEL}")]
        self.assertEqual(complete_count(items), 2)

    def test_ignores_low_score_and_partial_text(self) -> None:
        items = [item(COMPLETE_LABEL, 0.2), item("Incubation"), item("Complete"), item("Not set")]
        self.assertEqual(complete_count(items), 0)

    def test_does_not_collect_before_ten(self) -> None:
        items = [item(HATCHERY_TITLE), *[item(COMPLETE_LABEL) for _ in range(9)], item(COLLECT_LABEL)]
        decision = hatchery_decision(items)
        self.assertEqual(decision["complete"], 9)
        self.assertFalse(decision["ready"])

    def test_requires_ancient_hatchery_title(self) -> None:
        items = [*[item(COMPLETE_LABEL) for _ in range(READY_COUNT)], item(COLLECT_LABEL)]
        self.assertFalse(has_hatchery_title(items))
        self.assertFalse(hatchery_decision(items)["ready"])

    def test_requires_collect_button(self) -> None:
        items = [item(HATCHERY_TITLE), *[item(COMPLETE_LABEL) for _ in range(READY_COUNT)]]
        decision = hatchery_decision(items)
        self.assertIsNone(decision["button"])
        self.assertFalse(decision["ready"])

    def test_result_modal_exposes_close(self) -> None:
        items = [item("Incubation Complete"), item("4 Pals hatched!"), item(CLOSE_LABEL)]
        self.assertTrue(hatched_result_visible(items))
        self.assertEqual(close_point(items), (10.0, 20.0))
        self.assertFalse(hatchery_decision(items)["ready"])

    def test_close_alone_is_not_the_result_modal(self) -> None:
        items = [item(HATCHERY_TITLE), item(CLOSE_LABEL)]
        self.assertFalse(hatched_result_visible(items))

    def test_close_button_pixels_distinguish_the_gray_control(self) -> None:
        button = Image.new("RGB", (80, 24), (90, 110, 125))
        panel = Image.new("RGB", (80, 24), (24, 42, 54))
        self.assertGreaterEqual(close_button_gray_ratio(button), 0.35)
        self.assertLess(close_button_gray_ratio(panel), 0.35)


class _FakeInput:
    def __init__(self) -> None:
        self.user32 = mock.Mock()
        self.user32.GetAsyncKeyState.return_value = 0

    def find_window(self) -> int:
        return 1

    def focus_game(self) -> bool:
        return True

    def game_is_foreground(self) -> bool:
        return True

    def move_cursor(self, _x: int, _y: int) -> None:
        return None


class HatcheryCollectLoopTests(unittest.TestCase):
    def test_keeps_running_after_a_cycle_until_stop(self) -> None:
        ready = [item(HATCHERY_TITLE), *[item(COMPLETE_LABEL) for _ in range(READY_COUNT)], item(COLLECT_LABEL)]
        result = [item("Incubation Complete"), item("4 Pals hatched!"), item(CLOSE_LABEL)]
        waiting = [item(HATCHERY_TITLE), item("Not set"), item(COLLECT_LABEL)]
        screens = [ready, result, waiting, ready, result, waiting]
        loop = HatcheryCollect(_FakeInput())
        clicks: list[str] = []
        close_visible = {"value": False}

        def read_window():
            items = screens.pop(0) if screens else waiting
            return items, (0, 0, 100, 100), 1.0, 1.0

        def click_point(_point, _rect, _sx, _sy) -> None:
            clicks.append("click")
            close_visible["value"] = True

        def click_close() -> None:
            clicks.append("close")
            close_visible["value"] = False

        with (
            mock.patch.object(loop, "_read_window", side_effect=read_window),
            mock.patch.object(loop, "_click_point", side_effect=click_point),
            mock.patch.object(loop, "_close_button_ready", side_effect=lambda: close_visible["value"]),
            mock.patch.object(loop, "_click_close", side_effect=click_close),
            mock.patch.object(loop, "_press_left"),
            mock.patch.object(loop, "_preload_ocr"),
            mock.patch("server.hatchery_collect._enter_per_monitor_dpi"),
        ):
            loop.start()
            deadline = time.monotonic() + 5.0
            while loop.active and time.monotonic() < deadline:
                if loop.snapshot()["iterations"] >= 2:
                    loop.stop()
                    break
                time.sleep(0.02)
            stop_deadline = time.monotonic() + 1.0
            while loop.active and time.monotonic() < stop_deadline:
                time.sleep(0.02)

        snap = loop.snapshot()
        self.assertFalse(loop.active)
        self.assertGreaterEqual(snap["iterations"], 2)
        self.assertEqual(snap["status"], "stopped")
        self.assertGreaterEqual(len(clicks), 4)

    def test_focuses_game_before_collect_and_close_clicks(self) -> None:
        fake = _FakeInput()
        focuses: list[str] = []

        def focus_game() -> bool:
            focuses.append("focus")
            return True

        fake.focus_game = focus_game  # type: ignore[method-assign]
        loop = HatcheryCollect(fake)
        with (
            mock.patch.object(loop, "_window_rect", return_value=(0, 0, 100, 100)),
            mock.patch.object(loop.game_input, "move_cursor"),
            mock.patch.object(loop, "_press_left"),
            mock.patch.object(loop, "_wait"),
        ):
            loop._click_point((10.0, 10.0), (0, 0, 100, 100), 1.0, 1.0)
            loop._click_close()
        self.assertEqual(focuses, ["focus", "focus"])

    def test_keeps_watching_when_the_game_loses_focus(self) -> None:
        fake = _FakeInput()
        fake.game_is_foreground = lambda: False  # type: ignore[method-assign]
        loop = HatcheryCollect(fake)
        self.assertEqual(loop._checkpoint(), 0.0)
        self.assertNotEqual(loop.snapshot().get("status"), "paused")

    def test_refocuses_and_clicks_when_the_game_is_in_the_background(self) -> None:
        fake = _FakeInput()
        fake.game_is_foreground = lambda: False  # type: ignore[method-assign]
        focuses: list[str] = []

        def focus_game() -> bool:
            focuses.append("focus")
            return True

        fake.focus_game = focus_game  # type: ignore[method-assign]
        loop = HatcheryCollect(fake)
        with (
            mock.patch.object(loop, "_window_rect", return_value=(0, 0, 100, 100)),
            mock.patch.object(loop.game_input, "move_cursor"),
            mock.patch.object(loop, "_press_left"),
            mock.patch.object(loop, "_wait"),
        ):
            loop._click_point((10.0, 10.0), (0, 0, 100, 100), 1.0, 1.0)
            loop._click_close()
        self.assertEqual(focuses, ["focus", "focus"])

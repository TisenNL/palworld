"""Watch Ancient Hatchery and click Collect all hatched Pals when 10 eggs are ready."""
from __future__ import annotations

import threading
import time
from typing import Optional

from .autoloop import (
    CLICK_HOLD,
    OCR_MIN_SCORE,
    OCR_RETRY_PAUSE,
    VK_F10,
    AutoLoop,
    AutoLoopError,
    AutoLoopStopped,
    _enter_per_monitor_dpi,
    _norm,
    _ocr_items,
    pick_match,
    text_matches,
)

HATCHERY_TITLE = "Ancient Hatchery"
COMPLETE_LABEL = "Incubation Complete"
COLLECT_LABEL = "Collect all hatched Pals"
CLOSE_LABEL = "Close"
READY_COUNT = 10
HATCHERY_OCR_MAX_WIDTH = 1600
POLL_PAUSE = 0.8
CLOSE_FIND_TIMEOUT = 20.0
DEFAULT_TIMEOUT = 0.0  # 0 = watch until ready or stop
# Close stays at the bottom center of the hatch result. Fractions of the game window.
CLOSE_REGION = (0.41, 0.775, 0.59, 0.835)
CLOSE_CLICK = (0.50, 0.805)
CLOSE_GRAY_MIN = 0.35


def _label_score_ok(score: float) -> bool:
    return score >= OCR_MIN_SCORE


def has_hatchery_title(items: list[tuple[str, float, float, float]]) -> bool:
    return any(
        _label_score_ok(score) and text_matches(text, HATCHERY_TITLE)
        for text, score, _cx, _cy in items
    )


def complete_count(items: list[tuple[str, float, float, float]]) -> int:
    """Count Incubation Complete labels. A merged OCR line can contain several copies."""
    total = 0
    needle = _norm(COMPLETE_LABEL)
    for text, score, _cx, _cy in items:
        if not _label_score_ok(score):
            continue
        found = _norm(text)
        copies = found.count(needle)
        if copies:
            total += copies
        elif text_matches(text, COMPLETE_LABEL):
            total += 1
    return total


def collect_point(items: list[tuple[str, float, float, float]]) -> Optional[tuple[float, float]]:
    return pick_match(items, (COLLECT_LABEL,))


def close_point(items: list[tuple[str, float, float, float]]) -> Optional[tuple[float, float]]:
    return pick_match(items, (CLOSE_LABEL,))


def close_button_gray_ratio(image) -> float:
    import numpy as np

    pixels = np.asarray(image.convert("RGB")).astype("int16")
    if pixels.size == 0:
        return 0.0
    red, green, blue = pixels[:, :, 0], pixels[:, :, 1], pixels[:, :, 2]
    gray = (
        (red > 55)
        & (red < 150)
        & (green > 70)
        & (green < 170)
        & (blue > 80)
        & (blue < 180)
        & (np.abs(red - green) < 35)
        & (np.abs(green - blue) < 35)
    )
    return float(gray.mean())


def close_button_visible(image) -> bool:
    """The Close control is fixed. Text is optional; the gray button is enough."""
    crop = image.resize((max(1, image.width * 2), max(1, image.height * 2)))
    if close_point(_ocr_items(crop)) is not None:
        return True
    return close_button_gray_ratio(image) >= CLOSE_GRAY_MIN


def hatched_result_visible(items: list[tuple[str, float, float, float]]) -> bool:
    """The post-collect modal shows N Pals hatched and a Close button."""
    for text, score, _cx, _cy in items:
        if not _label_score_ok(score):
            continue
        found = _norm(text)
        if "palhatched" in found or "palshatched" in found:
            return True
    return close_point(items) is not None and any(
        _label_score_ok(score) and "incubationcomplete" in _norm(text)
        for text, score, _cx, _cy in items
    )


def hatchery_decision(items: list[tuple[str, float, float, float]]) -> dict:
    complete = complete_count(items)
    hatchery = has_hatchery_title(items)
    button = collect_point(items)
    return {
        "complete": complete,
        "hatchery": hatchery,
        "button": button,
        "ready": hatchery and complete >= READY_COUNT and button is not None,
    }


class HatcheryCollect(AutoLoop):
    """One watch: OCR the game window, click Collect only when 10 eggs are ready."""

    def __init__(self, game_input=None) -> None:
        super().__init__(game_input)
        self._timeout = DEFAULT_TIMEOUT
        self._state.update(complete=0, hatchery=False)

    def snapshot(self) -> dict:
        with self._lock:
            snap = dict(self._state)
        snap.update(active=self.active)
        return snap

    def start(self, timeout: float = DEFAULT_TIMEOUT) -> None:  # type: ignore[override]
        with self._lock:
            if self.busy:
                raise AutoLoopError("Hatchery collect is already active")
            if not self.game_input.user32:
                raise AutoLoopError("Input automation is unavailable on this system")
            if not self.game_input.find_window():
                raise AutoLoopError("Palworld window not found")
            self._timeout = max(0.0, float(timeout))
            self._stop.clear()
            self._state.update(
                status="running",
                step="watch",
                stepIndex=0,
                iterations=0,
                complete=0,
                hatchery=False,
                message="Watching Ancient Hatchery · F10 to stop",
                error="",
            )
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def _read_window(self) -> tuple[list[tuple[str, float, float, float]], tuple[int, int, int, int], float, float]:
        from .coord_tooltip import grab_bbox_rgb

        left, top, right, bottom = self._window_rect()
        width, height = right - left, bottom - top
        if width < 50 or height < 50:
            raise AutoLoopError("Palworld window is too small to read")
        image = grab_bbox_rgb((left, top, right, bottom))
        scale = min(1.0, HATCHERY_OCR_MAX_WIDTH / image.width)
        if scale < 1.0:
            image = image.resize((int(image.width * scale), int(image.height * scale)))
        items = _ocr_items(image)
        sx = width / max(1, image.width)
        sy = height / max(1, image.height)
        return items, (left, top, right, bottom), sx, sy

    def _checkpoint(self) -> float:
        """Keep watching while Palworld is on another screen; abort only on stop/F10."""
        if self._stop.is_set() or self._f10_pressed():
            self._stop.set()
            raise AutoLoopStopped()
        return 0.0

    def _focus_for_click(self) -> None:
        if not self.game_input.focus_game():
            raise AutoLoopError("Palworld window not found or not focused")

    def _click_point(self, point: tuple[float, float], rect: tuple[int, int, int, int], sx: float, sy: float) -> None:
        left, top, _right, _bottom = rect
        self._checkpoint()
        self._focus_for_click()
        self.game_input.move_cursor(int(left + point[0] * sx), int(top + point[1] * sy))
        self._wait(0.08)
        self._press_left(CLICK_HOLD)

    def _click_fraction(self, fx: float, fy: float) -> None:
        left, top, right, bottom = self._window_rect()
        self._checkpoint()
        self.game_input.move_cursor(int(left + (right - left) * fx), int(top + (bottom - top) * fy))
        self._wait(0.08)
        self._press_left(CLICK_HOLD)

    def _close_crop(self):
        from .coord_tooltip import grab_bbox_rgb

        left, top, right, bottom = self._window_rect()
        width, height = right - left, bottom - top
        x0, y0, x1, y1 = CLOSE_REGION
        return grab_bbox_rgb(
            (
                left + int(width * x0),
                top + int(height * y0),
                left + int(width * x1),
                top + int(height * y1),
            )
        )

    def _close_button_ready(self) -> bool:
        return close_button_visible(self._close_crop())

    def _click_close(self) -> None:
        self._focus_for_click()
        self._click_fraction(*CLOSE_CLICK)

    def _wait_and_click_close(self) -> None:
        deadline = time.monotonic() + CLOSE_FIND_TIMEOUT
        while True:
            deadline += self._checkpoint()
            if self._close_button_ready():
                self._set(step="close", stepIndex=2, message="Clicking Close")
                self._click_close()
                return
            if time.monotonic() >= deadline:
                raise AutoLoopError("Close button not found after collecting hatched Pals")
            self._set(step="close", stepIndex=2, message="Waiting for Close")
            self._wait(OCR_RETRY_PAUSE)

    def _wait_hatchery_return(self) -> None:
        deadline = time.monotonic() + CLOSE_FIND_TIMEOUT
        while True:
            deadline += self._checkpoint()
            items, _rect, _sx, _sy = self._read_window()
            if has_hatchery_title(items) and not self._close_button_ready():
                return
            if time.monotonic() >= deadline:
                raise AutoLoopError("Ancient Hatchery did not return after Close")
            self._set(message="Returning to Ancient Hatchery")
            self._wait(OCR_RETRY_PAUSE)

    def _run(self) -> None:
        _enter_per_monitor_dpi()
        try:
            if not self.game_input.focus_game():
                raise AutoLoopError("Palworld window not found or not focused")
            self._f10_prev = bool(self.game_input.user32.GetAsyncKeyState(VK_F10) & 0x8000)
            threading.Thread(target=self._preload_ocr, daemon=True).start()
            started = time.monotonic()
            while True:
                paused = self._checkpoint()
                started += paused
                items, rect, sx, sy = self._read_window()
                decision = hatchery_decision(items)
                self._set(
                    complete=decision["complete"],
                    hatchery=decision["hatchery"],
                    message=self._watch_message(decision),
                )
                if decision["ready"]:
                    self._set(step="collect", stepIndex=1, message="Clicking Collect all hatched Pals")
                    self._click_point(decision["button"], rect, sx, sy)
                    self._wait(0.4)
                    self._wait_and_click_close()
                    self._wait(0.3)
                    self._wait_hatchery_return()
                    with self._lock:
                        self._state["iterations"] += 1
                        cycles = int(self._state["iterations"])
                    self._set(
                        status="running",
                        step="watch",
                        stepIndex=0,
                        message=f"Cycle {cycles} done · watching for the next 10",
                        error="",
                    )
                    started = time.monotonic()
                    continue
                if self._timeout > 0 and time.monotonic() - started >= self._timeout:
                    raise AutoLoopError(
                        f"Timed out waiting for {READY_COUNT} Incubation Complete "
                        f"({decision['complete']}/{READY_COUNT})"
                    )
                self._wait(POLL_PAUSE if decision["hatchery"] else OCR_RETRY_PAUSE)
        except AutoLoopStopped:
            self._set(status="stopped", step="", stepIndex=-1, message="Hatchery collect stopped", error="")
        except Exception as exc:
            msg = str(exc) or exc.__class__.__name__
            self._set(status="error", message=msg, error=msg)
        finally:
            self._stop.set()

    @staticmethod
    def _watch_message(decision: dict) -> str:
        if not decision["hatchery"]:
            return "Open Ancient Hatchery"
        complete = int(decision["complete"])
        if complete < READY_COUNT:
            return f"Waiting: {complete}/{READY_COUNT} Incubation Complete"
        if decision["button"] is None:
            return f"{READY_COUNT}/{READY_COUNT} ready · looking for Collect all hatched Pals"
        return f"{READY_COUNT}/{READY_COUNT} ready"


# Re-export so tests can use the same OCR width constant without importing Auto Loop internals only.
__all__ = [
    "CLOSE_LABEL",
    "COLLECT_LABEL",
    "COMPLETE_LABEL",
    "HATCHERY_TITLE",
    "READY_COUNT",
    "HatcheryCollect",
    "close_button_gray_ratio",
    "close_button_visible",
    "close_point",
    "collect_point",
    "complete_count",
    "has_hatchery_title",
    "hatched_result_visible",
    "hatchery_decision",
]

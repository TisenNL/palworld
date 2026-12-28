"""In-game 3D direction arrow drawn on a separate click-through overlay window.

Nothing is injected into the game: the player position and camera come from the read-only
reader in `player_position`, and the arrow is a transparent topmost window over the game.
"""

from __future__ import annotations

import ctypes
import math
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, Optional

from PIL import Image, ImageDraw, ImageFont

from .autoloop import _enter_per_monitor_dpi
from .game_marker_automation import WindowsGameInput
from .player_position import CameraView, PlayerView, PlayerViewReader, _position_zone

FRAME_SECONDS = 1 / 60
IDLE_SECONDS = 0.1
WINDOW_CHECK_SECONDS = 0.1
MAX_LABEL_LENGTH = 60

ARRIVED_HORIZONTAL_METERS = 4.0
ARRIVED_VERTICAL_METERS = 6.0
ARRIVED_NOTICE_SECONDS = 3.0
LEVEL_VERTICAL_METERS = 3.0
# Kept below the minimum view tilt so the arrow is never seen edge-on; the label has the rest.
MAX_ARROW_ELEVATION = 12.0
MIN_VIEW_TILT = 32.0
MAX_VIEW_TILT = 70.0

# Overlay size and position at a 1080p game window; scaled with the window height.
BASE_HEIGHT = 1080
BASE_SIZE = (320, 220)
ARROW_AREA = (156, 140)
CENTER_Y_RATIO = 0.64
SUPERSAMPLE = 3

# Arrow silhouette seen from above, as (right, forward) in arrow units, clockwise from the tip.
ARROW_OUTLINE = (
    (0.0, 1.0),
    (0.66, 0.16),
    (0.29, 0.16),
    (0.29, -0.82),
    (-0.29, -0.82),
    (-0.29, 0.16),
    (-0.66, 0.16),
)
ARROW_HALF_THICKNESS = 0.15
CAMERA_DISTANCE = 4.6
ARROW_COLOR = (62, 220, 120)
ARRIVED_COLOR = (250, 200, 70)
OUTLINE_COLOR = (10, 32, 22)
# Unit vector in view space (right, up, towards the camera).
LIGHT = (-0.35, 0.80, 0.49)

Vector = tuple[float, float, float]


@dataclass(frozen=True)
class ArrowTarget:
    game_x: float
    game_y: float
    game_z: Optional[float]
    label: str
    zone: str


@dataclass(frozen=True)
class Guidance:
    """Direction to the target relative to where the camera is looking."""

    bearing: float  # degrees; 0 = ahead, 90 = right
    elevation: float  # degrees; positive = target above the player
    distance_m: float
    vertical_m: Optional[float]
    arrived: bool


@dataclass(frozen=True)
class Face:
    points: tuple[tuple[float, float], ...]
    brightness: float


def parse_target(body: object) -> ArrowTarget:
    """Validate an HTTP payload. Raises ValueError with a user-facing message."""
    if not isinstance(body, dict):
        raise ValueError("A target object is required")

    def number(key: str) -> float:
        value = body.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{key} must be a number")
        try:
            result = float(value)
        except OverflowError:
            raise ValueError(f"{key} must be a finite number") from None
        if not math.isfinite(result):
            raise ValueError(f"{key} must be a finite number")
        return result

    x, y = number("gameX"), number("gameY")
    z = None if body.get("gameZ") is None else number("gameZ")
    zone = _position_zone(x, y)
    if zone is None:
        raise ValueError("The target is outside the known maps")
    label = " ".join(str(body.get("label") or "Target").split())[:MAX_LABEL_LENGTH]
    return ArrowTarget(x, y, z, label or "Target", zone)


def parse_stop_on_arrival(body: object) -> bool:
    value = body.get("stopOnArrival", True) if isinstance(body, dict) else None
    if not isinstance(value, bool):
        raise ValueError("stopOnArrival must be true or false")
    return value


def compute_guidance(
    position: Vector,
    camera_yaw: float,
    target: ArrowTarget,
) -> Guidance:
    dx = (target.game_x - position[0]) / 100.0
    dy = (target.game_y - position[1]) / 100.0
    vertical = None if target.game_z is None else (target.game_z - position[2]) / 100.0
    distance = math.hypot(dx, dy)
    bearing = math.degrees(math.atan2(dy, dx)) - camera_yaw
    elevation = 0.0
    if vertical is not None:
        elevation = math.degrees(math.atan2(vertical, max(distance, 0.01)))
        elevation = max(-MAX_ARROW_ELEVATION, min(MAX_ARROW_ELEVATION, elevation))
    return Guidance(
        bearing=(bearing + 180.0) % 360.0 - 180.0,
        elevation=elevation,
        distance_m=distance,
        vertical_m=vertical,
        arrived=distance <= ARRIVED_HORIZONTAL_METERS
        and (vertical is None or abs(vertical) <= ARRIVED_VERTICAL_METERS),
    )


def view_tilt(camera_pitch: float) -> float:
    """How far the arrow is seen from above.

    It follows the camera, plus the angle of sitting below the screen center. The limits keep
    the arrow from collapsing to a line when looking level or up, or to a flat icon from above.
    """
    return max(MIN_VIEW_TILT, min(MAX_VIEW_TILT, 20.0 - camera_pitch))


def _to_view(right: float, forward: float, up: float, guidance: Guidance, tilt: float) -> Vector:
    """Rotate an arrow vertex into view space: (right, up, depth away from the camera)."""
    elevation = math.radians(guidance.elevation)
    bearing = math.radians(guidance.bearing)
    pitch = math.radians(tilt)
    along = forward * math.cos(elevation) - up * math.sin(elevation)
    height = forward * math.sin(elevation) + up * math.cos(elevation)
    ahead = along * math.cos(bearing) - right * math.sin(bearing)
    side = along * math.sin(bearing) + right * math.cos(bearing)
    return (
        side,
        ahead * math.sin(pitch) + height * math.cos(pitch),
        ahead * math.cos(pitch) - height * math.sin(pitch),
    )


def _brightness(a: Vector, b: Vector, c: Vector) -> float:
    u = tuple(q - p for p, q in zip(a, b))
    v = tuple(q - p for p, q in zip(a, c))
    normal = (
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
    )
    length = math.sqrt(sum(value * value for value in normal)) or 1.0
    if normal[2] > 0:  # Visible faces always point back at the camera.
        length = -length
    x, y, z = (value / length for value in normal)
    return 0.45 + 0.6 * max(0.0, x * LIGHT[0] + y * LIGHT[1] - z * LIGHT[2])


def _signed_area(points: tuple[tuple[float, float], ...]) -> float:
    return sum(
        x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1])
    )


def arrow_faces(guidance: Guidance, tilt: float) -> list[Face]:
    """Visible arrow faces in drawing order, projected with perspective (y grows downward)."""

    def project(vertex: Vector) -> tuple[float, float]:
        scale = CAMERA_DISTANCE / (CAMERA_DISTANCE + vertex[2])
        return vertex[0] * scale, -vertex[1] * scale

    top = [_to_view(r, f, ARROW_HALF_THICKNESS, guidance, tilt) for r, f in ARROW_OUTLINE]
    bottom = [_to_view(r, f, -ARROW_HALF_THICKNESS, guidance, tilt) for r, f in ARROW_OUTLINE]
    top_2d = tuple(project(vertex) for vertex in top)
    bottom_2d = tuple(project(vertex) for vertex in bottom)

    sides: list[tuple[float, Face]] = []
    for i in range(len(top)):
        j = (i + 1) % len(top)
        points = (top_2d[i], bottom_2d[i], bottom_2d[j], top_2d[j])
        if _signed_area(points) <= 0:
            continue
        depth = (top[i][2] + top[j][2] + bottom[i][2] + bottom[j][2]) / 4
        sides.append((depth, Face(points, _brightness(top[i], bottom[i], bottom[j]))))
    sides.sort(key=lambda item: -item[0])
    faces = [face for _depth, face in sides]

    # The visible cap lies in front of every side face, so it is always drawn last.
    if _signed_area(top_2d) > 0:
        faces.append(Face(top_2d, _brightness(top[0], top[1], top[2])))
    elif _signed_area(bottom_2d) < 0:
        faces.append(Face(bottom_2d, _brightness(bottom[0], bottom[1], bottom[2])))
    return faces


def format_distance(guidance: Guidance) -> str:
    if guidance.arrived:
        return "Arrived"
    meters = guidance.distance_m
    text = f"{meters / 1000:.1f} km" if meters >= 1000 else f"{meters:.0f} m"
    vertical = guidance.vertical_m
    if vertical is not None and abs(vertical) >= LEVEL_VERTICAL_METERS:
        text += f"  ·  {'up' if vertical > 0 else 'down'} {abs(vertical):.0f} m"
    return text


class ArrowRenderer:
    """Turns guidance into an RGBA frame. Edges are antialiased by supersampling the arrow."""

    def __init__(self) -> None:
        self._fonts: dict[tuple[str, int], ImageFont.ImageFont] = {}
        self._text_key: Optional[tuple[str, str, float]] = None
        self._text_layer: Optional[Image.Image] = None

    def _font(self, name: str, size: int):
        key = (name, size)
        if key not in self._fonts:
            try:
                self._fonts[key] = ImageFont.truetype(name, size)
            except OSError:
                self._fonts[key] = ImageFont.load_default(size)
        return self._fonts[key]

    def render(self, guidance: Guidance, camera: CameraView, label: str, scale: float) -> Image.Image:
        area = tuple(round(value * scale) for value in ARROW_AREA)
        big = (area[0] * SUPERSAMPLE, area[1] * SUPERSAMPLE)
        # Transparent pixels carry the outline color so that averaging does not tint the edges.
        arrow = Image.new("RGBA", big, (*OUTLINE_COLOR, 0))
        draw = ImageDraw.Draw(arrow)
        unit = 62 * scale * SUPERSAMPLE
        center_x, center_y = big[0] / 2, big[1] / 2
        color = ARRIVED_COLOR if guidance.arrived else ARROW_COLOR
        line = max(1, round(1.6 * scale * SUPERSAMPLE))
        for face in arrow_faces(guidance, view_tilt(camera.pitch)):
            points = [(center_x + x * unit, center_y + y * unit) for x, y in face.points]
            fill = tuple(min(255, round(channel * face.brightness)) for channel in color)
            draw.polygon(points, fill=(*fill, 235))
            draw.line([*points, points[0], points[1]], fill=(*OUTLINE_COLOR, 235), width=line,
                      joint="curve")

        frame = self._text(format_distance(guidance), label, scale).copy()
        frame.paste(arrow.reduce(SUPERSAMPLE), ((frame.width - area[0]) // 2, 0))
        return frame

    def _text(self, distance: str, label: str, scale: float) -> Image.Image:
        key = (distance, label, scale)
        if self._text_layer is None or key != self._text_key:
            size = tuple(round(value * scale) for value in BASE_SIZE)
            layer = Image.new("RGBA", size, (0, 0, 0, 0))
            y = round(ARROW_AREA[1] * scale)
            self._draw_text(layer, distance, y, "segoeuib.ttf", round(20 * scale),
                            (255, 255, 255, 255))
            self._draw_text(layer, label, y + round(30 * scale), "seguisb.ttf",
                            round(16 * scale), (255, 226, 150, 255))
            self._text_key, self._text_layer = key, layer
        return self._text_layer

    def _draw_text(self, frame, text: str, y: int, font_name: str, size: int, fill) -> None:
        draw = ImageDraw.Draw(frame)
        font = self._font(font_name, size)
        stroke = max(1, round(size / 9))
        limit = frame.width - 2 * stroke
        if draw.textlength(text, font=font) > limit:
            while text and draw.textlength(f"{text}…", font=font) > limit:
                text = text[:-1]
            text = f"{text.rstrip()}…"
        draw.text((frame.width / 2, y), text, font=font, anchor="ma", fill=fill,
                  stroke_width=stroke, stroke_fill=(0, 0, 0, 210))


class _BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", wintypes.BYTE),
        ("BlendFlags", wintypes.BYTE),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", wintypes.BYTE),
    ]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _CURSORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hCursor", wintypes.HANDLE),
        ("ptScreenPos", wintypes.POINT),
    ]


def _user32():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    ]
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.UINT,
    ]
    user32.UpdateLayeredWindow.argtypes = [
        wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
        ctypes.POINTER(wintypes.SIZE), wintypes.HDC, ctypes.POINTER(wintypes.POINT),
        wintypes.DWORD, ctypes.POINTER(_BLENDFUNCTION), wintypes.DWORD,
    ]
    user32.UpdateLayeredWindow.restype = wintypes.BOOL
    user32.PeekMessageW.argtypes = [
        ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT,
    ]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user32.GetCursorInfo.argtypes = [ctypes.POINTER(_CURSORINFO)]
    return user32


class LayeredWindow:
    """Topmost per-pixel-alpha window that never takes focus or mouse input."""

    # LAYERED | TRANSPARENT | TOPMOST | TOOLWINDOW | NOACTIVATE
    EX_STYLE = 0x00080000 | 0x00000020 | 0x00000008 | 0x00000080 | 0x08000000
    WS_POPUP = 0x80000000

    def __init__(self) -> None:
        self._user32 = _user32()
        self._gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        self._gdi32.CreateCompatibleDC.restype = wintypes.HDC
        self._gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
        self._gdi32.CreateDIBSection.restype = wintypes.HBITMAP
        self._gdi32.CreateDIBSection.argtypes = [
            wintypes.HDC, ctypes.POINTER(_BITMAPINFOHEADER), wintypes.UINT,
            ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
        ]
        self._gdi32.SelectObject.restype = wintypes.HGDIOBJ
        self._gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        self._gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        self._gdi32.DeleteDC.argtypes = [wintypes.HDC]
        self._dc = None
        self._bitmap = None
        self._original_bitmap = None
        self._bits = ctypes.c_void_p()
        self._size = (0, 0)
        self._visible = False
        self._hwnd = self._user32.CreateWindowExW(
            self.EX_STYLE, "STATIC", "Palworld Checklist Arrow", self.WS_POPUP,
            0, 0, 1, 1, None, None, None, None,
        )
        if not self._hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        self._dc = self._gdi32.CreateCompatibleDC(None)
        if not self._dc:
            self.close()
            raise OSError("Could not create the arrow drawing context")

    def pump(self) -> None:
        message = wintypes.MSG()
        while self._user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
            self._user32.DispatchMessageW(ctypes.byref(message))

    def _resize(self, size: tuple[int, int]) -> None:
        if size == self._size:
            return
        header = _BITMAPINFOHEADER()
        header.biSize = ctypes.sizeof(header)
        header.biWidth, header.biHeight = size[0], -size[1]
        header.biPlanes, header.biBitCount = 1, 32
        bits = ctypes.c_void_p()
        bitmap = self._gdi32.CreateDIBSection(
            self._dc, ctypes.byref(header), 0, ctypes.byref(bits), None, 0
        )
        if not bitmap or not bits.value:
            raise OSError("Could not create the arrow bitmap")
        previous = self._gdi32.SelectObject(self._dc, bitmap)
        if self._bitmap:
            self._gdi32.DeleteObject(self._bitmap)
        else:
            self._original_bitmap = previous
        self._bitmap, self._bits, self._size = bitmap, bits, size

    def show(self, frame: Image.Image, x: int, y: int) -> None:
        self._resize(frame.size)
        data = frame.convert("RGBa").tobytes("raw", "BGRa")
        ctypes.memmove(self._bits, data, len(data))
        position, origin = wintypes.POINT(x, y), wintypes.POINT(0, 0)
        size = wintypes.SIZE(*frame.size)
        blend = _BLENDFUNCTION(0, 0, 255, 1)
        if not self._user32.UpdateLayeredWindow(
            self._hwnd, None, ctypes.byref(position), ctypes.byref(size), self._dc,
            ctypes.byref(origin), 0, ctypes.byref(blend), 2,
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        if not self._visible:
            # HWND_TOPMOST with NOSIZE | NOMOVE | NOACTIVATE | SHOWWINDOW
            self._user32.SetWindowPos(self._hwnd, wintypes.HWND(-1), 0, 0, 0, 0, 0x0053)
            self._visible = True

    def hide(self) -> None:
        if self._visible:
            self._user32.ShowWindow(self._hwnd, 0)
            self._visible = False

    def close(self) -> None:
        if self._bitmap:
            self._gdi32.SelectObject(self._dc, self._original_bitmap)
            self._gdi32.DeleteObject(self._bitmap)
            self._bitmap = None
        if self._dc:
            self._gdi32.DeleteDC(self._dc)
            self._dc = None
        if self._hwnd:
            self._user32.DestroyWindow(self._hwnd)
            self._hwnd = None


class GameScreen:
    """Where the game is on screen, and whether the player is in control of the character."""

    def __init__(self) -> None:
        self._user32 = _user32()
        self._game = WindowsGameInput()

    def playable_area(self) -> tuple[Optional[tuple[int, int, int, int]], str]:
        """Return (left, top, width, height), or None and the reason to hide the arrow."""
        hwnd = self._user32.GetForegroundWindow()
        if not hwnd or not self._game._is_game_window(hwnd, self._game._window_title(hwnd)):
            return None, "Hidden while Palworld is not in focus"
        cursor = _CURSORINFO()
        cursor.cbSize = ctypes.sizeof(cursor)
        # Palworld shows the mouse cursor only in menus, the map and the inventory.
        if self._user32.GetCursorInfo(ctypes.byref(cursor)) and cursor.flags & 1:
            return None, "Hidden while a game menu is open"
        rect, origin = wintypes.RECT(), wintypes.POINT(0, 0)
        if (
            not self._user32.GetClientRect(hwnd, ctypes.byref(rect))
            or not self._user32.ClientToScreen(hwnd, ctypes.byref(origin))
            or rect.right < 320
            or rect.bottom < 240
        ):
            return None, "Hidden while Palworld is minimized"
        return (origin.x, origin.y, rect.right, rect.bottom), ""


def _idle_state() -> dict:
    return {
        "active": False,
        "status": "idle",
        "target": None,
        "distanceMeters": None,
        "message": "",
        "error": "",
    }


class DirectionArrow:
    """Owns the overlay thread. `start` replaces the target when the arrow is already running."""

    def __init__(
        self,
        reader_factory: Callable[[], PlayerViewReader] = PlayerViewReader,
        window_factory: Callable[[], LayeredWindow] = LayeredWindow,
        screen_factory: Callable[[], GameScreen] = GameScreen,
    ) -> None:
        self._reader_factory = reader_factory
        self._window_factory = window_factory
        self._screen_factory = screen_factory
        self._lock = threading.Lock()
        self._stop: Optional[threading.Event] = None
        self._target: Optional[ArrowTarget] = None
        self._stop_on_arrival = True
        self._state = _idle_state()

    def start(self, target: ArrowTarget, stop_on_arrival: bool = True) -> None:
        with self._lock:
            self._target = target
            self._stop_on_arrival = stop_on_arrival
            self._state = {
                **_idle_state(),
                "active": True,
                "status": "waiting",
                "target": {
                    "gameX": target.game_x,
                    "gameY": target.game_y,
                    "gameZ": target.game_z,
                    "label": target.label,
                },
                "message": "Starting the direction arrow",
            }
            if self._stop is not None:
                return
            stop = self._stop = threading.Event()
            threading.Thread(
                target=self._run, args=(stop,), name="direction-arrow", daemon=True
            ).start()

    def set_stop_on_arrival(self, enabled: bool) -> None:
        with self._lock:
            self._stop_on_arrival = enabled

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()

    def _stop_locked(self) -> None:
        if self._stop is not None:
            self._stop.set()
            self._stop = None
        self._target = None
        self._state = _idle_state()

    def _finish(self, stop: threading.Event, target: ArrowTarget) -> None:
        with self._lock:
            # The user may have picked another target or unticked the option meanwhile.
            if self._stop is stop and self._target is target and self._stop_on_arrival:
                self._stop_locked()

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._state)

    def _update(self, stop: threading.Event, target: ArrowTarget, **values) -> None:
        with self._lock:
            # A stopped thread or an old target must not overwrite the current state.
            if self._stop is stop and self._target is target:
                self._state.update(values)

    def _run(self, stop: threading.Event) -> None:
        window = None
        reader = None
        try:
            _enter_per_monitor_dpi()
            reader = self._reader_factory()
            screen = self._screen_factory()
            window = self._window_factory()
            self._loop(stop, reader, screen, window)
        except Exception as exc:
            print(f"Direction arrow stopped: {exc}", flush=True)
            with self._lock:
                if self._stop is stop:
                    self._stop = None
                    self._target = None
                    self._state = {**_idle_state(), "status": "error", "error": str(exc)}
        finally:
            if window is not None:
                window.close()
            if reader is not None:
                reader.close()

    def _loop(self, stop: threading.Event, reader, screen, window) -> None:
        renderer = ArrowRenderer()
        area = None
        reason = ""
        next_check = -math.inf
        last_frame = None
        arrival: Optional[tuple[ArrowTarget, float]] = None
        while not stop.is_set():
            started = time.perf_counter()
            window.pump()
            with self._lock:
                target = self._target
                stop_on_arrival = self._stop_on_arrival
            if target is None:
                return
            if arrival is not None:
                if not stop_on_arrival or arrival[0] is not target:
                    arrival = None
                elif started - arrival[1] >= ARRIVED_NOTICE_SECONDS:
                    self._finish(stop, target)
                    arrival = None
                    continue
            if started >= next_check:
                area, reason = screen.playable_area()
                next_check = started + WINDOW_CHECK_SECONDS

            view: Optional[PlayerView] = reader.read() if area is not None else None
            if area is None:
                status, message = "hidden", reason
            elif view is None:
                status, message = "waiting", reader.error
            elif _position_zone(view.position[0], view.position[1]) != target.zone:
                status, message = "wrong_zone", "The target is on the other map"
            else:
                status, message = "guiding", ""
            if status != "guiding" or view is None or area is None:
                window.hide()
                last_frame = None
                self._update(stop, target, status=status, message=message, distanceMeters=None)
                stop.wait(IDLE_SECONDS)
                continue

            guidance = compute_guidance(view.position, view.camera.yaw, target)
            if guidance.arrived and stop_on_arrival and arrival is None:
                arrival = (target, started)
            frame_key = (
                area,
                target,
                round(guidance.bearing, 1),
                round(guidance.elevation, 1),
                round(view_tilt(view.camera.pitch), 1),
                format_distance(guidance),
            )
            if frame_key != last_frame:
                left, top, width, height = area
                scale = max(0.6, min(2.5, height / BASE_HEIGHT))
                frame = renderer.render(guidance, view.camera, target.label, scale)
                window.show(
                    frame,
                    left + (width - frame.width) // 2,
                    top + round(height * CENTER_Y_RATIO) - frame.height // 2,
                )
                last_frame = frame_key
            self._update(
                stop,
                target,
                status=status,
                message="Arrived" if guidance.arrived else "",
                distanceMeters=round(guidance.distance_m, 1),
            )
            stop.wait(max(0.001, FRAME_SECONDS - (time.perf_counter() - started)))

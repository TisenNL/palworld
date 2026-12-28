from __future__ import annotations

import struct
import threading
import time
import unittest
from unittest import mock

from server.direction_arrow import (
    ArrowRenderer,
    ArrowTarget,
    DirectionArrow,
    arrow_faces,
    compute_guidance,
    format_distance,
    parse_stop_on_arrival,
    parse_target,
    view_tilt,
)
from server.player_position import (
    CAMERA_POV_FOV_OFFSET,
    CAMERA_POV_OFFSET,
    CAMERA_POV_READ_SIZE,
    CAMERA_POV_ROTATION_OFFSET,
    PLAYER_CONTROLLER_CAMERA_MANAGER_OFFSET,
    CameraView,
    PlayerView,
    PlayerViewReader,
    _read_camera_from_memory,
)


def target(x: float, y: float, z: float | None = 0.0, zone: str = "palpagos") -> ArrowTarget:
    return ArrowTarget(x, y, z, "Chest", zone)


class GuidanceTest(unittest.TestCase):
    def test_bearing_is_relative_to_the_camera_in_unreal_axes(self):
        # Unreal: yaw 0 looks at +X and yaw grows clockwise towards +Y.
        cases = (
            ((10_000, 0), 0, 0),
            ((0, 10_000), 0, 90),
            ((0, -10_000), 0, -90),
            ((0, 10_000), 90, 0),
            ((10_000, 0), 90, -90),
            ((-10_000, 1), -179, -1),
        )
        for (x, y), yaw, expected in cases:
            with self.subTest(x=x, y=y, yaw=yaw):
                self.assertAlmostEqual(
                    expected, compute_guidance((0, 0, 0), yaw, target(x, y)).bearing, delta=0.1
                )

    def test_distance_text_includes_height_only_when_it_matters(self):
        def text(x, z):
            return format_distance(compute_guidance((0, 0, 0), 0, target(x, 0, z)))

        self.assertEqual("45 m", text(4_500, 100))
        self.assertEqual("45 m", text(4_500, None))
        self.assertEqual("45 m  ·  down 16 m", text(4_500, -1_600))
        self.assertEqual("1.5 km  ·  up 20 m", text(150_000, 2_000))

    def test_arrival_requires_being_close_in_height_too(self):
        self.assertTrue(compute_guidance((0, 0, 0), 0, target(200, 0, 100)).arrived)
        self.assertTrue(compute_guidance((0, 0, 0), 0, target(200, 0, None)).arrived)
        self.assertFalse(compute_guidance((0, 0, 0), 0, target(200, 0, 5_000)).arrived)


class ArrowGeometryTest(unittest.TestCase):
    def test_tip_points_to_the_target_side_of_the_screen(self):
        for (x, y), axis, sign in (
            ((10_000, 0), 1, -1),
            ((-10_000, 0), 1, 1),
            ((0, 10_000), 0, 1),
            ((0, -10_000), 0, -1),
        ):
            with self.subTest(x=x, y=y):
                guidance = compute_guidance((0, 0, 0), 0, target(x, y))
                tip = arrow_faces(guidance, view_tilt(-10))[-1].points[0]
                self.assertGreater(tip[axis] * sign, 0.4)

    def test_arrow_always_shows_its_top_and_some_thickness(self):
        for pitch in (-89, -30, 0, 45, 89):
            for bearing_y in (-10_000, 0, 10_000):
                for z in (-90_000, 0, 90_000):
                    with self.subTest(pitch=pitch, y=bearing_y, z=z):
                        guidance = compute_guidance((0, 0, 0), 0, target(5_000, bearing_y, z))
                        faces = arrow_faces(guidance, view_tilt(pitch))
                        self.assertEqual(7, len(faces[-1].points))
                        self.assertGreater(len(faces), 1)

    def test_renders_a_transparent_frame_scaled_to_the_game(self):
        guidance = compute_guidance((0, 0, 0), 0, target(10_000, 0))
        frame = ArrowRenderer().render(guidance, CameraView(-10, 0, 90), "x" * 60, 1.5)
        self.assertEqual((480, 330), frame.size)
        self.assertEqual(0, frame.getpixel((0, 0))[3])
        self.assertGreater(frame.getpixel((240, 105))[3], 200)


class ParseTargetTest(unittest.TestCase):
    def test_accepts_targets_with_and_without_height(self):
        self.assertEqual(
            ArrowTarget(100.0, 200.0, None, "Pal spawn", "palpagos"),
            parse_target({"gameX": 100, "gameY": 200, "gameZ": None, "label": " Pal\nspawn "}),
        )
        self.assertEqual("world-tree", parse_target({"gameX": 500_000, "gameY": -600_000}).zone)

    def test_rejects_invalid_targets(self):
        for body in (
            None,
            [],
            {},
            {"gameX": "1", "gameY": 2},
            {"gameX": True, "gameY": 2},
            {"gameX": float("nan"), "gameY": 2},
            {"gameX": 10**400, "gameY": 2},
            {"gameX": 9_000_000, "gameY": 0},
            {"gameX": 0, "gameY": 0, "gameZ": float("inf")},
        ):
            with self.subTest(body=str(body)[:40]), self.assertRaises(ValueError):
                parse_target(body)


    def test_stop_on_arrival_defaults_to_on_and_must_be_boolean(self):
        self.assertTrue(parse_stop_on_arrival({}))
        self.assertFalse(parse_stop_on_arrival({"stopOnArrival": False}))
        for body in (None, {"stopOnArrival": "false"}, {"stopOnArrival": None}):
            with self.subTest(body=body), self.assertRaises(ValueError):
                parse_stop_on_arrival(body)


class CameraReaderTest(unittest.TestCase):
    CONTROLLER = 0x10000
    MANAGER = 0x20000

    def read(self, pitch: float, yaw: float, fov: float):
        raw = bytearray(CAMERA_POV_READ_SIZE)
        struct.pack_into("<ddd", raw, CAMERA_POV_ROTATION_OFFSET, pitch, yaw, 0.0)
        struct.pack_into("<f", raw, CAMERA_POV_FOV_OFFSET, fov)
        memory = {
            self.CONTROLLER + PLAYER_CONTROLLER_CAMERA_MANAGER_OFFSET: struct.pack(
                "<Q", self.MANAGER
            ),
            self.MANAGER + CAMERA_POV_OFFSET: bytes(raw),
        }
        return _read_camera_from_memory(self.CONTROLLER, lambda address, _size: memory.get(address))

    def test_reads_and_normalizes_the_camera(self):
        self.assertEqual(CameraView(-20.0, 45.0, 90.0), self.read(340.0, 45.0, 90.0))

    def test_rejects_implausible_values(self):
        self.assertIsNone(self.read(float("nan"), 0, 90))
        self.assertIsNone(self.read(0, 1e9, 90))
        self.assertIsNone(self.read(0, 0, 0))
        self.assertIsNone(_read_camera_from_memory(self.CONTROLLER, lambda *_args: None))


class PlayerViewReaderTest(unittest.TestCase):
    def test_reopens_after_the_game_closes_and_throttles_retries(self):
        class DeadSession:
            world_global = 0x10000
            closed = 0

            def read_memory(self, _address, _size):
                return None

            def close(self):
                self.closed += 1

        now = [0.0]
        session = DeadSession()
        results = [(session, None), (None, {"error": "Palworld is not running"})]
        opened = []

        def open_session():
            opened.append(now[0])
            return results[min(len(opened), 2) - 1]

        reader = PlayerViewReader(open_session, lambda: now[0])
        for now[0] in (0.0, 1.0, 2.5):
            self.assertIsNone(reader.read())
        self.assertEqual(1, session.closed)
        for now[0] in (2.6, 2.7, 3.0):
            self.assertIsNone(reader.read())
        self.assertEqual([0.0, 2.6], opened)
        self.assertEqual("Palworld is not running", reader.error)


class FakeReader:
    error = ""

    def __init__(self):
        self.closed = False

    def read(self):
        return PlayerView((0.0, 0.0, 0.0), CameraView(-10.0, 0.0, 90.0))

    def close(self):
        self.closed = True


class FakeScreen:
    area = (0, 0, 1920, 1080)
    reason = "Hidden while a game menu is open"

    def playable_area(self):
        return self.area, "" if self.area else self.reason


class FakeWindow:
    def __init__(self):
        self.shown = 0
        self.visible = False
        self.closed = threading.Event()

    def pump(self):
        pass

    def show(self, _frame, _x, _y):
        self.shown += 1
        self.visible = True

    def hide(self):
        self.visible = False

    def close(self):
        self.closed.set()


class DirectionArrowTest(unittest.TestCase):
    def setUp(self):
        self.reader, self.screen, self.window = FakeReader(), FakeScreen(), FakeWindow()
        self.arrow = DirectionArrow(lambda: self.reader, lambda: self.window, lambda: self.screen)
        self.addCleanup(self.arrow.stop)

    def wait_status(self, status: str) -> dict:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            state = self.arrow.snapshot()
            if state["status"] == status:
                return state
            time.sleep(0.01)
        self.fail(f"status {status} not reached: {self.arrow.snapshot()}")

    def test_guides_replaces_the_target_and_releases_everything_on_stop(self):
        self.arrow.start(target(10_000, 0))
        self.assertEqual(100.0, self.wait_status("guiding")["distanceMeters"])
        self.assertTrue(self.window.visible)

        self.arrow.start(target(20_000, 0))
        self.assertEqual(200.0, self.wait_status("guiding")["distanceMeters"])

        self.arrow.stop()
        self.assertEqual("idle", self.arrow.snapshot()["status"])
        self.assertTrue(self.window.closed.wait(5))
        self.assertFalse(self.arrow.snapshot()["active"])

    @mock.patch("server.direction_arrow.ARRIVED_NOTICE_SECONDS", 0.2)
    def test_turns_itself_off_shortly_after_arriving(self):
        self.arrow.start(target(200, 0))
        self.assertEqual("Arrived", self.wait_status("guiding")["message"])
        self.wait_status("idle")
        self.assertTrue(self.window.closed.wait(5))

        self.window.closed.clear()
        self.arrow.start(target(10_000, 0))
        self.wait_status("guiding")

    @mock.patch("server.direction_arrow.ARRIVED_NOTICE_SECONDS", 0.05)
    def test_stays_on_after_arriving_until_the_option_is_enabled(self):
        self.arrow.start(target(200, 0), stop_on_arrival=False)
        self.wait_status("guiding")
        time.sleep(0.2)
        self.assertEqual("guiding", self.arrow.snapshot()["status"])

        self.arrow.set_stop_on_arrival(True)
        self.wait_status("idle")

    def test_does_not_redraw_while_nothing_changes(self):
        self.arrow.start(target(10_000, 0))
        self.wait_status("guiding")
        time.sleep(0.15)
        self.assertEqual(1, self.window.shown)

    def test_hides_in_menus_and_on_the_other_map(self):
        self.screen.area = None
        self.arrow.start(target(10_000, 0))
        self.assertEqual(FakeScreen.reason, self.wait_status("hidden")["message"])
        self.assertFalse(self.window.visible)

        self.screen.area = FakeScreen.area
        self.arrow.start(target(500_000, -600_000, zone="world-tree"))
        self.assertTrue(self.wait_status("wrong_zone")["active"])
        self.assertFalse(self.window.visible)

    def test_reports_failures_and_can_start_again(self):
        def broken():
            raise OSError("no window")

        arrow = DirectionArrow(lambda: self.reader, broken, lambda: self.screen)
        self.arrow, original = arrow, self.arrow
        arrow.start(target(10_000, 0))
        state = self.wait_status("error")
        self.assertEqual((False, "no window"), (state["active"], state["error"]))
        arrow._window_factory = lambda: self.window
        arrow.start(target(10_000, 0))
        self.wait_status("guiding")
        arrow.stop()
        self.arrow = original


if __name__ == "__main__":
    unittest.main()

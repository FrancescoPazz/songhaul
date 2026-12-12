"""The app's logic, on a fake page: loading, selecting, the download's events, history and settings files.

Flet isn't installed by the test job on GitHub (requirements.txt only), so there these tests are skipped.
"""

import asyncio
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HAS_FLET = importlib.util.find_spec("flet") is not None
gui = None
_tmp = None


def setUpModule():
    global gui, _tmp
    if not HAS_FLET:
        return
    _tmp = tempfile.TemporaryDirectory()
    # Data in a throwaway folder; a/b so that the pre-rename folder looked up two levels up doesn't exist either.
    with mock.patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": str(Path(_tmp.name) / "a" / "b" / "data")}):
        from songhaul import gui as module
    gui = module


def tearDownModule():
    if _tmp:
        _tmp.cleanup()


def track(index, vid, problem=None, title=None):
    return {"index": index, "id": vid, "title": title or f"Song {vid}", "duration": 61, "problem": problem,
            "thumbnail": None}


PLAYLIST = {"url": "https://www.youtube.com/playlist?list=PLx", "title": "Mix", "is_playlist": True,
            "tracks": [track(1, "a"), track(2, "b", problem="drm"), track(3, "c"), track(4, "d")]}


@unittest.skipUnless(HAS_FLET, "Flet not installed")
class GuiCase(unittest.TestCase):
    mobile = False

    def setUp(self):
        for name in ("settings.json", "history.json", "cookies.txt"):
            (gui.DATA / name).unlink(missing_ok=True)
        self.music = tempfile.TemporaryDirectory()
        self.addCleanup(self.music.cleanup)
        gui.save_json("settings.json", {"folder": self.music.name})
        self.page = mock.MagicMock()
        self.page.platform.is_mobile.return_value = self.mobile
        self.page.route = "/"
        self.page.controls = []
        self.app = gui.App(self.page)
        self.page.reset_mock()  # the startup link and the update check aren't what these tests look at
        quiet = mock.patch("builtins.print")  # the diagnostics the app prints for logcat
        quiet.start()
        self.addCleanup(quiet.stop)

    def load(self, playlist=PLAYLIST):
        with mock.patch.object(gui.core, "list_playlist", return_value=json.loads(json.dumps(playlist))):
            self.app.load_worker(playlist["url"])


class Files(GuiCase):
    def test_json_round_trip_and_format(self):
        gui.save_json("history.json", [{"title": "Città"}])
        self.assertEqual((gui.DATA / "history.json").read_text(encoding="utf-8"), '[\n {\n  "title": "Città"\n }\n]')
        self.assertEqual(gui.load_json("history.json", None), [{"title": "Città"}])
        self.assertFalse((gui.DATA / "history.json.tmp").exists())

    def test_json_tolerates_bom_and_falls_back(self):
        (gui.DATA / "history.json").write_text('﻿[1]', encoding="utf-8")
        self.assertEqual(gui.load_json("history.json", []), [1])
        (gui.DATA / "history.json").write_text('{oops', encoding="utf-8")
        self.assertEqual(gui.load_json("history.json", "default"), "default")
        self.assertEqual(gui.load_json("missing.json", []), [])

    def test_settings_saved_with_every_default(self):
        self.app.set_setting("covers", False)
        saved = json.loads((gui.DATA / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, gui.DEFAULTS | {"folder": self.music.name, "covers": False})

    def test_duration_text(self):
        cases = {None: "", 0: "", 59: "0:59", 61.7: "1:01", 3600: "1:00:00", 3725: "1:02:05"}
        for seconds, text in cases.items():
            self.assertEqual(gui.duration_text(seconds), text)

    def test_theme_mode(self):
        for value, mode in (("light", gui.ft.ThemeMode.LIGHT), ("dark", gui.ft.ThemeMode.DARK),
                            ("system", gui.ft.ThemeMode.SYSTEM)):
            self.app.settings["theme"] = value
            self.app.apply_theme()
            self.assertEqual(self.page.theme_mode, mode)


class Loading(GuiCase):
    def test_loaded_playlist(self):
        self.app.percent = {"old": 50}
        self.load()
        self.assertEqual(self.app.selected, {"a", "c", "d"})
        self.assertEqual(self.app.status, {"b": ("skipped", "drm", "")})
        self.assertEqual(self.app.percent, {})
        self.assertFalse(self.app.loading)
        self.assertEqual(self.app.output_dir(), Path(self.music.name) / "Mix")

    def test_archived_tracks_are_already_there(self):
        out = Path(self.music.name) / "Mix"
        out.mkdir()
        (out / ".ytmpd-archive.txt").write_text("youtube c\nsoundcloud d\n", encoding="utf-8")
        self.load()
        self.assertEqual(self.app.status["c"], "already")
        self.assertNotIn("d", self.app.status)  # another platform's id
        self.assertEqual(self.app.selected, {"a", "d"})

    def test_mark_archived_keeps_this_sessions_done_and_forgets_stale(self):
        self.load()
        self.app.status.update({"a": "done", "d": "already"})
        out = Path(self.music.name) / "Mix"
        out.mkdir()
        (out / ".ytmpd-archive.txt").write_text("youtube a\nyoutube c\n", encoding="utf-8")
        self.app.mark_archived()
        self.assertEqual(self.app.status, {"a": "done", "b": ("skipped", "drm", ""), "c": "already"})
        self.assertNotIn("c", self.app.selected)

    def test_failure(self):
        with mock.patch.object(gui.core, "list_playlist", side_effect=Exception("ERROR: Private video")):
            self.app.load_worker("https://www.youtube.com/watch?v=x")
        self.assertIsNone(self.app.playlist)
        self.assertEqual(self.app.last_line, self.app.t("load_failed", reason=self.app.t("reason_private")))
        self.assertEqual(self.app.errors, ["ERROR: Private video"])

    def test_sync_with_nothing_new(self):
        out = Path(self.music.name) / "Mix"
        out.mkdir()
        (out / ".ytmpd-archive.txt").write_text("youtube a\nyoutube c\nyoutube d\n", encoding="utf-8")
        self.app.auto_start = True
        self.load()
        self.assertEqual(self.app.last_line, self.app.t("sync_nothing"))
        self.assertFalse(self.app.auto_start)
        self.page.run_task.assert_not_called()

    def test_sync_starts_the_download(self):
        self.app.auto_start = True
        self.load()
        self.page.run_task.assert_called_once_with(self.app.start, None)

    def test_load_ignored_while_busy(self):
        self.app.url, self.app.loading = "https://www.youtube.com/watch?v=x", True
        self.app.load()
        self.page.run_thread.assert_not_called()

    def test_open_link(self):
        self.app.tab = 2
        self.app.open_link("https://www.youtube.com/watch?v=x")
        self.assertEqual((self.app.tab, self.app.url, self.app.loading), (0, "https://www.youtube.com/watch?v=x", True))
        self.page.run_thread.assert_called_with(self.app.load_worker, "https://www.youtube.com/watch?v=x")


def texts(control):
    """Every text shown in a control tree."""
    if isinstance(control, (list, tuple)):
        return [t for c in control for t in texts(c)]
    if not isinstance(control, gui.ft.BaseControl):
        return []
    found = [control.value] if isinstance(control, gui.ft.Text) else []
    for name in ("content", "controls", "actions", "title"):
        found += texts(getattr(control, name, None))
    return found


class Selecting(GuiCase):
    def test_count_follows_the_checkboxes(self):
        self.load()
        self.app.toggle("a", False)
        self.assertIn(self.app.t("tracks_count", n=4, selected=2), texts(self.page.controls))
        self.app.toggle("a", True)
        self.assertIn(self.app.t("tracks_count", n=4, selected=3), texts(self.page.controls))

    def test_all_none_and_toggle(self):
        self.load()
        self.app.status["d"] = "already"
        self.app.select(False)
        self.assertEqual(self.app.selected, set())
        self.app.select(True)
        self.assertEqual(self.app.selected, {"a", "c"})  # not the one with a problem, nor the one already there
        self.app.toggle("a", False)
        self.app.toggle("b", True)
        self.assertEqual(self.app.selected, {"b", "c"})


class Downloading(GuiCase):
    def setUp(self):
        super().setUp()
        self.load()
        self.clock = mock.patch.object(gui.time, "monotonic", return_value=100.0)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)

    def begin(self, ids):
        self.app.selected = set(ids)
        self.app.begin([t for t in self.app.playlist["tracks"] if t["id"] in ids])

    def test_items_only_when_some_new_tracks_are_left_out(self):
        self.begin({"a", "c", "d", "b"})
        self.assertIsNone(self.page.run_thread.call_args.args[1])
        self.app.cancel = None
        self.begin({"a", "d"})
        self.assertEqual(self.page.run_thread.call_args.args[1:], ("1,4", "mp3"))
        self.assertEqual(self.app.run["total"], 2)
        self.assertEqual(self.app.run["titles"], {"a": "Song a", "d": "Song d"})
        self.assertNotIn("b", self.app.status)  # its earlier problem is cleared only if chosen
        self.assertTrue(self.app.downloading)

    def test_items_skip_archived_tracks_in_the_count(self):
        self.app.status["d"] = "already"
        self.begin({"a", "b", "c"})
        self.assertIsNone(self.page.run_thread.call_args.args[1])

    def test_events(self):
        self.begin({"a", "c", "d"})
        app, run = self.app, self.app.run
        app.on_event({"type": "track_started", "id": "a", "index": 1, "title": "Song a"})
        self.assertEqual((run["n"], app.status["a"], app.percent["a"]), (1, "downloading", 0))
        self.assertEqual(app.progress_text.value, app.t("progress", n=1, total=3, title="Song a"))
        self.assertIsInstance(app.rows["a"].content, gui.ft.ProgressRing)

        self.now.return_value = 100.1  # within 0.2 s of the last redraw: remembered, not drawn
        app.on_event({"type": "progress", "id": "a", "index": 1, "percent": 50.0, "speed": None, "eta": None})
        self.assertEqual(app.percent["a"], 50.0)
        self.assertEqual(app.progress_bar.value, 0)
        self.now.return_value = 100.4
        app.on_event({"type": "progress", "id": "a", "index": 1, "percent": 60.0, "speed": None, "eta": None})
        self.assertAlmostEqual(app.progress_bar.value, 0.6 / 3)
        self.assertAlmostEqual(app.rows["a"].content.value, 0.6)

        app.on_event({"type": "progress", "id": "a", "index": 1, "percent": None, "speed": None, "eta": None})
        self.assertEqual(app.percent["a"], 0)
        app.on_event({"type": "track_done", "id": "a", "index": 1, "title": "Song a", "path": "x.mp3"})
        self.assertEqual((run["done"], app.status["a"]), (1, "done"))
        self.assertAlmostEqual(app.progress_bar.value, 1 / 3)
        self.assertIsInstance(app.rows["a"].content, gui.ft.Icon)

        # A 403 skips the track, the retry starts it again: counted once, the failure forgotten.
        app.on_event({"type": "track_started", "id": "c", "index": 3, "title": "Song c"})
        app.on_event({"type": "track_skipped", "id": "c", "title": "Song c", "reason": "HTTP Error 403",
                      "kind": "forbidden"})
        self.assertEqual(run["skipped"], {"c": {"title": "Song c", "kind": "forbidden"}})
        self.assertEqual(app.status["c"], ("skipped", "forbidden", "HTTP Error 403"))
        app.on_event({"type": "track_started", "id": "c", "index": 3, "title": "Song c"})
        self.assertEqual((run["n"], run["skipped"]), (2, {}))

        # Skipped before it started (e.g. private): counted, and the title comes from the list.
        app.on_event({"type": "track_skipped", "id": "d", "title": None, "reason": "Private video", "kind": "private"})
        self.assertEqual((run["n"], run["skipped"]["d"]), (3, {"title": "Song d", "kind": "private"}))
        self.assertEqual(app.errors, ["HTTP Error 403", "Private video"])
        self.assertAlmostEqual(app.progress_bar.value, 2 / 3)  # c is downloading again at 0%

        # Without an id the error belongs to the current track; warnings and the rest draw nothing.
        app.on_event({"type": "track_skipped", "id": None, "title": None, "reason": "boom", "kind": "other"})
        self.assertEqual(run["skipped"]["c"], {"title": "Song c", "kind": "other"})
        drawn = self.page.update.call_count
        app.on_event({"type": "warning", "message": "careful"})
        app.on_event({"type": "finished", "done": 1, "skipped": 2, "cancelled": False})
        self.assertEqual(self.page.update.call_count, drawn)

    def fake_download(self, events, result=None, error=None):
        def download(url, out, fmt, bitrate, browser, items, **kwargs):
            self.kwargs = kwargs | {"out": out, "fmt": fmt, "bitrate": bitrate, "browser": browser, "items": items}
            for e in events:
                kwargs["on_event"](e)
            if error:
                raise error
            return result
        return mock.patch.object(gui.core, "download", side_effect=download)

    def test_finished_run_goes_to_history(self):
        self.begin({"a", "c"})
        events = [{"type": "track_started", "id": "a", "index": 1, "title": "Song a"},
                  {"type": "track_done", "id": "a", "index": 1, "title": "Song a", "path": "x"},
                  {"type": "track_skipped", "id": "c", "title": None, "reason": "Private video", "kind": "private"}]
        with self.fake_download(events, {"type": "finished", "done": 1, "skipped": 1, "cancelled": False}), \
                mock.patch.object(gui, "datetime") as clock:
            clock.now.return_value.isoformat.return_value = "2026-12-12T10:30"
            self.app.download_worker(None, "mp3")
        out = str(Path(self.music.name) / "Mix")
        self.assertEqual(self.kwargs["out"], out)
        self.assertEqual(self.kwargs["archive"], str(Path(out) / ".ytmpd-archive.txt"))
        self.assertEqual((self.kwargs["covers"], self.kwargs["clean_titles"], self.kwargs["temp_dir"]),
                         (True, False, None))
        entry = {"url": PLAYLIST["url"], "title": "Mix", "folder": out, "when": "2026-12-12T10:30", "format": "mp3",
                 "done": 1, "skipped": [{"title": "Song c", "kind": "private"}]}
        self.assertEqual(self.app.history, [entry])
        self.assertEqual(gui.load_json("history.json", None), [entry])
        self.assertEqual(self.app.last_line, self.app.t("finished", done=1, skipped=1))
        self.assertFalse(self.app.downloading)

    def test_cancelled_and_failed_runs(self):
        self.begin({"a"})
        with self.fake_download([], {"type": "finished", "done": 0, "skipped": 0, "cancelled": True}):
            self.app.download_worker(None, "mp3")
        self.assertEqual(self.app.last_line, self.app.t("cancelled", done=0, skipped=0))
        self.begin({"a"})
        with self.fake_download([], error=Exception("unable to download webpage")):
            self.app.download_worker(None, "mp3")
        self.assertEqual(self.app.last_line, self.app.t("download_failed", reason=self.app.t("reason_network")))
        self.assertEqual(len(self.app.history), 2)

    def test_history_is_capped(self):
        self.app.history = [{"n": i} for i in range(gui.HISTORY_LIMIT)]
        self.begin({"a"})
        with self.fake_download([], {"type": "finished", "done": 0, "skipped": 0, "cancelled": False}):
            self.app.download_worker(None, "m4a")
        self.assertEqual(len(self.app.history), gui.HISTORY_LIMIT)
        self.assertEqual((self.app.history[0]["format"], self.app.history[-1]), ("m4a", {"n": gui.HISTORY_LIMIT - 2}))

    def spin(self, less_motion=False, steps=3):
        """Runs the record's loop for a few turns, then ends the download; returns the angle it reached."""
        features = mock.AsyncMock(return_value=mock.Mock(disable_animations=less_motion))
        self.app.semantics = mock.Mock(get_accessibility_features=features)

        async def run():
            task = asyncio.ensure_future(self.app.spin())
            for _ in range(steps):
                await asyncio.sleep(0)
            self.app.cancel = None
            await asyncio.wait_for(task, 1)

        with mock.patch.dict(gui.theme.MOTION, spin_ms=0):
            asyncio.run(run())
        return self.app.angle

    def test_record_turns_while_its_download_runs(self):
        self.begin({"a"})
        self.assertGreater(self.spin(), 0)  # and the loop ended with the download
        self.page.update.assert_called_with(self.app.disc)

    def test_record_stays_still_with_less_motion(self):
        self.begin({"a"})
        self.assertEqual(self.spin(less_motion=True), 0)


class Mobile(GuiCase):
    mobile = True

    def test_android_layout(self):
        self.assertEqual((self.app.settings["format"], self.app.settings["folder"]), ("m4a", str(gui.ANDROID_MUSIC)))
        self.load()
        archive = self.app.archive()
        self.assertEqual(archive.parent, gui.DATA / "archives")
        self.assertRegex(archive.name, r"^[0-9a-f]{16}\.txt$")


class Views(GuiCase):
    """Every screen draws, in every state, on the desktop and on a phone."""

    def draw_everything(self):
        for tab in (0, 1, 2):
            self.app.tab = tab
            self.app.render()
        self.load()
        self.app.status.update({"c": "done", "d": "already", "a": ("skipped", "private", "why")})
        self.app.history = [{"url": PLAYLIST["url"], "title": "Mix", "folder": "/nowhere", "when": "2026-12-12T10:30",
                             "format": "mp3", "done": 1, "skipped": [{"title": f"t{i}", "kind": "private"}
                                                                      for i in range(7)]},
                            {"url": "https://www.youtube.com/watch?v=x", "title": None, "folder": "/", "format": "m4a",
                             "when": "2026-12-12T10:31", "done": 0, "skipped": []}]
        self.app.update = {"tag": "v9.9.9", "url": "https://example.invalid"}
        self.app.loading = True
        self.app.tab = 0
        self.app.render()
        self.app.loading = False
        self.begin_and_draw()

    def begin_and_draw(self):
        self.app.begin([self.app.playlist["tracks"][0]])
        self.app.on_event({"type": "track_started", "id": "a", "index": 1, "title": "Song a"})
        for tab in (0, 1, 2, 0):
            self.app.tab = tab
            self.app.render()
        self.app.cancel.set()
        self.app.render()

    def test_desktop(self):
        self.draw_everything()

    def test_phone(self):
        self.page.platform.is_mobile.return_value = True
        self.app = gui.App(self.page)
        self.draw_everything()


if __name__ == "__main__":
    unittest.main()

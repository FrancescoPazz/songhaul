"""GUI for desktop and Android (Flet): Download, History and Settings. songhaul.core does the work in a thread."""

import asyncio
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import flet as ft
import yt_dlp
from yt_dlp.utils import sanitize_filename

from . import __version__, core, paths, sources, theme, update
from .i18n import STRINGS, resolve_language
from .sources.youtube import link_from_route

REPO = f"https://github.com/{update.REPO}"
PACKAGED_DATA = os.getenv("FLET_APP_STORAGE_DATA")
DATA = Path(PACKAGED_DATA or Path.home() / ".songhaul")
paths.migrate(paths.old_data(DATA, packaged=bool(PACKAGED_DATA)), DATA)
DEFAULTS = {
    "folder": str(paths.music_folder(Path.home() / "Music")),
    "format": "mp3",
    "bitrate": "192",
    "browser": "none",
    "language": "auto",
    "theme": "system",
    "covers": True,
    "clean_titles": False,
    "artist_names": False,
    "allowed_only": False,
}
HISTORY_LIMIT = 100
COOKIES = DATA / "cookies.txt"
# Android (see DEVLOG, phase 2): only M4A (no FFmpeg), files end up in the shared Music folder, while partial files
# and the archive stay in app storage because Music/ refuses anything that isn't audio.
ANDROID_MUSIC = paths.music_folder(Path("/storage/emulated/0/Music"))
ANDROID_PARTIAL = DATA / "partial"
NAV = (
    (ft.Icons.DOWNLOAD_OUTLINED, ft.Icons.DOWNLOAD_ROUNDED, "nav_download"),
    (ft.Icons.HISTORY_OUTLINED, ft.Icons.HISTORY_ROUNDED, "nav_history"),
    (ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS_ROUNDED, "nav_settings"),
)


def load_json(name, default):
    try:
        return json.loads((DATA / name).read_text(encoding="utf-8-sig"))  # -sig: tolerate a BOM from Notepad
    except (OSError, ValueError):
        return default


def save_json(name, value):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = DATA / (name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(DATA / name)  # never leave a half-written file behind


def duration_text(seconds):
    if not seconds:
        return ""
    seconds = int(seconds)
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}" if seconds >= 3600 \
        else f"{seconds // 60}:{seconds % 60:02d}"


def muted(text, **kwargs):
    """Secondary text: help, counts, paths."""
    return ft.Text(text, color=ft.Colors.ON_SURFACE_VARIANT, **kwargs)


def centered(*controls):
    """An empty or waiting screen: the controls in the middle of the space left."""
    return ft.Container(ft.Column(list(controls), horizontal_alignment=ft.CrossAxisAlignment.CENTER, tight=True),
                        expand=True, alignment=ft.Alignment.CENTER)


def panel(content, radius=theme.RADIUS["card"], **kwargs):
    """A raised surface: the track list, a history entry, a settings section."""
    return ft.Container(content, bgcolor=ft.Colors.SURFACE_CONTAINER, border_radius=radius, **kwargs)


def field(**kwargs):
    """Look of text fields and menus: filled, outlined only while focused."""
    return dict(filled=True, fill_color=ft.Colors.SURFACE_CONTAINER_HIGH, border_color=ft.Colors.TRANSPARENT,
                focused_border_color=ft.Colors.PRIMARY, border_radius=theme.RADIUS["control"]) | kwargs


def disc(size, label=theme.BRAND, angle=0.0):
    """A record: grooves, its label with the hole, and a mark on the label so that a turn shows."""
    a, b, edge = theme.VINYL
    inner, mark = size * 0.38, max(3, size * 0.06)
    return ft.Container(
        ft.Container(ft.Container(width=mark, height=mark, shape=ft.BoxShape.CIRCLE,
                                  bgcolor=ft.Colors.with_opacity(0.75, ft.Colors.WHITE)),
                     width=inner, height=inner, shape=ft.BoxShape.CIRCLE, alignment=ft.Alignment(0, -0.6),
                     gradient=ft.RadialGradient(colors=[a, a, label, label], stops=[0, 0.16, 0.2, 1])),
        width=size, height=size, shape=ft.BoxShape.CIRCLE, alignment=ft.Alignment.CENTER,
        gradient=ft.RadialGradient(colors=[b, a, b, a, b, a, b, edge],
                                   stops=[0.38, 0.48, 0.58, 0.68, 0.78, 0.88, 0.95, 1]),
        rotate=ft.Rotate(angle), animate_rotation=ft.Animation(theme.MOTION["spin_ms"], ft.AnimationCurve.LINEAR),
    )


def open_folder(path):
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])


class App:
    def __init__(self, page: ft.Page):
        self.page = page
        self.mobile = page.platform.is_mobile()
        self.settings = DEFAULTS | load_json("settings.json", {})
        if self.mobile:
            self.settings |= {"folder": str(ANDROID_MUSIC), "format": "m4a"}
            # yt-dlp's cache: the default, ~/.cache, can't be written on Android
            os.environ.setdefault("XDG_CACHE_HOME", os.getenv("FLET_APP_STORAGE_CACHE") or str(DATA / "cache"))
        self.history = load_json("history.json", [])
        self.lang = resolve_language(self.settings["language"])
        self.tab = 0
        self.url = ""
        self.playlist = None  # {"url", "title", "is_playlist", "tracks"}
        self.selected = set()  # video ids
        self.status = {}  # id -> "already" | "downloading" | "done" | ("skipped", kind, reason)
        self.percent = {}  # id -> 0..100
        self.loading = False
        self.cancel = None  # threading.Event while a download runs
        self.run = None  # counters of the running download
        self.last_line = ""  # result of the last load/download, shown under the list
        self.errors = []  # recent yt-dlp errors, for "Report a problem"
        self.update = None  # {"tag", "url"} when GitHub has a newer release
        self.auto_start = False  # Sync: download the new tracks as soon as the playlist is loaded
        self.rows = {}  # id -> status switcher, updated in place during downloads
        self.angle = 0.0  # the record's turn: it carries on where it was when the screen is redrawn
        self.picker = ft.FilePicker()
        self.clipboard = ft.Clipboard()
        self.launcher = ft.UrlLauncher()
        self.wakelock = ft.Wakelock()
        self.connectivity = ft.Connectivity()
        self.semantics = ft.SemanticsService()
        self.share = self.keep_alive = None
        self.service_on = False  # the foreground service is keeping a download alive (Android)
        if self.mobile:
            try:  # the ytmpd_android extension is only in the Android build (android/extension)
                from ytmpd_android import KeepAlive, ShareReceiver
                self.share = ShareReceiver(on_shared=lambda e: self.open_link(sources.link_in(e.data)))
                self.keep_alive = KeepAlive()
            except ImportError:
                pass

        page.title = paths.NAME
        page.window.width, page.window.height = 1000, 720
        page.window.min_width, page.window.min_height = 720, 520
        page.window.prevent_close = True
        page.window.on_event = self.on_window_event
        page.on_app_lifecycle_state_change = self.on_lifecycle
        page.on_route_change = lambda e: self.open_link(link_from_route(e.route))
        page.fonts = theme.FONTS
        page.theme, page.dark_theme = theme.build(dark=False), theme.build(dark=True)
        self.apply_theme()
        self.render()
        # Not sys.argv: in the packaged app Flet's runner takes the first argument as the page URL.
        start_link = os.getenv("SONGHAUL_URL") or link_from_route(page.route)
        if start_link:
            self.open_link(start_link)
        else:
            page.run_task(self.startup_link)
        page.run_thread(self.check_update)

    # ---- helpers -------------------------------------------------------------------------------------------

    def t(self, key, **values):
        return STRINGS[self.lang][key].format(**values)

    def reason(self, kind):
        return self.t(f"reason_{kind}")

    def set_setting(self, key, value):
        self.settings[key] = value
        save_json("settings.json", self.settings)

    def apply_theme(self):
        self.page.theme_mode = {"light": ft.ThemeMode.LIGHT, "dark": ft.ThemeMode.DARK}.get(
            self.settings["theme"], ft.ThemeMode.SYSTEM)

    def snack(self, text):
        self.page.show_dialog(ft.SnackBar(ft.Text(text)))

    def playlist_title(self):
        return self.playlist["title"] or sources.source_for(self.playlist["url"]).name

    def output_dir(self):
        base = Path(self.settings["folder"])
        if self.playlist and self.playlist["is_playlist"]:
            return base / sanitize_filename(self.playlist_title())
        return base

    def archive(self):
        out = self.output_dir()
        if not self.mobile:
            return core.archive_path(out)
        return DATA / "archives" / (hashlib.sha1(str(out).encode()).hexdigest()[:16] + ".txt")

    def remember_error(self, message):
        self.errors = (self.errors + [message])[-10:]

    def open_url(self, url):
        self.page.run_task(self.launcher.launch_url, url)

    def check_update(self):
        try:
            latest = update.latest_release()
        except Exception:  # offline, rate-limited, no release yet: just don't say anything
            return
        if not update.is_newer(latest["tag"], __version__):
            return
        self.update = latest
        self.page.show_dialog(ft.SnackBar(
            ft.Text(self.t("update_available", tag=latest["tag"])), action=self.t("update_open"),
            on_action=lambda e: self.open_url(latest["url"]), duration=ft.Duration(seconds=12)))
        if self.tab == 2:
            self.render()

    @staticmethod
    def cookies():
        return str(COOKIES) if COOKIES.is_file() else None

    @property
    def downloading(self):
        return self.cancel is not None

    # ---- layout --------------------------------------------------------------------------------------------

    def render(self):
        view = (self.download_view, self.history_view, self.settings_view)[self.tab]()
        if self.mobile:
            self.page.navigation_bar = ft.NavigationBar(
                selected_index=self.tab, on_change=self.on_tab,
                destinations=[ft.NavigationBarDestination(icon=i, selected_icon=s, label=self.t(k)) for i, s, k in NAV])
            self.page.controls[:] = [
                ft.SafeArea(ft.Container(view, padding=theme.SPACE["md"], expand=True), expand=True)]
        else:
            logo = ft.Column([disc(theme.DISC["logo"]), ft.Text(paths.NAME, font_family=theme.DISPLAY, size=13)],
                             horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6)
            rail = ft.NavigationRail(
                selected_index=self.tab, label_type=ft.NavigationRailLabelType.ALL, on_change=self.on_tab,
                leading=ft.Container(logo, padding=ft.Padding.only(top=theme.SPACE["sm"], bottom=theme.SPACE["xl"])),
                destinations=[ft.NavigationRailDestination(icon=i, selected_icon=s, label=self.t(k)) for i, s, k in NAV])
            self.page.controls[:] = [
                ft.Row([rail, ft.VerticalDivider(width=1),
                        ft.Container(view, expand=True, padding=theme.SPACE["xl"])], expand=True, spacing=0)
            ]
        self.page.update()

    def on_tab(self, e):
        self.tab = e.control.selected_index
        self.render()

    # ---- Download ------------------------------------------------------------------------------------------

    def download_view(self):
        self.url_field = ft.TextField(
            # one line: on a phone the label would wrap inside the field
            label=ft.Text(self.t("url_label"), max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            hint_text=self.t("url_hint"), value=self.url, expand=True,
            prefix_icon=None if self.mobile else ft.Icons.LINK_ROUNDED,  # on a phone the label needs the room
            on_submit=self.load, disabled=self.downloading or self.loading,
            autofocus=not self.mobile,  # on a phone it would pop the keyboard over the list
            on_change=lambda e: setattr(self, "url", e.control.value),
            **field(border_radius=theme.RADIUS["field"]),
        )
        top = ft.Row([
            self.url_field,
            ft.FilledButton(self.t("load"), icon=ft.Icons.QUEUE_MUSIC_ROUNDED, on_click=self.load,
                            disabled=self.downloading or self.loading, height=theme.CONTROL_HEIGHT),
        ])
        return ft.Column([top, self.tracks_area(), self.bottom_bar()], expand=True, spacing=theme.SPACE["lg"])

    def tracks_area(self):
        if self.loading:
            return centered(ft.ProgressRing(), ft.Text(self.t("loading")))
        if not self.playlist:
            return centered(
                disc(theme.DISC["empty"], angle=self.angle),
                ft.Container(height=theme.SPACE["sm"]),
                ft.Text(self.t("empty_title"), theme_style=ft.TextThemeStyle.TITLE_LARGE),
                muted(self.last_line or self.t("empty_body"), text_align=ft.TextAlign.CENTER),
            )

        tracks = self.playlist["tracks"]
        self.count = muted(self.count_line())
        # The record, inside a ring that fills up as the download goes on.
        size = theme.DISC["header_phone" if self.mobile else "header"]
        self.ring = ft.ProgressRing(value=0, width=size, height=size, stroke_width=4)
        self.disc = disc(size - 20, theme.label_color(self.playlist["title"]), self.angle)
        header = ft.Row([
            ft.Stack([self.ring, self.disc], width=size, height=size, alignment=ft.Alignment.CENTER),
            ft.Column([
                ft.Text(self.playlist["title"] or "", theme_style=ft.TextThemeStyle.TITLE_LARGE,
                        max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                self.count,
                ft.Row([
                    ft.TextButton(self.t("select_all"), on_click=lambda e: self.select(True),
                                  disabled=self.downloading),
                    ft.TextButton(self.t("select_none"), on_click=lambda e: self.select(False),
                                  disabled=self.downloading),
                ], spacing=0, wrap=True),
            ], spacing=2, expand=True),
        ], spacing=theme.SPACE["lg"])
        self.rows = {}
        items = [self.track_row(track) for track in tracks]
        return panel(ft.Column([header, ft.ListView(items, expand=True, spacing=0)], expand=True,
                               spacing=theme.SPACE["sm"]),
                     radius=theme.RADIUS["panel"], expand=True, padding=theme.SPACE["md" if self.mobile else "lg"])

    def count_line(self):
        tracks = len(self.playlist["tracks"])
        return self.t("tracks_count_one" if tracks == 1 else "tracks_count", n=tracks, selected=len(self.selected))

    def track_row(self, track):
        vid = track["id"]
        already = self.status.get(vid) == "already"
        ms = theme.MOTION["state_ms"]
        status = ft.AnimatedSwitcher(self.status_icon(vid) or ft.Container(width=20, height=20), duration=ms,
                                     reverse_duration=ms, switch_in_curve=ft.AnimationCurve.EASE_OUT_CUBIC)
        self.rows[vid] = status
        return ft.Row([
            ft.Checkbox(value=vid in self.selected and not already, disabled=self.downloading or already,
                        on_change=lambda e, vid=vid: self.toggle(vid, e.control.value)),
            muted(f"{track['index']:03d}", font_family=theme.NUMBERS, width=32),
            ft.Text(track["title"] or vid, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            muted(duration_text(track["duration"])),
            ft.Container(status, width=28, alignment=ft.Alignment.CENTER),
        ])

    def status_icon(self, vid):
        state = self.status.get(vid)
        if state == "downloading":
            return ft.ProgressRing(value=(self.percent.get(vid) or 0) / 100, width=18, height=18, stroke_width=2.5)
        if state == "done":
            return ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED, color=ft.Colors.PRIMARY, size=20)
        if state == "already":
            return ft.Icon(ft.Icons.DOWNLOAD_DONE_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT, size=20,
                           tooltip=self.t("already"))
        if isinstance(state, tuple):
            _, kind, reason = state
            return ft.Icon(ft.Icons.ERROR_OUTLINE_ROUNDED, color=ft.Colors.ERROR, size=20,
                           tooltip=f"{self.reason(kind)}\n\n{reason}".strip())
        return None

    def bottom_bar(self):
        fmt = self.settings["format"]
        out = str(self.output_dir())
        controls = [ft.Column([
            muted(self.t("saves_to"), size=12),
            ft.Text(f"M4A · {out.removeprefix('/storage/emulated/0/')}", max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS),
        ], spacing=0, expand=True)] if self.mobile else [
            ft.Dropdown(label=self.t("format"), value=fmt, width=210, disabled=self.downloading, **field(),
                        options=[ft.DropdownOption(key="mp3", text=self.t("format_mp3")),
                                 ft.DropdownOption(key="m4a", text=self.t("format_m4a"))],
                        on_select=lambda e: (self.set_setting("format", e.control.value), self.render())),
            ft.Dropdown(label=self.t("quality"), value=self.settings["bitrate"], width=150,
                        disabled=self.downloading or fmt != "mp3", **field(),
                        options=[ft.DropdownOption(key=b, text=f"{b} kbps") for b in core.BITRATES],
                        on_select=lambda e: self.set_setting("bitrate", e.control.value)),
            ft.Column([
                muted(self.t("saves_to"), size=12),
                ft.Text(out, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, tooltip=out),
            ], spacing=0, expand=True),
            ft.IconButton(ft.Icons.FOLDER_OPEN_ROUNDED, tooltip=self.t("change_folder"), on_click=self.pick_folder,
                          disabled=self.downloading),
        ]
        if self.downloading:
            controls.append(ft.OutlinedButton(
                self.t("cancelling") if self.cancel.is_set() else self.t("cancel"), icon=ft.Icons.STOP_ROUNDED,
                on_click=self.stop, disabled=self.cancel.is_set(), height=theme.CONTROL_HEIGHT))
        else:
            controls.append(ft.FilledButton(self.t("download"), icon=ft.Icons.DOWNLOAD_ROUNDED, on_click=self.start,
                                            disabled=not self.playlist or self.loading, height=theme.CONTROL_HEIGHT))
        self.progress_bar = ft.ProgressBar(value=0, visible=self.downloading)
        self.progress_text = muted(self.last_line, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
        return ft.Column([self.progress_bar, self.progress_text, ft.Row(controls, spacing=theme.SPACE["md"])],
                         spacing=theme.SPACE["sm"])

    def select(self, value):
        self.selected = {t["id"] for t in self.playlist["tracks"]
                         if not t["problem"] and self.status.get(t["id"]) != "already"} if value else set()
        self.render()

    def toggle(self, vid, value):
        """The checkbox already shows the change: only the count is redrawn, not the whole list."""
        (self.selected.add if value else self.selected.discard)(vid)
        self.count.value = self.count_line()
        self.page.update(self.count)

    async def pick_folder(self, e):
        path = await self.picker.get_directory_path(initial_directory=self.settings["folder"])
        if path:
            self.set_setting("folder", path)
            self.mark_archived()
            self.render()

    def mark_archived(self):
        """Tracks already in the target folder's archive are shown as done and left unselected."""
        if not self.playlist:
            return
        archived = core.archived_ids(self.archive(), sources.source_for(self.playlist["url"]).platform)
        for track in self.playlist["tracks"]:
            vid = track["id"]
            if vid in archived and self.status.get(vid) != "done":  # keep this session's check marks
                self.status[vid] = "already"
                self.selected.discard(vid)
            elif self.status.get(vid) == "already":
                del self.status[vid]

    async def prefill_from_clipboard(self):
        try:
            text = (await self.clipboard.get() or "").strip()
        except Exception:
            return
        # Replace only an empty field or an earlier link, never something the user is typing.
        if sources.is_known(text) and text != self.url and (not self.url or sources.is_known(self.url)) and not (
                self.loading or self.downloading):
            self.url = text
            if self.tab == 0:
                self.url_field.value = text
                self.url_field.update()

    async def startup_link(self):
        """A link shared from another app if the Share menu started the app, else one in the clipboard."""
        shared = None
        if self.share:
            try:
                shared = sources.link_in(await self.share.get_initial())
            except Exception:
                pass
        if shared:
            self.open_link(shared)
        else:
            await self.prefill_from_clipboard()

    def on_lifecycle(self, e):
        # Back from another app after "Share → Copy link": the link is waiting in the clipboard.
        if e.state == ft.AppLifecycleState.RESUME:
            self.page.run_task(self.prefill_from_clipboard)

    def open_link(self, url):
        if url and not (self.loading or self.downloading):
            self.url, self.tab = url, 0
            self.load()

    # ---- loading and downloading (background threads) ------------------------------------------------------

    def load(self, e=None):
        url = self.url.strip()
        if not url or self.loading or self.downloading:
            return
        self.loading, self.last_line = True, ""
        self.render()
        self.page.run_thread(self.load_worker, url)

    def load_worker(self, url):
        try:
            playlist = core.list_playlist(url, self.settings["browser"], self.cookies(), self.settings["allowed_only"])
        except Exception as ex:
            self.playlist = None
            self.last_line = self.t("load_failed", reason=self.reason(core.reason_kind(str(ex))))
            self.remember_error(str(ex))
        else:
            self.playlist = playlist
            self.percent = {}
            self.status = {t["id"]: ("skipped", t["problem"], "") for t in playlist["tracks"] if t["problem"]}
            self.selected = {t["id"] for t in playlist["tracks"] if not t["problem"]}
            self.mark_archived()
        finally:
            self.loading = False
            sync, self.auto_start = self.auto_start, False
            if sync and self.playlist and not self.selected:
                self.last_line = self.t("sync_nothing")
            self.render()
        if sync and self.playlist and self.selected:
            self.page.run_task(self.start, None)

    async def start(self, e):
        tracks = [t for t in self.playlist["tracks"] if t["id"] in self.selected]
        if not tracks:
            return self.snack(self.t("nothing_selected"))
        if self.settings["format"] == "mp3" and not core.ffmpeg_available():
            return self.snack(self.t("no_ffmpeg"))
        if self.mobile and await self.on_mobile_data():
            def go(_):
                self.page.pop_dialog()
                self.begin(tracks)

            return self.page.show_dialog(ft.AlertDialog(
                title=ft.Text(self.t("mobile_data_title")), content=ft.Text(self.t("mobile_data_body")),
                actions=[ft.TextButton(self.t("cancel"), on_click=lambda _: self.page.pop_dialog()),
                         ft.FilledButton(self.t("mobile_data_go"), on_click=go)]))
        self.begin(tracks)

    async def keep_running(self):
        """A foreground service with a notification, so the download goes on with the screen off. Without the
        extension, or if Android refuses the service, fall back to keeping the screen on."""
        self.service_on, started = False, False
        if self.keep_alive:
            try:  # the first time this waits for the notification permission dialog
                started = await self.keep_alive.start(self.playlist_title(),
                                                      self.progress_text.value or self.t("notification_starting"),
                                                      self.t("notification_channel"))
            except Exception:
                pass
        # No await between here and the flag, so stop_running can't slip in between on the event loop.
        if not self.downloading:  # a short download can end while Android is still asking for the permission
            if started:
                await self.keep_alive.stop()
            return
        self.service_on = started
        if not started:
            await self.wakelock.enable()

    async def stop_running(self):
        if self.service_on:
            self.service_on = False
            await self.keep_alive.stop()
        else:
            await self.wakelock.disable()

    async def on_mobile_data(self):
        try:
            kinds = await self.connectivity.get_connectivity()
        except Exception:
            return False
        return ft.ConnectivityType.MOBILE in kinds and not {ft.ConnectivityType.WIFI, ft.ConnectivityType.ETHERNET} & set(kinds)

    def begin(self, tracks):
        fmt = self.settings["format"]
        pending = [t for t in self.playlist["tracks"] if self.status.get(t["id"]) != "already"]
        # Only pass the positions when some new tracks were left out: archived ones are skipped anyway.
        items = None if len(tracks) == len(pending) else ",".join(str(t["index"]) for t in tracks)
        for t in tracks:
            self.status.pop(t["id"], None)
        self.cancel = threading.Event()
        self.run = {"total": len(tracks), "n": 0, "done": 0, "skipped": {}, "started": set(), "current": None, "last_draw": 0.0,
                    "titles": {t["id"]: t["title"] for t in tracks}}
        self.last_line = ""
        self.render()
        if self.mobile:  # a long playlist must not stop when the screen turns off
            self.page.run_task(self.keep_running)
        self.page.run_task(self.spin)
        self.page.run_thread(self.download_worker, items, fmt)

    async def spin(self):
        """The record turns while the download runs, a quarter turn a second (the animation joins the steps up),
        unless the system asks for less motion."""
        run = self.cancel  # this download's: a new one started within a second gets its own loop
        try:
            still = (await self.semantics.get_accessibility_features()).disable_animations
        except Exception:
            still = False
        while self.cancel is run and not still:
            self.angle += math.pi / 2
            if self.tab == 0:
                self.disc.rotate = ft.Rotate(self.angle)
                self.page.update(self.disc)
            await asyncio.sleep(theme.MOTION["spin_ms"] / 1000)

    def stop(self, e):
        self.cancel.set()
        self.render()

    def download_worker(self, items, fmt):
        out = self.output_dir()
        archive = self.archive()
        archive.parent.mkdir(parents=True, exist_ok=True)
        result = None
        try:
            result = core.download(self.playlist["url"], str(out), fmt, self.settings["bitrate"],
                                   self.settings["browser"], items, on_event=self.on_event, cancel=self.cancel,
                                   cookies=self.cookies(), temp_dir=str(ANDROID_PARTIAL) if self.mobile else None,
                                   archive=str(archive), covers=self.settings["covers"],
                                   clean_titles=self.settings["clean_titles"],
                                   artist_names=self.settings["artist_names"],
                                   allowed_only=self.settings["allowed_only"])
        except Exception as ex:
            self.last_line = self.t("download_failed", reason=self.reason(core.reason_kind(str(ex))))
            self.remember_error(str(ex))
        run, self.cancel = self.run, None
        if self.mobile:
            self.page.run_task(self.stop_running)
        if result:
            key = "cancelled" if result["cancelled"] else "finished"
            self.last_line = self.t(key, done=run["done"], skipped=len(run["skipped"]))
        self.history.insert(0, {
            "url": self.playlist["url"], "title": self.playlist["title"], "folder": str(out),
            "when": datetime.now().isoformat(timespec="minutes"), "format": fmt,
            "done": run["done"], "skipped": list(run["skipped"].values()),
        })
        del self.history[HISTORY_LIMIT:]
        save_json("history.json", self.history)
        self.mark_archived()
        self.render()

    def on_event(self, e):
        run, kind = self.run, e["type"]
        if kind in ("warning", "track_skipped"):  # to the console log (logcat on Android), for diagnosing
            print(f"songhaul {kind}: {e.get('message') or e.get('reason')}", flush=True)
        vid = e.get("id") or run["current"]
        if kind in ("track_started", "track_skipped") and vid not in run["started"]:
            run["started"].add(vid)  # a track counts once, however many times it's retried
            run["n"] += 1
        if kind == "track_started":
            run["skipped"].pop(vid, None)  # a retry after a 403 clears the earlier failure
            run["current"] = vid
            self.status[vid], self.percent[vid] = "downloading", 0
            self.progress_text.value = self.t("progress", n=run["n"], total=run["total"], title=e["title"] or "")
            if self.service_on:
                self.page.run_task(self.keep_alive.update, self.playlist_title(), self.progress_text.value)
        elif kind == "progress":
            self.percent[vid] = e["percent"] or 0
            if time.monotonic() - run["last_draw"] < 0.2:  # a few redraws per second are plenty
                return
        elif kind == "track_done":
            run["done"] += 1
            self.status[vid] = "done"
        elif kind == "track_skipped":
            self.status[vid] = ("skipped", e["kind"], e["reason"])
            self.remember_error(e["reason"])
            run["skipped"][vid] = {"title": run["titles"].get(vid) or e.get("title") or vid or "?", "kind": e["kind"]}
        else:
            return
        run["last_draw"] = time.monotonic()
        finished = run["done"] + len(run["skipped"])
        current = self.percent.get(run["current"], 0) / 100 if self.status.get(run["current"]) == "downloading" else 0
        self.progress_bar.value = self.ring.value = min(1, (finished + current) / run["total"])
        changed = [self.progress_bar, self.progress_text, self.ring]
        if vid in self.rows:
            ring = self.rows[vid].content
            if kind == "progress" and isinstance(ring, ft.ProgressRing):
                ring.value = self.percent[vid] / 100  # the same ring, moved on
            else:
                self.rows[vid].content = self.status_icon(vid)
            changed.append(self.rows[vid])
        if self.tab == 0:  # only the controls that changed: diffing a long list took tens of ms per redraw
            self.page.update(*changed)

    # ---- History -------------------------------------------------------------------------------------------

    def history_view(self):
        if not self.history:
            return centered(ft.Icon(ft.Icons.HISTORY_ROUNDED, size=56, color=ft.Colors.PRIMARY),
                            muted(self.t("history_empty")))
        return ft.ListView([self.history_card(h) for h in self.history], expand=True, spacing=theme.SPACE["md"])

    def history_card(self, h):
        when = datetime.fromisoformat(h["when"]).strftime("%d/%m/%Y %H:%M")
        lines = [
            ft.Text(h["title"] or h["url"], theme_style=ft.TextThemeStyle.TITLE_MEDIUM, max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS),
            muted(f"{when} · {h['format'].upper()} · {h['folder']}", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            ft.Text(self.t("history_summary", done=h["done"], skipped=len(h["skipped"]))),
        ]
        lines += [ft.Text(f"• {s['title']}: {self.reason(s['kind'])}", size=12, color=ft.Colors.ERROR)
                  for s in h["skipped"][:5]]
        if len(h["skipped"]) > 5:
            lines.append(ft.Text(f"• … +{len(h['skipped']) - 5}", size=12, color=ft.Colors.ERROR))
        actions = ft.Row([
            ft.TextButton(self.t("open_folder"), icon=ft.Icons.FOLDER_OPEN_ROUNDED, visible=not self.mobile,
                          on_click=lambda e, f=h["folder"]: open_folder(f), disabled=not Path(h["folder"]).is_dir()),
            ft.TextButton(self.t("load_again"), icon=ft.Icons.REFRESH_ROUNDED,
                          on_click=lambda e, u=h["url"]: self.load_again(u), disabled=self.downloading),
            ft.TextButton(self.t("sync"), icon=ft.Icons.SYNC_ROUNDED, tooltip=self.t("sync_help"),
                          on_click=lambda e, u=h["url"]: self.load_again(u, sync=True), disabled=self.downloading,
                          visible=core.is_playlist_url(h["url"])),  # a song has nothing new to sync
        ], wrap=True, spacing=0)
        size = theme.DISC["card_phone" if self.mobile else "card"]
        return panel(ft.Row([disc(size, theme.label_color(h["title"])),
                             ft.Column(lines + [actions], spacing=4, expand=True)],
                            spacing=theme.SPACE["lg"], vertical_alignment=ft.CrossAxisAlignment.START),
                     padding=theme.SPACE["lg"])

    def load_again(self, url, sync=False):
        self.url, self.tab, self.auto_start = url, 0, sync
        self.load()

    # ---- Settings ------------------------------------------------------------------------------------------

    def settings_view(self):
        browser_names = {"none": self.t("browser_none")} | {b: b.capitalize() for b in core.BROWSERS[1:]}
        ffmpeg = self.t("ffmpeg_system") if shutil.which("ffmpeg") else \
            self.t("ffmpeg_bundled") if core.bundled_ffmpeg() else self.t("ffmpeg_missing")
        js = ", ".join(core.js_runtime_names()) or self.t("js_none")
        cookies_when = datetime.fromtimestamp(COOKIES.stat().st_mtime).strftime("%d/%m/%Y") if self.cookies() else None

        def section(title, *controls):
            return panel(ft.Column([ft.Text(title, theme_style=ft.TextThemeStyle.TITLE_MEDIUM), *controls],
                                   spacing=theme.SPACE["sm"]), padding=theme.SPACE["lg" if self.mobile else "xl"])

        def switch(key):
            return ft.Switch(label=self.t(key), value=self.settings[key], disabled=self.downloading,
                             on_change=lambda e: self.set_setting(key, e.control.value))

        browser = section(
            self.t("browser"),
            ft.Dropdown(value=self.settings["browser"], width=260, disabled=self.downloading, **field(),
                        options=[ft.DropdownOption(key=k, text=v) for k, v in browser_names.items()],
                        on_select=lambda e: self.set_setting("browser", e.control.value)),
            muted(self.t("browser_help")))
        cookies = section(
            self.t("cookies_file"),
            ft.Text(self.t("cookies_loaded", when=cookies_when) if cookies_when else self.t("cookies_none")),
            ft.Row([
                ft.OutlinedButton(self.t("cookies_import"), icon=ft.Icons.UPLOAD_FILE_ROUNDED,
                                  on_click=self.import_cookies, disabled=self.downloading),
                ft.TextButton(self.t("cookies_remove"), on_click=self.remove_cookies, visible=bool(cookies_when),
                              disabled=self.downloading),
            ], wrap=True),
            muted(self.t("cookies_help")))
        files = section(
            self.t("files"),
            switch("covers"),
            switch("clean_titles"),
            switch("artist_names"),
            muted(self.t("files_help")))
        soundcloud = section(
            "SoundCloud",
            switch("allowed_only"),
            muted(self.t("allowed_only_help")))
        return ft.ListView([
            files,
            *([] if self.mobile else [browser]),
            cookies,
            soundcloud,
            section(self.t("language"),
                    ft.Dropdown(value=self.settings["language"], width=260, **field(),
                                options=[ft.DropdownOption(key="auto", text=self.t("language_auto")),
                                         ft.DropdownOption(key="it", text="Italiano"),
                                         ft.DropdownOption(key="en", text="English")],
                                on_select=self.on_language)),
            section(self.t("theme"),
                    ft.Dropdown(value=self.settings["theme"], width=260, **field(),
                                options=[ft.DropdownOption(key=k, text=self.t(f"theme_{k}"))
                                         for k in ("system", "light", "dark")],
                                on_select=self.on_theme)),
            section(self.t("about"),
                    ft.Text(self.t("about_versions", app=__version__, ytdlp=yt_dlp.version.__version__)),
                    ft.Text(self.t("about_ffmpeg", ffmpeg=ffmpeg), visible=not self.mobile),
                    ft.Text(self.t("about_js", js=js)),
                    muted(self.t("disclaimer")),
                    ft.FilledTonalButton(self.t("update_available", tag=self.update["tag"]) if self.update else "",
                                         icon=ft.Icons.SYSTEM_UPDATE_ROUNDED, visible=bool(self.update),
                                         on_click=lambda e: self.open_url(self.update["url"])),
                    ft.Row([
                        ft.TextButton(self.t("repo"), icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
                                      on_click=lambda e: self.open_url(REPO)),
                        ft.TextButton(self.t("report"), icon=ft.Icons.BUG_REPORT_ROUNDED, on_click=self.report),
                    ], wrap=True)),
        ], expand=True, spacing=theme.SPACE["md"])

    def diagnostics(self):
        """What a bug report needs, without links: a playlist link can be private."""
        errors = "\n".join(f"- {m[:300]}" for m in self.errors) or "- none"
        return (f"**App** {__version__}, {'Android' if self.mobile else platform.system()} {platform.release()}\n"
                f"**yt-dlp** {yt_dlp.version.__version__}, JavaScript: {', '.join(core.js_runtime_names()) or 'none'}, "
                f"FFmpeg: {'yes' if core.ffmpeg_available() else 'no'}\n\n"
                f"**What happened**\n\n(describe it here)\n\n**Last errors**\n{errors}\n")

    async def report(self, e):
        text = self.diagnostics()
        await self.clipboard.set(text)
        await self.launcher.launch_url(update.ISSUES + "?" + urlencode({"title": self.t("report_title"), "body": text}))
        self.snack(self.t("report_copied"))

    async def import_cookies(self, e):
        files = await self.picker.pick_files(allowed_extensions=["txt"])
        if not files or not files[0].path:
            return
        try:
            text = Path(files[0].path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        if not sources.has_cookies(text):
            return self.snack(self.t("cookies_invalid"))
        DATA.mkdir(parents=True, exist_ok=True)
        COOKIES.write_text(text, encoding="utf-8")
        self.snack(self.t("cookies_imported"))
        self.render()

    def remove_cookies(self, e):
        COOKIES.unlink(missing_ok=True)
        self.render()

    def on_language(self, e):
        self.set_setting("language", e.control.value)
        self.lang = resolve_language(e.control.value)
        self.render()

    def on_theme(self, e):
        self.set_setting("theme", e.control.value)
        self.apply_theme()
        self.page.update()

    # ---- closing -------------------------------------------------------------------------------------------

    async def on_window_event(self, e):
        if e.type != ft.WindowEventType.CLOSE:
            return
        if not self.downloading:
            await self.page.window.destroy()
            return

        async def close(_):
            self.cancel.set()
            await self.page.window.destroy()

        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text(self.t("close_title")), content=ft.Text(self.t("close_body")),
            actions=[ft.TextButton(self.t("close_keep"), on_click=lambda _: self.page.pop_dialog()),
                     ft.FilledButton(self.t("close_confirm"), on_click=close)],
        ))


def main(page: ft.Page):
    App(page)

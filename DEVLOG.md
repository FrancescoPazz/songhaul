# Devlog

## 2026-12-12 — A new look, and fewer redraws

- New look, "Groove": the icon's plum is the ground. While a download runs, a record turns inside a ring that fills up
  with the playlist's progress. Bricolage Grotesque for titles and numbers, Figtree for text, both under the SIL Open Font
  License. The static weights were cut from the variable fonts with fontTools, because Flet's `TextStyle` can't set a
  font axis.
- Colours, fonts, sizes and motion live in `songhaul/theme.py`. `tests/test_theme.py` checks every text and background
  pair against WCAG AA, in both themes, and doesn't need Flet.
- The theme's text styles need a colour: without one, Flet drew the text black in dark mode.
- The label on the record takes its colour from the playlist's title (crc32), so a playlist keeps the same colour in
  History. The record doesn't turn when the system asks for less motion
  (`SemanticsService.get_accessibility_features()`).
- On a phone, the link field's label wrapped inside the field. It now stays on one line, and on phones the field drops its
  link icon.
- Before the code was touched, `tests/test_gui.py` pinned down the app's logic with a fake page: loading, selection,
  download events, history and the JSON files. These 24 tests are skipped where Flet isn't installed, as in CI.
- Each progress event redrew the whole page, so Flet diffed every track row: 7.5 ms with 50 tracks and 63 ms with 500,
  five times a second. Now only the ring, the bar and that track's status are sent: 0.2 ms at either size.
- A checkbox click redrew the list too: 39 ms and 27 KB with 50 tracks, 351 ms and 254 KB with 500. Now it takes
  0.05 ms and sends 27 bytes.
- These timings come from a real Flet session with its msgpack encoding, without a client.
- Checked in web mode with Playwright: every screen in both themes and both languages, at desktop and phone width. The
  desktop screenshots in `docs/` come from there. The Android ones are still the old look, taken on a phone.
- Not checked: `flet build`, a real phone.

## 2026-11-26 — The platforms' terms

- Read YouTube's Terms of Service (30 May 2023), the Paid Service Terms, SoundCloud's Terms of Use (the newest readable,
  December 2020: the live page needs JavaScript), SoundCloud's API terms and branding rules, Google's trademark
  guidelines and GitHub's policies on circumvention claims.
- YouTube allows downloads only through its own features, with written permission, or as the law allows; SoundCloud only
  through its own download and offline features, where the uploader allows them. No code can make a downloader fit that:
  the READMEs now say so near the top, and the app's About section says it's not affiliated with them.
- Go+ tracks are now skipped for subscribers too (`monetization_model` `SUB_HIGH_TIER`, asked to SoundCloud before the
  format is chosen): SoundCloud lets subscribers keep them offline only in its app. The README used to say a subscription
  could be used.
- New setting, off by default: **Only downloads the uploader allows** (`--allowed-only`). From SoundCloud it takes only
  the `download` format, the original file that SoundCloud's download button gives where the uploader turned it on: the
  one way its terms allow. SoundCloud answers 401 to guests for it, so the track is skipped with a "login" reason when
  `downloadable` is true but the format is missing. The flag travels in yt-dlp's params (`allowed_only`), where the
  sources read it. Checked live without an account: a downloadable track gives "login", a free stream "not_offered".
  YouTube stays as it was, with the notice: nothing in it fits its terms.

## 2026-11-26 — Phase 4: the same tags everywhere

- One tag writer (`core.write_tags()`, mutagen) instead of FFmpeg for MP3 and mutagen for M4A. Both formats now get title,
  artist, album, track number (position in the playlist), year and genre, and nothing else: the MP3 used to carry the
  whole description, the link and FFmpeg's technical fields, the M4A had no number, year or genre.
- mutagen turns a v2.3 year into a v2.4 one when it reads a file: `embed_cover()` wrote it back into a v2.3 tag. Both
  writers now call `update_to_v23()`.
- The year is the release's. When that isn't known, SoundCloud's upload year stands in; YouTube's doesn't, since an
  old song's video is often years younger (the MP3 used to get it).
- Option "Artist in the file name" (`--artist-names`). A channel isn't taken for an artist.
- `youtu.be` links are normalised like the others (a mix becomes its song). "This video is unavailable" has its reason.
- The CLI explains errors in plain words, as the app does, followed by yt-dlp's message.
- `tests.yml` runs the tests on every push, on Python 3.11 and 3.13. Its first run showed that yt-dlp needs 3.11 since
  2026.10.26: the README said 3.10.
- Checked by reading the tags back from real files: a YouTube song and playlist, a SoundCloud set, both formats.

## 2026-11-25 — Phase 1: SoundCloud

- M4A without FFmpeg, tried first: each 10-second segment has its own index (`sidx`) and Android believes the first, so
  MediaStore and `MediaExtractor` said 10 s of 151 and seeking failed. `mp4.single_index()` joins the indexes in one, as
  in YouTube's files: 151.4 s, same samples, seeking works, also with tags and cover written afterwards. Nothing changes
  where there's FFmpeg (yt-dlp rebuilds the file) or if the file has another shape.
- Sets: yt-dlp lists them without titles. `SoundCloud.extract()` asks `api-v2/tracks?ids=` (50 per request) through
  yt-dlp's `_call_api`, which also tells DRM and previews beforehand; if that internal call breaks, the list has ids.
- Previews: `prepare()`, called before the format is chosen, drops `*_preview` formats, and skips the track with its
  reason if nothing else is left. Before, 30 seconds were saved and archived as the song.
- A short link can lead to a profile: yt-dlp would list every track of it. Short links are resolved first, and anything
  that isn't a track or a set is refused.
- New reasons: `drm`, `preview`, `format` ("Requested format is not available", which used to say "Video removed"),
  `rate_limited`, `unsupported_link`. An empty playlist is now listed as empty.
- Covers are tried from the best down (yt-dlp's order) and reduced to 1000 pixels. On YouTube the same picture is chosen,
  sometimes in another compression.
- On Android yt-dlp's cache went to `/data/.cache`, which can't be written: SoundCloud's client id was fetched again
  every time. `XDG_CACHE_HOME` now points to the app's cache.
- Checked with a set of six tracks, three with DRM: CLI (MP3, M4A, two runs), desktop app, emulator (shared text, download,
  Sync, playback and seeking in YouTube Music's player). YouTube's recording from phase 0B still matches, except the
  empty playlist and the cover's compression. Not checked: private links, Go+ accounts, a real phone.

## 2026-11-25 — Phase 0B: sources

- `songhaul/sources/` has what depends on the platform: hosts, normal form of a link, playlist or not, error phrases,
  the id in an error. `core` asks `source_for(url)`; a link of no known platform goes to yt-dlp as before.
- `Source.list()` and `Source.jobs()` of the roadmap aren't there yet: with one platform they'd only wrap yt-dlp.
- Hosts are compared whole. The clipboard used to accept any text containing `youtube.com/`, even another site's link or
  a sentence; now it must be just a link. The fallback name of an untitled playlist on other sites is "Playlist".
- Checked by recording, with the code before and after, 9 listings and 8 downloads (song, song in a mix, part of a
  playlist twice, song inside a playlist, removed video, MP3 with cover, SoundCloud track): events, file names, sizes and
  archives are identical.
- On the emulator: a link inside shared text, a link opened with the app, Sync shown for playlists only.
- Two defects found on the way are in the roadmap's table (empty playlists, "This video is unavailable").

## 2026-11-25 — Phase 0A: renamed to Songhaul

- New plan in [`docs/ROADMAP.md`](docs/ROADMAP.md) (SoundCloud and Spotify links). Its first step is the name: the
  package `ytmpd` is now `songhaul`, the app YT Music Playlist Downloader is Songhaul. Older entries keep the old names.
- `bundle_id` goes in `[tool.flet]`, not only in the Android table: Flet otherwise derives it from `name`, and the data
  folders on macOS and Linux depend on it as much as Android updates do. On Android the template turns its hyphens into
  underscores, so the id stays `io.github.francescopazz.yt_music_playlist_downloader`.
- Windows is the only system with the app's name in the data path (company/product): `paths.migrate()` copies the old
  files once, with `settings.json` last as the mark. Without the mark, a `cookies.txt` removed in Settings would come
  back at the next start. `paths.py` doesn't import Flet, which the test job on GitHub doesn't install.
- Checked on the emulator: the new APK over 0.3.0 (same debug key) kept one app, its history and the old Music folder;
  Sync said there was nothing new. On Windows, with data laid out as 0.5.0 leaves it, Sync said the same.
- A manual run of `release.yml` built all four platforms; its APK has the id and certificate of the published 0.5.0 and
  a higher versionCode. The update check of 0.5.0 follows GitHub's redirect from the old repository name.
- After renaming the project, the local CMake cache in `build/flutter/build/windows` still names the old target and the
  Windows build fails: delete that folder once. GitHub builds from scratch and isn't affected.
- yt-dlp 2026.10.26 can't solve YouTube's current JavaScript challenge (it warns and goes on with the formats left);
  2026.11.23 can, so the minimum goes up with this release.
- Building the APK while the emulator runs can use up Windows' virtual memory: the Gradle daemon died with 140 MB left.
  `GRADLE_OPTS=-Dorg.gradle.jvmargs=-Xmx2g` is enough for this app (Flet's template asks for 8 GB).

## 2026-11-21 — Single songs

- A song link (`watch?v=…`) already went through yt-dlp as a one-entry download, but its file was called
  `NA - <title>`: the template now writes the number only when there is one (`%(playlist_index&{:03d} - |)s`).
- `normalize_url()` turns song links into a plain `watch?v=` link, and a song playing inside a radio mix
  (`list=RD…`, except the curated `RDCLAK`/`RDTMAK` playlists) into the song: the mix is endless.
- GUI texts talk about playlists *or* songs; **Sync** is hidden for songs; Android opens `music.youtube.com/watch`
  links too. Checked from the CLI with a mix link: one file, no number.

## 2026-11-19 — Downloads in the background on Android

- The extension is now `ytmpd_android` (`android/extension`, wheel 0.2.0) with a second service, `KeepAlive`, on top of
  `flutter_foreground_task` 11.0.3: a `dataSync` foreground service with `allowWakeLock`, and a notification. The
  manifest gets `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_DATA_SYNC`, `POST_NOTIFICATIONS` and the `<service>` tag from
  `pyproject.toml`. Without the extension, or if Android refuses the service, the app keeps the screen on as before.
- Adding the plugin made the build fail in `receive_sharing_intent` ("Inconsistent JVM-target compatibility", Java 1.8
  vs Kotlin 17): the newer Kotlin Gradle plugin turns that check into an error.
  `kotlin.jvm.target.validation.mode = "warning"` in `[tool.flet.android.gradle_properties]` fixes it.
- Bug found on the emulator: the first time, starting the service waits for the notification permission dialog; a
  short download had already ended by then, so the service started after the stop and stayed on. `keep_running()` now
  checks, with no `await` in between, whether the download is still running before keeping the service.
- Checked with `dumpsys activity services`: tapping Allow after the download ended leaves no foreground service; with
  the permission granted the service is in the foreground (`types=0x1`) during the download and gone after it. The
  notification's progress text ("Track 1 of 1") wasn't seen in the 6 seconds watched; a run with the screen off on a
  real phone is still to do.

## 2026-11-19 — Share from YouTube Music

- A Flet extension is a Python package that also installs `flutter/<name>/` (a Dart package) at the root of
  site-packages: `serious_python` copies it to `build/flutter-packages`, and the template imports
  `package:<name>/<name>.dart` and calls `<name>.Extension()`. `ytmpd_share` (in `android/share`, packed by
  `build_wheel.py` into `android/wheels`) is a `ShareReceiver` service: `get_initial()` for the share that started the
  app, the `shared` event for later ones. The native side is the `receive_sharing_intent` Flutter plugin.
- `receive_sharing_intent` 1.9.0 compiles against Android SDK 37; Gradle installs it as `android-37.0` and the Android
  Gradle Plugin of Flet 1.1.2's template looks for `android-37`, so the build fails. 1.8.1 (SDK 34) has the same Dart API.
- Tested on the emulator with `am start -a SEND -t text/plain`: with the app closed, "Ascolta su YouTube Music
  https://music.youtube.com/playlist?list=…" opened it with the playlist loaded (the link is picked out of the text);
  with the app open on Settings, a second share reached the same instance (`singleTop`) and loaded the new link.

## 2026-11-18 — Phase 7, and the release workflow on GitHub

- With Actions unblocked, manual runs of `release.yml` built every platform. The APK from CI is signed with the release
  certificate (`4720a0ca…`) and has versionCode 3, above v0.2.0's 2, so it installs as an update.
- The first macOS run failed in `version.sh`: macOS's BSD `sed -i` wants a suffix; `sed -i.bak … && rm *.bak` works
  with both seds. Linux needed nothing beyond Flet's own apt list (`flet_cli.utils.linux_deps`).
- Covers: `hqdefault.jpg` is 480x360 with the 16:9 picture between black bands; cutting the bands before the square
  crop keeps them out (tested). "Me at the zoo" has no `maxresdefault.jpg`, so the fallback was exercised live: MP3
  and M4A both got a 270x270 cover, the MP3 still in ID3v2.3.
- Clean titles: the first rule for endings like " - Official Video" also matched inside "(Girls Trip - Official
  Visualizer)" and left a bracket open; endings now can't contain brackets.
- Sync, run twice through the GUI logic: the first downloaded the track, the second said there was nothing new.
- Not done: downloads in the background on Android (item 4); it needs a Kotlin foreground service.

## 2026-11-18 — Phase 6: keeping up with YouTube

- `yt-dlp-update.yml` (Mondays) runs `.github/scripts/bump_ytdlp.py`. With `--latest 2026.11.10 --ejs 0.8.1` on a copy of
  the files it raised yt-dlp in `requirements.txt`, `pyproject.toml` and the README badges, set the Android
  `yt-dlp-ejs` pin to the one yt-dlp asks for, bumped the app to 0.2.1 and printed `v0.2.1`; against PyPI
  (still 2026.10.26) it changed nothing.
- A tag pushed with `GITHUB_TOKEN` doesn't start other workflows, so the update workflow starts `release.yml` itself
  with `gh workflow run --ref <tag>`; on that ref `github.ref` is the tag, so the release job runs.
- The app asks `api.github.com/repos/…/releases/latest` once at startup, in a thread, with certifi's CA bundle (Android's
  Python has no system one). Run from source as 0.1.0, it showed "Version v0.2.0 is available" with a Download button.
- **Report a problem** builds the report without any link (a playlist can be private) and opens
  `issues/new?title=…&body=…`; with two errors the URL is about 450 characters.

## 2026-11-18 — Phase 5: release workflow and v0.2.0

- `release.yml` is written but has not run yet: GitHub refuses to start any job ("your account is locked due to a
  billing issue"), both for the manual run and for tag `v0.2.0`.
- v0.2.0 was therefore built on the maintainer's PC from the tag, with the same versions as the workflow
  (`--build-version 0.2.0 --build-number 2`) and the release key: `apksigner` shows the certificate
  `CN=YT Music Playlist Downloader`, SHA-256 `4720a0ca…815914`, versionCode 2. The next build from the workflow must
  use a higher build number; GitHub's run numbers for this workflow start at 3, so they do.
- The first local APK build failed with the JVM out of memory (Gradle asks for 8 GB) while the emulator was running;
  closing the emulator was enough.
- Re-running workflow run 2 (tag `v0.2.0`) would now fail at the last step, because the release already exists.

## 2026-11-18 — Phase 4: Android app

Same `ytmpd/gui.py` as the desktop, switching on `page.platform.is_mobile()`. Built with
`flet build apk --arch arm64-v8a x86_64` (54 MB) and tested on the emulator (Android 16, x86_64).

### What works, and how it was checked

| Feature | Check |
|---|---|
| Opening a playlist link with the app | `am start -a VIEW -d https://music.youtube.com/playlist?list=…`: the app opens with the playlist loaded (Flet passes the link as the route `/playlist?list=…`). |
| Phone layout | Navigation bar at the bottom, no format/folder controls, no browser cookies; screenshots in `docs/screenshots`. |
| M4A into `Music/` | yt-dlp's `paths` downloads and tags in app storage and moves only the finished file: `Music/YT Music Playlist Downloader/Uploads from jawed/` holds just the `.m4a`; the archive stays in app storage. |
| QuickJS | `qjs` from quickjs-ng 0.18.0, cross-compiled with NDK r28 and shipped as `ytmpd_qjs/libqjs.so` in a wheel per ABI. Flet's packaging copies any plain `.so` of an installed package into `jniLibs`, and `legacy_packaging = true` extracts it to `ANDROID_NATIVE_LIBRARY_DIR`, where it can run. Settings shows "quickjs"; the download log no longer has the "No supported JavaScript runtime" warning of phase 2. |
| Screen kept on | `dumpsys window` shows `KEEP_SCREEN_ON` during the download and not after. |
| Mobile data warning | With Wi-Fi off, Download asks first; "Download anyway" saves the file. |

### Findings

- Flet's Android activity is a bare `FlutterFragmentActivity`: an intent filter for `SEND` can be declared in
  `pyproject.toml`, but nothing hands `EXTRA_TEXT` to Python. Real sharing needs a Flet extension with Kotlin code.
- Every `subprocess` launch logs `libsigchain: Setting SIGSEGV to SIG_DFL` with a stack trace: it's the child
  resetting its signal handlers, not a crash.
- The emulator shell has no clipboard command and its clipboard is synced with the host's, so the clipboard check on
  resume wasn't tested automatically.
- `cookies.txt` import wasn't tested on the emulator (it needs the system file picker); its code is shared with the
  desktop app.

## 2026-11-18 — Phase 3: desktop app

The Flet app (`main.py`, `ytmpd/gui.py`) was tested three ways: a script driving `App` with a fake page and real
downloads, the window run from source with screenshots, and the packaged `.exe` from `flet build windows`.

### What the tests found

| Found | Fix |
|---|---|
| YouTube sometimes answers the first download with HTTP 403; five downloads in a row then worked. | `core.download()` runs a second pass for 403s only; the archive skips the tracks already done. |
| A 403 message has no video id, so the GUI didn't know which row failed and history saved `null` as title. | A `pre_process` postprocessor remembers the video being processed; errors without an id are attributed to it. |
| `settings.json` written by Windows PowerShell 5.1 starts with a BOM and failed to load, silently resetting the settings. | Read with `utf-8-sig`. |
| A link to a missing playlist showed "Unexpected error". | New reason kind `not_found`. |
| In the packaged app, a command-line argument leaves the window blank. Flet's runner uses `args[0]` as the page URL and never starts Python. | The startup link comes from the `YTMPD_URL` environment variable instead of `sys.argv`. |

### Windows build notes

- Needs Visual Studio Build Tools 2022 (C++ desktop workload) and Developer Mode. Developer Mode was off again
  by the time of the Windows build, after working for the Android one; check `AllowDevelopmentWithoutDevLicense` under
  `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock` if Flutter asks for it again. PowerShell 5.1's
  `New-Item -ItemType SymbolicLink` needs admin even with Developer Mode; `cmd /c mklink` is the right test.
- Output: `build/windows`, 210 MB (Python 3.14, yt-dlp, the 100 MB FFmpeg from `imageio-ffmpeg`); 85 MB zipped.
- The first start after a build takes 25–40 s while Python unpacks; later starts show the UI in about 3 s.
- The packaged app keeps its data in `%APPDATA%\Francesco Pazzaglia\YT Music Playlist Downloader\data`
  (`FLET_APP_STORAGE_DATA`) and its Python console in `%LOCALAPPDATA%\Francesco Pazzaglia\YT Music Playlist Downloader\console.log`.
- Faking the user folder (`USERPROFILE`) to keep test files out of the real one breaks the packaged app
  (`MissingPlatformDirectoryException`); point the download folder in `settings.json` somewhere else instead.

## 2026-11-17 — Phase 2: Android spike

A throwaway Flet app ([`spike/android/main.py`](spike/android/main.py)) that imports `ytmpd.core` and runs every check
at startup. Built with Flet 1.1.2 (`flet build apk --arch arm64-v8a x86_64`), run on the Android Studio emulator:
Android 16 (API 36.1), x86_64, Google Play image. Test video: "Me at the zoo" (19 s, public), through its channel's
uploads playlist.

### Answers

| Question | Answer | Evidence |
|---|---|---|
| Does yt-dlp run inside a Flet APK? | **Yes.** | Python 3.14.10 and yt-dlp 2026.10.26 start; `list_playlist()` returns the track in 2.3 s. |
| Is there a JavaScript runtime? | **No, and today it still works without one.** | `download()` finishes in 3.5 s, but yt-dlp warns that extraction without a JS runtime is deprecated and some formats may be missing. `yt-dlp-ejs` is installed; it just has nothing to run on. |
| Can the app run FFmpeg? | **Not needed for v1.** Bundling it was not tried. | M4A works without it: the file is tagged by `Mp4Tags` (title, artist). yt-dlp warns that it wrote a "DASH m4a", but Android's MediaStore reads it fine: duration 19 064 ms, `audio/mp4`, title and artist from the tags. |
| Where do files go? | **Download to app storage, then copy into `Music/`.** No permission needed. | `shutil.copy` of the `.m4a` into `/storage/emulated/0/Music/ytmpd-spike/` works and the file shows up in MediaStore owned by the app. Writing a `.txt` there fails with `PermissionError: [Errno 1] Operation not permitted`. Downloading straight into `Music/` leaves nothing, most likely because yt-dlp's `.part` temp file is refused the same way. |
| Does a 50-track playlist finish with the screen off? | **Not tested.** | Needs a real phone and a real playlist. |

### Decisions

- **Stack confirmed: Flet.** No need for the Kotlin fallback.
- **Android v1 is M4A only.** MP3 on Android waits until someone needs it; then try a static `ffmpeg` packed as
  `libffmpeg.so` with `--android-legacy-packaging`.
- **Storage layout on Android:** yt-dlp's `paths` option (`{"temp": <app storage>, "home": <Music folder>}`) downloads
  and tags in app storage and moves only the finished `.m4a` into `Music/`. The archive file stays in app storage.
  `core.download()` needs two new optional arguments for this (`temp_dir`, `archive`); do it in phase 4.
- **JS runtime is the main open risk.** It works now, but yt-dlp has deprecated the no-runtime path. Before phase 4:
  try a QuickJS binary for arm64 packed as a native library, and enable `quickjs` with its path.

### Build notes

- Windows needs **Developer Mode** on (Settings → System → For developers): Flutter's plugin build uses symlinks.
- The first build downloads Flutter 3.47.9, Python 3.14 for Android and the Android cmdline-tools; Gradle took 11
  minutes the first time.
- `flet build` crashed at the very end while logging Flutter's "√ Built" line to a file in cp1252, after the APK was
  already written. Run it with `PYTHONUTF8=1` to avoid it.
- The APK is 112 MB with two ABIs; `--split-per-abi` will roughly halve each download.
- Packages: only pure-Python ones (`yt-dlp`, `yt-dlp-ejs`, `mutagen`, `requests`, `certifi`). The native extras of
  `yt-dlp[default]` (brotli, pycryptodomex, websockets) were left out and YouTube doesn't need them.
- The emulator reloaded its boot snapshot once and wiped the installed APK; reinstall if `pm list packages` doesn't
  show it.

### Reproduce

```bash
cp -r ytmpd spike/android/ytmpd          # the build only packages the app folder
cd spike/android
PYTHONUTF8=1 ../../.venv/Scripts/flet build apk --arch arm64-v8a x86_64 --yes
adb install -r build/flutter/build/app/outputs/flutter-apk/app-release.apk
adb logcat | grep SPIKE                  # results, also shown on screen
```

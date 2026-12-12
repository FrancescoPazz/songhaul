"""Groove, the app's look, in one place: a record at night. The plum of the icon is the ground, its ring a record that
turns while a download runs, the logo's red its label.

Colours, type, sizes and motion are plain values, so the tests can check the contrast without Flet; build() turns them
into Flet's Theme.
"""

import zlib

BRAND = "#E0475B"  # the logo's red

PALETTES = {
    "dark": {
        "surface": "#1D1517",  # the icon's ground
        "panel_low": "#241A1D",
        "panel": "#2B2024",  # lists, cards, settings sections
        "panel_high": "#382A2F",
        "panel_highest": "#43333A",
        "ink": "#F3DFE2",  # the icon's light pink
        "muted": "#C4A9B0",
        "outline": "#8C737A",
        "line": "#4A3A40",
        "primary": "#FF8597",  # the brand red, lighter, so text and filled buttons read on plum
        "on_primary": "#1D1517",
        "tonal": "#4A2A33",  # navigation indicator, tonal buttons
        "on_tonal": "#FFD9DF",
        "gold": "#F0B860",  # already in the folder
        "on_gold": "#1D1517",
        "error": "#FFB4AB",
        "on_error": "#690005",
        "inverse": "#F3DFE2",  # snack bars
        "on_inverse": "#2A1A1E",
        "inverse_primary": "#A8203A",
    },
    "light": {
        "surface": "#FFF7F8",
        "panel_low": "#FBEEF0",
        "panel": "#F7E6E9",
        "panel_high": "#F0D8DC",
        "panel_highest": "#EACDD3",
        "ink": "#2A1A1E",
        "muted": "#6E525A",
        "outline": "#8E6F77",
        "line": "#E3C9CF",
        "primary": "#B3263D",
        "on_primary": "#FFFFFF",
        "tonal": "#F6D0D7",
        "on_tonal": "#3B0A14",
        "gold": "#8A5A00",
        "on_gold": "#FFFFFF",
        "error": "#BA1A1A",
        "on_error": "#FFFFFF",
        "inverse": "#3A2A2F",
        "on_inverse": "#FCEFF1",
        "inverse_primary": "#FF8597",
    },
}

# (text, background, minimum ratio): WCAG AA, 4.5 for text and 3 for borders and icons. The tests check them.
CONTRAST = [
    *(("ink", bg, 4.5) for bg in ("surface", "panel_low", "panel", "panel_high", "panel_highest", "tonal")),
    *(("muted", bg, 4.5) for bg in ("surface", "panel_low", "panel", "panel_high")),
    *(("primary", bg, 4.5) for bg in ("surface", "panel", "panel_high")),
    *(("error", bg, 4.5) for bg in ("surface", "panel")),
    ("on_primary", "primary", 4.5), ("on_tonal", "tonal", 4.5), ("on_gold", "gold", 4.5), ("on_error", "error", 4.5),
    ("on_inverse", "inverse", 4.5), ("inverse_primary", "inverse", 4.5),
    ("gold", "panel", 3), ("outline", "surface", 3), ("outline", "panel", 3),
]

# The record itself is vinyl in both themes (two groove shades, then the edge catching the light); its label takes
# one of these, chosen by the playlist's title.
VINYL = ("#120C0E", "#2A1E22", "#4A3A40")
LABELS = (BRAND, "#F0B860", "#FF8597", "#A8324A")

# Static weights: Flet can't pick a weight from a variable font. SIL Open Font License, texts in assets/fonts.
DISPLAY, NUMBERS, TEXT, LABEL = "Bricolage", "Bricolage SemiBold", "Figtree", "Figtree SemiBold"
FONTS = {
    DISPLAY: "fonts/BricolageGrotesque-ExtraBold.ttf",
    NUMBERS: "fonts/BricolageGrotesque-SemiBold.ttf",
    TEXT: "fonts/Figtree-Regular.ttf",
    LABEL: "fonts/Figtree-SemiBold.ttf",
}

SPACE = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24}
RADIUS = {"field": 26, "panel": 22, "card": 20, "control": 14, "check": 6}
CONTROL_HEIGHT = 52  # the link field and the buttons next to it
DISC = {"header": 104, "header_phone": 72, "empty": 128, "card": 56, "card_phone": 40, "logo": 36}
MOTION = {"spin_ms": 1000, "state_ms": 150}  # a quarter turn a second while downloading; status icons cross-fade


def label_color(title: str | None) -> str:
    """The same playlist always gets the same label."""
    return LABELS[zlib.crc32((title or "").encode()) % len(LABELS)]


def build(dark: bool):
    """Flet's Theme for one brightness. Every colour role the app shows is set, so nothing falls back to the
    defaults Material would derive from the seed."""
    import flet as ft

    p = PALETTES["dark" if dark else "light"]

    def style(family, size, color=p["ink"], **kwargs):  # without a colour Flet's text would be black in dark mode
        return ft.TextStyle(font_family=family, size=size, color=color, **kwargs)

    pill = ft.ButtonStyle(shape=ft.StadiumBorder(), text_style=style(LABEL, 14),
                          padding=ft.Padding.symmetric(horizontal=SPACE["xl"], vertical=SPACE["md"]))
    return ft.Theme(
        color_scheme_seed=BRAND,
        color_scheme=ft.ColorScheme(
            primary=p["primary"], on_primary=p["on_primary"],
            primary_container=p["tonal"], on_primary_container=p["on_tonal"],
            secondary=p["primary"], on_secondary=p["on_primary"],
            secondary_container=p["tonal"], on_secondary_container=p["on_tonal"],
            tertiary=p["gold"], on_tertiary=p["on_gold"],
            error=p["error"], on_error=p["on_error"],
            surface=p["surface"], on_surface=p["ink"], on_surface_variant=p["muted"],
            surface_container_lowest=p["surface"], surface_container_low=p["panel_low"],
            surface_container=p["panel"], surface_container_high=p["panel_high"],
            surface_container_highest=p["panel_highest"], surface_tint=p["surface"],
            outline=p["outline"], outline_variant=p["line"],
            inverse_surface=p["inverse"], on_inverse_surface=p["on_inverse"], inverse_primary=p["inverse_primary"],
            shadow="#000000", scrim="#000000",
        ),
        font_family=TEXT,
        text_theme=ft.TextTheme(
            headline_small=style(DISPLAY, 30, letter_spacing=-0.5),
            title_large=style(DISPLAY, 22, letter_spacing=-0.3),
            title_medium=style(DISPLAY, 18),
            title_small=style(LABEL, 14),
            body_large=style(TEXT, 16), body_medium=style(TEXT, 14), body_small=style(TEXT, 12),
            label_large=style(LABEL, 14), label_medium=style(LABEL, 12), label_small=style(LABEL, 11),
        ),
        scaffold_bgcolor=p["surface"],
        divider_color=p["line"],
        filled_button_theme=ft.FilledButtonTheme(style=pill),
        outlined_button_theme=ft.OutlinedButtonTheme(style=pill),
        text_button_theme=ft.TextButtonTheme(
            style=ft.ButtonStyle(shape=ft.StadiumBorder(), text_style=style(LABEL, 14))),
        checkbox_theme=ft.CheckboxTheme(shape=ft.RoundedRectangleBorder(radius=RADIUS["check"])),
        progress_indicator_theme=ft.ProgressIndicatorTheme(
            color=p["primary"], linear_track_color=p["panel_high"], circular_track_color=p["panel_high"],
            linear_min_height=6, border_radius=3, stroke_cap=ft.StrokeCap.ROUND),
        navigation_rail_theme=ft.NavigationRailTheme(
            bgcolor=p["surface"], indicator_color=p["tonal"], indicator_shape=ft.StadiumBorder(), min_width=92,
            selected_label_text_style=style(LABEL, 12),
            unselected_label_text_style=style(LABEL, 12, color=p["muted"])),
        navigation_bar_theme=ft.NavigationBarTheme(
            bgcolor=p["panel_low"], indicator_color=p["tonal"], indicator_shape=ft.StadiumBorder(),
            label_text_style={ft.ControlState.SELECTED: style(LABEL, 12),
                              ft.ControlState.DEFAULT: style(LABEL, 12, color=p["muted"])}),
        dialog_theme=ft.DialogTheme(bgcolor=p["panel"], shape=ft.RoundedRectangleBorder(radius=RADIUS["panel"]),
                                    title_text_style=style(DISPLAY, 22)),
        snackbar_theme=ft.SnackBarTheme(
            behavior=ft.SnackBarBehavior.FLOATING, bgcolor=p["inverse"], action_text_color=p["inverse_primary"],
            content_text_style=style(TEXT, 14, color=p["on_inverse"]),
            shape=ft.RoundedRectangleBorder(radius=RADIUS["control"])),
    )

# main.py


from pathlib import Path

from kivy.app import App
from kivy.core.audio import SoundLoader
from kivy.animation import Animation
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.clock import Clock
from engine import GameEngine
from kivy.core.text import LabelBase
import os
from kivy.resources import resource_add_path

resource_add_path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


import sys

def resource_path(relative_path: str) -> str:
    """
    Absolute path to resource; works in dev + PyInstaller onefile.
    """
    base_path = getattr(sys, "_MEIPASS", os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    return os.path.join(base_path, relative_path)

LabelBase.register(name="Medieval", fn_regular=resource_path("assets/fonts/medieval.ttf"))
LabelBase.register(name="StorySerif", fn_regular=resource_path("assets/fonts/serif.ttf"))


KV = r"""
<FancyButton>:
    color: (0.98, 0.95, 0.88, 1)
    font_size: "16sp"
    markup: True
    canvas.before:
        Color:
            rgba: (0.18, 0.11, 0.06, 1)  # shadow/bevel base
        RoundedRectangle:
            pos: self.x, self.y - dp(2)
            size: self.size
            radius: [dp(10)]

<GameUI>:
    orientation: "vertical"
    spacing: dp(10)
    padding: dp(12)

    canvas.before:
        # 1) Faint medieval background image (behind everything)
        Color:
            rgba: (1, 1, 1, 0.25)   # <-- opacity of the art (tweak 0.08 to 0.20)
        Rectangle:
            pos: self.pos
            size: self.size
            source: root.global_bg_source

        # 2) Dark overlay so text/buttons remain readable
        Color:
            rgba: (0.12, 0.09, 0.06, 0.05)  # <-- overlay alpha (tweak 0.80 to 0.95)
        Rectangle:
            pos: self.pos
            size: self.size


    # =========================
    # HEADER (Title + HUD)
    # =========================
    FloatLayout:
        size_hint_y: None
        height: dp(120)

        Image:
            id: parchment
            source: ""
            allow_stretch: True
            keep_ratio: False
            opacity: 1

        BoxLayout:
            orientation: "vertical"
            spacing: dp(8)
            padding: dp(18)
            pos_hint: {"x": 0, "y": 0}
            size_hint: (1, 1)

            canvas.before:
                Color:
                    rgba: (0.95, 0.92, 0.84, 1)
                RoundedRectangle:
                    pos: self.pos
                    size: self.size
                    radius: [dp(16)]
                Color:
                    rgba: (0.25, 0.18, 0.10, 1)
                Line:
                    rounded_rectangle: (self.x, self.y, self.width, self.height, dp(16))
                    width: dp(1.2)

            Label:
                text: "[b]A Knight's Road[/b]"
                markup: True
                font_name: "Medieval"
                font_size: "26sp"
                color: (0.10, 0.06, 0.03, 1)
                size_hint_y: None
                height: dp(38)

            BoxLayout:
                id: hud
                size_hint_y: None
                height: dp(42)
                spacing: dp(10)
                padding: dp(10), dp(6)

                canvas.before:
                    Color:
                        rgba: (0.20, 0.14, 0.08, 0.95)
                    RoundedRectangle:
                        pos: self.pos
                        size: self.size
                        radius: [dp(14)]

                BoxLayout:
                    orientation: "vertical"
                    size_hint_x: 0.40
                    spacing: dp(2)

                    Label:
                        id: hp_text
                        text: "HP: --/--"
                        font_name: "StorySerif"
                        font_size: "14sp"
                        color: (0.98, 0.95, 0.88, 1)
                        halign: "left"
                        valign: "middle"
                        text_size: self.size

                    ProgressBar:
                        id: hp_bar
                        max: 100
                        value: 100

                Label:
                    id: loc_text
                    text: "Location: --"
                    font_name: "StorySerif"
                    font_size: "14sp"
                    color: (0.98, 0.95, 0.88, 1)
                    halign: "center"
                    valign: "middle"
                    text_size: self.size
                    size_hint_x: 0.35

                BoxLayout:
                    orientation: "vertical"
                    size_hint_x: 0.25
                    spacing: dp(2)

                    Label:
                        id: gold_text
                        text: "Gold: --"
                        font_name: "StorySerif"
                        font_size: "14sp"
                        color: (0.98, 0.95, 0.88, 1)
                        halign: "right"
                        valign: "middle"
                        text_size: self.size

                    Label:
                        id: lvl_text
                        text: "Lvl: --"
                        font_name: "StorySerif"
                        font_size: "14sp"
                        color: (0.98, 0.95, 0.88, 1)
                        halign: "right"
                        valign: "middle"
                        text_size: self.size

    # =========================
    # MAIN CONTENT
    # =========================

    Image:
        id: bg
        size_hint_y: 0.44
        allow_stretch: True
        keep_ratio: False

    Image:
        id: portrait
        size_hint_y: 0.14
        allow_stretch: True
        keep_ratio: True

    BoxLayout:
        size_hint_y: 0.30
        padding: dp(10)
        canvas.before:
            Color:
                rgba: (0.98, 0.96, 0.90, 0.92)
            RoundedRectangle:
                pos: self.pos
                size: self.size
                radius: [dp(14)]
            Color:
                rgba: (0.25, 0.18, 0.10, 1)
            Line:
                rounded_rectangle: (self.x, self.y, self.width, self.height, dp(14))
                width: dp(1.2)

        ScrollView:
            do_scroll_x: False
            bar_width: dp(8)

            Label:
                id: log
                text: ""
                markup: True
                font_name: "StorySerif"
                font_size: "18sp"
                color: (0.10, 0.06, 0.03, 1)
                text_size: self.width - dp(10), None
                size_hint_y: None
                height: self.texture_size[1]
                halign: "left"
                valign: "top"

    ScrollView:
        do_scroll_x: False
        bar_width: dp(8)
        size_hint_y: 0.20

        GridLayout:
            id: choices_grid
            cols: 2
            spacing: dp(8)
            size_hint_y: None
            height: self.minimum_height

    BoxLayout:
        size_hint_y: None
        height: dp(48)
        spacing: dp(8)

        TextInput:
            id: input
            multiline: False
            on_text_validate: root.on_submit()
            hint_text: "Type (name, etc.) then press Submit"
            font_size: "16sp"
            background_color: (0.95, 0.92, 0.85, 1)
            foreground_color: (0.10, 0.06, 0.03, 1)
            cursor_color: (0.10, 0.06, 0.03, 1)

        FancyButton:
            text: "Submit"
            on_press: root.on_submit()

        FancyButton:
            text: "Clear"
            on_press: root.on_clear()

    Label:
        id: ad_banner
        text: "[i]Ad banner placeholder[/i]"
        markup: True
        font_size: "14sp"
        color: (0.10, 0.06, 0.03, 1)
        size_hint_y: None
        height: dp(22)

"""

Builder.load_string(KV)


from kivy.properties import ListProperty, StringProperty
from kivy.uix.button import Button
from kivy.core.window import Window
from kivy.animation import Animation

class FancyButton(Button):
    base_color = ListProperty([0.35, 0.22, 0.12, 1])
    hover_color = ListProperty([0.42, 0.28, 0.16, 1])
    down_color = ListProperty([0.25, 0.16, 0.09, 1])

    def __init__(self, **kwargs):
        # If a button is created with a custom background_color (like your choice buttons),
        # treat that as its base color and auto-generate hover/down colors from it.
        provided_bg = kwargs.get("background_color", None)

        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""

        if provided_bg is not None:
            self.base_color = list(provided_bg)
            self.hover_color = self._tint(self.base_color, 1.15)
            self.down_color = self._tint(self.base_color, 0.82)

        self.background_color = self.base_color

        self._inside = False
        Window.bind(mouse_pos=self._on_mouse_pos)

    def _tint(self, rgba, mult):
        # brighten/darken RGB only; keep alpha the same
        r, g, b, a = rgba
        r = min(1.0, max(0.0, r * mult))
        g = min(1.0, max(0.0, g * mult))
        b = min(1.0, max(0.0, b * mult))
        return [r, g, b, a]

    def _animate_bg(self, target, d=0.12):
        Animation.cancel_all(self, "background_color")
        Animation(background_color=target, d=d, t="out_quad").start(self)

    def _animate_press(self, pressed: bool):
        # subtle “pop” effect using opacity (safe in layouts)
        Animation.cancel_all(self, "opacity")
        if pressed:
            Animation(opacity=0.90, d=0.06, t="out_quad").start(self)
        else:
            Animation(opacity=1.0, d=0.10, t="out_quad").start(self)

    def _on_mouse_pos(self, _win, pos):
        if not self.get_root_window():
            return

        inside = self.collide_point(*self.to_widget(*pos))
        if inside == self._inside:
            return

        self._inside = inside

        # Don’t fight the pressed state
        if self.state == "down":
            return

        self._animate_bg(self.hover_color if inside else self.base_color, d=0.10)

    def on_press(self):
        self._animate_bg(self.down_color, d=0.06)
        self._animate_press(True)
        return super().on_press()

    def on_release(self):
        # go back to hover or base depending on pointer location
        target = self.hover_color if self._inside else self.base_color
        self._animate_bg(target, d=0.10)
        self._animate_press(False)
        return super().on_release()

    def on_state(self, *_):
        # if state changes without mouse move, keep visuals correct
        if self.state == "down":
            self._animate_bg(self.down_color, d=0.06)
        else:
            target = self.hover_color if self._inside else self.base_color
            self._animate_bg(target, d=0.10)


from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget
from kivy.uix.image import Image
from kivy.graphics import Color, Ellipse, Rectangle
from kivy.animation import Animation
from kivy.metrics import dp

class MapOverlay(FloatLayout):
    """
    Fullscreen overlay: map + moving marker.
    Now supports:
      - a mid-travel callback (for encounters)
      - pausing/resuming the marker animation
    """

        # --- NEW: make the overlay modal (block clicks/touches) ---
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if self.collide_point(*touch.pos):
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if self.collide_point(*touch.pos):
            return True
        return super().on_touch_up(touch)


    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint = (1, 1)

        # Internal state for pausing/resuming
        self._anim = None
        self._mid_fired = False
        self._end_px = None

        # Darken background a bit
        with self.canvas.before:
            Color(0, 0, 0, 0.55)
            self._shade = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync_bg, size=self._sync_bg)

        # Map image
        self.map_image = Image(
            source=resource_path("assets/ui/map_placeholder.png"),
            allow_stretch=True,
            keep_ratio=False,
            opacity=1,
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
        )
        self.add_widget(self.map_image)

        # Marker dot (no asset needed)
        self.marker = Widget(size_hint=(None, None), size=(dp(18), dp(18)))
        with self.marker.canvas:
            Color(0.90, 0.20, 0.15, 1)
            self._dot = Ellipse(pos=self.marker.pos, size=self.marker.size)
        self.marker.bind(pos=self._sync_marker, size=self._sync_marker)
        self.add_widget(self.marker)

    def _sync_bg(self, *_):
        self._shade.pos = self.pos
        self._shade.size = self.size

    def _sync_marker(self, *_):
        self._dot.pos = self.marker.pos
        self._dot.size = self.marker.size

    def _to_px_center(self, xy):
        """xy is (0..1, 0..1) normalized -> return pixel center (x,y)."""
        return (self.x + xy[0] * self.width, self.y + xy[1] * self.height)

    def start(self, start_xy, end_xy, duration=1.6, mid_progress=0.55, on_mid=None, on_finish=None):
        """
        Animates marker start->end.
        Calls on_mid once when progress >= mid_progress.
        Calls on_finish at the end if not interrupted.
        """
        self._mid_fired = False
        sx, sy = self._to_px_center(start_xy)
        ex, ey = self._to_px_center(end_xy)
        self._end_px = (ex, ey)

        # Place marker at start
        self.marker.pos = (sx - self.marker.width / 2, sy - self.marker.height / 2)

        # Build animation
        self._anim = Animation(
            x=ex - self.marker.width / 2,
            y=ey - self.marker.height / 2,
            d=duration,
            t="in_out_quad"
        )

        # Mid callback
        if on_mid:
            def _progress(_anim, _widget, prog):
                if (not self._mid_fired) and prog >= float(mid_progress):
                    self._mid_fired = True
                    on_mid()
            self._anim.bind(on_progress=_progress)

        # Finish callback
        if on_finish:
            self._anim.bind(on_complete=lambda *_: on_finish())

        self._anim.start(self.marker)

    def pause(self):
        """Cancel current animation but leave marker where it is."""
        if self._anim:
            Animation.cancel_all(self.marker)
            self._anim = None

    def resume_to_end(self, duration=0.8, on_finish=None):
        """Resume marker from current position to the saved end point."""
        if not self._end_px:
            if on_finish:
                on_finish()
            return

        ex, ey = self._end_px
        self._anim = Animation(
            x=ex - self.marker.width / 2,
            y=ey - self.marker.height / 2,
            d=duration,
            t="in_out_quad"
        )
        if on_finish:
            self._anim.bind(on_complete=lambda *_: on_finish())

        self._anim.start(self.marker)


class GameUI(BoxLayout):

    # faint “global” background image shown behind all screens
    global_bg_source = StringProperty("")  # set in __init__

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.global_bg_source = resource_path("assets/ui/codex_bg.png")
        self.sfx_click = SoundLoader.load(resource_path("assets/sfx/click.wav"))
        self.sfx_sword = SoundLoader.load(resource_path("assets/sfx/sword.wav"))
        self.sfx_travel = SoundLoader.load(resource_path("assets/sfx/travel.wav"))
        self._bg_front = "a"  # which one is currently visible
        from kivy.app import App
        self.engine = GameEngine(save_dir=App.get_running_app().user_data_dir)

                # Simple map coordinates (0..1). You can fine-tune later.
        self.map_coords = {
            "Prague, Czech Republic": (0.503, 0.55),
            "Rothenburg ob der Tauber, Germany": (0.387, 0.50),
            "Mont Saint Michel, France": (0.248, 0.43),
            "San Gimignano, Italy": (0.38, 0.305),
            "Florence, Italy": (0.39, 0.32),
        }

                # --- travel/map state ---
        self._map_overlay = None
        self._travel_dest = None
        self._travel_end_xy = None
        self._travel_paused_for_encounter = False
        self._travel_pending_arrival_step = None


        self._map_overlay = None
        self._pending_travel_step = None
        self._pending_travel_dest = None


        from kivy.app import App
        self.save_dir = App.get_running_app().user_data_dir

        self.current_choices = []
        self.current_step = None  # last StepResult rendered (used by on_submit)
        Window.bind(size=self._on_window_size)
        self._on_window_size()  # set initial columns
        # Track last screen state so we only fade on big changes
        self._last_bg = None
        self._last_in_combat = False
        self.render(self.engine.start())
        self.music = SoundLoader.load(resource_path("assets/music/ambience.mp3"))
        if self.music:
            self.music.loop = True
            self.music.volume = 0.35
            self.music.play()
        else:
            print("WARNING: Could not load music file.")


    def _choice_color(self, label: str):
        t = (label or "").lower()

    # Combat
        if any(k in t for k in ["attack", "fight", "strike", "tournament", "challenge"]):
            return (0.45, 0.18, 0.12, 1)

    # Travel / Explore
        if any(k in t for k in ["travel", "go to", "ride", "walk", "explore", "map"]):
            return (0.20, 0.32, 0.22, 1)

    # Shop / Gold
        if any(k in t for k in ["shop", "buy", "sell", "gold", "merchant"]):
            return (0.45, 0.36, 0.14, 1)

    # Rest / Heal
        if any(k in t for k in ["rest", "sleep", "heal", "inn"]):
            return (0.22, 0.26, 0.40, 1)

    # Default
        return (0.35, 0.22, 0.12, 1)


    def _on_window_size(self, *_):
        cols = 1 if Window.width < 520 else 2
        self.ids.choices_grid.cols = cols

    def on_clear(self):
        self.ids.log.text = ""

    def append_lines(self, lines):
        log = self.ids.log
        for line in lines:
            if line.strip():  # avoid empty lines looking weird
                log.text += f"{line}\n"
            else:
                log.text += "\n"
    # Optional: scroll to bottom
        log.parent.scroll_y = 0

    def _set_ui_enabled(self, enabled: bool):
    # Choice buttons
        self.ids.choices_grid.disabled = not enabled
    # Text input + submit/clear row (optional but recommended)
        self.ids.input.disabled = not enabled


    def clear_choices(self):
        self.ids.choices_grid.clear_widgets()

    def _update_images(self, step):
        if step.background:
            self.ids.bg.source = resource_path(step.background)

        if step.portrait:
            self.ids.portrait.opacity = 0
            self.ids.portrait.source = resource_path(step.portrait)
            Animation(opacity=1, duration=0.25).start(self.ids.portrait)
        else:
            self.ids.portrait.source = ""
            self.ids.portrait.opacity = 0

    def _update_hud(self):
        p = getattr(self.engine, "player", None)
        if not p:
            self.ids.hp_text.text = "HP: --/--"
            self.ids.loc_text.text = "Location: --"
            self.ids.gold_text.text = "Gold: --"
            self.ids.lvl_text.text = "Lvl: --"
            self.ids.hp_bar.max = 100
            self.ids.hp_bar.value = 100
            return

        hp = int(getattr(p, "health", 0))
        mx = int(getattr(p, "max_health", 100))
        gold = int(getattr(p, "gold", 0))
        lvl = int(getattr(p, "level", 1))

        loc = getattr(self.engine, "location", None) or "Unknown"

        self.ids.hp_text.text = f"HP: {hp}/{mx}"
        self.ids.hp_bar.max = max(1, mx)
        self.ids.hp_bar.value = max(0, min(hp, mx))

        self.ids.loc_text.text = f"Location: {loc}"
        self.ids.gold_text.text = f"Gold: {gold}"
        self.ids.lvl_text.text = f"Lvl: {lvl}"


    def _update_ads(self):
        banner = self.ids.ad_banner
        if self.engine.player and getattr(self.engine.player, "no_ads", False):
            banner.opacity = 0
            banner.height = dp(1)
            banner.disabled = True
        else:
            banner.opacity = 1
            banner.height = dp(22)
            banner.disabled = False

    def render(self, step):

        self.current_step = step
        # Detect "big transitions"
        new_bg = getattr(step, "background", None)
        new_in_combat = any(getattr(c, "id", "").startswith("combat_") for c in getattr(step, "choices", []))

        should_fade = (new_bg != self._last_bg) or (new_in_combat != self._last_in_combat)

    # Save state for next time
        self._last_bg = new_bg
        self._last_in_combat = new_in_combat

    # Fade ONLY on travel (bg change) or combat mode changes
        if should_fade:
            try:
                self.opacity = 0.0
                Animation(opacity=1.0, d=0.12, t="out_quad").start(self)
            except Exception:
                pass

        self.append_lines(step.lines)
        self.current_choices = list(step.choices)
        self._update_images(step)
        self.clear_choices()

        for i, ch in enumerate(step.choices, start=1):
            b = FancyButton(
                text=f"{i}. {ch.label}",
                size_hint_y=None,
                height=dp(46),
                font_size="16sp",
                background_normal="",
                background_color=self._choice_color(ch.label),
                color=(0.98, 0.95, 0.88, 1),
            )
            b.bind(on_press=lambda _, c=ch: self.on_choice(c))
            self.ids.choices_grid.add_widget(b)

        self._update_hud()

        self._update_ads()

    def _overlay_remove(self, on_done=None):
        """Fade out + remove overlay from Window safely."""
        from kivy.core.window import Window

        if not self._map_overlay:
            if on_done:
                on_done()
            return

        overlay = self._map_overlay
        overlay.disabled = True

        def _finish(_anim=None, _w=None):
            try:
                Window.remove_widget(overlay)
            except Exception:
                pass
        # IMPORTANT: only clear if this is still the active overlay
            if self._map_overlay is overlay:
                self._map_overlay = None
            if on_done:
                on_done()

        Animation.cancel_all(overlay, "opacity")
        anim = Animation(opacity=0, d=0.18, t="out_quad")
        anim.bind(on_complete=_finish)
        anim.start(overlay)


    def _overlay_show(self, overlay, on_shown=None):
        """Add overlay to Window and fade it in."""
        from kivy.core.window import Window

        if not overlay:
            if on_shown:
                on_shown()
            return

        overlay.opacity = 0
        overlay.disabled = False  # overlay should never eat clicks
        try:
            Window.add_widget(overlay)
        except Exception:
            pass

        Animation.cancel_all(overlay, "opacity")

        def _finish(_anim=None, _w=None):
            if on_shown:
                on_shown()

        anim = Animation(opacity=1, d=0.18, t="out_quad")
        anim.bind(on_complete=_finish)
        anim.start(overlay)


    def _reset_travel_state(self):
        self._travel_dest = None
        self._travel_end_xy = None
        self._travel_paused_for_encounter = False
        self._travel_pending_arrival_step = None
        

    def play_travel_map(self, dest: str):
        """
        Smooth travel:
        - show map + move marker
        - at mid-point, roll travel event
             - if encounter: pause marker, fade map out, show encounter screen
             - if peaceful: keep moving, then show arrival
        """
        if not self.engine.location:
            step = self.engine.choose("travel_to", {"dest": dest})
            self.render(step)
            return

        start_xy = self.map_coords.get(self.engine.location)
        end_xy = self.map_coords.get(dest)

    # If we don't have coords, fallback to instant travel (no animation)
        if not start_xy or not end_xy:
            step = self.engine.choose("travel_to", {"dest": dest})
            self.render(step)
            return

        self._set_ui_enabled(False)

    # Build + show overlay (on Window)
        self._map_overlay = MapOverlay()
        self._map_overlay.disabled = False
        self._map_overlay.opacity = 1

        self._overlay_show(self._map_overlay)

        self._travel_dest = dest
        self._travel_end_xy = end_xy
        self._travel_paused_for_encounter = False
        self._travel_pending_arrival_step = None


    # Travel SFX (optional)
        if self.sfx_travel:
            self.sfx_travel.stop()
            self.sfx_travel.play()

        def on_mid():
        # Roll travel outcome mid-animation
            step = self.engine.choose("travel_to", {"dest": dest})
            ids = [c.id for c in step.choices]

        # Encounter screen detected
            if "travel_continue" in ids and "travel_back" in ids:
                self._travel_paused_for_encounter = True

                if self._map_overlay:
                    self._map_overlay.pause()

            # Fade map out, remove it, then show encounter (clean cut)
                def _show_encounter():
                    self._set_ui_enabled(True)
                    self.render(step)

                self._overlay_remove(on_done=_show_encounter)
                return

        # Peaceful travel: save the arrival step, let animation finish
            self._travel_pending_arrival_step = step

        def on_finish():
        # If we paused for encounter, don't auto-finish the trip here
            if self._travel_paused_for_encounter:
                return

        # Remove overlay cleanly, then render arrival
            def _after_remove():
                if self._travel_pending_arrival_step is not None:
                    self.render(self._travel_pending_arrival_step)
                else:
                # safety fallback
                    step = self.engine.choose("travel_to", {"dest": dest})
                    self.render(step)

                self._reset_travel_state()
                self._set_ui_enabled(True)


            self._overlay_remove(on_done=_after_remove)

    # Start marker movement
        self._map_overlay.start(
            start_xy,
            end_xy,
            duration=3.0,
            mid_progress=0.55,
            on_mid=on_mid,
            on_finish=on_finish
        )

    # keep log scrolled
        Clock.schedule_once(lambda _dt: setattr(self.ids.log.parent, "scroll_y", 0), 0)
        self._update_ads()

# Safely scroll the story log to the bottom after Kivy finishes layout
        def _scroll_to_bottom(_dt):
            self.ids.log.parent.scroll_y = 0

        Clock.schedule_once(_scroll_to_bottom, 0)
        self._update_ads()

    def on_submit(self):
        text = (self.ids.input.text or "").strip()
        self.ids.input.text = ""

        if not text:
            return
        
    # 1) If user typed a number, pick that option
        if text.isdigit():
            idx = int(text) - 1
            if 0 <= idx < len(self.current_choices):
                ch = self.current_choices[idx]
                self.on_choice(ch)   # ✅ routes through travel map + sounds + everything
            return

            
    # 2) Try to match by button label (prefix or full match)
        lowered = text.lower()

        def normalize(s: str) -> str:
            return "".join(c for c in s.lower() if c.isalnum() or c.isspace()).strip()

        norm_in = normalize(lowered)

    # build best match: exact, startswith, contains

        best = None
        for ch in self.current_choices:
            lbl = normalize(ch.label)
            if norm_in == lbl:
                best = ch
                break

        if best is None:
            for ch in self.current_choices:
                lbl = normalize(ch.label)
                if lbl.startswith(norm_in) or norm_in.startswith(lbl):
                    best = ch
                    break

        if best is None:
            for ch in self.current_choices:
                lbl = normalize(ch.label)
                if norm_in in lbl:
                    best = ch
                    break

        if best is not None:
            self.on_choice(best)   # ✅ same behavior as clicking
            return

    # 3) Fallback to engine text submit (mainly for entering your name)
        step = self.engine.submit_text(text)
        self.render(step)


    def on_choice(self, choice):
    # --- click SFX ---
        if self.sfx_click:
            self.sfx_click.stop()
            self.sfx_click.play()

    # sword SFX
        if choice.id == "combat_attack" and self.sfx_sword:
            self.sfx_sword.stop()
            self.sfx_sword.play()

    # 1) Travel destination chosen: start map animation instead of instant travel screen
        if choice.id == "travel_to":
            dest = (choice.payload or {}).get("dest")
            if dest:
                self.play_travel_map(dest)
            return

    # 2) Player backs out of travel encounter
        if choice.id == "travel_back":
            step = self.engine.choose(choice.id, choice.payload)

        # Remove overlay if it exists
            if self._map_overlay:
                self._overlay_remove()

        # reset travel state
            self._travel_paused_for_encounter = False
            self._travel_dest = None
            self._travel_end_xy = None
            self._travel_pending_arrival_step = None

            self.render(step)
            self._set_ui_enabled(True)
            return

    # 3) Player hits Continue (after encounter)
        if choice.id == "travel_continue":
            def _go_to_combat():
                step = self.engine.choose(choice.id, choice.payload)
                self.render(step)
                self._set_ui_enabled(True)

        # If an overlay exists, fade it out and remove it first
            if self._map_overlay:
                self._overlay_remove(on_done=_go_to_combat)
            else:
                _go_to_combat()
            return

    # 4) DEFAULT: all other buttons should advance the game normally
        step = self.engine.choose(choice.id, choice.payload)
        self.render(step)
        self._set_ui_enabled(True)


class KnightQuestApp(App):
    def build(self):
        Window.minimum_width = 420
        Window.minimum_height = 780
        return GameUI()

    def on_stop(self):
        if hasattr(self.root, "music") and self.root.music:
            self.root.music.stop()

if __name__ == "__main__":
    KnightQuestApp().run()

# engine.py
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
import random

from player import Player
from world import locations, city_tournaments, start_travel_event, KINGDOM_LEADERS, get_kingdom_for_city
from combat import CombatSession, enemies, roll_loot
from tournament import Tournament32
from save_load import save_game, load_game


@dataclass
class Choice:
    id: str
    label: str
    payload: Dict[str, Any]


@dataclass
class StepResult:
    lines: List[str]
    choices: List[Choice]
    background: Optional[str] = None
    portrait: Optional[str] = None


class GameEngine:
    def __init__(self, save_dir: str = ""):
        self.player: Optional[Player] = None
        self.location: Optional[str] = None
        self.state: str = "ASK_NAME"
        self.pending: Optional[Any] = None  # CombatSession, etc.
        self.tournament: Optional[Tournament32] = None
        self.pending_context: Optional[dict] = None  # {"mode": "tournament"} etc.
        self.save_dir = save_dir or ""

        self.bg_map = {
            "Prague, Czech Republic": "assets/backgrounds/prague.png",
            "Rothenburg ob der Tauber, Germany": "assets/backgrounds/rothenburg.png",
            "Mont Saint Michel, France": "assets/backgrounds/mont_saint_michel.png",
            "San Gimignano, Italy": "assets/backgrounds/san_gimignano.png",
            "Florence, Italy": "assets/backgrounds/florence.png",
        }

    def _bg(self) -> Optional[str]:
        return self.bg_map.get(self.location)
    
    def _header(self) -> List[str]:
        """
        Tiny HUD/header shown at the top of most screens.
        """
        if not self.player:
            return []

        location = self.location or "Unknown"
        return [
            f"HP: {self.player.health}/{self.player.max_health} | "
            f"Gold: {self.player.gold} | "
            f"Location: {location}",
            "-" * 48,
        ]

    def _screen(self, body_lines: List[str], choices: List[Choice]) -> StepResult:
        """
        Standard screen wrapper with header + background.
        """
        lines: List[str] = []
        lines.extend(self._header())
        lines.extend(body_lines)

        return StepResult(lines, choices, background=self._bg())

    def _prologue_lines(self) -> List[str]:
        """
        One-time opening story beat.
        Kept in one place so you can edit the narrative without touching game logic.
        """
        p = self.player
        birth = getattr(p, "birth_kingdom", None) or "your homeland"

        weapon_name = "blade"
        if p and getattr(p, "weapon", None):
            weapon_name = p.weapon.get("name", "blade")

        lines: List[str] = []
        lines.append("--- PROLOGUE ---")
        lines.append("")
        lines.append("You were an orphan with no family name to inherit—only a job at a tavern and a pair of calloused hands.")
        lines.append("When a fire swallowed the building, you carried a frightened girl through smoke and splintered beams.")
        lines.append("A knight witnessed it: Sir David. He took you as his squire, not out of charity… but because you moved when others froze.")
        lines.append("")
        lines.append("Years pass. You are a young man now—trained, tested, and still hungry to prove you belong in a world of banners and blood.")
        lines.append(f"On the road near {self.location}, arrows hiss from the treeline.")
        lines.append("The ambush is meant for Sir David.")
        lines.append("")
        lines.append(f"You raise your {weapon_name}—too late to stop the first volley.")
        lines.append("Sir David stumbles. You catch him before he hits the mud.")
        lines.append("")
        lines.append("He grips your wrist, forcing the words through broken breath:")
        lines.append(f"“Swear it… protect the people of {birth}. Don’t let them suffer as we have.”")
        lines.append("")
        lines.append("With trembling effort, he draws his sword and taps each of your shoulders—")
        lines.append("a final act of will, a final gift.")
        lines.append("")
        lines.append("“Rise… Knight of the Road,” he whispers.")
        lines.append("And then his hand goes still.")
        lines.append("")
        lines.append("The life you wanted did not ask permission.")
        lines.append("It found you. It chose you.")
        return lines

    
    def _hud_lines(self) -> List[str]:
        """One-line HUD shown on most screens."""
        if not self.player:
            return []
        loc = self.location or "Unknown"
        return [f"HP: {self.player.health}/{self.player.max_health}   Gold: {self.player.gold}   Location: {loc}"]

    def _home(self, extra_lines: Optional[List[str]] = None) -> StepResult:
        """
        A consistent 'home' screen: HUD + optional message + main buttons.
        Use this instead of repeating 'What now?' everywhere.
        """
        lines: List[str] = []
        lines.extend(self._hud_lines())

        if self.player:
            all_kingdoms = list(KINGDOM_LEADERS.keys())
            defeated = set(getattr(self.player, "defeated_leaders", []) or [])
            defeated_count = sum(1 for k in all_kingdoms if k in defeated)

            if defeated_count >= len(all_kingdoms) and len(all_kingdoms) > 0:
                lines.append("Road to Victory: 🏆 Champion of Europe!")
            else:
                lines.append(f"Road to Victory: {defeated_count}/{len(all_kingdoms)} leaders defeated")

        if extra_lines:
            lines.append("")
            lines.extend(extra_lines)

        lines.extend(["", "What now?"])
        return StepResult(lines, self._main_choices(), background=self._bg())

    def _autosave(self, lines: List[str]) -> None:
        """
        Saves quietly after meaningful actions (mobile-friendly).
        Appends a short confirmation line to the current log.
        """
        if not self.player or not self.location:
            return
        try:
            save_game(self.player, self.location, self.save_dir)
            lines.append("(Autosaved)")
        except Exception:
            # Never crash the game because of a save error
            pass


    def start(self) -> StepResult:
        self.state = "ASK_NAME"
        self.player = None
        self.location = None
        self.pending = None
                # ---- Travel encounter flow ----
        self.travel_event: Optional[Dict[str, Any]] = None   # holds the rolled travel event
        self.travel_dest: Optional[str] = None               # where we intended to go
        self.travel_after_combat_dest: Optional[str] = None  # set when combat starts; used to "arrive" afterward


        preset = [
            ("name_preset", "Sir Rowan", {"name": "Rowan"}),
            ("name_preset", "Sir Elric", {"name": "Elric"}),
            ("name_preset", "Sir Bren", {"name": "Bren"}),
            ("name_random", "Random Name", {}),
            ("start_load", "Load Game", {}),
        ]
        return StepResult(
            lines=[
                "A Knight's Road",
                "Tap a name to begin (recommended for touch screens),",
                "or type your own name below and press Submit.",
            ],
            choices=[Choice(i, label, payload) for (i, label, payload) in preset],
        )

    def submit_text(self, text: str) -> StepResult:
        text = (text or "").strip()

    # Only accept typed input during the name prompt
        if self.state != "ASK_NAME":
            return StepResult(["Typed input isn't used right now."], self._main_choices(), background=self._bg())

        if not text:
            return StepResult(
                ["Please type a name, then press Submit."],
                self.start().choices,   # re-show title choices
            )
    # Treat typed text as the player's custom name
        self.player = Player(text.title())
        self.state = "ASK_WEAPON"
        return StepResult(
            lines=[f"Hail, Sir {self.player.name}!", "Choose your weapon:"],
            choices=[
                Choice("weapon_short", "Short Sword", {"weapon": "short_sword"}),
                Choice("weapon_long", "Long Sword", {"weapon": "long_sword"}),
            ],
        )
    
    def choose(self, choice_id: str, payload: Dict[str, Any]) -> StepResult:
        # ---- start/load (from title screen) ----
        if choice_id == "start_load" and self.state == "ASK_NAME":
            try:
                data = load_game(self.save_dir)
                self.player = data["player"]
                if not getattr(self.player, "quest", None):
                    self.player.set_quest(self._generate_quest())
                self.location = data["location"] or random.choice(locations)
                if not getattr(self.player, "birth_kingdom", None):
                    self.player.birth_kingdom = get_kingdom_for_city(self.location)
                self.state = "PLAYING"
                return StepResult(
                    lines=[
                        f"Welcome back, Sir {self.player.name}.",
                        f"Loaded save in {self.location}.",
                        *self._status_lines(),
                        "",
                        "What now?",
                    ],
                    choices=self._main_choices(),
                    background=self._bg(),
                )
            except Exception as e:
                return StepResult(
                    [f"Could not load save: {e}", "Enter your name to start a new game."],
                    [Choice("start_load", "Load Game", {})],
                )
            
        # ---- name selection from buttons ----
        if self.state == "ASK_NAME" and choice_id in ("name_preset", "name_random"):
            if choice_id == "name_random":
                name = random.choice(["Rowan", "Elric", "Bren", "Cedric", "Alaric", "Gareth"])
            else:
                name = payload.get("name", "Knight")

            self.player = Player(name.title())
            self.state = "ASK_WEAPON"
            return StepResult(
                lines=[f"Hail, Sir {self.player.name}!", "Choose your weapon:"],
                choices=[
                    Choice("weapon_short", "Short Sword", {"weapon": "short_sword"}),
                    Choice("weapon_long", "Long Sword", {"weapon": "long_sword"}),
                ],
            )
        # ---- weapon selection ----
        if self.state == "ASK_WEAPON" and choice_id.startswith("weapon_"):
            weapon = payload.get("weapon")  # FIXED
            ok = self.player.equip_weapon(weapon)
            if not ok:
                return StepResult(
                    ["Invalid weapon.", "Choose your weapon:"],
                    choices=[
                        Choice("weapon_short", "Short Sword", {"weapon": "short_sword"}),
                        Choice("weapon_long", "Long Sword", {"weapon": "long_sword"}),
                    ],
                )

            # Next: ask for birthplace EARLY so it can shape the whole arc
            self.state = "ASK_BIRTHPLACE"
            return StepResult(
                lines=[
                    "Before you ride under any banner…",
                    "Choose your birthplace (this will matter later for titles and lands):",
                ],
                choices=[
                    Choice("birth_pick", k, {"kingdom": k}) for k in KINGDOM_LEADERS.keys()
                ],
                background=self._bg(),
            )

        # ---- birthplace (kingdom) ----
        if self.state == "ASK_BIRTHPLACE" and choice_id == "birth_pick":
            kingdom = payload.get("kingdom")
            if not kingdom or kingdom not in KINGDOM_LEADERS:
                return StepResult(
                    ["Invalid birthplace.", "Choose your birthplace:"],
                    choices=[Choice("birth_pick", k, {"kingdom": k}) for k in KINGDOM_LEADERS.keys()],
                    background=self._bg(),
                )

    # Save the player's chosen birthplace (used later for land/castle)
            self.player.birth_kingdom = kingdom

    # Start them in the home city of that kingdom (predictable + lore-friendly)
            self.location = KINGDOM_LEADERS[kingdom].get("home_city") or random.choice(locations)

            self.state = "INTRO_PROLOGUE"
            return StepResult(
                lines=self._prologue_lines(),
                choices=[Choice("intro_continue", "Continue", {})],
                background=self._bg(),
            )


# ---- prologue ----
        if self.state == "INTRO_PROLOGUE" and choice_id == "intro_continue":
            if self.player and getattr(self.player, "story_flags", None) is not None:
                self.player.story_flags["prologue_shown"] = True

            self.state = "ASK_TAG"
            return StepResult(
                lines=[
                    "Before the road hardens you…",
                    "Choose one trait others will sense in you.",
                ],
                choices=[
                    Choice("tag_pick", "Honorable", {"tag": "Honorable"}),
                    Choice("tag_pick", "Selfish", {"tag": "Selfish"}),
                    Choice("tag_pick", "Ruthless", {"tag": "Ruthless"}),
                    Choice("tag_pick", "Merciful", {"tag": "Merciful"}),
                ],
                background=self._bg(),
            )


        # ---- personality tag ----
        if self.state == "ASK_TAG" and choice_id == "tag_pick":
            tag = (payload or {}).get("tag", "").strip()
            if tag:
                if not hasattr(self.player, "personality_tags"):
                    self.player.personality_tags = []
                if tag not in self.player.personality_tags:
                    self.player.personality_tags.append(tag)

            # Now begin play
            self.state = "PLAYING"
            self.player.set_quest(self._generate_quest())

            lines = [
                f"Your journey begins in {self.location}.",
                *self._status_lines(),
                *self._quest_popup_lines(),
                "",
                "What now?",
            ]
            return StepResult(lines, self._main_choices(), background=self._bg())


        # ---- main menu ----
        if self.state == "PLAYING":
            if choice_id == "menu_status":
                return self._screen(
                    self._status_lines(),
                    [Choice("menu_home", "Back", {})],
                )
            if choice_id == "menu_inventory":
                return self._inventory_menu()
            if choice_id == "menu_help":
                return self._help_menu()
            if choice_id == "menu_road":
                return self._road_to_victory_menu()
            if choice_id == "menu_home":
                return self._screen(["", "What now?"], self._main_choices())
            if choice_id.startswith("inv_"):
                return self._inventory_action(choice_id)
            if choice_id == "menu_travel":
                return self._travel_menu()
            if choice_id == "menu_tavern":
                return self._tavern_menu()
            if choice_id.startswith("tavern_"):
                return self._tavern_action(choice_id)
            if choice_id == "menu_journal":
                return self._journal_menu()
            if choice_id == "journal_reflect":
                return self._journal_reflect()
            if choice_id == "journal_back":
                return self._screen(
                    ["", "What now?"],
                    self._main_choices(),
                )
            if choice_id == "menu_tournament":
                return self._tournament()
            if choice_id == "menu_campaign":
                return self._campaign_menu()
            
            if choice_id == "menu_war":                      # <-- ADD
                return self._war_menu()

            if choice_id == "war_accept":                    # <-- ADD
                return self._war_start(payload)

            if choice_id == "war_next":                      # <-- ADD
                return self._war_next()

            if choice_id == "menu_castle":
                return self._castle_menu()
            if choice_id.startswith("camp_"):
                return self._campaign_action(choice_id, payload)
            if choice_id.startswith("castle_"):
                return self._castle_action(choice_id)
            if choice_id == "menu_armorer":
                return self._armorer_menu()
            if choice_id == "menu_save":
                msg = save_game(self.player, self.location, self.save_dir)
                return StepResult([msg, "", "What now?"], self._main_choices(), background=self._bg())
            if choice_id == "menu_load":
                try:
                    data = load_game(self.save_dir)
                    self.player = data["player"]
                    if not getattr(self.player, "quest", None):
                        self.player.set_quest(self._generate_quest())
                    self.location = data["location"] or self.location or random.choice(locations)
                    return StepResult(
                        [
                            f"Loaded save in {self.location}.",
                            *self._status_lines(),
                            *self._quest_popup_lines(),
                            "",
                            "What now?",
                        ],
                        self._main_choices(),
                        background=self._bg(),
                    )
                except Exception as e:
                    return StepResult([f"Could not load save: {e}"], self._main_choices(), background=self._bg())
            if choice_id == "menu_remove_ads":
                return self._remove_ads_menu()

        # ---- travel destination chosen ----
        if choice_id == "travel_to":
            dest = payload["dest"]
            return self._do_travel(dest)
        
                # ---- travel encounter screen actions ----
        if choice_id == "travel_back":
            # Player backed out; clear pending travel event and return to travel menu.
            self.travel_event = None
            self.travel_dest = None
            return self._travel_menu()

        if choice_id == "travel_continue":
            # Start the combat that was previewed on the encounter screen.
            if not self.travel_event or self.travel_event.get("type") != "combat":
                return StepResult(["Nothing blocks your path now."], self._main_choices(), background=self._bg())

            enemy_key = self.travel_event["enemy"]
            enemy_data = {**enemies[enemy_key], "key": enemy_key}
            self.pending = CombatSession(self.player, enemy_data)

            # After this combat ends, we will "arrive" at the destination.
            self.travel_after_combat_dest = self.travel_dest

            # Clear the encounter event so it's not reused.
            dest = self.travel_dest or "your destination"
            intro = self.travel_event.get("intro", "")
            self.travel_event = None
            self.travel_dest = None

            lines = [f"On the road to {dest}…", intro, *self.pending.opening_lines()]
            return StepResult(
                lines,
                self._combat_choices(),
                background=self._bg(),
                portrait=enemies[enemy_key].get("portrait"),
            )


        # ---- tournament start ----
        if choice_id == "tourney_start":
            return self._start_tournament_combat()
        
        # ---- tournament (32 bracket) actions ----
        if choice_id == "tourney_begin_32":
            t = city_tournaments[self.location]
            diff = float(t.get("difficulty", 1.0))
            reward = int(t.get("reward", 100))

            self.tournament = Tournament32(
                player_name=self.player.name,
                player_level=self.player.level,
                difficulty=diff,
                grand_prize_gold=reward,
            )
            return self._tournament()

        if choice_id == "tourney_fight":
            if not self.tournament or not self.tournament.active:
                return StepResult(["No active tournament right now."], self._main_choices(), background=self._bg())

            opp = self.tournament.get_player_opponent()
            enemy = opp.as_enemy()

            self.pending = CombatSession(self.player, enemy)
            self.pending_context = {"mode": "tournament"}

            return StepResult(
                lines=["The crowd roars as you step into the arena!", *self.pending.opening_lines()],
                choices=self._combat_choices(),
                background=self._bg(),
                portrait=enemy.get("portrait"),
            )

        if choice_id == "tourney_advance":
            if not self.tournament or not self.tournament.active:
                return StepResult(["No active tournament to advance."], self._main_choices(), background=self._bg())

    # Simulate everyone else, then advance the round
            sim_lines = self.tournament.simulate_other_matches()
            try:
                self.tournament.advance_round()
            except Exception:
        # If something goes wrong, show what we can
                return StepResult(["Could not advance the round."] + sim_lines, [Choice("menu_home", "Back", {})], background=self._bg())

    # If champion decided after advancing
            if not self.tournament.active and self.tournament.champion == self.player.name:
                prize = int(self.tournament.grand_prize_gold)
                self.player.add_gold(prize)
                #  Track tournament wins (for dynamic NPC respect)
                self.player.tournament_wins = int(
                    getattr(self.player, "tournament_wins", 0)
                ) + 1

                lines = [
                    "🏆 YOU ARE THE CHAMPION! 🏆",
                    f"You win the grand prize: {prize} gold!",
                    "",
                ] + sim_lines
                self._autosave(lines)
                return StepResult(lines + ["", "What now?"], self._main_choices(), background=self._bg())

    # Otherwise keep going
            return self._tournament()

        if choice_id == "tourney_end":
            self.tournament = None
            return StepResult(["You leave the tournament grounds.", "", "What now?"], self._main_choices(), background=self._bg())

        # ---- armorer actions ----
        if choice_id.startswith("arm_"):
            return self._armorer_action(choice_id)

        # ---- remove-ads actions ----
        if choice_id.startswith("ads_"):
            return self._remove_ads_action(choice_id)

        # ---- combat actions ----
        # ---- combat actions ----
        # ---- combat actions ----
        # ---- combat actions ----
        if choice_id.startswith("combat_"):
    # Safety: if UI shows combat buttons but there's no active combat, recover gracefully
            if not isinstance(self.pending, CombatSession):
                return StepResult(
                    ["No combat is active.", "", "What now?"],
                    self._main_choices(),
                    background=self._bg(),
                )
            
            action = payload.get("action", "")
            res = self.pending.step(action)

    # Combat continues normally
            if not res.get("done"):
                return StepResult(
                    res["lines"],
                    self._combat_choices(),
                    background=self._bg(),
                    portrait=res.get("portrait"),
                )

    # ---- Combat ended (victory/defeat/escaped) ----
            result = res.get("result")


            # ---- Siege boss duel ended? ----
            if self.pending_context and self.pending_context.get("mode") == "siege_boss" and self.player:
                self._ensure_castle_state()
                cs = self.player.castle_state
                siege = cs.get("siege", {})
                wave = int(self.pending_context.get("wave", siege.get("wave", 1)))
                self.pending_context = None

                if result == "victory":
                    res["lines"].append("")
                    res["lines"].append("🏆 You win the duel! The enemy line wavers and retreats.")
                    siege["wave"] = wave + 1

                    if siege["wave"] > 25:
                        siege["active"] = False
                        siege["completed"] = True
                        res["lines"].append("🏰 The final commander falls. The siege is WON.")
                    cs["siege"] = siege
                    self._autosave(res["lines"])
                    return StepResult(res["lines"], [Choice("menu_castle", "Return to Castle", {}), Choice("menu_home", "Back to City", {})], background=self._bg())

                else:
                    res["lines"].append("")
                    res["lines"].append("💀 You fall in the duel. Your defenders lose heart.")
                    siege["active"] = False
                    siege["completed"] = False
                    cs["siege"] = siege
                    self._autosave(res["lines"])
                    return StepResult(res["lines"], [Choice("menu_castle", "Return to Castle", {}), Choice("menu_home", "Back to City", {})], background=self._bg())


    # Clear the combat session FIRST so we never get stuck in combat UI
            self.pending = None

            # ---- Tournament combat ended? ----
            if self.pending_context and self.pending_context.get("mode") == "tournament" and self.tournament:
                self.pending_context = None  # clear context

                if result == "victory":
        # Record your win, BUT do not simulate others yet.
        # (Per your request: simulate others only when you tap Advance Next Round.)
                    self.tournament.record_player_result(player_won=True)

                    round_bonus = 15 + self.tournament.round_index * 10
                    self.player.add_gold(round_bonus)

                    res["lines"].extend(self.player.add_renown(2))
                    res["lines"].append(f"Round bonus: {round_bonus} gold.")
                    res["lines"].append("")
                    res["lines"].append("You advance in the bracket!")
                    return StepResult(
                        res["lines"],
                        [Choice("menu_tournament", "Return to Bracket", {})],
                        background=self._bg(),
                    )

    # Defeat or escaped counts as eliminated (you can change this if you want)
                self.tournament.record_player_result(player_won=False)

                # Track tournament loss
                self.player.tournament_losses = int(getattr(self.player, "tournament_losses", 0)) + 1

                res["lines"].append("")
                res["lines"].append("You are eliminated from the tournament.")
                
                # Crowd reaction grows sharper over time
                losses = int(getattr(self.player, "tournament_losses", 0))
                if losses == 1:
                    res["lines"].append("A few jeers follow you out of the arena.")
                elif losses == 3:
                    res["lines"].append("The crowd remembers your stumbles. Laughter bites harder.")
                elif losses >= 5:
                    res["lines"].append("You hear it again: 'Pretender.' The word sticks.")
                
                return StepResult(
                    res["lines"],
                    [Choice("menu_tournament", "View Bracket", {}), Choice("menu_home", "Back to City", {})],
                    background=self._bg(),
                )
            # ---- Regular combat ended ----
            if result == "victory":

                if self.pending_context and self.pending_context.get("mode") == "war":
                    res["lines"].append("")
                    res["lines"].append("The line buckles. You push forward with the surviving men.")
                    self._autosave(res["lines"])
                    return StepResult(
                        res["lines"],
                    [Choice("war_next", "Next Battle", {}), Choice("menu_war", "Withdraw (End Contract)", {})],
                    background=self._bg(),
                )


                enemy_key = res.get("enemy_key") or ""

                # Renown gain rules
                if enemy_key in ("bandit", "thief"):
                    res["lines"].extend(self.player.add_renown(1))

                # One-time "first blood" beat: resolve, not panic
                if enemy_key in ("bandit", "thief") and not self.player.story_flags.get("first_blood", False):
                    self.player.story_flags["first_blood"] = True
                    res["lines"].append("")
                    res["lines"].append("Your hands are steady when it ends.")
                    res["lines"].append("You didn’t go looking for this life—this life found you.")
                    res["lines"].append("So you clean your blade, take one breath, and keep moving forward.")


                # Leader victory (campaign)
                if self.pending_context and self.pending_context.get("mode") == "leader":
                    kingdom = self.pending_context.get("kingdom")
                    self.pending_context = None

                    res["lines"].extend(self.player.add_renown(10))
                    res["lines"].extend(self.player.mark_leader_defeated(kingdom))

                    # Champion check
                    all_kingdoms = list(KINGDOM_LEADERS.keys())
                    res["lines"].extend(self.player.check_champion_of_europe(all_kingdoms))


                gold = random.randint(8, 20)
                self.player.add_gold(gold)
                res["lines"].append(f"You gain {gold} gold.")

                xp_lines = self.player.gain_xp(15)
                res["lines"].extend(xp_lines)

                quest_lines = self.player.progress_quest("win_fight", 1)
                res["lines"].extend(quest_lines)


                q = getattr(self.player, "quest", None)
                if q and q.get("completed"):
                    self.player.set_quest(self._generate_quest())
                    res["lines"].append("New quest received!")
                    res["lines"].extend(self._quest_popup_lines())

                try:
                    save_game(self.player, self.location, self.save_dir)
                    res["lines"].append("(Autosaved)")
                except Exception:
                    pass

            elif result == "defeat":
                res["lines"].append("You limp away in defeat...")

                # If we were in a war chain, record loss + optional scar (one-time)
                if self.pending_context and self.pending_context.get("mode") == "war":
                    self.player.war_losses = int(getattr(self.player, "war_losses", 0)) + 1

        # One-time irreversible scar example
                    if not self.player.story_flags.get("permanent_scar"):
                        self.player.story_flags["permanent_scar"] = True
                        self.player.max_health = max(60, int(self.player.max_health) - 5)
                        self.player.health = min(self.player.health, self.player.max_health)
                        res["lines"].append("A blade kisses deep. The scar never truly heals. (Max HP -5)")

        # War contract ends on defeat
                    self.pending_context = None


            elif result == "escaped":
                res["lines"].append("You break free and catch your breath...")

                # --- Reputation consequence: fleeing too often ---
                rep = getattr(self.player, "reputation", None)
                if isinstance(rep, dict):
                    rep["cowardice"] = int(rep.get("cowardice", 0)) + 1

                    # Escalation thresholds (simple, memorable)
                    c = rep["cowardice"]
                    if c == 3:
                        res["lines"].append("Word spreads: you’ve started to run when steel is drawn.")
                    elif c == 6:
                        res["lines"].append("They call you 'the Hare of the Road' behind your back.")
                    elif c >= 9:
                        res["lines"].append("Taverns hush—not in awe, but in disappointment.")
    
    # If this combat was triggered by travel, arrive afterward (victory OR escaped)
            if self.travel_after_combat_dest and result in ("victory", "escaped"):
                self.location = self.travel_after_combat_dest
                self.travel_after_combat_dest = None
                res["lines"].append("")
                res["lines"].append(f"You press onward and arrive in {self.location}.")
            else:
        # Always clear this so it doesn't leak into future fights
                self.travel_after_combat_dest = None

            # If we were in a leader fight and didn't win, clear context safely
            if self.pending_context and self.pending_context.get("mode") == "leader" and result != "victory":
                self.pending_context = None

            lines = res["lines"] + ["", "What now?"]
            return StepResult(lines, self._main_choices(), background=self._bg())
        
        
        # ----------------------------
    # Campaign / Leaders / Castle
    # ----------------------------

    def _campaign_menu(self) -> StepResult:
        p = self.player
        lines = ["--- Campaign: Champion of Europe ---", ""]

        birth = getattr(p, "birth_kingdom", None) or "Unknown"
        lines.append(f"Birth Kingdom: {birth}")
        lines.append(f"Renown: {getattr(p, 'renown', 0)}  ({p.renown_rank()})")
        lines.append("")

        all_kingdoms = list(KINGDOM_LEADERS.keys())
        defeated = set(getattr(p, "defeated_leaders", []) or [])

        lines.append("Leaders:")
        for k in all_kingdoms:
            info = KINGDOM_LEADERS[k]
            req = int(info["required_renown"])
            leader = info["leader_name"]
            home = info["home_city"]
            status = "✅ Defeated" if k in defeated else f"❌ Not defeated (Req Renown: {req})"
            lines.append(f"- {k}: {leader} @ {home} — {status}")

        lines.append("")
        lines.append("Choose a kingdom leader to challenge (must be in their city).")

        choices = [Choice("menu_home", "Back", {})]
        for k in all_kingdoms:
            info = KINGDOM_LEADERS[k]
            label = f"Challenge: {info['leader_name']} ({k})"
            choices.append(Choice("camp_challenge", label, {"kingdom": k}))

        return StepResult(lines, choices, background=self._bg())

    def _road_to_victory_menu(self) -> StepResult:
        """
        Road to Victory screen:
        - Defeat all kingdom leaders checklist
        - Renown + rank
        - Final reward tease / endgame status
        """
        p = self.player
        if not p:
            return StepResult(["No player found."], self._main_choices(), background=self._bg())

        lines: List[str] = []
        lines.append("--- ROAD TO VICTORY ---")
        lines.append("")
        lines.append("Goal: Defeat all Kingdom Leaders")
        lines.append("")

    # Progress checklist (5 total)
        all_kingdoms = list(KINGDOM_LEADERS.keys())
        defeated = set(getattr(p, "defeated_leaders", []) or [])
        defeated_count = sum(1 for k in all_kingdoms if k in defeated)

        lines.append(f"Progress: {defeated_count}/{len(all_kingdoms)} leaders defeated")
        lines.append("")

    # List each leader + status
        for kingdom in all_kingdoms:
            info = KINGDOM_LEADERS[kingdom]
            leader_name = info.get("leader_name", "Leader")
            home_city = info.get("home_city", "Unknown City")
            req = int(info.get("required_renown", 0))

            done = kingdom in defeated
            mark = "✅" if done else "❌"

        # Show a helpful hint line when not defeated yet
            if done:
                lines.append(f"{mark} {kingdom}: {leader_name}")
            else:
                lines.append(f"{mark} {kingdom}: {leader_name}  (Renown {req}+ @ {home_city})")

        lines.append("")
        lines.append(f"Renown: {int(getattr(p, 'renown', 0))}  ({p.renown_rank()})")
        lines.append("")

    # Final reward tease / status
    # Your Player.check_champion_of_europe() grants noble+land and unlocks castle building. :contentReference[oaicite:6]{index=6}
        all_defeated = defeated_count == len(all_kingdoms)

        if not all_defeated:
            lines.append("Final Reward (when all leaders fall):")
            lines.append("• 👑 Noble Title")
            lines.append("• 🏞️ Land Grant in your birth kingdom")
            lines.append("• 🏰 Castle building unlocked")
            lines.append("• ✨ Ending screen (Champion of Europe)")
        else:
        # They beat the leaders. Now tease the "post-win" completion path (castle).
            lines.append("👑 You have defeated every kingdom leader!")
            if not getattr(p, "land_owned", False):
            # Safety: if they somehow beat leaders but rewards weren't set yet
                lines.append("Your reward will be granted when the victory is recorded.")
            else:
                lines.append("You are a noble with land.")
                lvl = int(getattr(p, "castle_level", 0))
                if lvl < 3:
                    lines.append("")
                    lines.append("Your legend isn’t finished yet:")
                    lines.append(f"• Upgrade your castle to Level 3 (current: {lvl}/3)")
                    lines.append("• Become a lasting symbol of your kingdom")
                else:
                    lines.append("")
                    lines.append("🏰 Castle Level 3 achieved.")
                    lines.append("✨ You have built a legend that will outlive your battles.")

        choices = [
            Choice("menu_home", "Back", {}),
            Choice("menu_campaign", "Go to Campaign", {}),
        ]

    # If they already own land, Castle menu exists; offer shortcut
        if getattr(p, "land_owned", False):
            choices.append(Choice("menu_castle", "Go to Castle", {}))

        return StepResult(lines, choices, background=self._bg())

    def _campaign_action(self, choice_id: str, payload: Dict[str, Any]) -> StepResult:
        if choice_id == "camp_challenge":
            kingdom = payload.get("kingdom")
            return self._start_leader_fight(kingdom)
        return StepResult(["Unknown campaign action."], self._main_choices(), background=self._bg())

    def _start_leader_fight(self, kingdom: str) -> StepResult:
        p = self.player
        if not kingdom or kingdom not in KINGDOM_LEADERS:
            return StepResult(["That kingdom has no leader configured."], self._main_choices(), background=self._bg())

        info = KINGDOM_LEADERS[kingdom]
        req = int(info["required_renown"])
        home = info["home_city"]
        leader_name = info["leader_name"]

        if p.has_defeated_leader(kingdom):
            return StepResult([f"You already defeated {leader_name}.", "", "What now?"], self._main_choices(), background=self._bg())

        if int(getattr(p, "renown", 0)) < req:
            return StepResult(
                [f"You are not renowned enough to challenge {leader_name}.",
                 f"Required Renown: {req}",
                 f"Your Renown: {getattr(p, 'renown', 0)}",
                 "", "Win fights and tournaments to build renown."],
                [Choice("menu_campaign", "Back to Campaign", {}), Choice("menu_home", "Back to City", {})],
                background=self._bg()
            )

        if self.location != home:
            return StepResult(
                [f"{leader_name} will only face you in {home}.",
                 f"You are currently in {self.location}.",
                 "", "Travel there, then try again."],
                [Choice("menu_travel", "Travel", {}), Choice("menu_campaign", "Back to Campaign", {}), Choice("menu_home", "Back", {})],
                background=self._bg()
            )

        # Build a leader enemy (scales with player level a bit)
        lvl = int(getattr(p, "level", 1))
        enemy = {
            "key": f"leader::{kingdom}",
            "name": leader_name,
            "health": 100 + lvl * 15,
            "min_damage": 10 + lvl * 2,
            "max_damage": 18 + lvl * 3,
            "portrait": info.get("portrait"),
        }

        self.pending = CombatSession(self.player, enemy)
        self.pending_context = {"mode": "leader", "kingdom": kingdom}

        return StepResult(
            lines=[
                f"⚔️ You challenge {leader_name}!",
                f"Kingdom: {kingdom}",
                "",
                *self.pending.opening_lines()
            ],
            choices=self._combat_choices(),
            background=self._bg(),
            portrait=enemy.get("portrait"),
        )


    # ----------------------------
    # Castle / Siege Helpers
    # ----------------------------
    def _ensure_castle_state(self) -> None:
        p = self.player
        if not p:
            return

        if not hasattr(p, "story_flags") or not isinstance(getattr(p, "story_flags", None), dict):
            p.story_flags = {"village_burned": False, "note_found": False, "assailant_revealed": False}

        if not hasattr(p, "castle_state") or not isinstance(getattr(p, "castle_state", None), dict):
            p.castle_state = {}

        cs = p.castle_state
        if not cs:
            cs.update({
                "walls_level": 0,
                "walls_hp": 100,
                "walls_hp_max": 100,
                "troops": 0,
                "militia": 0,
                "food": 0,
                "scout_adv": 0,
                "last_tax_day": 0,
                "day": 1,
                "siege": {"active": False, "wave": 1, "completed": False, "morale": 100},
            })

        cs.setdefault("walls_level", 0)
        cs.setdefault("walls_hp", 100)
        cs.setdefault("walls_hp_max", 100)
        cs.setdefault("troops", 0)
        cs.setdefault("militia", 0)
        cs.setdefault("food", 0)
        cs.setdefault("scout_adv", 0)
        cs.setdefault("last_tax_day", 0)
        cs.setdefault("day", 1)
        cs.setdefault("siege", {"active": False, "wave": 1, "completed": False, "morale": 100})

    def _castle_tax_amount(self) -> int:
        """
        Taxes scale with your power so it feels rewarding:
        - castle level matters most
        - walls + militia add a little
        """
        p = self.player
        if not p:
            return 0
        self._ensure_castle_state()
        cs = p.castle_state
        base = 10
        base += int(getattr(p, "castle_level", 0)) * 12
        base += int(cs.get("walls_level", 0)) * 4
        base += int(cs.get("militia", 0)) * 2
        return max(0, base)

    def _siege_enemy_power(self, wave: int) -> int:
        """
        Main difficulty curve:
        - grows steadily
        - boss waves get a spike
        """
        wave = int(wave)
        power = 20 + wave * 9
        if wave % 5 == 0:
            power += 35
        return power

    def _siege_defense_power(self) -> int:
        p = self.player
        if not p:
            return 0
        self._ensure_castle_state()
        cs = p.castle_state

        walls_lvl = int(cs.get("walls_level", 0))
        walls_hp = int(cs.get("walls_hp", 0))
        troops = int(cs.get("troops", 0))
        militia = int(cs.get("militia", 0))
        morale = int(cs.get("siege", {}).get("morale", 100))

        power = 0
        power += walls_lvl * 22
        power += walls_hp // 5
        power += troops * 3
        power += militia * 2
        power += morale // 10
        return max(0, power)

    def _siege_apply_upkeep(self, lines: list[str]) -> None:
        """
        Food upkeep: every wave consumes food based on defenders.
        If no food, morale drops (simple but effective).
        """
        p = self.player
        if not p:
            return
        self._ensure_castle_state()
        cs = p.castle_state

        troops = int(cs.get("troops", 0))
        militia = int(cs.get("militia", 0))
        defenders = troops + militia

        needed = max(0, defenders // 5)  # 1 food per 5 defenders
        food = int(cs.get("food", 0))

        if needed <= 0:
            return

        if food >= needed:
            cs["food"] = food - needed
            lines.append(f"Upkeep: -{needed} food (defenders fed).")
        else:
            cs["food"] = 0
            missing = needed - food
            siege = cs.get("siege", {})
            morale = int(siege.get("morale", 100))
            morale_loss = 6 + missing * 2
            siege["morale"] = max(0, morale - morale_loss)
            cs["siege"] = siege
            lines.append(f"Upkeep FAILED: not enough food! Morale -{morale_loss}.")


    def _castle_menu(self) -> StepResult:
        p = self.player
        self._ensure_castle_state()
        cs = p.castle_state
        siege = cs.get("siege", {})

        lvl = int(getattr(p, "castle_level", 0))
        lines = ["--- Your Castle ---", ""]

        lines.append(f"Birth Kingdom: {getattr(p, 'birth_kingdom', 'Unknown')}")
        lines.append(f"Castle Level: {lvl}/3")
        lines.append(f"Gold: {p.gold}")
        lines.append("")

        stages = {
            0: ("Empty Land", "You own land, but no walls stand yet."),
            1: ("Wooden Keep", "A simple keep and palisade rises."),
            2: ("Stone Castle", "Stone walls and towers command the valley."),
            3: ("Fortress", "A fortress worthy of legends."),
        }
        name, desc = stages.get(lvl, ("Castle", ""))
        lines.append(f"Stage: {name}")
        lines.append(desc)
        lines.append("")

        # Show castle resources
        lines.append("--- Defenses & Stores ---")
        lines.append(f"Walls: Lv {int(cs.get('walls_level', 0))}  HP {int(cs.get('walls_hp', 0))}/{int(cs.get('walls_hp_max', 0))}")
        lines.append(f"Troops: {int(cs.get('troops', 0))}   Militia: {int(cs.get('militia', 0))}")
        lines.append(f"Food: {int(cs.get('food', 0))}   Scout Advantage: {int(cs.get('scout_adv', 0))}")
        lines.append(f"Morale: {int(siege.get('morale', 100))}")
        lines.append("")

        costs = {0: 80, 1: 160, 2: 260}
        choices = [Choice("menu_home", "Back", {})]

        # Upgrade castle (your existing behavior)
        if lvl < 3:
            cost = costs.get(lvl, 999)
            choices.insert(0, Choice("castle_upgrade", f"Upgrade Castle ({cost}g)", {}))
            lines.append(f"Next upgrade cost: {cost} gold")
            lines.append("")
        else:
            lines.append("Your castle is complete. You have built a legend.")
            lines.append("")

        # Story trigger: village burned once you are noble (and you have land)
        if getattr(p, "is_noble", False) and getattr(p, "land_owned", False) and not p.story_flags.get("village_burned", False):
            lines.append("A rider arrives at dusk—cloak torn, face ash-streaked.")
            lines.append("“My lord… your home village… it burns.”")
            lines.append("A scorched note is pressed into your hand. No seal. No name.")
            lines.append("")
            choices.insert(0, Choice("castle_investigate", "Return Home & Investigate the Ashes", {}))
            return StepResult(lines, choices, background=self._bg())

        # Castle management actions (available once land is owned)
        if getattr(p, "land_owned", False):
            choices.insert(0, Choice("castle_taxes", f"Collect Taxes (+{self._castle_tax_amount()}g)", {}))
            choices.insert(0, Choice("castle_build_walls", "Build/Upgrade Walls", {}))
            choices.insert(0, Choice("castle_recruit", "Recruit Troops", {}))
            choices.insert(0, Choice("castle_stock_food", "Stock Food", {}))
            choices.insert(0, Choice("castle_train", "Train Militia", {}))
            choices.insert(0, Choice("castle_hunt_scouts", "Hunt Enemy Scouts", {}))

        # Siege controls
        if lvl >= 3 and getattr(p, "is_noble", False) and getattr(p, "land_owned", False):
            if siege.get("completed", False):
                lines.append("🏆 The siege has been won. Your lands are safe… for now.")
            elif siege.get("active", False):
                lines.append(f"⚔️ SIEGE IN PROGRESS — Wave {int(siege.get('wave', 1))}/25")
                choices.insert(0, Choice("castle_defend_wave", "Defend Next Wave (choose 1 action)", {}))
            else:
                lines.append("Rumors spread: banners gather beyond the hills.")
                choices.insert(0, Choice("castle_begin_siege", "Prepare for the Siege (Begin Endgame)", {}))

        return StepResult(lines, choices, background=self._bg())


    def _castle_action(self, action_id: str) -> StepResult:
        p = self.player
        self._ensure_castle_state()
        cs = p.castle_state
        siege = cs.get("siege", {})

        # ----------------------------
        # Keep your existing upgrade
        # ----------------------------
        if action_id == "castle_upgrade":
            lvl = int(getattr(p, "castle_level", 0))
            costs = {0: 80, 1: 160, 2: 260}
            if lvl >= 3:
                return StepResult(["Your castle cannot be upgraded further."], [Choice("menu_castle", "Back", {})], background=self._bg())

            cost = costs.get(lvl, 999)
            if not p.spend_gold(cost):
                return StepResult([f"Not enough gold. You need {cost}g."], [Choice("menu_castle", "Back", {})], background=self._bg())

            p.castle_level = lvl + 1
            lines = [f"🏰 Castle upgraded to Level {p.castle_level}!"]
            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {}), Choice("menu_home", "Back to City", {})], background=self._bg())

        # ----------------------------
        # Story beat: burned village
        # ----------------------------
        if action_id == "castle_investigate":
            p.story_flags["village_burned"] = True
            p.story_flags["note_found"] = True
            lines = [
                "You ride through smoke and silence.",
                "Your home village is charred—frames of houses like ribs against the sky.",
                "Pinned to a burned post is a note:",
                "“A title does not make you untouchable.”",
                "",
                "You swear an oath: you will rebuild here… and you will make this land unbreakable.",
            ]
            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        # ----------------------------
        # Taxes (once per day)
        # ----------------------------
        if action_id == "castle_taxes":
            day = int(cs.get("day", 1))
            last_day = int(cs.get("last_tax_day", 0))
            if last_day == day:
                return StepResult(
                    ["You’ve already collected taxes today.", "Return tomorrow (take another castle action)."],
                    [Choice("menu_castle", "Back", {})],
                    background=self._bg(),
                )

            amt = self._castle_tax_amount()
            p.add_gold(amt)
            cs["last_tax_day"] = day
            lines = [f"📜 Taxes collected: +{amt} gold."]
            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        # ----------------------------
        # Castle management actions
        # (these DO NOT auto-fight; they prep resources)
        # ----------------------------
        if action_id == "castle_build_walls":
            cost = 40 + int(cs.get("walls_level", 0)) * 30
            if not p.spend_gold(cost):
                return StepResult([f"Not enough gold. You need {cost}g."], [Choice("menu_castle", "Back", {})], background=self._bg())

            cs["walls_level"] = int(cs.get("walls_level", 0)) + 1
            cs["walls_hp_max"] = int(cs.get("walls_hp_max", 100)) + 50
            cs["walls_hp"] = min(int(cs.get("walls_hp", 100)) + 50, int(cs.get("walls_hp_max", 150)))

            cs["day"] = int(cs.get("day", 1)) + 1

            lines = [
                f"🧱 Walls improved! (Lv {cs['walls_level']})",
                f"Walls HP: {cs['walls_hp']}/{cs['walls_hp_max']}",
            ]
            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        if action_id == "castle_recruit":
            # simple fixed bundle for touch UI
            bundle = 5
            cost = bundle * 6
            if not p.spend_gold(cost):
                return StepResult([f"Not enough gold. You need {cost}g."], [Choice("menu_castle", "Back", {})], background=self._bg())

            cs["troops"] = int(cs.get("troops", 0)) + bundle
            cs["day"] = int(cs.get("day", 1)) + 1

            lines = [f"🪖 You recruit {bundle} troops (+{bundle})."]
            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        if action_id == "castle_stock_food":
            bundle = 10
            cost = bundle * 2
            if not p.spend_gold(cost):
                return StepResult([f"Not enough gold. You need {cost}g."], [Choice("menu_castle", "Back", {})], background=self._bg())

            cs["food"] = int(cs.get("food", 0)) + bundle
            cs["day"] = int(cs.get("day", 1)) + 1

            lines = [f"🍞 Stores filled: +{bundle} food."]
            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        if action_id == "castle_train":
            cost = 25
            if not p.spend_gold(cost):
                return StepResult([f"Not enough gold. You need {cost}g."], [Choice("menu_castle", "Back", {})], background=self._bg())

            cs["militia"] = int(cs.get("militia", 0)) + 1
            siege["morale"] = min(100, int(siege.get("morale", 100)) + 5)
            cs["siege"] = siege
            cs["day"] = int(cs.get("day", 1)) + 1

            lines = ["🛡️ Militia trained: +1 militia, morale +5."]
            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        if action_id == "castle_hunt_scouts":
            cost = 15
            if not p.spend_gold(cost):
                return StepResult([f"Not enough gold. You need {cost}g."], [Choice("menu_castle", "Back", {})], background=self._bg())

            import random
            roll = random.random()
            cs["day"] = int(cs.get("day", 1)) + 1

            lines = ["You ride into the pines, hunting shadow-movement among the ridgelines…"]
            if roll < 0.65:
                cs["scout_adv"] = int(cs.get("scout_adv", 0)) + 8
                lines.append("✅ Success! You disrupt scouts and steal their plans. Scout Advantage +8.")
            else:
                lines.append("❌ The scouts slip away. You gain nothing but cold wind.")

            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        # ----------------------------
        # Siege start + wave defense
        # ----------------------------
        if action_id == "castle_begin_siege":
            if int(getattr(p, "castle_level", 0)) < 3:
                return StepResult(["Your fortress must be Level 3 to withstand what’s coming."], [Choice("menu_castle", "Back", {})], background=self._bg())

            siege["active"] = True
            siege["wave"] = 1
            siege["completed"] = False
            siege["morale"] = max(60, int(siege.get("morale", 100)))
            cs["siege"] = siege

            lines = [
                "War horns echo beyond the hills.",
                "A rival banner rises in the distance.",
                "The siege begins.",
                "",
                "Each wave: choose ONE major action, then the enemy attacks.",
            ]
            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        if action_id == "castle_defend_wave":
            if not siege.get("active", False) or siege.get("completed", False):
                return StepResult(["No siege is active right now."], [Choice("menu_castle", "Back", {})], background=self._bg())

            w = int(siege.get("wave", 1))
            if w > 25:
                siege["active"] = False
                siege["completed"] = True
                cs["siege"] = siege
                self._autosave(["🏆 You have already won the siege."])
                return StepResult(["🏆 You have already won the siege."], [Choice("menu_castle", "Back", {})], background=self._bg())

            # Present the 5 actions as wave choices
            lines = [
                f"⚔️ SIEGE WAVE {w}/25",
                "Choose ONE major action before the attack:",
                "",
                "(After your choice, the wave resolves immediately.)",
            ]
            choices = [
                Choice("castle_wave_walls", "Build/Upgrade Walls", {"wave": w}),
                Choice("castle_wave_recruit", "Recruit Troops", {"wave": w}),
                Choice("castle_wave_food", "Stock Food", {"wave": w}),
                Choice("castle_wave_train", "Train Militia", {"wave": w}),
                Choice("castle_wave_scouts", "Hunt the Enemy’s Scouts", {"wave": w}),
                Choice("menu_castle", "Back", {}),
            ]
            return StepResult(lines, choices, background=self._bg())

        # Wave action handlers (choose 1, then resolve wave)
        if action_id.startswith("castle_wave_"):
            if not siege.get("active", False) or siege.get("completed", False):
                return StepResult(["No siege is active right now."], [Choice("menu_castle", "Back", {})], background=self._bg())

            w = int(siege.get("wave", 1))
            lines = [f"⚔️ SIEGE WAVE {w}/25", ""]

            # Apply ONE action (lightweight versions so it feels fast)
            if action_id == "castle_wave_walls":
                cost = 30 + int(cs.get("walls_level", 0)) * 20
                if p.spend_gold(cost):
                    cs["walls_level"] = int(cs.get("walls_level", 0)) + 1
                    cs["walls_hp_max"] = int(cs.get("walls_hp_max", 100)) + 35
                    cs["walls_hp"] = min(int(cs.get("walls_hp", 100)) + 35, int(cs.get("walls_hp_max", 135)))
                    lines.append(f"🧱 You reinforce the walls. (-{cost}g)")
                else:
                    lines.append(f"Not enough gold to reinforce walls (need {cost}g). You do nothing.")

            elif action_id == "castle_wave_recruit":
                bundle = 3
                cost = bundle * 7
                if p.spend_gold(cost):
                    cs["troops"] = int(cs.get("troops", 0)) + bundle
                    lines.append(f"🪖 You recruit {bundle} troops. (-{cost}g)")
                else:
                    lines.append(f"Not enough gold to recruit troops (need {cost}g). You do nothing.")

            elif action_id == "castle_wave_food":
                bundle = 8
                cost = bundle * 2
                if p.spend_gold(cost):
                    cs["food"] = int(cs.get("food", 0)) + bundle
                    lines.append(f"🍞 You stock food. +{bundle} food (-{cost}g)")
                else:
                    lines.append(f"Not enough gold to stock food (need {cost}g). You do nothing.")

            elif action_id == "castle_wave_train":
                cost = 20
                if p.spend_gold(cost):
                    cs["militia"] = int(cs.get("militia", 0)) + 1
                    siege["morale"] = min(100, int(siege.get("morale", 100)) + 4)
                    lines.append(f"🛡️ You train militia (+1). Morale +4 (-{cost}g)")
                else:
                    lines.append(f"Not enough gold to train militia (need {cost}g). You do nothing.")

            elif action_id == "castle_wave_scouts":
                cost = 12
                if p.spend_gold(cost):
                    import random
                    if random.random() < 0.60:
                        cs["scout_adv"] = int(cs.get("scout_adv", 0)) + 7
                        lines.append(f"🏹 Scouts caught! Scout Advantage +7 (-{cost}g)")
                    else:
                        lines.append(f"🏹 The scouts escape. (-{cost}g)")
                else:
                    lines.append(f"Not enough gold to hunt scouts (need {cost}g). You do nothing.")

            # Upkeep happens every wave
            self._siege_apply_upkeep(lines)

            # Resolve the wave (army clash)
            enemy_power = self._siege_enemy_power(w)
            adv = int(cs.get("scout_adv", 0))
            if adv > 0:
                enemy_power = max(0, enemy_power - adv)
                cs["scout_adv"] = max(0, adv - 6)  # advantage decays
                lines.append(f"Your scouting weakens the assault (enemy power reduced).")

            defense_power = self._siege_defense_power()
            lines.append("")
            lines.append(f"Enemy Power: {enemy_power}   |   Your Defense: {defense_power}")

            # Damage model
            gap = enemy_power - defense_power
            if gap <= 0:
                # victory
                gold_reward = 12 + w * 3
                p.add_gold(gold_reward)
                lines.append("✅ You repel the wave!")
                lines.append(f"Loot taken from the retreat: +{gold_reward} gold.")

                # Boss waves trigger duel
                if w % 5 == 0:
                    boss_name = f"Enemy Captain (Wave {w})" if w < 25 else "Rival Warlord"
                    hp = 110 + w * 6
                    mn = 10 + w // 2
                    mx = 18 + w // 2

                    enemy = {
                        "key": f"siege_boss::{w}",
                        "name": boss_name,
                        "health": hp,
                        "min_damage": mn,
                        "max_damage": mx,
                        "portrait": "assets/enemies/knight.png",
                    }
                    lines.append("")
                    lines.append("🔥 The enemy’s commander steps forward.")
                    lines.append("“Face me, noble — let your people see your courage.”")

                    self.pending = CombatSession(self.player, enemy)
                    self.pending_context = {"mode": "siege_boss", "wave": w}
                    return StepResult(lines + [""] + self.pending.opening_lines(), self._combat_choices(), background=self._bg(), portrait=enemy.get("portrait"))

                # advance wave if not boss duel
                siege["wave"] = w + 1
                if siege["wave"] > 25:
                    siege["active"] = False
                    siege["completed"] = True
                    lines.append("")
                    lines.append("🏆 The final banners fall. Your lands are safe.")

            else:
                # you take losses
                walls_hp = int(cs.get("walls_hp", 0))
                troops = int(cs.get("troops", 0))
                militia = int(cs.get("militia", 0))

                wall_dmg = max(5, gap // 2)
                troop_loss = max(0, gap // 12)
                mil_loss = max(0, gap // 22)

                cs["walls_hp"] = max(0, walls_hp - wall_dmg)
                cs["troops"] = max(0, troops - troop_loss)
                cs["militia"] = max(0, militia - mil_loss)

                siege["morale"] = max(0, int(siege.get("morale", 100)) - (5 + gap // 20))

                lines.append("❌ The wave breaks against you with heavy force!")
                lines.append(f"Walls HP -{wall_dmg}, Troops -{troop_loss}, Militia -{mil_loss}, Morale падает.")

                # defeat condition
                if cs["walls_hp"] <= 0 or (cs["troops"] + cs["militia"] <= 0):
                    siege["active"] = False
                    siege["completed"] = False
                    lines.append("")
                    lines.append("💀 Your defenses collapse. The siege is lost.")
                    lines.append("This is not the end… but your people pay the price.")
                else:
                    siege["wave"] = w + 1

            cs["siege"] = siege
            cs["day"] = int(cs.get("day", 1)) + 1

            self._autosave(lines)
            return StepResult(lines, [Choice("menu_castle", "Back to Castle", {})], background=self._bg())

        return StepResult(["Unknown castle action."], self._main_choices(), background=self._bg())
    


    # ---- menus and actions ----
    def _main_choices(self) -> List[Choice]:
        buttons = [
            Choice("menu_status", "Status", {}),
            Choice("menu_journal", "Quest Journal", {}),
            Choice("menu_tournament", "Tournament", {}),
            Choice("menu_travel", "Travel", {}),
            Choice("menu_inventory", "Inventory", {}),
            Choice("menu_tavern", "Tavern", {}),
            Choice("menu_armorer", "Armorer", {}),
            Choice("menu_campaign", "Campaign", {}),
            Choice("menu_war", "War Contracts", {}),
            Choice("menu_road", "Road to Victory", {}),
            Choice("menu_armorer", "Armorer", {}),
            Choice("menu_help", "Help", {}),
            Choice("menu_save", "Save", {}),
            Choice("menu_load", "Load", {}),
        ]
        if self.player and getattr(self.player, "land_owned", False):
            buttons.append(Choice("menu_castle", "Castle", {}))

        if self.player and not self.player.no_ads:
            buttons.append(Choice("menu_remove_ads", "Remove Ads ($1.99)", {}))
        return buttons

    def _status_lines(self) -> List[str]:
        p = self.player
        weapon = p.weapon["name"] if p.weapon else "None"
        ads = "OFF (Purchased)" if p.no_ads else "ON"
        inv_str = ", ".join(p.inventory) if p.inventory else "Empty"
        skills_str = ", ".join(f"{k.replace('_',' ').title()}: {v}" for k, v in p.skills.items())

        return [
            f"{p.name} the Knight",
            f"Health: {p.health}/{p.max_health}",
            f"Level: {p.level}  XP: {p.xp}/{p.level * 25}",

        # 🔹 NEW LINES
            f"Renown: {getattr(p, 'renown', 0)}  ({p.renown_rank()})",
            f"Birth Kingdom: {getattr(p, 'birth_kingdom', 'Unknown')}",
            f"Land: {'Owned' if getattr(p, 'land_owned', False) else 'None'} | "
            f"Castle Level: {getattr(p, 'castle_level', 0)}",

            f"Gold: {p.gold}",
            f"Weapon: {weapon}",
            f"Armor: {p.armor} (protection: {p.armor_value})",
            f"Inventory: {inv_str}",
            f"Location: {self.location}",
            f"Ads: {ads}",
            f"Skills: {skills_str}",
            *p.quest_status_lines(),
        ]

    
    def _inventory_menu(self) -> StepResult:
        p = self.player
        items = p.inventory if p.inventory else []
        potion_count = p.count_item("Healing Potion")

        lines: List[str] = ["--- Inventory ---", ""]
        if not items:
            lines.append("Your pack is empty.")
        else:
        # Simple counts per item name
            counts: Dict[str, int] = {}
            for it in items:
                counts[it] = counts.get(it, 0) + 1

            lines.append("You are carrying:")
            for name, qty in sorted(counts.items()):
                lines.append(f"- {name} x{qty}")

        lines.append("")
        lines.append(f"Healing Potions: {potion_count}")
        lines.append(f"Health: {p.health}/{p.max_health}")

        choices = []
        if potion_count > 0:
            choices.append(Choice("inv_use_potion", "Use Healing Potion", {}))

        choices.append(Choice("inv_back", "Back", {}))
        return StepResult(lines, choices, background=self._bg())

    def _inventory_action(self, action_id: str) -> StepResult:
        p = self.player
        lines: List[str] = []

        if action_id == "inv_back":
            return self._screen(
                ["", "What now?"],
                self._main_choices(),
        )
        if action_id == "inv_use_potion":
            healed = p.use_healing_potion()
            if healed > 0:
                lines.append(f"You drink a Healing Potion and restore {healed} HP.")
                self._autosave(lines)
            else:
                lines.append("You have no Healing Potions.")
            return StepResult(lines, self._inventory_menu().choices, background=self._bg())

        return StepResult(["Unknown inventory action."], self._inventory_menu().choices, background=self._bg())

    def _tavern_flavor(self) -> list[str]:
        p = self.player
        if not p:
            return []

        lines = []
        rank = p.renown_rank()
        wins = int(getattr(p, "tournament_wins", 0))
        coward = int(getattr(getattr(p, "reputation", {}), "get", lambda *_: 0)("cowardice", 0))
        defeated = len(getattr(p, "defeated_leaders", []) or [])

    # Entrance reaction (tiered, memorable)
        if defeated >= 2:
            lines.append("The tavern quiets as you enter. Someone whispers your name.")
        elif rank in ("Famed Champion", "Legend of Europe"):
            lines.append("Cups pause mid-air. A bard stares like you stepped out of a song.")
        elif wins >= 1:
            lines.append("A few patrons nod—arena folk. They’ve seen you fight.")
        else:
            lines.append("The tavern is warm, loud, and indifferent to your arrival.")

    # Reputation sting
        if coward >= 6:
            lines.append("A drunk snorts: 'Careful—he runs when the blades come out.'")

        lines.append("")
        return lines


    def _tavern_npc_lines(self) -> list[str]:
        p = self.player
        if not p:
            return []
        wins = int(getattr(p, "tournament_wins", 0))
        defeated = len(getattr(p, "defeated_leaders", []) or [])
        rank = p.renown_rank()

    # Named NPCs (simple but sticky)
        barkeep = "Mara the Barkeep"
        veteran = "Old Jorren, a scarred veteran"
        squire = "Tomas, a wide-eyed squire"

        lines = [
            f"{barkeep}: 'Drink? Or news?'",
        ]

        if defeated >= 1:
            lines.append(f"{veteran}: 'I heard you humbled a crowned lion. Don’t deny it.'")
        elif wins >= 2:
            lines.append(f"{squire}: 'Is it true? You fought through the bracket and lived?'")
        elif rank == "Knight-Errant":
            lines.append(f"{veteran}: 'You’ve got the look. Steel in the eyes. Trouble on the road.'")
        else:
            lines.append(f"{barkeep}: 'Road’s been mean lately. Keep your purse close.'")

        lines.append("")
        lines.append("What do you do?")
        return lines


    def _tavern_menu(self) -> StepResult:
        lines = ["--- The Tavern ---", ""]
        lines.extend(self._tavern_flavor())
        lines.extend(self._tavern_npc_lines())

        choices = [
            Choice("tavern_gossip", "Listen for gossip", {}),
            Choice("tavern_irreversible", "Intervene in a heated argument", {}),
            Choice("menu_home", "Leave", {}),
        ]
        return StepResult(lines, choices, background=self._bg())
    
    def _tavern_action(self, choice_id: str) -> StepResult:
        p = self.player
        lines: list[str] = []

        if choice_id == "tavern_gossip":
        # Unlock wars later + show leader hints
            lines.append("You listen carefully. Names, banners, grudges…")
            lines.append("A rumor surfaces: nobles are hiring blades for border wars.")
            lines.append("")

        # Small renown drip (optional)
            lines.extend(p.add_renown(1))
            self._autosave(lines)
            return self._home(lines)

        if choice_id == "tavern_irreversible":
        # Example irreversible outcome: save one village, another suffers
            sf = getattr(p, "story_flags", {})
            if sf.get("saved_village_a") or sf.get("saved_village_b"):
                lines.append("You already made your choice. The road remembers.")
                return self._home(lines)

            lines.append("Two messengers argue over your attention—both desperate.")
            lines.append("One pleads for Village A. Another begs you to ride for Village B.")
            lines.append("")
            lines.append("You can only reach one in time.")
            return StepResult(
                lines,
                [
                    Choice("tavern_save_a", "Ride for Village A (Village B will fall)", {}),
                    Choice("tavern_save_b", "Ride for Village B (Village A will fall)", {}),
                    Choice("menu_tavern", "Step back", {}),
                ],
                background=self._bg()
            )

        if choice_id == "tavern_save_a":
            p.story_flags["saved_village_a"] = True
            p.story_flags["saved_village_b"] = False
            p.story_flags["village_burned"] = True  # reuse your existing flag idea
            lines.append("You ride hard through the night.")
            lines.append("Village A survives—but smoke rises on the horizon where Village B once stood.")
            lines.append("A black scar forms in your memory.")
            self._autosave(lines)
            return self._home(lines)

        if choice_id == "tavern_save_b":
            p.story_flags["saved_village_b"] = True
            p.story_flags["saved_village_a"] = False
            p.story_flags["village_burned"] = True
            lines.append("You choose speed over rest, mercy over comfort.")
            lines.append("Village B holds. Later, you hear Village A screamed until dawn.")
            lines.append("You will never forget the sound you weren’t there to stop.")
            self._autosave(lines)
            return self._home(lines)

        return self._home(["Nothing comes of it."])


    def _war_menu(self) -> StepResult:
        p = self.player
        renown = int(getattr(p, "renown", 0))

        if renown < 10:
            return StepResult(
                [
                    "--- War Contracts ---",
                    "",
                    "No lord will risk coin on an unknown blade.",
                    "Return when your Renown is 10+.",
                ],
                [Choice("menu_home", "Back", {})],
                background=self._bg(),
            )

        lines = ["--- War Contracts ---", ""]
        lines.append("Sealed letters wait—wax, steel, and desperation.")
        lines.append("Choose a contract:")

        contracts = [
            {"id": "war_small", "label": "Border Skirmish (3 fights)", "tier": 1, "gold": 60, "xp": 35, "renown": 3},
            {"id": "war_medium", "label": "Field Battle (3 fights)", "tier": 2, "gold": 90, "xp": 50, "renown": 5},
        ]

        if renown >= 25:
            contracts.append(
                {"id": "war_large", "label": "Siege Breaker (3 fights)", "tier": 3, "gold": 140, "xp": 70, "renown": 8}
            )

        choices = [Choice("menu_home", "Back", {})]
        for c in contracts:
            choices.append(Choice("war_accept", c["label"], {"contract": c}))

        return StepResult(lines, choices, background=self._bg())


    def _war_start(self, payload: Dict[str, Any]) -> StepResult:
        p = self.player
        contract = (payload or {}).get("contract") or {}
        tier = int(contract.get("tier", 1))

    # Store a simple war state on the engine
        self.pending_context = {
            "mode": "war",
            "tier": tier,
            "fight_index": 0,
            "reward": contract,
        }

        lines = [
            "You break the seal.",
            "The letter smells of smoke and iron.",
            "",
            "You march with hired men toward the clash of banners…",
        ]
        return StepResult(lines, [Choice("war_next", "Begin Battle", {})], background=self._bg())


    def _war_next(self) -> StepResult:
        p = self.player
        ctx = self.pending_context or {}
        if ctx.get("mode") != "war":
            return self._home(["No war contract is active."])

        idx = int(ctx.get("fight_index", 0))
        tier = int(ctx.get("tier", 1))

        if idx >= 3:
        # Completed war
            reward = ctx.get("reward", {})
            gold = int(reward.get("gold", 0))
            xp = int(reward.get("xp", 0))
            r = int(reward.get("renown", 0))

            p.add_gold(gold)
            xp_lines = p.gain_xp(xp)
            renown_lines = p.add_renown(r)

            p.war_wins = int(getattr(p, "war_wins", 0)) + 1

            lines = [
                "The battle ends at dusk.",
                "You are alive. That is not nothing.",
                "",
                f"Contract reward: +{gold} gold, +{xp} XP, +{r} Renown",
                *xp_lines,
                *renown_lines,
            ]
            self.pending_context = None
            self._autosave(lines)
            return self._home(lines)

    # Start next combat in the chain (scale enemy)
        enemy = self._war_enemy_for(tier=tier, fight_index=idx)
        self.pending = CombatSession(p, enemy)
        self.pending_context["fight_index"] = idx + 1  # increment now

        intro = [
            "War is not a duel.",
            "It is noise, mud, and men trying not to die.",
            "",
            *self.pending.opening_lines(),
        ]
        return StepResult(intro, self._combat_choices(), background=self._bg(), portrait=enemy.get("portrait"))


    def _war_enemy_for(self, tier: int, fight_index: int) -> Dict[str, Any]:
        base_hp = 60 + tier * 20 + fight_index * 15
        base_min = 6 + tier * 3 + fight_index * 2
        base_max = 12 + tier * 4 + fight_index * 3

        return {
            "key": f"war::{tier}::{fight_index}",
            "name": ["Footman", "Sergeant", "Knight-Captain"][min(fight_index, 2)],
            "health": base_hp,
            "min_damage": base_min,
            "max_damage": base_max,
            "portrait": "assets/enemies/knight.png",
        }


    def _journal_menu(self) -> StepResult:
        p = self.player
        lines = ["--- Journal ---", ""]

    # Personality traits
        tags = ", ".join(getattr(p, "personality_tags", []) or [])
        if tags:
            lines.append(f"Personality: {tags}")
            lines.append("")

    # Reflections
        refl = list(getattr(p, "journal_reflections", []) or [])
        if not refl:
            lines.append("(No reflections yet.)")
        else:
            lines.append("Reflections:")
            for r in refl[-5:]:
                lines.append(f"• {r}")

        return StepResult(
            lines,
            [
                Choice("journal_reflect", "Reflect", {}),
                Choice("journal_back", "Back", {}),
            ],
            background=self._bg(),
        )

    def _journal_reflect(self) -> StepResult:
        p = self.player

        tags = set(getattr(p, "personality_tags", []) or [])
        coward = int(getattr(getattr(p, "reputation", {}), "get", lambda *_: 0)("cowardice", 0))
        defeated = len(getattr(p, "defeated_leaders", []) or [])

    # Short monologue generator
        if defeated >= 1:
            line = "I keep replaying the moment they yielded. Victory has a sound—like breath returning."
        elif "Merciful" in tags:
            line = "Mercy is heavier than steel. I carry it anyway."
        elif "Ruthless" in tags:
            line = "If I hesitate, I die. So I don’t hesitate."
        elif coward >= 6:
            line = "Running kept me alive. I’m not sure it kept me whole."
        else:
            line = "The road is long. I am not who I was when I left."

    # Ensure reflections list exists
        if not hasattr(p, "journal_reflections"):
            p.journal_reflections = []

        p.journal_reflections.append(line)

        lines = [
            "You take a quiet moment.",
            f"“{line}”",
        ]

        self._autosave(lines)

        return StepResult(
            lines,
            [Choice("menu_journal", "Back to Journal", {})],
            background=self._bg(),
        )

    
    def _help_menu(self) -> StepResult:
        lines = [
            "--- Help ---",
            "",
            "• Status: View your stats and progress",
            "• Travel: Move to a new location (may trigger encounters)",
            "• Tournament: Fight a tough challenger in certain cities",
            "• Armorer: Buy potions, upgrade armor, repair, sell loot",
            "",
            "Combat Tips:",
            "• Attack: reliable damage",
            "• Defend: reduces damage on the next enemy hit",
            "• Use Potion: appears only if you have one",
            "• Run: may fail, but can save you",
            "",
            "Tip: If you get stuck, hit Back to return safely.",
        ]

        return self._screen(
            lines,
            [Choice("menu_home", "Back", {})],
        )


    def _quest_popup_lines(self) -> List[str]:
        """
        Returns 1-2 quest popup lines ONLY once per new quest.
        Keeps flow clean: shows after you receive a quest, then disappears.
        """
        p = self.player
        if not p:
            return []

        q = getattr(p, "quest", None)
        if not q:
            return []
        
    # If already announced, do nothing
        if q.get("announced", False):
            return []

    # Mark as announced so it won't show again
        q["announced"] = True

        title = q.get("title", "Objective")
        desc = q.get("desc", "")
        prog = q.get("progress", 0)
        target = q.get("target", 0)
        rg = q.get("reward_gold", 0)
        rxp = q.get("reward_xp", 0)

    # Keep it short (no clutter)
        return [
            f"Objective: {title} ({prog}/{target})",
            f"{desc}  Reward: {rg}g + {rxp} XP",
        ]


    def _generate_quest(self) -> dict:
        """
        Returns a new quest dict.
        Keep it simple: 1 active quest, auto-replace on completion.
        """
        p = self.player
        lvl = getattr(p, "level", 1)

    # Simple scaling so it stays relevant (but still easy)
    # Level 1: win 1 fight
    # Higher levels: win 2-4 fights gradually
        target = 1 if lvl <= 1 else min(4, 1 + (lvl // 2))

        reward_gold = 15 + (target * 10)
        reward_xp = 8 + (target * 6)

        titles = [
            ("First Blood", "Win {n} fight{plural}."),
            ("Roadside Justice", "Defeat {n} enemy{plural} while traveling."),
            ("Prove Your Steel", "Win {n} battle{plural}."),
        ]
        title, template = random.choice(titles)

        plural = "" if target == 1 else "s"
        desc = template.format(n=target, plural=plural)

        return {
            "id": f"q_win_fight_{target}_lvl_{lvl}",
            "title": title,
            "desc": desc,
            "type": "win_fight",
            "target": target,
            "progress": 0,
            "reward_gold": reward_gold,
            "reward_xp": reward_xp,
            "completed": False,
        }

    def _travel_menu(self) -> StepResult:
        dests = [l for l in locations if l != self.location]

        body = ["Choose a destination:"]
        choices = (
            [Choice("menu_home", "Back", {})]
            + [Choice("travel_to", d, {"dest": d}) for d in dests]
        )

        return self._screen(body, choices)


    def _travel_encounter_screen(self, dest: str, intro: str) -> StepResult:
        """
        Shows a short pre-combat encounter screen with Continue / Go Back.
        This prevents the game from instantly dropping the player into combat.
        """
        lines = [
            f"On the road to {dest}…",
            intro,
            "",
            "Proceed?",
        ]
        choices = [
            Choice("travel_continue", "Continue", {}),
            Choice("travel_back", "Go Back", {}),
        ]
        return StepResult(lines, choices, background=self._bg())


    def _do_travel(self, dest: str) -> StepResult:
        # Roll an event first; don't immediately force the player into combat.
        event = start_travel_event(self.player, dest)

        # Peaceful travel: now we actually arrive.
        if event["type"] == "none":
            self.location = dest
            lines = [f"You arrive in {dest}.", "What now?"]
            return StepResult(lines, self._main_choices(), background=self._bg())

        # Combat travel: store event + destination and show encounter screen.
        if event["type"] == "combat":
            self.travel_event = event
            self.travel_dest = dest
            return self._travel_encounter_screen(dest, event.get("intro", "Something blocks your path!"))

        return StepResult(["Travel event error."], self._main_choices(), background=self._bg())


    def _tournament(self) -> StepResult:
        if self.location not in city_tournaments:
            return StepResult(["No tournament is held in this city."], self._main_choices(), background=self._bg())

        t = city_tournaments[self.location]

    # If no active tournament, offer to start a full bracket
        if not self.tournament or not getattr(self.tournament, "active", False):
            lines = [
                f"{t['name']} is being held here!",
                "",
                "A full 32-knight bracket is open.",
                f"Grand Prize: {t.get('reward', 100)} gold",
                "",
                "Enter the tournament?",
            ]
            choices = [
                Choice("tourney_begin_32", "Enter Bracket (32)", {}),
                Choice("menu_home", "Back", {}),
            ]
            return StepResult(lines, choices, background=self._bg())

    # If tournament is active, show bracket + next action
        lines = [f"{t['name']} — In Progress", ""]
        lines.extend(self.tournament.bracket_lines())

    # Show simulated fight results (if any)
        if self.tournament.last_sim_lines:
            lines.append("")
            lines.append("Other results:")
            lines.extend(self.tournament.last_sim_lines[-8:])  # keep it short

        lines.append("")

    # Decide what button to show based on progress
        choices = []
        if not self.tournament.player_fight_done:
            opp = self.tournament.get_player_opponent()
            lines.append(f"Your next fight: {opp.name}")
            choices.append(Choice("tourney_fight", "Fight Your Match", {}))
        else:
            if self.tournament.player_won_last:
                lines.append("You won your match!")
                choices.append(Choice("tourney_advance", "Advance Next Round", {}))
            else:
                lines.append("You were eliminated.")
                choices.append(Choice("tourney_end", "Leave Tournament", {}))

        choices.append(Choice("menu_home", "Back", {}))
        return StepResult(lines, choices, background=self._bg())


    def _start_tournament_combat(self) -> StepResult:
        enemy = {
            "name": "Tournament Knight",
            "health": 70,
            "min_damage": 8,
            "max_damage": 15,
            "portrait": "assets/enemies/knight.png",
        }
        self.pending = CombatSession(self.player, enemy)
        return StepResult(
            lines=["The crowd roars as you enter the arena!", *self.pending.opening_lines()],
            choices=self._combat_choices(),
            background=self._bg(),
            portrait=enemy.get("portrait"),
        )

    # ---- Armorer ----
    def _armorer_menu(self) -> StepResult:
        p = self.player
        return StepResult(
            lines=["--- Armorer ---", f"Gold: {p.gold}", "What do you want to do?"],
            choices=[
                Choice("arm_buy_chain", "Buy Chainmail (50g)", {}),
                Choice("arm_buy_potion", "Buy Healing Potion (15g)", {}),
                Choice("arm_upgrade", "Upgrade Armor (+5, 30g)", {}),
                Choice("arm_repair", "Repair (restore HP, 10g)", {}),
                Choice("arm_sell", "Sell first loot item (+5g)", {}),
                Choice("arm_exit", "Exit", {}),
            ],
            background=self._bg(),
        )

    def _armorer_action(self, action_id: str) -> StepResult:
        p = self.player
        lines: List[str] = []
        changed = False

        if action_id == "arm_buy_chain":
            if p.armor == "Chainmail":
                lines.append("You already wear chainmail.")
            elif p.spend_gold(50):
                p.armor = "Chainmail"
                p.armor_value = max(p.armor_value, 20)
                lines.append("You buy Chainmail. Protection increases!")
                changed = True
            else:
                lines.append("Not enough gold.")

        elif action_id == "arm_buy_potion":
            if p.spend_gold(15):
                p.add_item("Healing Potion")
                lines.append("You buy a Healing Potion.")
                changed = True
            else:
                lines.append("Not enough gold.")

        elif action_id == "arm_upgrade":
            if p.spend_gold(30):
                p.armor_value += 5
                lines.append("Your armor is reinforced. Protection +5.")
                changed = True
            else:
                lines.append("Not enough gold.")

        elif action_id == "arm_repair":
            if p.spend_gold(10):
                p.health = p.max_health
                lines.append("Your armor is repaired and you feel renewed. HP restored.")
                changed = True
            else:
                lines.append("Not enough gold.")

        elif action_id == "arm_sell":
            if p.inventory:
                item = p.inventory.pop(0)
                p.add_gold(5)
                lines.append(f"You sell {item} for 5 gold.")
                changed = True
            else:
                lines.append("You have nothing to sell.")

        elif action_id == "arm_exit":
            lines.append("You leave the forge.")
            return StepResult(lines + ["What now?"], self._main_choices(), background=self._bg())

        else:
            lines.append("Unknown armorer action.")

        if changed:
            self._autosave(lines)

        return StepResult(lines, self._armorer_menu().choices, background=self._bg())

    # ---- Remove Ads (IAP hook) ----
    def _remove_ads_menu(self) -> StepResult:
        if self.player.no_ads:
            return StepResult(["Ads are already disabled on this device/account."], self._main_choices(), background=self._bg())
        return StepResult(
            lines=[
                "--- Remove Ads ---",
                "This is where the $1.99 in-app purchase will be triggered on mobile.",
                "For now, the demo button below simulates a successful purchase.",
            ],
            choices=[
                Choice("ads_buy", "Buy: Remove Ads ($1.99)", {}),
                Choice("ads_back", "Back", {}),
            ],
            background=self._bg(),
        )

    def _remove_ads_action(self, action_id: str) -> StepResult:
        if action_id == "ads_back":
            return self._screen(
                ["", "What now?"],
                self._main_choices(),
            )
        if action_id == "ads_buy":
            # TODO: Replace this with real billing callbacks on Android/iOS.
            self.player.grant_no_ads()
            save_game(self.player, self.location, self.save_dir)  # persist immediately
            return StepResult(["Purchase successful! Ads disabled.", "", "What now?"], self._main_choices(), background=self._bg())
        return StepResult(["Unknown option."], self._main_choices(), background=self._bg())

    def _combat_choices(self) -> List[Choice]:
        """Combat button set. Shows live hit chances if a CombatSession is active."""
        attack_label = "Attack"
        power_label = "Power Attack"

    # If we are currently in a CombatSession, show live hit chances on buttons.
        try:
            if isinstance(self.pending, CombatSession):
                attack_label = f"Attack ({self.pending.player_hit_chance('attack')}%)"
                power_label = f"Power Attack ({self.pending.player_hit_chance('power')}%)"
        except Exception:
        # Never let UI labels crash combat flow
            pass

        choices: List[Choice] = [
            Choice("combat_attack", attack_label, {"action": "attack"}),
            Choice("combat_power", power_label, {"action": "power"}),
            Choice("combat_defend", "Defend", {"action": "defend"}),
            Choice("combat_run", "Run", {"action": "run"}),
        ]

    # Show potion button only if player has one
        if self.player and self.player.count_item("Healing Potion") > 0:
            choices.insert(3, Choice("combat_potion", "Use Potion", {"action": "potion"}))

        return choices


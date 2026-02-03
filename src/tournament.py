# tournament.py
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
import random


@dataclass
class Fighter:
    name: str
    health: int
    min_damage: int
    max_damage: int
    portrait: Optional[str] = None

    def as_enemy(self) -> Dict[str, Any]:
        # CombatSession expects this dict shape
        return {
            "name": self.name,
            "health": int(self.health),
            "min_damage": int(self.min_damage),
            "max_damage": int(self.max_damage),
            "portrait": self.portrait or "assets/enemies/knight.png",
            "key": "tournament_knight",
        }


class Tournament32:
    """
    32-person single-elim bracket.
    Rounds: 32 -> 16 -> 8 -> 4 -> 2 -> Champion  (5 rounds)
    You fight ONE match per round. Other matches are simulated on 'advance'.
    """

    def __init__(self, player_name: str, player_level: int, difficulty: float, grand_prize_gold: int):
        self.player_name = player_name
        self.player_level = max(1, int(player_level))
        self.difficulty = float(difficulty)
        self.grand_prize_gold = max(0, int(grand_prize_gold))

        self.round_index = 0  # 0..4
        self.round_names = ["Round of 32", "Round of 16", "Quarterfinal", "Semifinal", "Final"]

        self.active: bool = True
        self.champion: Optional[str] = None

        # Each round: list of pairs (Fighter, Fighter)
        self.matchups: List[Tuple[Fighter, Fighter]] = []
        self.winners: List[Fighter] = []

        # Your position in matchups each round (index into self.matchups)
        self.player_match_index: Optional[int] = None

        # Flags used by the UI flow
        self.player_fight_done: bool = False
        self.player_won_last: Optional[bool] = None

        # Small “news feed” lines about simulated fights
        self.last_sim_lines: List[str] = []

        # Build the initial 32-person field
        field = self._build_field()
        self._pair_round(field)

    # ---------------------------
    # Building + scaling
    # ---------------------------

    def _scaled_stats_for_round(self, round_index: int) -> Tuple[int, int, int]:
        """
        Opponents get tougher each round + slightly tougher as player levels.
        Returns: (health, min_dmg, max_dmg)
        """
        base_hp = 55 + round_index * 18
        base_min = 6 + round_index * 3
        base_max = 12 + round_index * 4

        # Add gentle player-level scaling so it stays fair as you grow
        lvl = self.player_level
        base_hp += int(lvl * 4)
        base_min += int(lvl * 0.6)
        base_max += int(lvl * 0.9)

        # City difficulty multiplier
        hp = int(base_hp * self.difficulty)
        mn = max(1, int(base_min * self.difficulty))
        mx = max(mn + 1, int(base_max * self.difficulty))
        return hp, mn, mx

    def _random_knight_name(self) -> str:
        first = random.choice(["Sir", "Dame", "Lord", "Knight"])
        second = random.choice(["Aldric", "Rowan", "Gareth", "Elric", "Cedric", "Bren", "Oswin", "Tristan", "Hugh", "Roland"])
        epithet = random.choice(["the Bold", "the Grim", "the Swift", "the Ironhand", "the Unbroken", "the Valiant", "the Fox", "the Lion"])
        return f"{first} {second} {epithet}"

    def _build_field(self) -> List[Fighter]:
        """
        Creates 31 AI knights + the player as a 'fighter' entry.
        The player entry is just for bracket display; you fight via CombatSession using real Player.
        """
        field: List[Fighter] = []

        # AI knights (round 0 baseline)
        for _ in range(31):
            hp, mn, mx = self._scaled_stats_for_round(0)
            # Add a small random wobble so they aren't identical
            hp += random.randint(-8, 10)
            mn += random.randint(-1, 1)
            mx += random.randint(-1, 2)
            mn = max(1, mn)
            mx = max(mn + 1, mx)
            field.append(Fighter(self._random_knight_name(), hp, mn, mx, "assets/enemies/knight.png"))

        # Player “fighter” for bracket placement
        field.append(Fighter(f"YOU: {self.player_name}", 1, 1, 2, "assets/enemies/knight.png"))

        random.shuffle(field)
        return field

    # ---------------------------
    # Round pairing + UI info
    # ---------------------------

    def round_title(self) -> str:
        return self.round_names[self.round_index]

    def _pair_round(self, fighters: List[Fighter]) -> None:
        """
        Randomly pairs fighters into matchups for the current round.
        Also finds which matchup contains the player.
        """
        self.matchups = []
        self.winners = []
        self.last_sim_lines = []
        self.player_fight_done = False
        self.player_won_last = None
        self.player_match_index = None

        random.shuffle(fighters)

        for i in range(0, len(fighters), 2):
            a = fighters[i]
            b = fighters[i + 1]
            self.matchups.append((a, b))

        # Find player's matchup index
        for idx, (a, b) in enumerate(self.matchups):
            if a.name.startswith("YOU:") or b.name.startswith("YOU:"):
                self.player_match_index = idx
                break

    def get_player_opponent(self) -> Fighter:
        if self.player_match_index is None:
            raise RuntimeError("Player is not in the bracket (unexpected).")
        a, b = self.matchups[self.player_match_index]
        return b if a.name.startswith("YOU:") else a

    def bracket_lines(self) -> List[str]:
        """
        Simple text bracket display for the current round.
        """
        lines = []
        lines.append(f"=== {self.round_title()} ===")
        lines.append("Matchups:")
        for idx, (a, b) in enumerate(self.matchups, start=1):
            marker = ""
            if self.player_match_index is not None and (idx - 1) == self.player_match_index:
                marker = "  <- YOU"
            lines.append(f"{idx:02d}. {a.name}  vs  {b.name}{marker}")
        return lines

    # ---------------------------
    # Simulation + advancement
    # ---------------------------

    def _power_score(self, f: Fighter) -> float:
        avg_dmg = (f.min_damage + f.max_damage) / 2.0
        # hp matters most, damage matters a lot, add tiny randomness for upsets
        return f.health * 1.0 + avg_dmg * 11.0 + random.random() * 18.0

    def _rating(self, f: Fighter) -> float:
        """
        Deterministic strength rating (no randomness).
        Used to decide who was 'stronger on paper' for upset detection.
        """
        avg_dmg = (f.min_damage + f.max_damage) / 2.0
        return f.health * 1.0 + avg_dmg * 11.0

    def record_player_result(self, player_won: bool) -> None:
        """
        Call this immediately after the player's fight ends.
        """
        self.player_fight_done = True
        self.player_won_last = bool(player_won)

        if not player_won:
            self.active = False
            self.champion = self.get_player_opponent().name.replace("YOU: ", "")
            return

        # Player advances as a new fighter shell (for bracket display),
        # but with stronger “round stats” so the bracket “feels” tougher each round.
        # These stats do NOT affect your real Player in CombatSession.
        next_hp, next_mn, next_mx = self._scaled_stats_for_round(self.round_index + 1)
        self.winners.append(Fighter(f"YOU: {self.player_name}", next_hp, next_mn, next_mx, "assets/enemies/knight.png"))

    def simulate_other_matches(self) -> List[str]:
        """
        Simulates every non-player matchup and stores winners.
        Returns lines describing outcomes.
        """
        if self.player_match_index is None:
            return ["Tournament error: player matchup not found."]

        sim_lines: List[str] = []
        for idx, (a, b) in enumerate(self.matchups):
            if idx == self.player_match_index:
                continue  # skip player's match

            # Decide winner using your existing semi-random power score (creates upsets)
            winner = a if self._power_score(a) >= self._power_score(b) else b
            loser = b if winner is a else a

# Determine who was stronger "on paper" (no randomness)
            stronger = a if self._rating(a) >= self._rating(b) else b
            weaker = b if stronger is a else a

# Upset marker if weaker beats stronger
            upset_tag = "  **UPSET!**" if winner is weaker else ""

            self.winners.append(winner)
            if winner is weaker:
                sim_lines.append(f"🔥 {winner.name} stuns {loser.name}! **UPSET!**")
            else:
                sim_lines.append(f"{winner.name} defeats {loser.name}.")



        self.last_sim_lines = sim_lines
        return sim_lines

    def can_advance_round(self) -> bool:
        return self.player_fight_done and self.player_won_last is True

    def advance_round(self) -> None:
        """
        Moves winners into the next round (re-pair randomly).
        """
        if not self.can_advance_round():
            raise RuntimeError("Cannot advance: player has not won the round.")

        # If winners length is 1, tournament finished
        if len(self.winners) == 1:
            self.active = False
            self.champion = self.winners[0].name.replace("YOU: ", "")
            return

        self.round_index += 1
        fighters = list(self.winners)

        # IMPORTANT: opponents are stronger each round,
        # so re-roll AI stats for fighters that are not YOU:
        upgraded: List[Fighter] = []
        for f in fighters:
            if f.name.startswith("YOU:"):
                upgraded.append(f)
            else:
                hp, mn, mx = self._scaled_stats_for_round(self.round_index)
                hp += random.randint(-6, 10)
                mn += random.randint(-1, 1)
                mx += random.randint(-1, 2)
                mn = max(1, mn)
                mx = max(mn + 1, mx)
                upgraded.append(Fighter(f.name, hp, mn, mx, f.portrait))

        self._pair_round(upgraded)

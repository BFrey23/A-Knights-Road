# combat.py
import random
from typing import Dict, Any, List, Optional
from player import Player

LOOT_TABLES = {
    "bandit": [("Rusty Ring", 0.35), ("Leather Straps", 0.25), ("Healing Potion", 0.15), ("Small Gem", 0.10)],
    "thief":  [("Lockpick Set", 0.30), ("Dagger Hilt", 0.20), ("Healing Potion", 0.12), ("Small Gem", 0.08)],
}

def roll_loot(enemy_key: str):
    """
    Weighted loot roll.
    Returns an item name (str) or None.
    """
    table = LOOT_TABLES.get(enemy_key)
    if not table:
        return None

    total = sum(chance for _, chance in table)
    # Add "nothing" as the remaining chance so we don't always drop an item
    table_with_none = list(table)
    if total < 1.0:
        table_with_none.append((None, 1.0 - total))
        total = 1.0

    r = random.random() * total
    upto = 0.0
    for item, chance in table_with_none:
        upto += chance
        if r <= upto:
            return item
    return None


enemies = {
    "bandit": {
        "key": "bandit",
        "name": "Bandit",
        "health": 50,
        "min_damage": 5,
        "max_damage": 10,
        "portrait": "assets/enemies/bandit.png",
        "weapon_key": "short_sword",
        "weapon_skill": 3,
        "style": "brute",   # brute = blocks more
    },
    "thief": {
        "key": "thief",
        "name": "Thief",
        "health": 40,
        "min_damage": 3,
        "max_damage": 8,
        "portrait": "assets/enemies/thief.png",
        "weapon_key": "dagger",
        "weapon_skill": 2,
        "style": "agile",
    },
}

# -----------------------------
# Enemy Modifiers (Flags)
# -----------------------------

ENEMY_MODIFIERS = {
    # Example: "Drunk bandit" => lower accuracy, sometimes wild swings (high damage, low hit chance)
    "drunk": {
        "label": "Drunk",
        "enemy_accuracy_mod": -20,     # less likely to hit
        "damage_mult": 1.15,           # when it hits, it can still hurt
        "parry_power_chance": 0.0,
        "flee_threshold": 0.0,
        "flee_chance": 0.0,
        "intro": "It staggers, laughing—swinging wide and sloppy.",
    },

    # Example: "Desperate thief" => may flee at low HP
    "desperate": {
        "label": "Desperate",
        "enemy_accuracy_mod": 0,
        "damage_mult": 1.0,
        "parry_power_chance": 0.0,
        "flee_threshold": 0.25,        # tries to flee at <= 25% HP
        "flee_chance": 0.65,           # chance to flee when threshold reached
        "intro": "Its eyes dart for an escape route. It will bolt if cornered.",
    },

    # Example: "Veteran knight" => parries power attacks sometimes
    "veteran": {
        "label": "Veteran",
        "enemy_accuracy_mod": +5,      # slightly more reliable
        "damage_mult": 1.05,
        "parry_power_chance": 0.35,    # 35% chance to parry your power attack
        "flee_threshold": 0.0,
        "flee_chance": 0.0,
        "intro": "It watches your shoulders and blade—calm, trained, dangerous.",
    },
}


def _pick_random_modifier(enemy_key: str) -> list[str]:
    """
    Returns a list of modifier keys.
    We keep it simple: 0 or 1 modifier most of the time.
    """
    # You can tune these per enemy type later.
    roll = random.random()

    # 55% no modifier (keeps it from feeling gimmicky every single fight)
    if roll < 0.55:
        return []

    # 45% chance of 1 modifier
    # Slight bias: thieves are more likely to be desperate, bandits more likely drunk
    if enemy_key == "thief":
        return [random.choice(["desperate", "veteran"])]
    if enemy_key == "bandit":
        return [random.choice(["drunk", "desperate"])]

    return [random.choice(list(ENEMY_MODIFIERS.keys()))]



class CombatSession:
    """
    Button-driven combat for your Kivy UI.
    engine.py calls:
      - opening_lines()
      - step("attack"/"defend"/"run")
    """

    def __init__(self, player: Player, enemy: Dict[str, Any]):
        self.player = player
        self.enemy = dict(enemy)
        self.enemy_health = int(enemy["health"])
        self.done = False
        self.result: Optional[str] = None
    # temporary defend buff (resets after enemy turn)
        self._defend_bonus = 0

    # player damage multiplier (future-proof: buffs, gear, perks, etc.)
        self.player_damage_mult = 1.0

    # -----------------------------
    # Modifier system (flags)
    # -----------------------------
        enemy_key = self.enemy.get("key", "")
        self.modifiers: List[str] = list(self.enemy.get("modifiers") or _pick_random_modifier(enemy_key))
        self.enemy["modifiers"] = self.modifiers  # store it back onto enemy dict

    # Prevent repeating one-time behaviors
        self._enemy_tried_flee = False

    # Apply a display name like "Drunk Bandit"
        if self.modifiers:
            first = self.modifiers[0]
            label = ENEMY_MODIFIERS.get(first, {}).get("label", "").strip()
            if label:
                self.enemy["name"] = f"{label} {self.enemy.get('name', 'Enemy')}".strip()
    # Base enemy accuracy (new): makes fights less robotic
        base_acc = 80  # default enemy hit chance
        acc_mod = sum(ENEMY_MODIFIERS.get(m, {}).get("enemy_accuracy_mod", 0) for m in self.modifiers)
        self.enemy_accuracy = max(10, min(95, base_acc + acc_mod))

    # Damage multiplier from modifiers (stack-friendly if you ever add more later)
        dmg_mult = 1.0
        for m in self.modifiers:
            dmg_mult *= float(ENEMY_MODIFIERS.get(m, {}).get("damage_mult", 1.0))
        self.enemy_damage_mult = dmg_mult

# ---------------:contentReference[oaicite:5]{index=5}ill (new)
# -----------------------------
        self.enemy_weapon_key = self.enemy.get("weapon_key") or self.enemy.get("key") or "short_sword"
        base_enemy_skill = int(self.enemy.get("weapon_skill", 2))

# Modifiers can bump skill up/down a little so fights feel different.
        if "veteran" in self.modifiers:
            base_enemy_skill += 3
        if "drunk" in self.modifiers:
            base_enemy_skill -= 1

        self.enemy_weapon_skill = max(1, min(10, base_enemy_skill))

# Style influences whether misses look like blocks or dodges
        self.enemy_style = (self.enemy.get("style") or ("agile" if self.enemy.get("key") == "thief" else "brute")).lower().strip()



    def opening_lines(self) -> List[str]:
        lines = [
            f"--- Combat: {self.player.name} vs {self.enemy['name']} ---",
        "Choose an action:",
        ]

    # Show modifier hint (1 short line, not spammy)
        if self.modifiers:
            m = self.modifiers[0]
            intro = ENEMY_MODIFIERS.get(m, {}).get("intro", "")
            if intro:
                lines.insert(1, intro)

        return lines

    def _weapon_skill_key(self) -> str:
        if not self.player.weapon:
            return "short_sword"
        return self.player.weapon.get("key") or self.player.weapon["name"].lower().replace(" ", "_")

# -----------------------------
# Hit chance model (new)
# -----------------------------
    def player_hit_chance(self, attack_type: str = "attack") -> int:
        """
        Returns % chance that the player's attack lands.
        Driven by (player weapon skill - enemy weapon skill).

        Targets:
          diff +5  => ~95% (cap)
          diff  0  => ~65% (normal)
          diff -5  => ~35%
        """
        attack_type = (attack_type or "attack").lower().strip()

        skill_key = self._weapon_skill_key()
        atk_skill = int(self.player.skills.get(skill_key, 1))
        def_skill = int(getattr(self, "enemy_weapon_skill", 2))

        diff = atk_skill - def_skill

        if attack_type == "power":
            base = 50
            per_diff = 6
            floor, ceiling = 5, 85
        else:
            base = 65
            per_diff = 6
            floor, ceiling = 10, 95

        chance = base + (diff * per_diff)
        return int(max(floor, min(ceiling, chance)))

    def _miss_feedback(self, attack_type: str, weapon_name: str) -> str:
        """
        When you miss, decide whether it looks like:
        - you whiff (low defender skill)
        - they block (brute style)
        - they weave/dodge (agile style)
        """
        attack_type = (attack_type or "attack").lower().strip()
        defender_skill = int(getattr(self, "enemy_weapon_skill", 2))

    # Higher defender skill => more likely the miss is because of THEM
        reaction_chance = min(0.85, 0.15 + defender_skill * 0.08)
        if random.random() > reaction_chance:
            if attack_type == "power":
                return f"Your power swing with {weapon_name} goes wide!"
            return f"You miss with {weapon_name}!"

        style = (getattr(self, "enemy_style", "brute") or "brute").lower()
        agile_bias = 0.65 if style == "agile" else 0.35
        if random.random() < agile_bias:
            return random.choice([
                f"{self.enemy['name']} weaves aside at the last second!",
                f"{self.enemy['name']} ducks under your strike!",
                f"{self.enemy['name']} sidesteps your {weapon_name}!",
            ])
        return random.choice([
            f"{self.enemy['name']} blocks your {weapon_name}!",
            f"{self.enemy['name']} turns your blade away with a quick parry!",
            f"{self.enemy['name']} meets your strike and stops it cold!",
        ])

    ##
    def _player_attack(self, lines: List[str]) -> None:
    # --- resolve weapon stats safely ---
        if not self.player.weapon:
            weapon_name = "Fists"
            dmg_range = (4, 6)
            speed = 1
        else:
            weapon_name = self.player.weapon.get("name", "Weapon")
            dmg_val = self.player.weapon.get("damage", (10, 10))

        # Damage can be stored as (min, max) or a single int
            if isinstance(dmg_val, (tuple, list)) and len(dmg_val) == 2:
                dmg_range = (int(dmg_val[0]), int(dmg_val[1]))
            else:
                v = int(dmg_val)
                dmg_range = (v, v)

            speed = int(self.player.weapon.get("speed", 1))

    # --- skill / hit chance ---
        skill_key = self._weapon_skill_key()
        skill_level = int(self.player.skills.get(skill_key, 1))
        hit_chance = self.player_hit_chance("attack")

    # number of attacks: speed 2+ can grant a second strike if skilled
        attacks = 1
        if speed >= 2 and skill_level >= 4 and random.random() < 0.45:
            attacks = 2

        for _ in range(attacks):
            if random.randint(1, 100) <= hit_chance:
                base = random.randint(dmg_range[0], dmg_range[1])
                dmg = int((base + (skill_level // 2)) * self.player_damage_mult)
                self.enemy_health -= dmg
                lines.append(f"You strike with {weapon_name} for {dmg} damage!")
            else:
                lines.append(self._miss_feedback("attack", weapon_name))

            if self.enemy_health <= 0:
                break

        if attacks == 2 and self.enemy_health > 0:
            lines.append("Swift strike! Your skill grants a second attack.")


    def _player_power_attack(self, lines: List[str]) -> None:
        """
        Stronger hit, but less accurate.
        Also makes you 'open' so the enemy hurts more on the next hit.
        """
        if not self.player.weapon:
            lines.append("You don't have a weapon for a power attack!")
            self._player_attack(lines)
            return

        dmg_val = self.player.weapon.get("damage", (10, 10))
        if isinstance(dmg_val, (tuple, list)) and len(dmg_val) == 2:
            base_damage = random.randint(int(dmg_val[0]), int(dmg_val[1]))
        else:
            base_damage = int(dmg_val)

        weapon_name = self.player.weapon.get("name", "Weapon")

        skill_key = self._weapon_skill_key()
        skill_level = int(self.player.skills.get(skill_key, 1))

        # Lower accuracy than normal attack
        hit_chance = self.player_hit_chance("power")

        if random.randint(1, 100) <= hit_chance:
            dmg = int((base_damage + (skill_level // 2)) * 1.6 * self.player_damage_mult)

            crit = 1.6 if random.random() < 0.15 else 1.0
            dmg = int(dmg * crit)

            self.enemy_health -= dmg
            if crit > 1.0:
                lines.append(f"POWER CRIT! You smash with {weapon_name} for {dmg} damage!")
            else:
                lines.append(f"You unleash a POWER ATTACK with {weapon_name} for {dmg} damage!")
        
        else:
            lines.append(self._miss_feedback("power", weapon_name))

    # Downside: next enemy hit hurts more (temporary 'open' penalty)
        self._defend_bonus = -4
        lines.append("You overextend and leave yourself open! (Next hit hurts more)")


    def _enemy_turn(self, lines: List[str]) -> None:
        if self.enemy_health <= 0 or self.done:
            return

    # 1) Desperate enemies may flee at low HP
        if (not self._enemy_tried_flee) and ("desperate" in self.modifiers):
            threshold = float(ENEMY_MODIFIERS["desperate"].get("flee_threshold", 0.25))
            flee_chance = float(ENEMY_MODIFIERS["desperate"].get("flee_chance", 0.65))

            if self.enemy_health <= int(int(self.enemy["health"]) * threshold):
                self._enemy_tried_flee = True
                if random.random() < flee_chance:
                # We treat this as a "victory" so engine flow stays consistent.
                    self.done = True
                    self.result = "victory"
                    lines.append(f"{self.enemy['name']} panics and flees the fight!")
                    return
                else:
                    lines.append(f"{self.enemy['name']} tries to flee... but you cut off the escape!")

    # 2) Roll enemy hit chance (new)
        if random.randint(1, 100) > int(self.enemy_accuracy):
            lines.append(f"{self.enemy['name']} swings and misses!")
        # Defend bonus should still reset after their attempt
            self._defend_bonus = 0
            return

    # 3) Roll damage (with modifier multiplier)
        base = random.randint(int(self.enemy["min_damage"]), int(self.enemy["max_damage"]))
        enemy_damage = max(1, int(base * self.enemy_damage_mult))

    # apply defend bonus for one enemy turn only
        original_armor = self.player.armor_value
        self.player.armor_value += self._defend_bonus

        taken = self.player.take_damage(enemy_damage)
        lines.append(
            f"{self.enemy['name']} attacks! You take {taken} damage "
            f"({enemy_damage} reduced by {enemy_damage - taken})."
        )

    # reset armor and defend bonus after the enemy hits
        self.player.armor_value = original_armor
        self._defend_bonus = 0


    def step(self, action: str) -> Dict[str, Any]:
        """
        Returns:
          {
            "lines": [...],
            "done": bool,
            "result": "victory"/"defeat"/"escaped"/None,
            "portrait": "path/to/enemy.png" (optional)
          }
        """
        if self.done:
            return {"lines": ["Combat is already over."], "done": True, "result": self.result}

        lines: List[str] = []
        lines.append("—" * 28)
        action = (action or "").lower().strip()

        # status line every step
        lines.append(f"Enemy HP: {self.enemy_health}")
        lines.append(f"Your HP: {self.player.health}/{self.player.max_health}")


        if action == "attack":
            self._player_attack(lines)

        elif action == "power":
            self._player_power_attack(lines)


        elif action == "defend":
            self._defend_bonus = 6  # simple +6 armor for the next enemy hit
            lines.append("You brace behind your guard. (Next damage reduced)")

        elif action == "run":
            escape_chance = 0.5 + (0.3 if self.player.health < 30 else 0)
            if random.random() < escape_chance:
                self.done = True
                self.result = "escaped"
                lines.append("You escape!")
                return {
                    "lines": lines,
                    "done": True,
                    "result": self.result,
                    "portrait": self.enemy.get("portrait"),
                    "enemy_key": self.enemy.get("key"),
                }
            else:
                lines.append("Escape failed!")

        elif action == "potion":
            healed = self.player.use_healing_potion()
            if healed > 0:
                lines.append(f"You drink a Healing Potion and restore {healed} HP.")
            else:
                lines.append("You have no Healing Potions!")

        else:
            lines.append("Invalid action.")

        # check if enemy died from player attacks
        if self.enemy_health <= 0:
            self.done = True
            self.result = "victory"
            skill_key = self._weapon_skill_key()
            self.player.level_up_skill(skill_key)
            enemy_key = self.enemy.get("key")
            if enemy_key in LOOT_TABLES:
                for item, chance in LOOT_TABLES[enemy_key]:
                    if random.random() < chance:
                        self.player.inventory.append(item)
                        lines.append(f"You loot: {item}")
            lines.append(f"You vanquish the {self.enemy['name']}!")
            lines.append(f"Your skill with {skill_key.replace('_', ' ')} increases!")
            return {
                "lines": lines,
                "done": True,
                "result": self.result,
                "portrait": self.enemy.get("portrait"),
                "enemy_key": self.enemy.get("key"),
            }

        # enemy turn
        # enemy turn
        lines.append("")  # spacing for readability
        self._enemy_turn(lines)

        # If enemy ended the fight (ex: fled), return now
        if self.done and self.result:
            return {
                "lines": lines,
                "done": True,
                "result": self.result,
                "portrait": self.enemy.get("portrait"),
                "enemy_key": self.enemy.get("key"),
            }

        # check defeat
        if self.player.health <= 0:
            self.done = True
            self.result = "defeat"
            lines.append("You are defeated...")
            return {
                "lines": lines,
                "done": True,
                "result": self.result,
                "portrait": self.enemy.get("portrait"),
                "enemy_key": self.enemy.get("key"),
            }

        return {"lines": lines, "done": False, "result": None, "portrait": self.enemy.get("portrait")}


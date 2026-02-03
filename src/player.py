# player.py


_WEAPONS = {
    "short_sword": {"name": "Short Sword", "damage": (8, 12), "speed": 2},
    "long_sword": {"name": "Long Sword", "damage": (15, 20), "speed": 1},
}


class Player:
    def __init__(self, name):
        self.name = name
        self.max_health = 100
        self.health = self.max_health
        self.gold = 50
        self.armor = "Ragged Armor"
        self.armor_value = 10
        self.weapon = None
        self.inventory = []
        self.no_ads = False  # <-- needed by engine
        self.skills = {"short_sword": 1, "long_sword": 1}
        self.level = 1
        self.xp = 0
        self.quest = None  # active quest dict (or None)
                # ---- Campaign / Renown ----
        self.renown = 0
        self.birth_kingdom = None
        # track defeated leaders by kingdom name
        self.defeated_leaders = []  # list[str]
        # endgame rewards
        self.is_noble = False
        self.land_owned = False
        self.castle_level = 0  # 0..3

        self.story_flags = {
            # triggers the “village burned” story beat once
            "village_burned": False,
            "note_found": False,
            "assailant_revealed": False,

            # one-time prologue / first-kill beats
            "prologue_shown": False,
            "first_blood": False,
        }

        # Persistent castle resources used for siege gameplay
        self.castle_state = {
            "walls_level": 0,
            "walls_hp": 100,
            "walls_hp_max": 100,
            "troops": 0,
            "militia": 0,
            "food": 0,
            "scout_adv": 0,      # your advantage from hunting scouts (reduces enemy power)
            "last_tax_day": 0,   # prevents spamming taxes in one “day”
            "day": 1,            # simple time counter (increments when you take siege actions)
            "siege": {
                "active": False,
                "wave": 1,
                "completed": False,
                "morale": 100,
            }
        }

                # -----------------------------
        # New: Narrative + Reputation + Records
        # -----------------------------
        # Reputation: consequences and world reaction
        self.reputation = {
            "cowardice": 0,   # increases when you flee too often
            "honor": 0,       # future use (choices, mercy, etc.)
        }

        # Tournament record (for crowd reaction + unlocks)
        self.tournament_wins = 0
        self.tournament_losses = 0

        # Mutually exclusive reward currency (gold OR favor)
        self.favor = 0

        # Personality tags (pure narrative color; no stat changes required)
        self.personality_tags = []   # e.g., ["Honorable", "Merciful"]

        # Journal reflection (short monologue entries)
        self.journal_reflections = []  # list[str]

        # War contracts / battles
        self.war_wins = 0
        self.war_losses = 0

        # Expand story flags for irreversible outcomes
        self.story_flags.setdefault("saved_village_a", False)
        self.story_flags.setdefault("saved_village_b", False)
        self.story_flags.setdefault("spared_leader_once", False)
        self.story_flags.setdefault("permanent_scar", False)





    def set_quest(self, quest: dict) -> None:
        """Sets/overwrites the active quest."""
        if quest is not None and isinstance(quest, dict):
            # show popup once per new quest
            quest.setdefault("announced", False)
            quest.setdefault("completed", False)
        self.quest = quest

    def quest_status_lines(self) -> list[str]:
        """Human-friendly quest text to show in Status."""
        q = getattr(self, "quest", None)
        if not q:
            return ["Quest: None"]
        progress = q.get("progress", 0)
        target = q.get("target", 0)
        title = q.get("title", "Quest")
        desc = q.get("desc", "")
        rg = q.get("reward_gold", 0)
        rxp = q.get("reward_xp", 0)
        return [
            f"Quest: {title} ({progress}/{target})",
            f" - {desc}",
            f"Reward: {rg}g + {rxp} XP",
        ]

    def progress_quest(self, event_type: str, amount: int = 1) -> list[str]:
        """
        Adds progress to the active quest if event_type matches.
        Returns lines to show the player (progress + completion rewards).
        """
        q = getattr(self, "quest", None)
        if not q:
            return []

        if q.get("type") != event_type:
            return []
        
        amount = max(0, int(amount))
        if amount == 0:
            return []

        lines = []
        q["progress"] = min(q.get("target", 0), q.get("progress", 0) + amount)

    # Progress feedback (nice little dopamine hit)
        lines.append(f"Quest progress: {q.get('title','Quest')} ({q['progress']}/{q.get('target',0)})")

    # Completion check
        if q["progress"] >= q.get("target", 0) and q.get("target", 0) > 0:
            rg = int(q.get("reward_gold", 0))
            rxp = int(q.get("reward_xp", 0))

            self.add_gold(rg)
            xp_lines = self.gain_xp(rxp)

            lines.append(f"QUEST COMPLETE! You gain {rg} gold and {rxp} XP.")
            lines.extend(xp_lines)

        # Mark completed so engine can replace it
            q["completed"] = True

        return lines



    def equip_weapon(self, weapon_type: str) -> bool:
        data = _WEAPONS.get(weapon_type)
        if not data:
            print("Invalid weapon choice.")
            return False

    # Store the range; combat will roll per hit
        self.weapon = {
            "name": data["name"],
            "damage": tuple(data["damage"]),  # (min, max)
            "speed": int(data["speed"]),
            "key": weapon_type,               # stable skill key
        }

        print(f"{self.name} equips the {self.weapon['name']}.")
        return True



    def take_damage(self, raw_damage: int) -> int:
        """
        Apply armor reduction, subtract HP, return damage actually taken.

        Design rule: armor can reduce damage a lot, but you should usually take at least 1
        when you get hit (keeps combat tense and prevents "invincible" builds).
        """
        raw_damage = max(0, int(raw_damage))
        if raw_damage == 0:
            return 0

        armor = max(0, int(self.armor_value))

    # armor can reduce up to (raw_damage - 1), so you usually take at least 1
        reduction = min(armor, raw_damage - 1)
        taken = raw_damage - reduction

        self.health = max(0, int(self.health) - taken)
        return taken

    
    def add_item(self, item_name: str) -> None:
        self.inventory.append(item_name)

    def count_item(self, item_name: str) -> int:
        return sum(1 for x in self.inventory if x == item_name)

    def remove_one_item(self, item_name: str) -> bool:
        for i, x in enumerate(self.inventory):
            if x == item_name:
                self.inventory.pop(i)
                return True
        return False
    

    def use_healing_potion(self) -> int:
        """
        Uses one Healing Potion if available.
        Returns amount healed (0 if none).
        """
        if not self.remove_one_item("Healing Potion"):
            return 0
        heal = 25
        before = self.health
        self.health = min(self.max_health, self.health + heal)
        return self.health - before
    

    def add_gold(self, amount: int) -> None:
        self.gold += max(0, int(amount))


    def spend_gold(self, amount: int) -> bool:
        if self.gold >= amount:
            self.gold -= amount
            return True
        return False
    
    def gain_xp(self, amount: int) -> list[str]:
        """
        Adds XP and handles level-ups.
        Returns a list of log lines to show the player.
        """
        lines = []
        self.xp += max(0, int(amount))
    # XP curve: next level costs level*25
        while self.xp >= self.level * 25:
            self.xp -= self.level * 25
            self.level += 1

        # Reward: permanent bonus + full heal
            self.max_health += 5
            self.health = self.max_health

            lines.append(
                f"LEVEL UP! You are now level {self.level}. "
                f"Max health increased to {self.max_health}."
            )

        return lines


    def grant_no_ads(self):
        self.no_ads = True


    def level_up_skill(self, weapon_type):
        # be safe if weapon_type isn't in dict
        self.skills[weapon_type] = self.skills.get(weapon_type, 1) + 1
        print(f"Your skill with {weapon_type.replace('_', ' ')} increases to {self.skills[weapon_type]}!")

        # ----------------------------
    # Renown / Campaign Helpers
    # ----------------------------

    def renown_rank(self) -> str:
        r = int(getattr(self, "renown", 0))
        if r < 5:
            return "Peasant of the Road"
        if r < 10:
            return "Known Squire"
        if r < 20:
            return "Knight-Errant"
        if r < 35:
            return "Renowned Knight"
        if r < 50:
            return "Famed Champion"
        return "Legend of Europe"

    def add_renown(self, amount: int) -> list[str]:
        amount = int(amount)
        if amount <= 0:
            return []
        before = int(getattr(self, "renown", 0))
        self.renown = before + amount
        after = self.renown

        lines = [f"Renown +{amount}! ({before} → {after})"]
        # small “rank up” dopamine hit
        if self.renown_rank() != self._rank_from_value(before):
            lines.append(f"TITLE EARNED: {self.renown_rank()}!")
        return lines

    def _rank_from_value(self, r: int) -> str:
        r = int(r)
        if r < 5:
            return "Peasant of the Road"
        if r < 10:
            return "Known Squire"
        if r < 20:
            return "Knight-Errant"
        if r < 35:
            return "Renowned Knight"
        if r < 50:
            return "Famed Champion"
        return "Legend of Europe"

    def has_defeated_leader(self, kingdom_name: str) -> bool:
        return kingdom_name in set(self.defeated_leaders or [])

    def mark_leader_defeated(self, kingdom_name: str) -> list[str]:
        if not self.defeated_leaders:
            self.defeated_leaders = []
        if kingdom_name not in self.defeated_leaders:
            self.defeated_leaders.append(kingdom_name)
            return [f"LEADER DEFEATED: {kingdom_name} kneels before you."]
        return []

    def check_champion_of_europe(self, all_kingdoms: list[str]) -> list[str]:
        """
        Call after defeating a leader.
        If all leaders are defeated, grant endgame rewards.
        """
        defeated = set(self.defeated_leaders or [])
        if all(k in defeated for k in all_kingdoms):
            if not self.land_owned:
                self.is_noble = True
                self.land_owned = True
                return [
                    "👑 CHAMPION OF EUROPE! 👑",
                    "Your name echoes across every court and battlefield.",
                    "You are granted noble status and land in your birth kingdom.",
                    "Castle building is now unlocked.",
                ]
        return []

    def to_dict(self):
        return {
            "name": self.name,
            "health": self.health,
            "gold": self.gold,
            "armor": self.armor,
            "armor_value": self.armor_value,
            "weapon": self.weapon,
            "inventory": self.inventory,
            "skills": self.skills,
            "no_ads": self.no_ads,
            "level": self.level,
            "xp": self.xp,
            "max_health": self.max_health,
            "quest": self.quest,
            "renown": self.renown,
            "birth_kingdom": self.birth_kingdom,
            "defeated_leaders": self.defeated_leaders,
            "is_noble": self.is_noble,
            "land_owned": self.land_owned,
            "castle_level": self.castle_level,
            "story_flags": self.story_flags,
            "castle_state": self.castle_state,
                        # --- New persistent fields ---
            "reputation": self.reputation,
            "tournament_wins": self.tournament_wins,
            "tournament_losses": self.tournament_losses,
            "favor": self.favor,
            "personality_tags": self.personality_tags,
            "journal_reflections": self.journal_reflections,
            "war_wins": self.war_wins,
            "war_losses": self.war_losses,


        }


    @classmethod
    def from_dict(cls, d):
        p = cls(d.get("name", "Knight"))
        p.health = int(d.get("health", 100))
        p.gold = int(d.get("gold", 50))
        p.armor = d.get("armor", "Ragged Armor")
        p.armor_value = int(d.get("armor_value", 10))
        p.weapon = d.get("weapon", None)
        p.inventory = list(d.get("inventory", []))
        p.skills = dict(d.get("skills", {"short_sword": 1, "long_sword": 1}))
        p.no_ads = bool(d.get("no_ads", False))
        p.level = d.get("level", 1)
        p.xp = d.get("xp", 0)
        p.max_health = d.get("max_health", 100)
        p.quest = d.get("quest", None)
        p.health = min(d.get("health", p.max_health), p.max_health)
        p.renown = int(d.get("renown", 0))
        p.birth_kingdom = d.get("birth_kingdom", None)
        p.defeated_leaders = list(d.get("defeated_leaders", []))
        p.is_noble = bool(d.get("is_noble", False))
        p.land_owned = bool(d.get("land_owned", False))
        p.castle_level = int(d.get("castle_level", 0))
        # New: story + castle/siege state (safe defaults for old saves)
        p.story_flags = dict(d.get("story_flags", {
            "village_burned": False,
            "note_found": False,
            "assailant_revealed": False,
            "prologue_shown": False,
            "first_blood": False,
        }))

        p.castle_state = dict(d.get("castle_state", {}))
        if not p.castle_state:
            p.castle_state = {
                "walls_level": 0,
                "walls_hp": 100,
                "walls_hp_max": 100,
                "troops": 0,
                "militia": 0,
                "food": 0,
                "scout_adv": 0,
                "last_tax_day": 0,
                "day": 1,
                "siege": {"active": False, "wave": 1, "completed": False, "morale": 100}
            }

        # Ensure keys exist even if you load an older/partial save
        p.castle_state.setdefault("walls_level", 0)
        p.castle_state.setdefault("walls_hp", 100)
        p.castle_state.setdefault("walls_hp_max", 100)
        p.castle_state.setdefault("troops", 0)
        p.castle_state.setdefault("militia", 0)
        p.castle_state.setdefault("food", 0)
        p.castle_state.setdefault("scout_adv", 0)
        p.castle_state.setdefault("last_tax_day", 0)
        p.castle_state.setdefault("day", 1)
        p.castle_state.setdefault("siege", {"active": False, "wave": 1, "completed": False, "morale": 100})

                # --- New: safe defaults for old saves ---
        p.reputation = dict(d.get("reputation", {"cowardice": 0, "honor": 0}))
        p.tournament_wins = int(d.get("tournament_wins", 0))
        p.tournament_losses = int(d.get("tournament_losses", 0))
        p.favor = int(d.get("favor", 0))
        p.personality_tags = list(d.get("personality_tags", []))
        p.journal_reflections = list(d.get("journal_reflections", []))
        p.war_wins = int(d.get("war_wins", 0))
        p.war_losses = int(d.get("war_losses", 0))


        return p

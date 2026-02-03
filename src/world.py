# world.py
import random
from typing import Dict, Any

locations = [
    "Prague, Czech Republic",
    "Rothenburg ob der Tauber, Germany",
    "Mont Saint Michel, France",
    "San Gimignano, Italy",
    "Florence, Italy",
]

city_tournaments = {
    "Prague, Czech Republic": {"name": "Bohemian Grand Melee", "difficulty": 1.0, "reward": 100},
    "Rothenburg ob der Tauber, Germany": {"name": "Bavarian Clash", "difficulty": 1.2, "reward": 120},
    "Mont Saint Michel, France": {"name": "Norman Joust Fest", "difficulty": 1.1, "reward": 110},
    "San Gimignano, Italy": {"name": "Tuscan Blade Tourney", "difficulty": 1.3, "reward": 130},
    "Florence, Italy": {"name": "Renaissance Melee", "difficulty": 1.4, "reward": 140},
}

def start_travel_event(player, dest: str) -> Dict[str, Any]:
    """
    Returns a dict describing what happens on travel.
    Engine/UI decides how to present it (text, combat, etc).
    """
    roll = random.random()
    if roll >= 0.4:
        return {"type": "none"}

    event = random.choice(["bandit_attack", "thief_ambush"])
    if event == "bandit_attack":
        return {"type": "combat", "enemy": "bandit", "intro": "Bandits burst from the treeline!"}
    if event == "thief_ambush":
        return {"type": "combat", "enemy": "thief", "intro": "A thief darts from an alley with a dagger!"}

    return {"type": "none"}

# ----------------------------
# Kingdoms / Campaign Content
# ----------------------------

# Map each location to a "birth kingdom" / campaign kingdom
CITY_TO_KINGDOM = {
    "Prague, Czech Republic": "Kingdom of Bohemia",
    "Rothenburg ob der Tauber, Germany": "Holy Roman Empire (Bavaria)",
    "Mont Saint Michel, France": "Kingdom of France (Normandy)",
    "San Gimignano, Italy": "Italian City-States (Tuscany)",
    "Florence, Italy": "Republic of Florence",
}

# One leader per kingdom (easy to expand later)
KINGDOM_LEADERS = {
    "Kingdom of Bohemia": {
        "leader_name": "Lord Zdeněk the Iron",
        "home_city": "Prague, Czech Republic",
        "required_renown": 5,
        "portrait": "assets/enemies/leader.png",
    },
    "Holy Roman Empire (Bavaria)": {
        "leader_name": "Duke Konrad of the Black Banner",
        "home_city": "Rothenburg ob der Tauber, Germany",
        "required_renown": 10,
        "portrait": "assets/enemies/leader.png",
    },
    "Kingdom of France (Normandy)": {
        "leader_name": "Marshal Étienne the Storm",
        "home_city": "Mont Saint Michel, France",
        "required_renown": 15,
        "portrait": "assets/enemies/leader.png",
    },
    "Italian City-States (Tuscany)": {
        "leader_name": "Condottiero Marcello the Red",
        "home_city": "San Gimignano, Italy",
        "required_renown": 20,
        "portrait": "assets/enemies/leader.png",
    },
    "Republic of Florence": {
        "leader_name": "Captain Lorenzo of the Lily Guard",
        "home_city": "Florence, Italy",
        "required_renown": 25,
        "portrait": "assets/enemies/leader.png",
    },
}

def get_kingdom_for_city(city: str) -> str:
    return CITY_TO_KINGDOM.get(city, "Unknown Kingdom")

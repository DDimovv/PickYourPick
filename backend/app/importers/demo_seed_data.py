from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.hero_model import Hero
from app.models.item_model import Item


DEMO_HEROES = [
    {"name": "anti-mage", "opendota_hero_id": 1, "primary_attribute": "agi", "attack_type": "melee", "roles": "carry,escape,nuker"},
    {"name": "axe", "opendota_hero_id": 2, "primary_attribute": "str", "attack_type": "melee", "roles": "initiator,durable,disabler"},
    {"name": "bane", "opendota_hero_id": 3, "primary_attribute": "all", "attack_type": "ranged", "roles": "support,disabler,nuker"},
    {"name": "bloodseeker", "opendota_hero_id": 4, "primary_attribute": "agi", "attack_type": "melee", "roles": "carry,disabler,nuker"},
    {"name": "crystal maiden", "opendota_hero_id": 5, "primary_attribute": "int", "attack_type": "ranged", "roles": "support,disabler,nuker"},
    {"name": "drow ranger", "opendota_hero_id": 6, "primary_attribute": "agi", "attack_type": "ranged", "roles": "carry,disabler,pusher"},
    {"name": "earthshaker", "opendota_hero_id": 7, "primary_attribute": "str", "attack_type": "melee", "roles": "support,initiator,disabler"},
    {"name": "juggernaut", "opendota_hero_id": 8, "primary_attribute": "agi", "attack_type": "melee", "roles": "carry,pusher,escape"},
    {"name": "mirana", "opendota_hero_id": 9, "primary_attribute": "all", "attack_type": "ranged", "roles": "carry,support,escape"},
    {"name": "morphling", "opendota_hero_id": 10, "primary_attribute": "agi", "attack_type": "ranged", "roles": "carry,escape,durable"},
    {"name": "shadow fiend", "opendota_hero_id": 11, "primary_attribute": "agi", "attack_type": "ranged", "roles": "carry,nuker"},
    {"name": "phantom lancer", "opendota_hero_id": 12, "primary_attribute": "agi", "attack_type": "melee", "roles": "carry,escape,pusher"},
    {"name": "puck", "opendota_hero_id": 13, "primary_attribute": "int", "attack_type": "ranged", "roles": "initiator,disabler,escape"},
    {"name": "pudge", "opendota_hero_id": 14, "primary_attribute": "str", "attack_type": "melee", "roles": "disabler,initiator,durable"},
    {"name": "razor", "opendota_hero_id": 15, "primary_attribute": "agi", "attack_type": "ranged", "roles": "carry,durable,nuker"},
    {"name": "sand king", "opendota_hero_id": 16, "primary_attribute": "str", "attack_type": "melee", "roles": "initiator,disabler,nuker"},
    {"name": "storm spirit", "opendota_hero_id": 17, "primary_attribute": "int", "attack_type": "ranged", "roles": "carry,escape,nuker"},
    {"name": "sven", "opendota_hero_id": 18, "primary_attribute": "str", "attack_type": "melee", "roles": "carry,disabler,durable"},
    {"name": "tiny", "opendota_hero_id": 19, "primary_attribute": "str", "attack_type": "melee", "roles": "carry,nuker,pusher"},
    {"name": "vengeful spirit", "opendota_hero_id": 20, "primary_attribute": "agi", "attack_type": "ranged", "roles": "support,initiator,disabler"},
    {"name": "windranger", "opendota_hero_id": 21, "primary_attribute": "all", "attack_type": "ranged", "roles": "carry,support,disabler"},
    {"name": "zeus", "opendota_hero_id": 22, "primary_attribute": "int", "attack_type": "ranged", "roles": "nuker"},
    {"name": "lina", "opendota_hero_id": 25, "primary_attribute": "int", "attack_type": "ranged", "roles": "support,carry,nuker"},
    {"name": "lion", "opendota_hero_id": 26, "primary_attribute": "int", "attack_type": "ranged", "roles": "support,disabler,nuker"},
    {"name": "lich", "opendota_hero_id": 31, "primary_attribute": "int", "attack_type": "ranged", "roles": "support,nuker"},
    {"name": "sniper", "opendota_hero_id": 35, "primary_attribute": "agi", "attack_type": "ranged", "roles": "carry,nuker"},
    {"name": "faceless void", "opendota_hero_id": 41, "primary_attribute": "agi", "attack_type": "melee", "roles": "carry,initiator,escape"},
    {"name": "phantom assassin", "opendota_hero_id": 44, "primary_attribute": "agi", "attack_type": "melee", "roles": "carry,escape"},
    {"name": "nature's prophet", "opendota_hero_id": 53, "primary_attribute": "int", "attack_type": "ranged", "roles": "carry,pusher,escape"},
    {"name": "rubick", "opendota_hero_id": 86, "primary_attribute": "int", "attack_type": "ranged", "roles": "support,disabler,nuker"},
    {"name": "skywrath mage", "opendota_hero_id": 101, "primary_attribute": "int", "attack_type": "ranged", "roles": "support,nuker,disabler"},
    {"name": "legion commander", "opendota_hero_id": 104, "primary_attribute": "str", "attack_type": "melee", "roles": "carry,disabler,initiator"},
    {"name": "ember spirit", "opendota_hero_id": 106, "primary_attribute": "agi", "attack_type": "melee", "roles": "carry,escape,nuker"},
    {"name": "winter wyvern", "opendota_hero_id": 112, "primary_attribute": "all", "attack_type": "ranged", "roles": "support,disabler,nuker"},
    {"name": "monkey king", "opendota_hero_id": 114, "primary_attribute": "agi", "attack_type": "melee", "roles": "carry,escape,disabler"},
    {"name": "dark willow", "opendota_hero_id": 119, "primary_attribute": "all", "attack_type": "ranged", "roles": "support,nuker,disabler"},
    {"name": "pangolier", "opendota_hero_id": 120, "primary_attribute": "all", "attack_type": "melee", "roles": "carry,nuker,disabler"},
    {"name": "void spirit", "opendota_hero_id": 126, "primary_attribute": "all", "attack_type": "melee", "roles": "carry,escape,nuker"},
    {"name": "snapfire", "opendota_hero_id": 128, "primary_attribute": "all", "attack_type": "ranged", "roles": "support,nuker,disabler"},
    {"name": "mars", "opendota_hero_id": 129, "primary_attribute": "str", "attack_type": "melee", "roles": "carry,initiator,disabler"},
    {"name": "dawnbreaker", "opendota_hero_id": 135, "primary_attribute": "str", "attack_type": "melee", "roles": "carry,durable"},
    {"name": "marci", "opendota_hero_id": 136, "primary_attribute": "all", "attack_type": "melee", "roles": "support,carry,initiator"},
    {"name": "primal beast", "opendota_hero_id": 137, "primary_attribute": "str", "attack_type": "melee", "roles": "initiator,durable,disabler"},
]

DEMO_ITEMS = [
    {"name": "blink dagger", "opendota_item_id": 1, "category": "initiation", "cost": 2250},
    {"name": "boots of speed", "opendota_item_id": 29, "category": "movement", "cost": 500},
    {"name": "magic wand", "opendota_item_id": 36, "category": "early", "cost": 450},
    {"name": "phase boots", "opendota_item_id": 50, "category": "movement", "cost": 1500},
    {"name": "power treads", "opendota_item_id": 63, "category": "movement", "cost": 1400},
    {"name": "scythe of vyse", "opendota_item_id": 96, "category": "disable", "cost": 5200},
    {"name": "force staff", "opendota_item_id": 102, "category": "utility", "cost": 2200},
    {"name": "aghanim's scepter", "opendota_item_id": 108, "category": "upgrade", "cost": 4200},
    {"name": "black king bar", "opendota_item_id": 116, "category": "defense", "cost": 4050},
    {"name": "butterfly", "opendota_item_id": 139, "category": "damage", "cost": 5450},
    {"name": "satanic", "opendota_item_id": 156, "category": "survivability", "cost": 5050},
    {"name": "maelstrom", "opendota_item_id": 166, "category": "damage", "cost": 2950},
    {"name": "dragon lance", "opendota_item_id": 236, "category": "stat", "cost": 1900},
    {"name": "wind lace", "opendota_item_id": 244, "category": "movement", "cost": 250},
]


def seed_demo_metadata(postgres_db: Session) -> tuple[int, int]:
    existing_hero_names = set(postgres_db.scalars(select(Hero.name)).all())
    existing_item_names = set(postgres_db.scalars(select(Item.name)).all())

    hero_count = 0
    item_count = 0

    for hero_data in DEMO_HEROES:
        if hero_data["name"] in existing_hero_names:
            continue

        postgres_db.add(Hero(**hero_data))
        existing_hero_names.add(hero_data["name"])
        hero_count += 1

    for item_data in DEMO_ITEMS:
        if item_data["name"] in existing_item_names:
            continue

        postgres_db.add(Item(**item_data))
        existing_item_names.add(item_data["name"])
        item_count += 1

    postgres_db.commit()

    return hero_count, item_count

"""ViiBeeZ: the trading cards of WiSP's favorite creators and the server's lore.

Nothing here touches Discord or the database. Each card's picture is
ASSETS/viibeez/<key>.jpg. A pack is CARDS_PER_PACK cards, each one rare with
CARD_RARE_CHANCE (or ultra rare with CARD_ULTRA_CHANCE), so doubles happen and
are what members trade. Rare cards are the lore characters and the few special
people Myra picked; ultra rares are mashups of two members, so no one person
outranks another; every other member card is the same as every other (Myra,
Dec 15 and Dec 22).
"""

import random
from dataclasses import dataclass
from typing import Final

from wisp.rules import CARD_RARE_CHANCE, CARD_ULTRA_CHANCE, CARDS_PER_PACK


@dataclass(frozen=True)
class ViiBee:
    """One card: its key (and picture's name), its name and its rarity.

    An ultra rare is not also `rare`: the two tiers are pulled separately.
    """

    key: str
    name: str
    rare: bool = False
    ultra: bool = False


VIIBEEZ: Final = (
    ViiBee("seven_star", "7Star"),
    ViiBee("immojunkie", "1MMOJUNKIE"),
    ViiBee("a_cat", "A_Cat"),
    ViiBee("ai_shamrock", "AI Shamrock"),
    ViiBee("airadio", "AIRadio"),
    ViiBee("alessandro", "Alessandro"),
    ViiBee("alfira", "Alfira"),
    ViiBee("alix", "Alix"),
    ViiBee("amber_ivey", "Amber Ivey", rare=True),
    ViiBee("anarchy_alive", "Anarchy Alive"),
    ViiBee("angel", "Angel"),
    ViiBee("animalmonk", "Animalmonk"),
    ViiBee("aosh", "Aosh"),
    ViiBee("ayxo", "Ayxo"),
    ViiBee("azurwarden", "Azurwarden"),
    ViiBee("axes", "Axes"),
    ViiBee("b_freeze", "B_Freeze"),
    ViiBee("baby_wisp", "Baby WiSP"),
    ViiBee("bell_god", "Bell God"),
    ViiBee("bitty", "Bitty"),
    ViiBee("blue_hermit", "Blue Hermit"),
    ViiBee("br33zy", "BR33ZY"),
    ViiBee("buckley_bunny", "Buckley Bunny"),
    ViiBee("caesar_hagpic_ii", "Caesar Hagpic II"),
    ViiBee("cashmoney", "Cashmoney"),
    ViiBee("chaos_fairy", "Chaos Fairy"),
    ViiBee("cinematic_queen", "Cinematic Queen"),
    ViiBee("cheese_vixen", "Cheese Vixen", rare=True),
    ViiBee("child_wisp", "Child WiSP"),
    ViiBee("cobra", "Cobra"),
    ViiBee("cobras_pup", "Angela", rare=True),
    ViiBee("debaphem", "Debaphemet"),
    ViiBee("dim_candles", "Dim Candles"),
    ViiBee("eme", "Eme"),
    ViiBee("evil_stink_monster", "Evil Stink Monster", rare=True),
    ViiBee("eclonix", "Eclonix"),
    ViiBee("exidious", "Exidious"),
    ViiBee("fake_pop", "Fake Pop"),
    ViiBee("foggy_x", "Foggy X"),
    ViiBee("fiona_milele", "Cherish Milele", rare=True),
    ViiBee("foggy_cat", "Foggy Cat", ultra=True),
    ViiBee("frank", "Frank", rare=True),
    ViiBee("fuzzy_blue_crusader", "Fuzzy Blue Crusader"),
    ViiBee("gabriel", "Gabriel"),
    ViiBee("ghostmkc", "GhostMKC"),
    ViiBee("green_bell_god", "Green Bell God"),
    ViiBee("hakukishin", "Hakukishin"),
    ViiBee("hee", "Hee", rare=True),
    ViiBee("hepcat", "Hepcat"),
    ViiBee("herbie", "Herbie the Hollerbot", rare=True),
    ViiBee("hillbilly_dj", "Hillbilly DJ"),
    ViiBee("hungry_puppy", "Hungry Puppy"),
    ViiBee("hybrider", "Hybrider"),
    ViiBee("joro", "Joro"),
    ViiBee("kaleidos", "Kaleidos"),
    ViiBee("kamekairos", "Kamekairos"),
    ViiBee("kiki", "Kiki"),
    ViiBee("lang", "Lang"),
    ViiBee("lemon", "Lemon", rare=True),
    ViiBee("lightjourner", "Lightjourner"),
    ViiBee("likes_d_ninjas", "Likes D Ninjas"),
    ViiBee("lili", "Lili", rare=True),
    ViiBee("lilfoggyx", "LilFoggyX", rare=True),
    ViiBee("llama_brain", "Llama Brain", rare=True),
    ViiBee("mace", "Mace"),
    ViiBee("mara", "Mara"),
    ViiBee("margy", "Margy"),
    ViiBee("maris", "Maris"),
    ViiBee("meltonian_physics", "Meltonian Physics"),
    ViiBee("midnight_raven", "Midnight Raven"),
    ViiBee("min", "Nuvia"),
    ViiBee("mini_draco", "Mini Draco"),
    ViiBee("mr_somes", "Mr. Somes"),
    ViiBee("nami", "Nami"),
    ViiBee("neutronstarlord", "NeutronStarLord"),
    ViiBee("nexus", "Nexus"),
    ViiBee("nix", "Nix"),
    ViiBee("nostaw777", "Nostaw777"),
    ViiBee("ode", "Ode", rare=True),
    ViiBee("og_cobra", "OG Cobra"),
    ViiBee("old_fogey_wisp", "Old Fogey WiSP"),
    ViiBee("pegasus", "Pegasus", ultra=True),
    ViiBee("pickle", "Pickle"),
    ViiBee("princethegoat", "PrinceTheGoat"),
    ViiBee("puffins", "Puffins"),
    ViiBee("rae", "Rae"),
    ViiBee("rarg", "R.A.R.G."),
    ViiBee("regtable", "Regtable the Vegetable"),
    ViiBee("rhinger", "Rhinger"),
    ViiBee("rianne", "Rianne"),
    ViiBee("riot_angels", "Riot Angels"),
    ViiBee("rockstar_wisp", "Rockstar WiSP"),
    ViiBee("rose_hex", "Rose Hex"),
    ViiBee("salina", "Salina"),
    ViiBee("salsizzle", "Salsizzle"),
    ViiBee("samsuelle", "Samsuelle"),
    ViiBee("shaine", "Shaine"),
    ViiBee("shannon_converse", "Shannon Converse"),
    ViiBee("spock", "Spock"),
    ViiBee("stara", "Stara"),
    ViiBee("super_stara_lang", "Super Stara & Super Lang", ultra=True),
    ViiBee("surj", "Surj"),
    ViiBee("sydney", "Sydney Lancaster", rare=True),
    ViiBee("tal_maru", "Tal Maru"),
    ViiBee("teen_wisp", "Teen WiSP"),
    ViiBee("tomie", "Tomie"),
    ViiBee("toot", "Toot", rare=True),
    ViiBee("twisted_lokikai", "Twisted Lokikai"),
    ViiBee("tyrayxo", "Tyrayxo", ultra=True),
    ViiBee("tyro", "Tyro"),
    ViiBee("vextharr", "Vextharr"),
    ViiBee("vibe_bee", "Vibe Bee"),
    ViiBee("voodoogod", "VoodooGodOne"),
    ViiBee("void_kitsune", "Void Kitsune"),
    ViiBee("weirdo", "Weirdo", rare=True),
    ViiBee("wisp", "WiSP"),
    ViiBee("wispenator", "WiSPENATOR", rare=True),
    ViiBee("xeno_dex", "Xeno / Dex"),
    ViiBee("xirbaf", "Xirbaf", rare=True),
    ViiBee("yellow_bell_god", "Yellow Bell God"),
    ViiBee("yukihana", "Yukihana"),
    ViiBee("zorgon", "Zorgon", rare=True),
)
VIIBEE_BY_KEY: Final = {card.key: card for card in VIIBEEZ}
ULTRAS: Final = tuple(card for card in VIIBEEZ if card.ultra)
RARES: Final = tuple(card for card in VIIBEEZ if card.rare)
COMMONS: Final = tuple(card for card in VIIBEEZ if not card.rare and not card.ultra)


def pull(rng: random.Random, count: int = CARDS_PER_PACK) -> list[ViiBee]:
    """`count` cards for a pack; doubles happen.

    Each card is ultra rare with CARD_ULTRA_CHANCE, else rare with
    CARD_RARE_CHANCE, else common.
    """
    return [_one(rng) for _ in range(count)]


def _one(rng: random.Random) -> ViiBee:
    roll = rng.random()
    if roll < CARD_ULTRA_CHANCE:
        return rng.choice(ULTRAS)
    if roll < CARD_ULTRA_CHANCE + CARD_RARE_CHANCE:
        return rng.choice(RARES)
    return rng.choice(COMMONS)


def starter(rng: random.Random) -> ViiBee:
    """The free first card WiSP hands a member: always a common one."""
    return rng.choice(COMMONS)

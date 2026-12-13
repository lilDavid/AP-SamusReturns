from dataclasses import dataclass

from Options import (
    Choice,
    DeathLink,
    DefaultOnToggle,
    OptionGroup,
    PerGameCommonOptions,
    Range,
    StartInventoryPool,
    Toggle,
)


# Game options
class MetroidDnaAvailable(Range):
    """Amount of Metroid DNA in the item pool"""

    display_name = "Metroid DNA Available"
    range_start = 0
    range_end = 39
    default = 10


class MetroidDnaRequired(Range):
    """Amount of Metroid DNA required to fight the final boss"""

    display_name = "Metroid DNA Required"
    range_start = 0
    range_end = 39
    default = 10


class Hints(DefaultOnToggle):
    """Makes DNA statues give hints about your items and locations"""


# Item pool
class LocalDna(Range):
    """Minimum percentage of Metroid DNA that will be in your game"""

    display_name = "Local Metroid DNA"
    range_start = 0
    range_end = 100
    default = 0


class ProgressiveBeams(Toggle):
    """
    Replace the Wave Beam, Spazer Beam, and Plasma Beam with Progressive Beam items.
    """


class ProgressiveSuits(Toggle):
    """
    Replace the Varia Suit and Gravity Suit with Progressive Suit items.
    """


class ReserveTankShuffle(Toggle):
    """
    Include the Energy, Missile, and Aeion Reserve Tanks in the item pool.
    """

    display_name = "Shuffle Reserve Tanks"


class ScanPulseStart(DefaultOnToggle):
    """Start with Scan Pulse."""

    display_name = "Starting Scan Pulse"


# Logic
class LogicTrick(Choice):
    option_disable = 0
    default = option_disable


class CombatLogic(Choice):
    """
    When enabled, logic includes energy tanks as requirements for combat throughout the game.
    """

    display_name = "Combat Logic"
    option_normal = 1
    option_minimal = 2  # Ammo logic only
    option_no_logic = 3
    default = option_normal


class WallJump(LogicTrick):
    """
    Jump off of walls in midair.

    Disable: Wall jumping will not be required by logic
    Simple: Logic can expect wall jumping to high ledges and up shafts
    Intermediate: Logic can expect wall jumping into tight spaces
    """

    display_name = "Wall Jump"
    option_simple = 1
    option_intermediate = 2


class SuperJump(LogicTrick):
    """
    Double tap B when jumping up from the ground to gain extra height.

    Beginner: Simple jumps to get more height jumping straight up
    Easy: Start to tilt the stick on the second B press for a higher spin jump
    Medium: Tighter jumps that may also require morph extends
    """

    display_name = "Super Jump"
    option_beginner = 1
    option_easy = 2
    option_medium = 3


class MorphExtend(LogicTrick):
    """
    Midair morph and unmorph to extend your Power Grip range.

    Easy: Grab ledges that are just out of reach with other movement options
    Medium: Tighter extends including ones chained out of things like super jumps
    """

    display_name = "Morph Extend"
    option_easy = 1
    option_medium = 2


class IBJ(LogicTrick):
    """
    Fly by bomb jumping in midair.

    Disable: Bomb jumping in midair will not be required by logic
    Double: Bomb jump in midair once, usually unmorphing in midair to grab ledges
    Vertical: Infinite bomb jump straight up to gain great height
    Diagonal: IBJ off the sides of bombs to fly at angles
    """

    display_name = "Infinite Bomb Jump"
    option_double = 1
    option_vertical = 2
    option_diagonal = 3


class DamageBoost(LogicTrick):
    """
    Taking damage and knockback to gain distance, or otherwise deliberately as part of navigation.

    Static: Boost off of spikes and stationary enemies like blobthrowers
    """

    display_name = "Damage Boost"
    option_static = 1


class PreciseAim(LogicTrick):
    """
    Tricks that require aiming at small, offscreen, or moving targets.
    """

    display_name = "Precise Aiming"
    option_easy = 1
    option_medium = 2


class Knowledge(LogicTrick):
    """
    Tricks that require knowledge of how the game works or offscreen portions of the map.
    """

    display_name = "Knowledge"
    option_simple = 1


class Movement(LogicTrick):
    """
    Miscellaneous movement tricks not encompassed by other logic options.
    """

    display_name = "Movement"
    option_simple = 1
    option_intermediate = 2


class DamageRuns(LogicTrick):
    """
    Running through hazards like thorns, fleech swarms, and purple liquid.
    Heated rooms and lava dives are not included in this trick.

    Generous: Expects 2x energy
    Normal: Expects 1.5x energy
    Strict: Expects 1x energy
    No Logic: Energy is not considered
    """

    display_name = "Damage Runs"
    option_generous = 1
    option_normal = 2
    option_strict = 3
    option_no_logic = 4

    MULTIPLIERS = (2.0, 1.5, 1.0, 0.0)


# World
class ReverseArea8(Toggle):
    """
    Remove the wall from the Hatchling Room going to Queen Arena, allowing you to fight the Queen
    Metroid from behind and navigate Area 8 backwards.
    """

    display_name = "Reverse Area 8"


# Game Patches
class TanksRefillAmmo(Toggle):
    """
    Makes collecting a tank refill its ammo to full capacity. In vanilla, only Energy and Aeion get
    refilled to maximum capacity.
    """

    display_name = "Tanks Refill Ammo"


# Cosmetics
class RoomNames(DefaultOnToggle):
    """
    Display the names of rooms at the bottom of the touch screen map
    """

    display_name = "Display Room Names"


class FusionSuit(Toggle):
    """
    Change Samus's suit to the Fusion suit
    """

    display_name = "Fusion Suit"


class PickupModels(Choice):
    """
    How to display pickups.

    Full: Pickups for other Metroid games appear as the matching item
    Native: Pickups for other Metroid: Samus Returns players appear as themselves
    Local: Pickups for other players appear as AP items; pickups for yourself appear as usual
    Hidden: All pickups (including your own!) look the same
    """

    display_name = "Pickup Models"
    option_full = 0
    option_native = 1
    option_local = 2
    option_hidden = 3
    default = option_full


class ApItemModels(Choice):
    """
    How to display external "AP Items."

    Progression: Progression items are RDV logos, and non-progression items look like Nothing items
    Generic: All AP items are RDV logos
    """

    display_name = "AP Item Models"
    option_progression = 1
    option_generic = 2
    default = option_progression


msr_option_groups = [
    OptionGroup(
        "Item Pool",
        [
            LocalDna,
            ProgressiveBeams,
            ProgressiveSuits,
            ReserveTankShuffle,
            ScanPulseStart,
        ],
    ),
    OptionGroup(
        "World",
        [
            ReverseArea8,
        ],
    ),
    OptionGroup(
        "Logic",
        [
            CombatLogic,
            Knowledge,
            PreciseAim,
            WallJump,
            SuperJump,
            IBJ,
            MorphExtend,
            DamageBoost,
            DamageRuns,
            Movement,
        ],
    ),
    OptionGroup(
        "Game Patches",
        [
            TanksRefillAmmo,
        ],
    ),
    OptionGroup(
        "Cosmetic",
        [
            RoomNames,
            FusionSuit,
            PickupModels,
            ApItemModels,
        ],
    ),
]


@dataclass
class SamusReturnsOptions(PerGameCommonOptions):
    # Game options
    dna_available: MetroidDnaAvailable
    dna_required: MetroidDnaRequired
    hints: Hints
    death_link: DeathLink

    # Item pool
    local_dna: LocalDna
    progressive_beams: ProgressiveBeams
    progressive_suits: ProgressiveSuits
    shuffle_reserve_tanks: ReserveTankShuffle
    starting_scan_pulse: ScanPulseStart

    # World
    reverse_area_8: ReverseArea8

    # Logic
    combat_logic: CombatLogic
    knowledge: Knowledge
    precise_aim: PreciseAim
    wall_jump: WallJump
    super_jump: SuperJump
    infinite_bomb_jump: IBJ
    morph_extends: MorphExtend
    damage_boost: DamageBoost
    damage_runs: DamageRuns
    movement: Movement

    # Game Patches
    tanks_refill_ammo: TanksRefillAmmo

    # Cosmetic
    display_room_names: RoomNames
    fusion_suit: FusionSuit
    pickup_models: PickupModels
    ap_item_models: ApItemModels

    # Item & location options
    start_inventory_from_pool: StartInventoryPool

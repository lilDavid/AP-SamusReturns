from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from BaseClasses import CollectionState
from NetUtils import JSONMessagePart
from rule_builder.options import OptionFilter
from rule_builder.rules import And, False_, Has, HasAll, HasAny, HasGroupUnique, Or, Rule, True_, WrapperRule
from typing_extensions import override

from ..data import GAME_NAME
from ..data.region_data import Door
from ..data.room_names import RoomName
from ..items import BASE_ENERGY, DAMAGE_REDUCTION, ItemName
from ..options import (
    IBJ,
    DamageBoost,
    DamageRuns,
    Knowledge,
    LogicTrick,
    MorphExtend,
    Movement,
    PreciseAim,
    SuperJump,
    WallJump,
)

if TYPE_CHECKING:
    from .. import SamusReturnsWorld

# TODO: Separate out midair morph tricks
# TODO: Separate vertical and diagonal IBJ tricks (so complex verticals and double diags are different)


@dataclass
class Skippable(WrapperRule["SamusReturnsWorld"], game=GAME_NAME):
    @override
    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        inner = self.child.resolve(world)
        if inner.always_true or not world.is_universal_tracker():
            return inner
        return self.Resolved(inner, Has(world.glitches_item_name).resolve(world), player=world.player)

    class Resolved(WrapperRule.Resolved):
        sequence_break: Rule.Resolved

        @override
        def _evaluate(self, state: CollectionState) -> bool:
            return self.child(state) or self.sequence_break(state)


@dataclass
class HasDna(Rule["SamusReturnsWorld"], game=GAME_NAME):
    @override
    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        return Has(ItemName.MetroidDna, world.options.dna_required.value).resolve(world)


@dataclass
class TrickWrapper(WrapperRule["SamusReturnsWorld"], game=GAME_NAME):
    trick: type[LogicTrick]
    difficulty: int

    @override
    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        return self.Resolved(
            self.child.resolve(world),
            self.trick.display_name,  # pyright: ignore[reportAttributeAccessIssue]
            self.trick.get_option_name(self.difficulty),
            player=world.player,
        )

    class Resolved(WrapperRule.Resolved):
        trick: str
        difficulty: str

        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            return [
                {"type": "text", "text": f"{self.trick} ("},
                {"type": "color", "color": "green" if state and self(state) else "salmon", "text": self.difficulty},
                {"type": "text", "text": ")"},
            ]

        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            return str(self)

        @override
        def __str__(self) -> str:
            return f"{self.trick} ({self.difficulty})"


@dataclass
class Trick(Rule["SamusReturnsWorld"], game=GAME_NAME):
    trick: type[LogicTrick]
    difficulty: int

    @override
    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        normal_rule = True_(options=[OptionFilter(self.trick, self.difficulty, "ge")])
        if not world.is_universal_tracker():
            return normal_rule.resolve(world)

        from ..settings import TrackerTrickLogic

        if world.settings.universal_tracker_settings.sequence_break_tricks == TrackerTrickLogic.NONE:
            return TrickWrapper(True_(), self.trick, self.difficulty, options=normal_rule.options).resolve(world)

        ut_rule = TrickWrapper(normal_rule | Has(world.glitches_item_name), self.trick, self.difficulty)
        if world.settings.universal_tracker_settings.sequence_break_tricks == TrackerTrickLogic.NEXT_LEVEL:
            ut_rule.options = [OptionFilter(self.trick, self.difficulty - 1, "ge")]
        return ut_rule.resolve(world)


def can_damage_boost(damage_boost: int):
    return Trick(DamageBoost, damage_boost)


def can_precise_aim(precise_aim: int):
    return Trick(PreciseAim, precise_aim)


def has_knowledge(knowledge: int):
    return Trick(Knowledge, knowledge)


def can_movement(movement: int):
    return Trick(Movement, movement)


def can_wall_jump(wall_jump: int):
    return Trick(WallJump, wall_jump)


def can_super_jump(super_jump: int):
    return Trick(SuperJump, super_jump)


def can_morph_extend(morph_extend: int):
    return Trick(MorphExtend, morph_extend)


can_super_jump_morph_extend = can_super_jump(SuperJump.option_medium) & can_morph_extend(MorphExtend.option_medium)

can_bomb = HasAll(ItemName.MorphBall, ItemName.Bomb)
can_power_bomb = HasAll(ItemName.MorphBall, ItemName.PowerBomb)
can_bomb_block = can_bomb | can_power_bomb


def can_ibj(ibj: int):
    return Trick(IBJ, ibj) & can_bomb


can_beam_burst = Has(ItemName.BeamBurst) & HasAny(ItemName.WaveBeam, ItemName.SpazerBeam, ItemName.PlasmaBeam)

can_beam_block_through_tunnel = Or(Has(ItemName.WaveBeam), can_bomb_block, can_precise_aim(PreciseAim.option_easy))
can_beam_block_through_fan_tunnel = Or(Has(ItemName.WaveBeam), can_power_bomb, can_precise_aim(PreciseAim.option_easy))

can_spider = HasAll(ItemName.MorphBall, ItemName.SpiderBall)
can_spider_boost = HasAll(ItemName.MorphBall, ItemName.SpiderBall, ItemName.PowerBomb)
can_spider_boost_underwater = And(can_spider_boost, has_knowledge(Knowledge.option_simple) | Has(ItemName.GravitySuit))
can_spider_boost_through_pitfalls = has_knowledge(Knowledge.option_simple) & can_spider_boost
can_cross_pitfall_bridge = Or(Has(ItemName.PhaseDrift), can_spider_boost_through_pitfalls)

can_fly_vertical = Or(Has(ItemName.SpaceJump), can_spider_boost, can_ibj(IBJ.option_vertical))
can_fly_vertical_underwater = Or(Has(ItemName.GravitySuit) & can_fly_vertical, can_spider_boost_underwater)
can_fly = Or(Has(ItemName.SpaceJump), can_ibj(IBJ.option_diagonal))
can_climb_wall = can_spider | can_fly_vertical
can_climb_wall_underwater = Or(can_spider, Has(ItemName.GravitySuit) & can_fly_vertical)

# High Jump Boots-ish height
can_high_jump_no_grip = Or(Has(ItemName.HighJumpBoots), can_ibj(IBJ.option_double), can_fly_vertical)
can_high_jump = can_high_jump_no_grip | can_super_jump_morph_extend
can_high_ledge = can_spider | can_high_jump
can_high_underwater_ledge = Or(Has(ItemName.GravitySuit) & can_high_jump, can_spider)

# Super jumps alone fall just short of other methods
can_almost_high_jump = can_high_jump_no_grip | can_super_jump(SuperJump.option_beginner)
can_almost_high_ledge = can_almost_high_jump | can_spider
can_almost_high_jump_gap = can_high_jump_no_grip | can_super_jump(SuperJump.option_easy)
can_underwater_almost_high_jump = Or(Has(ItemName.GravitySuit) & can_almost_high_jump, can_spider_boost_underwater)
can_underwater_almost_high_ledge = Or(Has(ItemName.GravitySuit) & can_almost_high_jump, can_spider)

# Basically almost-high-jump but with water added
can_jump_underwater = HasAny(ItemName.HighJumpBoots, ItemName.GravitySuit) | can_super_jump(SuperJump.option_easy)


def can_high_super_jump(super_jump: int = SuperJump.option_beginner):
    return Has(ItemName.HighJumpBoots) & can_super_jump(super_jump)


def can_high_super_jump_or_climb(super_jump: int = SuperJump.option_beginner):
    return can_high_super_jump(super_jump) | can_spider


can_almost_higher_jump = Or(
    can_high_super_jump(),
    Has(ItemName.HighJumpBoots) & can_ibj(IBJ.option_double),
    can_fly_vertical,
)
can_almost_higher_ledge = can_almost_higher_jump | can_spider

can_higher_jump = Or(
    can_high_super_jump(SuperJump.option_easy),
    Has(ItemName.HighJumpBoots) & can_ibj(IBJ.option_double),
    can_fly_vertical,
)
can_higher_ledge = can_higher_jump | can_spider

# Needs ~hi-jump height to break but not to access the tunnel
can_high_bomb_block = Or(can_high_ledge & can_bomb, can_power_bomb)
can_bomb_block_near_ceiling = Or(
    can_spider & can_bomb_block,
    Has(ItemName.SpaceJump) & can_power_bomb,
    # IBJ alone is possible but super tricky
)

can_shorter_shaft = can_wall_jump(WallJump.option_simple) | can_almost_high_ledge
can_short_shaft = can_wall_jump(WallJump.option_simple) | can_high_ledge
can_climb_shaft = can_wall_jump(WallJump.option_simple) | can_climb_wall
can_climb_elevated_shaft = Or(
    can_spider,
    can_climb_shaft & can_high_jump_no_grip,
    can_climb_shaft & can_super_jump(SuperJump.option_easy),
)

can_any_missile = HasAny(ItemName.MissileLauncher, ItemName.SuperMissile)
can_damage_tough_enemy_ranged = Or(can_any_missile, can_beam_burst, can_power_bomb)
can_damage_tough_enemy = Or(can_damage_tough_enemy_ranged, Has(ItemName.ScrewAttack))
can_blobthrower = can_beam_burst | can_power_bomb
can_tunnel_steel_orb = Or(can_beam_burst & can_beam_block_through_tunnel, can_power_bomb)


@dataclass
class HasEnergy(Rule["SamusReturnsWorld"], game=GAME_NAME):
    energy: int = 0

    @override
    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        e_tanks = math.ceil((self.energy - BASE_ENERGY) / world.ammo_amounts[ItemName.EnergyTank])
        return Has(ItemName.EnergyTank, count=e_tanks).resolve(world)


def can_take_damage(energy: int, no_gravity: bool = False):
    if energy <= 0:
        return True_()

    energy_1_suit = math.ceil(energy * DAMAGE_REDUCTION[1])
    energy_2_suits = math.ceil(energy * DAMAGE_REDUCTION[2])

    if no_gravity:
        return Or(Has(ItemName.VariaSuit) & HasEnergy(energy_1_suit), HasEnergy(energy))

    return Or(
        HasGroupUnique("Suits", 2) & HasEnergy(energy_2_suits),
        HasGroupUnique("Suits", 1) & HasEnergy(energy_1_suit),
        HasEnergy(energy),
    )


@dataclass
class CanDamageRun(Rule["SamusReturnsWorld"], game=GAME_NAME):
    energy: int
    no_gravity: bool = False

    def get_rule(self, level: int):
        if level == DamageRuns.option_disable:
            return False_()
        return And(
            Trick(DamageRuns, level),
            can_take_damage(int(self.energy * DamageRuns.MULTIPLIERS[level - 1]), no_gravity=self.no_gravity),
        )

    @override
    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        damage_runs = world.options.damage_runs.value
        rule = self.get_rule(damage_runs)
        if not world.is_universal_tracker():
            return rule.resolve(world)

        from ..settings import TrackerTrickLogic

        seq_break_tricks = world.settings.universal_tracker_settings.sequence_break_tricks
        if damage_runs + 1 >= DamageRuns.option_no_logic or seq_break_tricks == TrackerTrickLogic.NONE:
            seq_break = False_()
        elif seq_break_tricks == TrackerTrickLogic.ALL:
            seq_break = self.get_rule(DamageRuns.option_no_logic - 1)
        else:
            seq_break = self.get_rule(damage_runs + 1)

        return Or(rule, seq_break).resolve(world)


def can_thorns(damage: int):
    return Has(ItemName.LightningArmor) | CanDamageRun(damage)


def can_fleech_swarm(damage: int):
    # Fleech swarms deactivate if you have Gravity Suit
    return Or(Has(ItemName.LightningArmor), Has(ItemName.GravitySuit), CanDamageRun(damage, no_gravity=True))


door_rules = {
    Door.Open: True_(),
    Door.Normal: True_(),  # Player always has a weapon to open this with (power beam can't be randomized)
    Door.Charge: Or(Has(ItemName.ChargeBeam), has_knowledge(Knowledge.option_simple) & can_beam_burst),
    Door.Missile: can_any_missile,
    Door.Super: Has(ItemName.SuperMissile),
    Door.PowerBomb: can_power_bomb,
    Door.MorphTunnel: Has(ItemName.MorphBall),
    Door.Gigadora: Has(ItemName.SpazerBeam),
    Door.Gryncore: Has(ItemName.PlasmaBeam),
    Door.Taramarga: Has(ItemName.WaveBeam),
    Door.Elevator: True_(),
    Door.Locked: False_(),
}


@dataclass
class CanEscape(WrapperRule["SamusReturnsWorld"], game=GAME_NAME):
    room: RoomName | str

    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        if not world.is_universal_tracker():
            return self.child.resolve(world)

        if world.settings.universal_tracker_settings.sequence_break_ponr:
            sequence_break = Has(world.glitches_item_name)
        else:
            sequence_break = False_()

        return self.Resolved(
            self.child.resolve(world),
            sequence_break.resolve(world),
            explain_rule=world.settings.universal_tracker_settings.explain_ponr,
            room=str(self.room),
            player=world.player,
        )

    @property
    def rule(self):
        return self.child

    class Resolved(Skippable.Resolved):
        room: str
        explain_rule: bool = True

        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            if self.explain_rule:
                return [
                    {"type": "text", "text": "Can escape "},
                    {"type": "color", "color": "cyan", "text": self.room},
                    {"type": "text", "text": " ["},
                    *self.child.explain_json(state),
                    {"type": "text", "text": "]"},
                ]
            if not state:
                color = "cyan"
                can = "Can"
            elif self(state):
                color = "green"
                can = "Can"
            else:
                color = "salmon"
                can = "Cannot"
            return [
                {"type": "color", "color": color, "text": can},
                {"type": "text", "text": " escape "},
                {"type": "color", "color": "cyan", "text": self.room},
            ]

        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            can = "Cannot" if self.explain_rule and state and not self(state) else "Can"
            message = f"{can} escape {self.room}"
            if self.explain_rule:
                message += f" [{self.child.explain_str(state)}]"
            return message

        @override
        def __str__(self) -> str:
            return self.explain_str()

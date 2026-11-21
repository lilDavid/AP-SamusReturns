from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, NamedTuple

from BaseClasses import CollectionState
from NetUtils import JSONMessagePart
from rule_builder.options import OptionFilter
from rule_builder.rules import And, Has, HasAll, HasAny, Or, Rule, True_, WrapperRule
from typing_extensions import override

from ..data import GAME_NAME
from ..data.room_names import Area
from ..items import ItemName, launcher_to_ammo
from ..options import CombatLogic
from . import (
    can_any_missile,
    can_beam_burst,
    can_bomb_block,
    can_power_bomb,
    can_spider,
    can_spider_boost,
    can_take_damage,
)

if TYPE_CHECKING:
    from .. import SamusReturnsWorld


class MissileDamageType(Enum):
    NORMAL = "normal enemy", 100, 1000
    WEAK_METROID = "weak Metroid", 100, 300  # Alpha, Gamma
    # ZETA_METROID = "Zeta Metroid", 70, 300
    # OMEGA_METROID = "Omega Metroid", (30 + 60) / 2, (70 + 135) / 2
    # OMEGA_METROID_ARMOR = "Omega Metroid armor", 850, 2100
    DIGGERNAUT = "Diggernaut", 140, 300
    QUEEN = "Queen Metroid", 120, 420

    def __init__(self, description: str, missile_damage: int, super_damage: int):
        self.description = description
        self.missile_damage = missile_damage
        self.super_damage = super_damage


@dataclass
class CanDamageWithMissiles(Rule["SamusReturnsWorld"], game=GAME_NAME):
    damage: int
    enemy_type: MissileDamageType

    @override
    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        return self.Resolved(
            self.damage,
            self.enemy_type,
            self.AmmoInfo.from_launcher(world, ItemName.MissileLauncher),
            self.AmmoInfo.from_launcher(world, ItemName.SuperMissile),
            player=world.player,
        )

    class AmmoInfo(NamedTuple):
        launcher_name: ItemName
        tank_name: ItemName
        launcher_ammo: int
        tank_ammo: int

        @classmethod
        def from_launcher(cls, world: SamusReturnsWorld, launcher: ItemName):
            tank = launcher_to_ammo[launcher]
            return cls(launcher, tank, world.ammo_amounts[launcher], world.ammo_amounts[tank])

    class Resolved(Rule.Resolved):
        damage: int
        enemy_type: MissileDamageType
        missiles: CanDamageWithMissiles.AmmoInfo
        supers: CanDamageWithMissiles.AmmoInfo

        def get_ammo(self, ammo_info: CanDamageWithMissiles.AmmoInfo, state: CollectionState):
            if not state.has(ammo_info.launcher_name, self.player):
                return 0
            return ammo_info.launcher_ammo + state.count(ammo_info.tank_name, self.player) * ammo_info.tank_ammo

        def get_current_ammo(self, state: CollectionState) -> int:
            missile_damage = self.enemy_type.missile_damage * self.get_ammo(self.missiles, state)
            super_damage = self.enemy_type.super_damage * self.get_ammo(self.supers, state)
            return missile_damage + super_damage

        @override
        def _evaluate(self, state: CollectionState) -> bool:
            return self.get_current_ammo(state) >= self.damage

        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            if not state:
                color = "cyan"
                damage = str(self.damage)
            else:
                current = self.get_current_ammo(state)
                color = "green" if current >= self.damage else "salmon"
                damage = f"{current}/{self.damage}"
            return [
                {"type": "text", "text": "Can deal "},
                {"type": "color", "color": color, "text": damage},
                {"type": "text", "text": " missile damage to "},
                {"type": "color", "color": "cyan", "text": self.enemy_type.description},
            ]

        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            if not state:
                damage = str(self.damage)
            else:
                damage = f"{self.get_current_ammo(state)}/{self.damage}"
            return f"Can deal {damage} missile damage to {self.enemy_type.description}"

        @override
        def __str__(self) -> str:
            return f"Can deal {self.damage} missile damage to {self.enemy_type.description}"


@dataclass
class CanCombat(WrapperRule["SamusReturnsWorld"], game=GAME_NAME):
    area: Area | None = None

    @override
    def _instantiate(self, world: SamusReturnsWorld) -> Rule.Resolved:
        inner = self.child.resolve(world)

        if inner.always_true or not world.is_universal_tracker():
            return inner

        return self.Resolved(
            inner,
            Has(world.glitches_item_name).resolve(world),
            area_name=None if self.area is None else self.area.full_name,
            player=world.player,
        )

    class Resolved(WrapperRule.Resolved):
        sequence_break: Rule.Resolved
        area_name: str | None

        @override
        def _evaluate(self, state: CollectionState) -> bool:
            return self.child(state) or self.sequence_break(state)

        def header(self) -> str:
            if self.area_name is None:
                return "Combat Logic"
            return f"{self.area_name} Combat"

        @override
        def explain_json(self, state: CollectionState | None = None) -> list[JSONMessagePart]:
            return [
                {"type": "text", "text": self.header()},
                {"type": "text", "text": " ["},
                *self.child.explain_json(state),
                {"type": "text", "text": "]"},
            ]

        @override
        def explain_str(self, state: CollectionState | None = None) -> str:
            return f"{self.header()} [{self.child.explain_str(state)}]"

        @override
        def __str__(self) -> str:
            return f"{self.header()} [{self.child}]"


can_damage_metroid_no_ammo = Has(ItemName.IceBeam) | can_beam_burst
# For when Beam Burst alone is too tight on aeion, but you can supplement with Ice Beam damage
can_beam_burst_and_ice_beam = Has(ItemName.IceBeam) & can_beam_burst

can_damage_metroid = can_damage_metroid_no_ammo | can_any_missile


def combat_logic_normal(rule: Rule[SamusReturnsWorld], area: Area | None = None):
    return CanCombat(rule, area=area) | OptionFilter(CombatLogic, CombatLogic.option_normal, "gt")


def combat_logic_minimal(rule: Rule[SamusReturnsWorld]):
    return rule | OptionFilter(CombatLogic, CombatLogic.option_minimal, "gt")


def can_combat(
    no_logic: Rule[SamusReturnsWorld] | None = None,
    minimal: Rule[SamusReturnsWorld] | None = None,
    normal: Rule[SamusReturnsWorld] | None = None,
):
    if no_logic is None:
        no_logic = True_()
    if minimal is None:
        minimal = True_()
    if normal is None:
        normal = True_()
    return And(no_logic, combat_logic_minimal(minimal), combat_logic_normal(normal))


def can_combat_boss(
    can_kill: Rule[SamusReturnsWorld],
    has_ammo: Rule[SamusReturnsWorld] | None = None,
    energy: int = 0,
):
    return can_combat(can_kill, has_ammo, can_take_damage(energy, lightning_armor=False))


def has_weak_metroid_ammo(health: int):
    return can_damage_metroid_no_ammo | CanDamageWithMissiles(health, MissileDamageType.WEAK_METROID)


can_combat_alpha = can_combat_boss(can_damage_metroid)  # Farm the projectiles for ammo
can_combat_evolved_alpha = can_combat_boss(can_damage_metroid, has_weak_metroid_ammo(2000), energy=150)
can_combat_gamma = can_combat_boss(can_damage_metroid, energy=200)
can_combat_evolved_gamma = can_combat_boss(can_damage_metroid, has_weak_metroid_ammo(2500), energy=300)

# Honestly fine as long as you can farm missiles with grapple
has_zeta_ammo = Or(can_damage_metroid_no_ammo, Has(ItemName.GrappleBeam) & can_any_missile)
can_combat_zeta = can_combat_boss(can_damage_metroid, has_zeta_ammo, energy=400)
can_combat_evolved_zeta = can_combat_boss(can_damage_metroid, has_zeta_ammo, energy=500)

can_dodge_omega = HasAll(ItemName.SpaceJump, ItemName.MorphBall)
can_damage_omega_with_missiles = can_any_missile & HasAny(ItemName.IceBeam, ItemName.PlasmaBeam)  # Farm the rocks
can_combat_omega_minimal = And(
    # Ice can break the armor and damage the omega, but it's a lot of HP to chew through
    can_beam_burst | can_damage_omega_with_missiles,
    # No counter sequence until you break the armor, but can supplement with ice beam
    Or(can_beam_burst_and_ice_beam, can_power_bomb, can_damage_omega_with_missiles, Has(ItemName.PlasmaBeam)),
)
can_combat_omega = can_combat_boss(can_damage_metroid & can_dodge_omega, can_combat_omega_minimal, energy=500)
can_combat_evolved_omega = can_combat_boss(can_damage_metroid & can_dodge_omega, can_combat_omega_minimal, energy=600)

can_combat_metroid_larva = can_combat_boss(Has(ItemName.IceBeam) & can_any_missile, can_bomb_block)
can_combat_queen = can_combat_boss(
    And(can_spider, Has(ItemName.SpaceJump) | can_spider_boost),
    # The resource logic for this fight is super weird. Expect renewable damage and at least one limited source I guess
    And(can_beam_burst_and_ice_beam, CanDamageWithMissiles(3500, MissileDamageType.QUEEN) | can_power_bomb),
    energy=750,
)

can_combat_arachnus = can_combat_boss(True_(), energy=150)
can_combat_diggernaut = can_combat_boss(
    And(
        Has(ItemName.PlasmaBeam) | can_any_missile,
        HasAll(ItemName.MorphBall, ItemName.Bomb, ItemName.SpiderBall, ItemName.SpaceJump),
    ),
    # Only the first phase has a resources issue, the rest can be done with bombs as your only damage
    Has(ItemName.PlasmaBeam) | CanDamageWithMissiles(3000, MissileDamageType.DIGGERNAUT),
    energy=750,
)
can_combat_ridley = can_combat(
    Has(ItemName.SpaceJump),  # Get over tail slide attack
    normal=And(
        HasAll(ItemName.SpazerBeam, ItemName.PlasmaBeam),  # Courtesy to the player
        can_take_damage(900, lightning_armor=False),
    ),
)

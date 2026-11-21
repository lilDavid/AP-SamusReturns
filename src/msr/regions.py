from __future__ import annotations

import itertools
from typing import TYPE_CHECKING

from BaseClasses import Region
from rule_builder.rules import Has, True_

from .data.region_data import AreaData, ExitData, Subregion
from .data.region_data.area_1 import area_1_data
from .data.region_data.area_2 import area_2_entryway_data, area_2_exterior_data, area_2_interior_data
from .data.region_data.area_3 import area_3_caverns_data, area_3_exterior_data, area_3_interior_data
from .data.region_data.area_4 import area_4_caves_data, area_4_mines_data
from .data.region_data.area_5 import area_5_exterior_data, area_5_interior_data, area_5_lobby_data
from .data.region_data.area_6 import area_6_data
from .data.region_data.area_7 import area_7_data
from .data.region_data.area_8 import area_8_data
from .data.region_data.surface import surface_east_data, surface_west_data
from .data.room_names import RoomName
from .items import ItemName, SamusReturnsItem
from .locations import SamusReturnsLocation, location_table
from .logic import door_rules
from .logic.combat import combat_logic_normal

if TYPE_CHECKING:
    from . import SamusReturnsWorld

all_areas_data = (
    surface_east_data,
    area_1_data,
    area_2_entryway_data,
    area_2_exterior_data,
    area_2_interior_data,
    area_3_caverns_data,
    area_3_exterior_data,
    area_3_interior_data,
    area_4_caves_data,
    area_4_mines_data,
    area_5_exterior_data,
    area_5_interior_data,
    area_5_lobby_data,
    area_6_data,
    area_7_data,
    area_8_data,
    surface_west_data,
)


def combat_logic(area: AreaData):
    if area.combat_etanks == 0:
        return True_()
    return combat_logic_normal(Has(ItemName.EnergyTank, count=area.combat_etanks), area=area.area)


def walk_region_graph():
    for area in all_areas_data:
        for room in area.rooms:
            for subregion in room.regions:
                yield area, room, subregion


def can_take_exit(exit: ExitData):
    return door_rules[exit.door] & exit.access_rule


def create_regions(world: SamusReturnsWorld):
    regions: list[Region] = []
    for _, room, subregion in walk_region_graph():
        name = room.name.subregion(subregion.name)
        region = Region(
            name,
            world.player,
            multiworld=world.multiworld,
            hint=f"in {room.name.area().short_name}: {room.name}",
        )

        for pickup in subregion.pickups:
            pickup_name = room.name.location(pickup.name)
            location = SamusReturnsLocation(world.player, pickup_name, location_table[pickup_name].ap_id, region)
            region.locations.append(location)

        for event in subregion.events:
            region.add_event(
                room.name.location(event.name),
                event.item_name,
                show_in_spoiler=event.show_in_spoiler,
                location_type=SamusReturnsLocation,
                item_type=SamusReturnsItem,
            )
        regions.append(region)
    world.multiworld.regions += regions


def set_location_rules(world: SamusReturnsWorld):
    for area, room, subregion in walk_region_graph():
        for action in itertools.chain(subregion.pickups, subregion.events):
            location = world.get_location(room.name.location(action.name))
            access_rule = combat_logic(area) & action.access_rule
            world.set_rule(location, access_rule)


def connect_entrances(world: SamusReturnsWorld):
    for area, room, subregion in walk_region_graph():

        def resolve_region_name(name: str | RoomName | Subregion, room: RoomName = room.name):
            if isinstance(name, RoomName):
                return name.subregion()
            if isinstance(name, Subregion):
                return room.subregion(name)
            return name

        region_name = room.name.subregion(subregion.name)
        region = world.get_region(region_name)
        for exit in subregion.exits:
            world.create_entrance(
                region,
                world.get_region(resolve_region_name(exit.destination)),
                combat_logic(area) & can_take_exit(exit),
                f"{region_name} - {exit.door.value} to {exit.destination}",
            )

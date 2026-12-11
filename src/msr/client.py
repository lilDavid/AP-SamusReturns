from __future__ import annotations

import asyncio
import logging
import pkgutil
import struct
import time
import traceback
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import Utils
from CommonClient import ClientCommandProcessor, ClientStatus, get_base_parser, gui_enabled, logger, server_loop
from NetUtils import HintStatus, NetworkItem
from worlds._bizhawk.context import AuthStatus
from worlds.Files import AutoPatchRegister

from . import lib  # Set up module importer for open-samus-returns-rando  # noqa: F401
from .connector import (
    UUID_LENGTH,
    PacketType,
    SamusReturnsConnector,
    SRConnectorError,
    Subscription,
)
from .data import GAME_NAME
from .data.internal_names import AreaId, ItemId
from .items import (
    ItemName,
    ProgressiveItemData,
    UniqueItemData,
    default_ammo_amounts,
    get_ammo_id,
    inventory_items,
    item_data_table,
    launcher_to_ammo,
    progressive_items,
    tanks,
    unique_items,
)
from .locations import location_table
from .patch import SamusReturnsPatch, create_resource
from .settings import SamusReturnsSettings, TargetSystem

if TYPE_CHECKING:
    from CommonClient import CommonContext as BaseContext

    tracker_loaded = False
else:
    try:
        from worlds.tracker.TrackerClient import TrackerGameContext as BaseContext

        tracker_loaded = True
    except ModuleNotFoundError:
        from CommonClient import CommonContext as BaseContext

        tracker_loaded = False


ALL_ITEMS = 0b111


BACKOFF_LONG = 3.0
BACKOFF_SHORT = 1.0
POLL_COOLDOWN = 0.5


class SamusReturnsFilter(logging.Filter):
    last_message: str | None

    def __init__(self):
        self.last_message = None

    def clear(self):
        self.last_message = None

    def filter(self, record: logging.LogRecord):
        if record.levelno < logging.INFO:
            return True
        matches = record.getMessage() == self.last_message
        if matches:
            return False
        self.last_message = record.getMessage()
        return True


class SamusReturnsCommandProcessor(ClientCommandProcessor):
    ctx: SamusReturnsContext

    def _cmd_test_hud(self, *text: str):
        """Write a message to the HUD."""
        Utils.async_start(self.ctx.display_hud_message(" ".join(text)))

    def _cmd_console_ip(self, ip_address: str | None = None):
        """Get or set the IP address to connect to the game. Use "localhost" to connect to emulator."""
        if ip_address is None:
            logger.info(self.ctx.ip_address or "<unset>")
        else:
            self.ctx.ip_address = ip_address
            self.ctx.connector.disconnect()

    def _cmd_death_link(self):
        """Toggle Death Link from client. Overrides default setting."""
        self.ctx.death_link = not self.ctx.death_link


class SamusReturnsDebugCommandProcessor(SamusReturnsCommandProcessor):
    def _cmd_test_lua(self, *code: str):
        """Run some Lua code in the game."""
        joined_code = " ".join(code)
        Utils.async_start(self.ctx.run_lua(joined_code))

    def _cmd_reload_ap_code(self):
        """Reload the multiworld handling code"""
        Utils.async_start(self.ctx.load_rando_code())

    def _cmd_dump_state(self):
        """Dump the current game state in the client"""
        logger.info(self.ctx.game_state)

    # Logic testing
    def _cmd_set_item(self, *item: str):
        """
        Enable an item without affecting the AP server. You must return to your last save or
        checkpoint to reset the item.
        """
        item_name = " ".join(item)
        if item_name not in unique_items:
            logger.warning("No effect!")
            return
        current_inventory = self.ctx.game_state.inventory
        if current_inventory is None:
            current_inventory = Counter()
        item_data = unique_items[item_name]
        Utils.async_start(
            self.ctx.give_item_if_not_owned(
                current_inventory,
                NetworkItem(item_data.ap_id, self.ctx.slot or 0, 0),
            )
        )


def get_lua_file(file):
    lua = pkgutil.get_data(__name__, f"data/lua/{file}")
    assert lua is not None
    return lua


@dataclass
class SamusReturnsState:
    config_id: str | None = None
    scenario: AreaId | None = None
    locations: frozenset[int] = frozenset()
    inventory: Counter[str] | None = None
    received_item_index: int | None = None
    hints_seen: frozenset[str] = frozenset()
    game_beaten: bool = False
    last_death: float = 0
    killing_player: bool = False

    def is_in_game(self):
        return self.scenario is not None


INVENTORY_ITEM_MAPPING: dict[str, str] = {data.item_id: name for name, data in inventory_items.items()}

AREA_TO_DNA: dict[AreaId | None, ItemId] = {
    AreaId.SURFACE_EAST: ItemId.DNA_1,
    AreaId.AREA_1: ItemId.DNA_2,
    AreaId.AREA_2_EXTERIOR: ItemId.DNA_3,
    AreaId.AREA_2_INTERIOR: ItemId.DNA_4,
    AreaId.AREA_2_ENTRYWAY: ItemId.DNA_5,
    AreaId.AREA_3_EXTERIOR: ItemId.DNA_6,
    AreaId.AREA_3_CAVERNS: ItemId.DNA_7,
    AreaId.AREA_3_INTERIOR: ItemId.DNA_8,
    AreaId.AREA_4_CAVES: ItemId.DNA_9,
    AreaId.AREA_4_MINES: ItemId.DNA_10,
    AreaId.AREA_5_LOBBY: ItemId.DNA_11,
    AreaId.AREA_5_EXTERIOR: ItemId.DNA_12,
    AreaId.AREA_5_INTERIOR: ItemId.DNA_13,
    AreaId.AREA_6: ItemId.DNA_14,
    AreaId.AREA_7: ItemId.DNA_15,
    AreaId.AREA_8: ItemId.DNA_16,
    AreaId.SURFACE_WEST: ItemId.DNA_17,
    None: ItemId.DNA_18,
}

INVENTORY_ITEMS = [
    *INVENTORY_ITEM_MAPPING.keys(),
    *AREA_TO_DNA.values(),
    ItemId.MISSILE_CAPACITY,
    ItemId.SUPER_MISSILE_CAPACITY,
    ItemId.POWER_BOMB_CAPACITY,
    ItemId.MAX_ENERGY,
]


class SamusReturnsContext(BaseContext):
    game = GAME_NAME
    items_handling = ALL_ITEMS
    want_slot_data = True

    # AP server
    auth_status: AuthStatus
    password_requested: bool

    log_filter: SamusReturnsFilter

    current_area: AreaId | None
    hints_seen: frozenset[str]
    last_death: float
    killing_player: bool

    # Game info
    game_sync_task: asyncio.Task | None
    game_reader_task: asyncio.Task | None
    ip_address: str
    connector: SamusReturnsConnector
    game_state: SamusReturnsState

    # Slot data
    ammo_amounts = default_ammo_amounts
    dna_required: int
    hints: dict[str, list[tuple[int, int]]] | None
    death_link: bool | None

    def __init__(self, server_address: str | None, password: str | None):
        from . import SamusReturnsWorld

        super().__init__(server_address, password)
        self.tags = {"AP"}
        if SamusReturnsWorld.is_debug():
            self.command_processor = SamusReturnsDebugCommandProcessor
        else:
            self.command_processor = SamusReturnsCommandProcessor

        self.log_filter = SamusReturnsFilter()
        logger.addFilter(self.log_filter)

        self.auth_status = AuthStatus.NOT_AUTHENTICATED
        self.password_requested = False

        self.current_area = None
        self.hints_seen = frozenset()
        self.last_death = 0

        self.ip_address = self.get_default_ip_address()
        self.connector = SamusReturnsConnector()
        self.game_state = SamusReturnsState()
        self.killing_player = False

        self.ammo_amounts = {}
        self.death_link = None

        self.game_sync_task = None
        self.game_reader_task = None

    @staticmethod
    def get_default_ip_address():
        from . import SamusReturnsWorld

        settings: SamusReturnsSettings = SamusReturnsWorld.settings
        if settings.target_system == TargetSystem.EMULATOR:
            return "localhost"
        return settings.console_settings.ip_address or ""

    def make_gui(self):
        import kvui  # noqa: F401
        from kivy.clock import mainthread
        from kivy.metrics import dp
        from kivymd.uix.boxlayout import MDBoxLayout
        from kivymd.uix.label import MDLabel
        from kivymd.uix.progressindicator import MDLinearProgressIndicator

        class PatchProgress(MDBoxLayout):
            def __init__(self, *args, **kwargs):
                super().__init__(
                    *args,
                    orientation="vertical",
                    size_hint_y=None,
                    spacing=5,
                    padding=(5, 10),
                    height=dp(0),
                    opacity=0.0,
                    **kwargs,
                )

                self._progress_bar = MDLinearProgressIndicator(size_hint_y=None, height=dp(12))
                self.add_widget(self._progress_bar)

                self._label = MDLabel(size_hint_y=None, height=dp(16), shorten=True, shorten_from="right")
                self.add_widget(self._label)

            @mainthread
            def hide(self):
                self.height = dp(0)
                self.opacity = 0.0

            @mainthread
            def show(self):
                self.height = dp(50)
                self.opacity = 1.0

            @mainthread
            def update_status(self, progress: float, message: str):
                self._progress_bar.value = int(progress * 100)
                self._label.text = f"Patching game: {message}"

        base_class = super().make_gui()

        class SamusReturnsManager(base_class):
            base_title = "Metroid: Samus Returns Client"

            def build(self):
                super().build()

                bottom_layout: MDBoxLayout = self.textinput.parent
                self.grid.remove_widget(bottom_layout)

                self.patch_progress = PatchProgress()
                self.grid.add_widget(self.patch_progress)

                self.grid.add_widget(bottom_layout)

                return self.container

        return SamusReturnsManager

    async def server_auth(self, password_requested: bool = False):
        self.password_requested = password_requested
        if not self.auth:
            logger.info("Awaiting connection to game before authenticating")
            return
        await super().server_auth(password_requested)
        await self.send_connect()
        self.auth_status = AuthStatus.PENDING

    async def shutdown(self):
        await super().shutdown()
        self.connector.disconnect()
        if self.game_sync_task:
            self.game_sync_task.cancel()
        if self.game_reader_task:
            self.game_reader_task.cancel()

    def datastorage_key(self, name: str):
        return f"msr_{name}_{self.team}_{self.slot}"

    def on_package(self, cmd: str, args: dict):
        super().on_package(cmd, args)
        if cmd == "Connected":
            slot_data = args["slot_data"]
            try:
                self.ammo_amounts = slot_data["ammo_amounts"]
                self.dna_required = slot_data["options"]["dna_required"]
                self.hints = slot_data.get("hints", None)
                if self.death_link is None:
                    self.death_link = slot_data["options"].get("death_link", None)

                self.hints_seen = frozenset()
            except KeyError as e:
                message = f'Missing slot data key: "{e}"'
                logger.exception(message)
                self._messagebox_connection_loss = self.gui_error("Could not connect", message)
                Utils.async_start(self.disconnect(False))

            Utils.async_start(
                self.send_msgs(
                    [
                        {"cmd": "SetNotify", "keys": [self.datastorage_key("hints")]},
                        {"cmd": "Get", "keys": [self.datastorage_key("hints")]},
                    ]
                )
            )
        if cmd == "Retrieved":
            self.hints_seen = self.hints_seen.union(args["keys"].get(self.datastorage_key("hints")) or ())
        if cmd == "SetReply":
            if args["key"] == self.datastorage_key("hints"):
                self.hints_seen = self.hints_seen.union(args["value"])

    def on_deathlink(self, data):
        super().on_deathlink(data)
        self.killing_player = True

    async def game_sync_loop(self):
        logger.debug("Starting Samus Returns connector, attempting to connect to game")
        while not self.exit_event.is_set():
            try:
                if not self.connector.is_connected():
                    if not self.ip_address:
                        logger.error("Client IP address is unset. Use /console_ip to connect to the game.")
                        await asyncio.sleep(BACKOFF_LONG)
                        continue

                    if not await self.connector.connect(self.ip_address):
                        self.connector.disconnect()
                        await asyncio.sleep(BACKOFF_LONG)
                        continue

                    await asyncio.wait_for(self.setup_game(), 5)

                    self.game_reader_task = asyncio.create_task(self.handle_messages(), name="Samus Returns Messages")

                    if self.server is None:
                        logger.info("Connected to game, waiting for player to connect to server")
                    else:
                        logger.info("Connected to game")

                config_id = self.game_state.config_id
                if config_id is None:
                    await asyncio.sleep(BACKOFF_SHORT)
                    continue
                seed_name, auth = SamusReturnsPatch.parse_config_identifier(config_id)
                if (seed_name, auth) != (self.seed_name, self.auth):
                    self.seed_name, self.auth = seed_name, auth
                    logger.debug(f"Connected to {seed_name} as {auth}")

                if self.server is None or self.server.socket.closed:
                    self.auth_status = AuthStatus.NOT_AUTHENTICATED
                    await asyncio.sleep(BACKOFF_SHORT)
                    continue

                if self.auth_status == AuthStatus.NOT_AUTHENTICATED:
                    await self.server_auth(self.password_requested)
                    await asyncio.sleep(BACKOFF_SHORT)
                    continue

                if self.death_link is not None:
                    await self.update_death_link(self.death_link)
                if self.game_state.is_in_game():
                    await self.handle_game_ready()

                await asyncio.sleep(POLL_COOLDOWN)

            except (SRConnectorError, ConnectionResetError, OSError) as e:
                self.connector.disconnect()
                logger.debug(e, exc_info=True)
                logger.info("Unable to connect to game")
                await asyncio.sleep(BACKOFF_LONG)
            except:
                logger.error(traceback.format_exc())
                self.connector.disconnect()
                await asyncio.sleep(BACKOFF_LONG)
                raise

        self.connector.disconnect()
        if self.game_reader_task:
            await self.game_reader_task

    async def setup_game(self):
        await self.connector.send_msg(
            PacketType.HANDSHAKE,
            struct.pack("<B", Subscription.LOGGING | Subscription.MULTIWORLD),
        )
        await self._read_msg()

        await self.load_rando_code()

        await self.connector.run_lua('Game.AddSF(0.5, RL.SendRandoIdentifier, "")')
        await self._read_msg()
        await self.connector.run_lua('Game.AddSF(1.0, RL.UpdateRDVClient, "")')
        await self._read_msg()

    async def handle_game_ready(self):
        await self.check_locations(self.game_state.locations)
        await self.handle_received_items()
        if self.game_state.scenario != self.current_area:
            await self.send_msg(
                cmd="Set",
                key=self.datastorage_key("area"),
                default=None,
                want_reply=False,
                operations=[{"operation": "replace", "value": self.game_state.scenario}],
            )
            self.current_area = self.game_state.scenario
        await self.handle_hints()
        if self.game_state.game_beaten and not self.finished_game:
            await self.send_msg(cmd="StatusUpdate", status=ClientStatus.CLIENT_GOAL)
        await self.handle_death_link()

    async def send_msg(self, **kwargs):
        await self.send_msgs([kwargs])

    async def _read_msg(self):
        while self.connector.is_connected():
            try:
                return await asyncio.wait_for(self.connector.read_msg(), 1)
            except TimeoutError:
                continue
        raise SRConnectorError("Disconnected from game")

    async def load_rando_code(self):
        await self.connector.run_lua(get_lua_file("bootstrap.lua"))
        logger.debug(await self._read_msg())
        await self.connector.run_lua(get_lua_file("hooks.lua"))
        logger.debug(await self._read_msg())

        location_data = [
            (location.ap_id, location.scenario, location.internal_name()) for location in location_table.values()
        ]
        batches = [
            location_data[: len(location_data) // 2],
            location_data[len(location_data) // 2 :],
        ]
        template = "for k, v in pairs{} do RL.LocationMapping[k] = RandomizerPowerup.PropertyForLocation(v) end"
        for batch in batches:
            table = "{"
            for id, scenario, name in batch:
                table += f'[{id}]="{scenario}_{name}",'
            table += "}"
            code = template.format(table)
            await self.connector.run_lua(code)
            logger.debug(await self._read_msg())

        name_list = ",".join(f'"{item}"' for item in INVENTORY_ITEMS)
        code = f"RL.Items = {{{name_list}}}"
        await self.connector.run_lua(code)
        logger.debug(await self._read_msg())

    async def handle_messages(self):
        from . import SamusReturnsWorld

        try:
            while self.connector.is_connected():
                packet, data = await self._read_msg()
                logger.debug("%s", data)
                match packet:
                    case PacketType.GAME_STATE:
                        key, value = data.split(":")
                        match key:
                            case "rando_id":
                                self.game_state.config_id = value[:-UUID_LENGTH]
                            case "scenario":
                                try:
                                    self.game_state.scenario = AreaId(value)
                                except ValueError:
                                    self.game_state.scenario = None
                            case "hint":
                                self.game_state.hints_seen = self.game_state.hints_seen.union((value,))
                            case "player_death":
                                self.game_state.last_death = time.time()
                            case "killing_player":
                                self.game_state.killing_player = value == "true"
                            case "game_beaten":
                                self.game_state.game_beaten = True
                            case _:
                                logger.debug("Unrecognized game state key: %s", key)
                    case PacketType.COLLECTED_INDICES:
                        if not data:
                            continue
                        locations = frozenset(map(int, data.split(",")))
                        new_locations = locations.difference(self.game_state.locations)
                        self.game_state.locations = locations
                        if SamusReturnsWorld.is_debug():
                            for location in new_locations:
                                logger.info(f"New location: {self.location_names.lookup_in_game(location, GAME_NAME)}")
                    case PacketType.NEW_INVENTORY:
                        pairs = [pair.split("=") for pair in data.split(",")]
                        internal_inventory = {k: int(v) for k, v in pairs}
                        inventory = Counter(
                            {
                                INVENTORY_ITEM_MAPPING[k]: v
                                for k, v in internal_inventory.items()
                                if k in INVENTORY_ITEM_MAPPING
                            }
                        )
                        if inventory[ItemName.MissileLauncher]:
                            inventory[ItemName.MissileTank] = internal_inventory[ItemId.MISSILE_CAPACITY]
                        if inventory[ItemName.SuperMissile]:
                            inventory[ItemName.SuperMissileTank] = internal_inventory[ItemId.SUPER_MISSILE_CAPACITY]
                        if inventory[ItemName.PowerBomb]:
                            inventory[ItemName.PowerBombTank] = internal_inventory[ItemId.POWER_BOMB_CAPACITY]
                        inventory[ItemName.EnergyTank] = internal_inventory[ItemId.MAX_ENERGY]
                        for item in AREA_TO_DNA.values():
                            inventory[item] = internal_inventory.get(item, 0)
                        self.game_state.inventory = inventory
                    case PacketType.RECEIVED_ITEMS:
                        self.game_state.received_item_index = int(data)
                    case PacketType.LOG_MESSAGE:
                        logger.info(data)
        except SRConnectorError as e:
            self.connector.disconnect()
            logger.debug(e, exc_info=True)
            logger.info("Disconnected from game")
            await asyncio.sleep(BACKOFF_LONG)
        except Exception:
            self.connector.disconnect()
            logger.error(traceback.format_exc())
            await asyncio.sleep(BACKOFF_LONG)

    async def handle_received_items(self):
        current_inventory = self.game_state.inventory
        if current_inventory is None:
            return

        # Uniques and E-tanks
        # (E-tanks can't be received in bulk, so may as well have fun and mix them into the majors)
        item_counts: Counter[str] = Counter()
        energy_capacity = 99
        dna_counted = Counter()
        for network_item in self.items_received:
            item = self.item_names.lookup_in_slot(network_item.item)
            if item in unique_items or item in progressive_items:
                item_counts[item] += 1
                if await self.give_item_if_not_owned(current_inventory, network_item, item_counts[item]):
                    return
            if item == ItemName.EnergyTank:
                energy_capacity += self.ammo_amounts[ItemName.EnergyTank]
                if energy_capacity > 1099:
                    energy_capacity = 1099
                if energy_capacity > current_inventory[ItemName.EnergyTank]:
                    await self.give_e_tank(network_item)
                    return
            if item == ItemName.MetroidDna:
                area = self.get_area_for_item(network_item)
                dna_counted[area] += 1
                if dna_counted[area] > current_inventory[AREA_TO_DNA[area]]:
                    await self.give_metroid_dna(network_item)
                    return

        if await self.handle_weapon_capacity(current_inventory, ItemName.MissileLauncher):
            return
        if await self.handle_weapon_capacity(current_inventory, ItemName.SuperMissile):
            return
        if await self.handle_weapon_capacity(current_inventory, ItemName.PowerBomb):
            return
        if await self.handle_aeion_capacity(current_inventory):
            return

    async def give_items(
        self, msg: str | None, items: Sequence[tuple[str, int]], index: int, area: AreaId | None = None
    ):
        from open_samus_returns_rando.misc_patches.lua_util import lua_convert
        from open_samus_returns_rando.pickups.multiworld_integration import get_lua_for_item

        self.game_state.received_item_index = None
        message = lua_convert(msg, wrap_strings=True)
        item_code = get_lua_for_item([create_resource(*items)], f'"{area or ""}"')
        await self.connector.run_lua(f"RL.ReceivePickup({message}, '{item_code}', {index})")

    async def give_item_if_not_owned(self, current_inventory: Counter[str], network_item: NetworkItem, count: int = 1):
        received_item_index = self.game_state.received_item_index
        if received_item_index is None:
            return False

        item_name = self.item_names.lookup_in_game(network_item.item, GAME_NAME)
        match item_data_table[item_name]:
            case UniqueItemData():
                if current_inventory[item_name] > 0:
                    return False
            case ProgressiveItemData(_, sequence):
                if count > len(sequence):
                    return False
                subitem = sequence[count - 1]
                if current_inventory[subitem] > 0:
                    return False
                item_name = subitem
            case _:
                raise KeyError(item_name)

        resources = [(unique_items[item_name].item_id, 1)]
        current_inventory[item_name] = 1
        ammo_id = get_ammo_id(item_name)
        if ammo_id is not None:
            ammo_amount = self.ammo_amounts[item_name]
            resources.append((ammo_id, ammo_amount))
            current_inventory[ammo_id] += ammo_amount

        if self.has_collected_item(network_item):
            message = None
        else:
            message = f"{item_name} "
            message += "acquired" if item_name == ItemName.Hatchling else "online"
            if network_item.player != self.slot:
                message += f" ({self.player_names[network_item.player]})"

        await self.give_items(message, resources, received_item_index)
        return True

    async def handle_weapon_capacity(self, current_inventory: Counter[str], launcher: ItemName):
        received_item_index = self.game_state.received_item_index
        if received_item_index is None:
            return False

        ammo = launcher_to_ammo[launcher]
        item_data = tanks[ammo]
        current_capacity = current_inventory[ammo]
        new_capacity, last_item = self.get_received_count(ammo, self.ammo_amounts[ammo])
        new_capacity += self.ammo_amounts[launcher] * current_inventory[launcher]

        diff = new_capacity - current_capacity
        if diff <= 0:
            return False

        assert last_item is not None
        message = f"{ammo[: -len(' Tank')]} capacity increased by {diff}"
        if diff == self.ammo_amounts[ammo]:
            if self.has_collected_item(last_item):
                message = None
            elif last_item.player != self.slot:
                message += f" ({self.player_names[last_item.player]})"
        await self.give_items(message, [(item_data.item_id, diff)], received_item_index)
        return True

    async def give_e_tank(self, network_item: NetworkItem):
        received_item_index = self.game_state.received_item_index
        if received_item_index is None:
            return False

        if self.has_collected_item(network_item):
            message = None
        else:
            message = f"{ItemName.EnergyTank} acquired"
            if network_item.player != self.slot:
                message += f" ({self.player_names[network_item.player]})"

        await self.give_items(message, [(tanks[ItemName.EnergyTank].item_id, 1)], received_item_index)
        self.game_state.received_item_index = None
        return True

    async def handle_aeion_capacity(self, current_inventory: Counter[str]):
        received_item_index = self.game_state.received_item_index
        if received_item_index is None:
            return False

        current_capacity = current_inventory[ItemName.AeionTank]
        new_capacity, last_item = self.get_received_count(ItemName.AeionTank, self.ammo_amounts[ItemName.AeionTank])
        for upgrade in (ItemName.ScanPulse, ItemName.LightningArmor, ItemName.BeamBurst, ItemName.PhaseDrift):
            new_capacity += self.ammo_amounts[upgrade] * current_inventory[upgrade]
        new_capacity += 1000
        diff = new_capacity - current_capacity
        if diff <= 0:
            return False

        assert last_item is not None
        message = f"Aeion capacity increased by {diff}"
        if diff == self.ammo_amounts[ItemName.AeionTank]:
            if self.has_collected_item(last_item):
                message = None
            elif last_item.player != self.slot:
                message += f" ({self.player_names[last_item.player]})"
        await self.give_items(message, [(tanks[ItemName.AeionTank].item_id, diff)], received_item_index)
        return True

    async def give_metroid_dna(self, network_item: NetworkItem):
        received_item_index = self.game_state.received_item_index
        if received_item_index is None:
            return False

        if self.has_collected_item(network_item):
            message = None
        else:
            message = "Metroid DNA acquired"
            if network_item.player != self.slot:
                message += f" ({self.player_names[network_item.player]})"

        area = self.get_area_for_item(network_item)
        await self.give_items(message, [(AREA_TO_DNA[area], 1)], received_item_index, area)
        self.game_state.received_item_index = None
        return True

    def get_received_count(self, item: ItemName, amount_per_item: int = 1):
        amount = 0
        last_item = None
        for network_item in self.items_received:
            if network_item.item != item_data_table[item].ap_id:
                continue
            amount += 1
            last_item = network_item
        return amount * amount_per_item, last_item

    def has_collected_item(self, item: NetworkItem):
        return item.player == self.slot and item.location in self.game_state.locations

    def get_area_for_item(self, item: NetworkItem):
        if item.player != self.slot or item.location <= 0:
            return None
        return location_table[self.location_names.lookup_in_slot(item.location)].scenario

    async def handle_hints(self):
        if self.hints is None or self.hints_seen == self.game_state.hints_seen:
            return

        new_hints = self.game_state.hints_seen.difference(self.hints_seen)
        if not new_hints:
            return
        await self.send_msgs(
            [
                *(
                    {
                        "cmd": "CreateHints",
                        "locations": [location],
                        "player": player,
                        "status": HintStatus.HINT_UNSPECIFIED,
                    }
                    for statue in new_hints
                    for location, player in self.hints.get(statue, [])
                ),
                {
                    "cmd": "Set",
                    "key": self.datastorage_key("hints"),
                    "default": [],
                    "want_reply": False,
                    "operations": [{"operation": "update", "value": new_hints}],
                },
            ]
        )

    async def handle_death_link(self):
        if not self.death_link:
            self.killing_player = False
            self.last_death = self.game_state.last_death
            return

        if self.last_death >= self.game_state.last_death:
            if self.killing_player and not self.game_state.killing_player:
                await self.run_lua("RL.KillPlayer()")
                self.game_state.killing_player = True
            return

        self.last_death = self.game_state.last_death

        if self.killing_player:
            self.killing_player = False
        else:
            await self.send_death()

    async def run_lua(self, code: str):
        try:
            await self.connector.run_lua(code)
        except SRConnectorError as e:
            logger.error(str(e))
        except Exception as e:
            logger.exception(str(e))

    async def display_hud_message(self, text: str):
        from open_samus_returns_rando.misc_patches.lua_util import wrap_string

        text = text.replace('"', '\\"')
        await self.run_lua(f"Scenario.QueueAsyncPopup({wrap_string(text)})")


def launch_game():
    import shlex
    import subprocess
    import webbrowser

    from . import SamusReturnsWorld

    settings: SamusReturnsSettings = SamusReturnsWorld.settings
    if settings.target_system == TargetSystem.CONSOLE:
        return

    # In 3DS modding, we supply a patch to the loader, so we actually need to launch the original rom
    auto_start = settings.emulator_settings.rom_start
    rom_file = settings.rom_file

    if isinstance(auto_start, str):
        subprocess.Popen([*shlex.split(auto_start), rom_file], close_fds=True)
    elif auto_start:
        webbrowser.open(rom_file)


def get_patch_destination(patch_file: str):
    from . import SamusReturnsWorld

    settings: SamusReturnsSettings = SamusReturnsWorld.settings
    if settings.target_system == TargetSystem.CONSOLE:
        path = settings.console_settings.sd_path
        if path is None:
            return Path(patch_file).with_suffix(SamusReturnsPatch.result_file_ending)
        output_path = SamusReturnsPatch.get_path(path) / "luma"
        output_path.mkdir(exist_ok=True)
        output_path /= "titles"
    else:
        path = settings.emulator_settings.user_path
        if path is None:
            return Path(patch_file).with_suffix(SamusReturnsPatch.result_file_ending)
        output_path = SamusReturnsPatch.get_path(path) / "load"
        output_path.mkdir(exist_ok=True)
        output_path /= "mods"
    return output_path


def verify_patch(patch_file: str | None) -> SamusReturnsPatch | None:
    if patch_file is None:
        return None
    auto_handler = AutoPatchRegister.get_handler(patch_file)
    if auto_handler is not SamusReturnsPatch:
        logger.error("Invalid Samus Returns patch file: %s", patch_file)
        return None
    patch = SamusReturnsPatch(patch_file)
    patch.read()
    return patch


def patch_game(ctx: SamusReturnsContext, patcher: SamusReturnsPatch, target: Path):
    def update_status(progress: float, message: str):
        if ctx.ui:
            try:
                ctx.ui.patch_progress.show()
                ctx.ui.patch_progress.update_status(progress, message)
            except AttributeError:
                pass

    try:
        patcher.patch_with_status_update(target, update_status)
    finally:
        if ctx.ui:
            try:
                ctx.ui.patch_progress.hide()
            except AttributeError:
                pass


def launch(*launch_args: str):
    async def main():
        parser = get_base_parser()
        parser.add_argument("patch_file", default="", type=str, nargs="?", help="Path to an apmsr patch")
        args = parser.parse_args(launch_args)

        patcher = verify_patch(args.patch_file)
        if patcher is not None:
            args.connect = patcher.server

        ctx = SamusReturnsContext(args.connect, args.password)
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")

        if tracker_loaded:
            ctx.run_generator()  # pyright: ignore[reportAttributeAccessIssue]
        if gui_enabled:
            ctx.run_gui()
        ctx.run_cli()

        if patcher is not None:
            try:
                target = get_patch_destination(args.patch_file)
                await asyncio.get_event_loop().run_in_executor(None, patch_game, ctx, patcher, target)
                logger.info(f"Wrote randomizer patch to {target}")
                launch_game()
            except Exception as e:
                logger.exception(e)

        ctx.game_sync_task = asyncio.create_task(ctx.game_sync_loop(), name="Samus Returns Sync")

        await ctx.exit_event.wait()
        await ctx.shutdown()

    import logging

    import colorama

    Utils.init_logging("Metroid Samus Returns Client", exception_logger="Client", loglevel=logging.DEBUG)
    colorama.just_fix_windows_console()
    asyncio.run(main())
    colorama.deinit()

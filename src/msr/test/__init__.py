import json
from collections import Counter
from typing import cast
from urllib.request import urlopen

import jsonschema
from Fill import distribute_items_restrictive
from test.bases import WorldTestBase
from worlds.AutoWorld import call_all

from .. import SamusReturnsWorld
from ..data import GAME_NAME
from ..patch import SamusReturnsPatch, patch_schema

with urlopen(patch_schema()) as schema:
    PATCH_SCHEMA = json.load(schema)


class SamusReturnsTestBase(WorldTestBase):
    game = GAME_NAME

    def get_item_pool(self):
        item_pool = (
            *(item.name for item in self.multiworld.itempool),
            *(loc.item.name for loc in self.multiworld.worlds[1].prefilled_locations),
        )
        return Counter(item_pool)

    def test_patch_json_is_valid(self):
        if not self.constructed:
            return

        distribute_items_restrictive(self.multiworld)
        call_all(self.multiworld, "post_fill")
        call_all(self.multiworld, "finalize_multiworld")
        call_all(self.multiworld, "pre_output")

        world = cast(SamusReturnsWorld, self.multiworld.worlds[1])
        patch = SamusReturnsPatch(player=1, player_name=world.player_name)
        patch.create_config(world)

        jsonschema.validate(patch.config, PATCH_SCHEMA)

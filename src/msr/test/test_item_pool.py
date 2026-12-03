from collections import Counter

from ..items import ItemName
from ..options import SamusReturnsOptions
from . import SamusReturnsTestBase

VANILLA_ITEMS: Counter[str] = Counter(
    {
        ItemName.SuperMissile: 1,
        ItemName.PowerBomb: 1,
        ItemName.WaveBeam: 1,
        ItemName.SpazerBeam: 1,
        ItemName.PlasmaBeam: 1,
        ItemName.ChargeBeam: 1,
        ItemName.IceBeam: 1,
        ItemName.MorphBall: 1,
        ItemName.SpiderBall: 1,
        ItemName.Bomb: 1,
        ItemName.SpringBall: 1,
        ItemName.VariaSuit: 1,
        ItemName.GravitySuit: 1,
        ItemName.GrappleBeam: 1,
        ItemName.HighJumpBoots: 1,
        ItemName.SpaceJump: 1,
        ItemName.ScrewAttack: 1,
        ItemName.ScanPulse: 1,
        ItemName.LightningArmor: 1,
        ItemName.BeamBurst: 1,
        ItemName.PhaseDrift: 1,
        ItemName.EnergyTank: 10,
        ItemName.AeionTank: 15,
        ItemName.MissileTank: 80,
        ItemName.SuperMissileTank: 30,
        ItemName.PowerBombTank: 15,
        ItemName.MetroidDna: 39,
        ItemName.Hatchling: 1,
    }
)


class TestVanilla(SamusReturnsTestBase):
    options = {  # noqa: RUF012
        "dna_available": 39,
        "starting_scan_pulse": False,
    }

    def test_item_pool_is_vanilla(self):
        if not self.constructed:
            return

        item_pool = self.get_item_pool()
        vanilla_item_pool = VANILLA_ITEMS

        if item_pool != vanilla_item_pool:
            msg = [""]
            item_pool_diff = +(item_pool - vanilla_item_pool)
            vanilla_diff = +(vanilla_item_pool - item_pool)
            if item_pool_diff:
                pairs = ", ".join(f"{k}: {v}" for k, v in item_pool_diff.items())
                msg.append(f"Extra items: {{{pairs}}}")
            if vanilla_diff:
                pairs = ", ".join(f"{k}: {v}" for k, v in vanilla_diff.items())
                msg.append(f"Missing items: {{{pairs}}}")
            self.fail(self._formatMessage("\n".join(msg), "item_pool != vanilla_item_pool"))
        self.assertDictEqual(item_pool, vanilla_item_pool)


class TestProgressive(SamusReturnsTestBase):
    options = {  # noqa: RUF012
        field: True for field in SamusReturnsOptions.type_hints.keys() if field.startswith("progressive")
    }

    def assert_pool_contains(self, item_pool: Counter[str], item: ItemName, expected: int):
        self.assertEqual(item_pool[item], expected, f"{item}{'s' if expected > 1 else ''} in item pool")

    def test_all_progressive_sets(self):
        if not self.constructed:
            return

        item_pool = self.get_item_pool()

        with self.subTest("Progressive Suits"):
            self.assert_pool_contains(item_pool, ItemName.ProgressiveSuit, 2)
            self.assert_pool_contains(item_pool, ItemName.VariaSuit, 0)
            self.assert_pool_contains(item_pool, ItemName.GravitySuit, 0)
        with self.subTest("Progressive Beams"):
            self.assert_pool_contains(item_pool, ItemName.ProgressiveBeam, 3)
            self.assert_pool_contains(item_pool, ItemName.WaveBeam, 0)
            self.assert_pool_contains(item_pool, ItemName.SpazerBeam, 0)
            self.assert_pool_contains(item_pool, ItemName.PlasmaBeam, 0)

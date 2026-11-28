from rule_builder.rules import And, Has, HasAll, HasAny, Or

from ...items import ItemName
from ...logic import (
    CanEscape,
    can_almost_high_jump_gap,
    can_almost_high_ledge,
    can_almost_higher_ledge,
    can_any_missile,
    can_blobthrower,
    can_bomb,
    can_bomb_block,
    can_bomb_block_near_ceiling,
    can_climb_elevated_shaft,
    can_climb_shaft,
    can_climb_wall,
    can_damage_boost,
    can_damage_tough_enemy_ranged,
    can_high_jump,
    can_high_ledge,
    can_ibj,
    can_jump_underwater,
    can_movement,
    can_power_bomb,
    can_short_shaft,
    can_shorter_shaft,
    can_spider,
    can_spider_boost,
    can_super_jump,
    can_thorns,
    can_wall_jump,
)
from ...logic.combat import can_combat_evolved_omega, can_combat_omega, combat_logic_normal
from ...options import IBJ, DamageBoost, Movement, SuperJump, WallJump
from ..room_names import Area, Area6, Area7, Area8
from . import AreaData, Door, ExitData, PickupData, RegionData, RoomData, Subregion

can_cross_omega_arena_north_access = Or(Has(ItemName.SpaceJump), can_spider_boost, can_thorns(90))
can_cross_wallfire_workstation_top = HasAny(ItemName.LightningArmor, ItemName.PhaseDrift) | can_blobthrower
can_jump_up_wallfire_workstation = And(
    HasAny(ItemName.PhaseDrift, ItemName.LightningArmor),
    HasAny(ItemName.HighJumpBoots, ItemName.SpaceJump) | can_super_jump(SuperJump.option_easy),
)

can_thorns_spider_tunnel_s = can_thorns(280)
can_escape_transport_to_area_6_bottom = CanEscape(can_climb_wall, f"{Area7.TransportArea6} bottom")
can_escape_robot_regime_bottom = CanEscape(
    Or(
        can_high_jump,
        And(
            can_thorns_spider_tunnel_s,
            can_wall_jump(WallJump.option_intermediate) | can_spider,
        ),
    ),
    Area7.RobotRegime,
)
can_escape_spider_boost_tunnel_s_water = CanEscape(
    can_jump_underwater | can_spider,
    f"{Area7.SpiderBoostTunnelS} water",
)
can_escape_grapple_puzzle_madness = CanEscape(
    HasAll(ItemName.MorphBall, ItemName.ScrewAttack) & can_climb_shaft,
    Area7.GrapplePuzzleMadness,
)

can_combat_to_area_8 = combat_logic_normal(Has(ItemName.EnergyTank, count=5))

area_7_data = AreaData(
    area=Area.Area7,
    combat_etanks=4,
    rooms=[
        RoomData(
            Area7.LabTeleporterW,
            id="collision_camera_005",
            regions=[
                RegionData(
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.TransportArea6.subregion("Left"),
                            access_rule=And(
                                can_bomb_block,
                                Or(
                                    Has(ItemName.ScrewAttack),
                                    can_thorns(74) & can_damage_boost(DamageBoost.option_static),
                                ),
                            ),
                        ),
                        ExitData(
                            Door.Open,
                            Area7.RobotRetreat.subregion("Bottom"),
                            # TODO: Adjust damage logic to account for spider boost taking you straight to teleporter?
                            access_rule=And(
                                # Get to the teleporter area
                                Or(
                                    # Via the first SB on the pickup route
                                    And(
                                        can_spider_boost,
                                        can_thorns(100),
                                        Or(
                                            HasAny(ItemName.Bomb, ItemName.SpringBall),
                                            # Tricky unmorph to not get ejected by spikes
                                            can_movement(Movement.option_intermediate),
                                            # Spider boost low to hit the spikes next to the teleporter
                                            can_damage_boost(DamageBoost.option_static),
                                        ),
                                    ),
                                    # Through the screw blocks
                                    And(
                                        Has(ItemName.ScrewAttack),
                                        Or(
                                            # By climbing
                                            And(
                                                can_climb_wall,
                                                Or(
                                                    Has(ItemName.SpaceJump),
                                                    # By grabbing the morph tunnel
                                                    # Midair morph to use reg bombs
                                                    can_almost_high_jump_gap & can_bomb_block,
                                                    can_spider & can_bomb_block,
                                                ),
                                            ),
                                            # By going through the pickup route and grabbing the tunnel as you roll out
                                            And(
                                                can_movement(Movement.option_simple),
                                                Has(ItemName.GrappleBeam),
                                                can_spider_boost,
                                            ),
                                        ),
                                    ),
                                ),
                                # Get to the area with the fan
                                Or(
                                    # Through the screw blocks
                                    And(
                                        HasAll(ItemName.MorphBall, ItemName.ScrewAttack),
                                        Or(
                                            Has(ItemName.SpaceJump),
                                            Has(ItemName.HighJumpBoots) & can_wall_jump(WallJump.option_simple),
                                        ),
                                    ),
                                    # Into the morph tunnel
                                    # You can super jump in there but that needs thorns contact anyway which
                                    # the next condition covers
                                    can_climb_wall & can_bomb_block,
                                    # Up from the teleporter
                                    can_thorns(130) & can_bomb_block,
                                ),
                                # Get to the save station
                                Or(
                                    # Right path
                                    And(
                                        Has(ItemName.ScrewAttack),
                                        can_climb_shaft,
                                        Has(ItemName.HighJumpBoots) | can_super_jump(SuperJump.option_beginner),
                                    ),
                                    # Left path
                                    can_power_bomb,
                                ),
                                # Get to the door
                                can_climb_shaft,
                            ),
                        ),
                    ],
                    pickups=[
                        PickupData(
                            access_rule=can_spider_boost,
                        )
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.GrapplePuzzleMadness,
            id="collision_camera_006",
            regions=[
                RegionData(
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.TransportArea6.subregion("Bottom"),
                        ),
                        ExitData(
                            Door.Normal,
                            Area7.GrapplePuzzleFoyer.subregion("Top"),
                        ),
                        ExitData(
                            Door.Normal,
                            Area7.GrapplePuzzleFoyer.subregion("Prize"),
                            access_rule=And(
                                can_escape_grapple_puzzle_madness,
                                Has(ItemName.GrappleBeam),
                                can_bomb_block_near_ceiling,
                                can_any_missile,
                            ),
                        ),
                    ]
                )
            ],
        ),
        RoomData(
            Area7.SpiderBoostTunnelS,
            id="collision_camera_007",
            regions=[
                RegionData(
                    "Northeast",
                    exits=[
                        ExitData(
                            Door.Charge,
                            Area7.RobotRegime.subregion("Lower"),
                            access_rule=can_escape_spider_boost_tunnel_s_water.rule,
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Southeast"),
                            access_rule=can_bomb_block,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Northwest"),
                        ),
                    ],
                ),
                RegionData(
                    "Northwest",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Northeast"),
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.RobotRegime.subregion("Lower"),
                            access_rule=And(
                                can_shorter_shaft,
                                can_thorns_spider_tunnel_s,
                                # You need spring ball to jump low enough to not get ejected by the spikes LMAO
                                # Tougher with high jump but I think still doable with a small enough jump
                                Has(ItemName.SpringBall) & can_movement(Movement.option_intermediate),
                            ),
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.RobotRegime.subregion("Tunnels"),
                            access_rule=And(
                                Has(ItemName.GrappleBeam),
                                can_spider_boost,
                            ),
                        ),
                        ExitData(
                            Door.Charge,
                            Area7.RobotRetreat.subregion("Center"),
                        ),
                    ],
                ),
                RegionData(
                    "Southeast",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Northeast"),
                            access_rule=Or(
                                can_spider & can_bomb_block,
                                # Can IBJ out w/o PB but can't be bothered to put that in logic yet
                                can_climb_shaft & can_power_bomb,
                            ),
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Southwest"),
                            access_rule=Or(
                                can_power_bomb,
                                And(
                                    can_bomb,
                                    Or(
                                        can_spider,
                                        # Lay bomb as you fall through pit blocks then navigate around to grab the ledge
                                        can_movement(Movement.option_simple),
                                    ),
                                ),
                            ),
                        ),
                    ],
                ),
                RegionData(
                    "Southwest",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Southeast"),
                            access_rule=can_bomb_block,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.RobotRetreat.subregion("Grapple Block"),
                            access_rule=Has(ItemName.GrappleBeam),
                        ),
                    ],
                    pickups=[
                        PickupData(
                            access_rule=can_power_bomb,
                        )
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.LabTeleporterE,
            id="collision_camera_008",
            regions=[
                RegionData(
                    "Upper",
                    exits=[
                        ExitData(
                            Door.Gryncore,
                            Area7.RobotRegime.subregion("Lower"),
                        ),
                        ExitData(
                            Door.Locked,
                            Area7.WallfireWorkstation.subregion("Top"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Lower"),
                        ),
                    ],
                ),
                RegionData(
                    "Lower",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Upper"),
                            access_rule=Has(ItemName.ScrewAttack) | can_almost_high_ledge,
                        ),
                        ExitData(
                            Door.Gigadora,
                            Area7.OmegaSAccess.subregion("Right"),
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Bottom"),
                        ),
                    ],
                ),
                RegionData(
                    "Bottom",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Lower"),
                            access_rule=can_shorter_shaft,
                        ),
                        ExitData(
                            Door.Charge,
                            Area7.WallfireWorkstation.subregion("Save Station"),
                        ),
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.Omega2,
            id="collision_camera_009",
            regions=[
                RegionData(
                    exits=[
                        ExitData(
                            Door.Gigadora,
                            Area7.WallfireWorkstation.subregion("Arena"),
                        ),
                    ],
                    pickups=[
                        PickupData(
                            access_rule=can_combat_evolved_omega,
                        )
                    ],
                )
            ],
        ),
        RoomData(
            Area7.RobotRegime,
            id="collision_camera_010",
            regions=[
                RegionData(
                    "Lower",
                    exits=[
                        ExitData(
                            Door.Gryncore,
                            Area7.LabTeleporterE.subregion("Upper"),
                        ),
                        ExitData(
                            Door.Charge,
                            Area7.SpiderBoostTunnelS.subregion("Northeast"),
                            access_rule=can_escape_spider_boost_tunnel_s_water,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.SpiderBoostTunnelS.subregion("Northwest"),
                            access_rule=can_thorns_spider_tunnel_s,
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Upper"),
                            access_rule=can_escape_robot_regime_bottom.rule,
                        ),
                    ],
                ),
                RegionData(
                    "Upper",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Lower"),
                            access_rule=can_escape_robot_regime_bottom,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.SpiderBoostTunnelN.subregion("Tunnel"),
                            access_rule=can_climb_wall,
                        ),
                    ],
                    pickups=[
                        PickupData(
                            "Upper",
                            access_rule=can_climb_shaft & HasAll(ItemName.GrappleBeam, ItemName.MorphBall),
                        ),
                    ],
                ),
                RegionData(
                    "Tunnels",
                    exits=[
                        ExitData(
                            Door.Open,
                            Area7.SpiderBoostTunnelS.subregion("Northwest"),
                            access_rule=can_spider_boost,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Lower"),
                        ),
                    ],
                    pickups=[
                        # Spider boosting is expected to get anywhere near here
                        PickupData("Lower"),
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.TransportArea6,
            id="collision_camera_011",
            regions=[
                RegionData(
                    "Transport",
                    exits=[
                        ExitData(
                            Door.Elevator,
                            Area6.TransportArea7,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Tunnels"),
                            access_rule=can_power_bomb,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Left"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Top"),
                            access_rule=can_shorter_shaft,
                        ),
                    ],
                ),
                RegionData(
                    "Top",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Left"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Transport"),
                        ),
                        ExitData(
                            Door.Locked,
                            Area7.WallfireWorkstation.subregion("Bottom"),
                            access_rule=can_almost_higher_ledge,
                        ),
                    ],
                    pickups=[
                        PickupData(
                            "Alcove",
                            access_rule=can_almost_higher_ledge & can_any_missile,
                        )
                    ],
                ),
                RegionData(
                    "Tunnels",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Left"),
                            access_rule=can_bomb_block & can_climb_shaft,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Transport"),
                            access_rule=can_power_bomb,
                        ),
                    ],
                    pickups=[
                        PickupData(
                            "Tunnel",
                            access_rule=And(
                                CanEscape(
                                    Or(can_power_bomb, can_bomb_block & can_climb_shaft),
                                    f"{Area7.TransportArea6} tunnels",
                                ),
                                Has(ItemName.SuperMissile),
                                can_bomb_block,
                                Or(
                                    can_spider,
                                    And(
                                        can_climb_shaft,
                                        can_movement(Movement.option_intermediate),
                                    ),
                                ),
                            ),
                        )
                    ],
                ),
                RegionData(
                    "Left",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Tunnels"),
                            access_rule=can_bomb_block,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Transport"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Top"),
                            access_rule=can_shorter_shaft,
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Bottom"),
                            access_rule=can_escape_transport_to_area_6_bottom,
                        ),
                        ExitData(
                            Door.Normal,
                            Area7.LabTeleporterW,
                            access_rule=can_almost_high_ledge,
                        ),
                    ],
                    pickups=[
                        PickupData(
                            "Crystals",
                            access_rule=Has(ItemName.Hatchling) & can_bomb_block,
                        )
                    ],
                ),
                RegionData(
                    "Bottom",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Left"),
                            access_rule=can_combat_to_area_8 & can_escape_transport_to_area_6_bottom.rule,
                        ),
                        ExitData(
                            Door.Normal,
                            Area7.GrapplePuzzleMadness,
                            access_rule=can_combat_to_area_8 & can_almost_high_ledge,
                        ),
                    ],
                    pickups=[
                        PickupData(
                            "Pitfall Blocks",
                            access_rule=And(
                                can_combat_to_area_8,
                                can_power_bomb,
                                can_spider | Has(ItemName.PhaseDrift),
                            ),
                        )
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.OmegaSAccess,
            id="collision_camera_012",
            regions=[
                RegionData(
                    "Right",
                    exits=[
                        ExitData(
                            Door.Gigadora,
                            Area7.LabTeleporterE.subregion("Lower"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Center"),
                            access_rule=Has(ItemName.ScrewAttack) | can_thorns(25),
                        ),
                    ],
                ),
                RegionData(
                    "Center",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Right"),
                            access_rule=Has(ItemName.ScrewAttack) | can_thorns(25),
                        ),
                        ExitData(
                            Door.Normal,
                            Area7.OmegaS,
                            access_rule=can_climb_shaft,
                        ),
                    ],
                    pickups=[
                        PickupData(
                            access_rule=can_spider_boost,
                        )
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.OmegaS,
            id="collision_camera_013",
            regions=[
                RegionData(
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.OmegaSAccess.subregion("Center"),
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.OmegaSAccess.subregion("Right"),
                            access_rule=can_any_missile,
                        ),
                    ],
                    pickups=[
                        PickupData(
                            access_rule=can_combat_omega,
                        )
                    ],
                )
            ],
        ),
        RoomData(
            Area7.OmegaN,
            id="collision_camera_014",
            regions=[
                RegionData(
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.OmegaNAccess.subregion("Left"),
                        )
                    ],
                    pickups=[
                        PickupData(
                            access_rule=can_combat_omega,
                        )
                    ],
                )
            ],
        ),
        RoomData(
            Area7.OmegaNAccess,
            id="collision_camera_015",
            regions=[
                RegionData(
                    "Right",
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.RobotRetreat.subregion("Left Exit"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Left"),
                            access_rule=can_cross_omega_arena_north_access,
                        ),
                    ],
                ),
                RegionData(
                    "Left",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Right"),
                            access_rule=can_cross_omega_arena_north_access,
                        ),
                        ExitData(
                            Door.Normal,
                            Area7.OmegaN,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.RobotRetreat.subregion("Top"),
                            access_rule=can_power_bomb,
                        ),
                    ],
                    pickups=[
                        PickupData(
                            access_rule=can_power_bomb,
                        )
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.WallfireWorkstation,
            id="collision_camera_016",
            regions=[
                RegionData(
                    "Save Station",
                    exits=[
                        ExitData(
                            Door.Charge,
                            Area7.LabTeleporterE.subregion("Bottom"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Bottom"),
                            access_rule=can_power_bomb,
                        ),
                    ],
                ),
                RegionData(
                    "Bottom",
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.TransportArea6.subregion("Top"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Save Station"),
                            access_rule=can_power_bomb,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Climb"),
                            access_rule=can_high_ledge,  # DBJ needs a little horizontal movement
                        ),
                    ],
                ),
                RegionData(
                    "Climb",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Bottom"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Top"),
                            access_rule=And(
                                can_climb_wall,
                                can_damage_tough_enemy_ranged | can_jump_up_wallfire_workstation,
                            ),
                        ),
                    ],
                    pickups=[
                        PickupData(
                            access_rule=And(
                                can_any_missile,
                                Or(
                                    can_spider & can_damage_tough_enemy_ranged,
                                    And(
                                        Has(ItemName.MorphBall),
                                        can_damage_tough_enemy_ranged | can_jump_up_wallfire_workstation,
                                    ),
                                ),
                            )
                        )
                    ],
                ),
                RegionData(
                    "Top",
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.LabTeleporterE.subregion("Upper"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Climb"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Arena"),
                            access_rule=And(
                                can_cross_wallfire_workstation_top,
                                CanEscape(
                                    Or(
                                        can_climb_shaft & can_cross_wallfire_workstation_top,
                                        HasAll(ItemName.ScrewAttack, ItemName.MorphBall),
                                    ),
                                    Area7.Omega2,
                                ),
                            ),
                        ),
                    ],
                ),
                RegionData(
                    "Arena",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Top"),
                            access_rule=can_climb_shaft & can_cross_wallfire_workstation_top,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Climb"),
                            access_rule=Has(ItemName.ScrewAttack),
                        ),
                        ExitData(
                            Door.Gigadora,
                            Area7.Omega2,
                        ),
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.GrapplePuzzleFoyer,
            id="collision_camera_017",
            regions=[
                RegionData(
                    "Top",
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.GrapplePuzzleMadness,
                        ),
                        ExitData(
                            Door.Normal,
                            Area7.TransportArea8,
                        ),
                    ],
                ),
                RegionData(
                    "Prize",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Subregion("Top"),
                            access_rule=can_escape_grapple_puzzle_madness.rule,
                        )
                    ],
                    pickups=[
                        PickupData(),
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.RobotRetreat,
            id="collision_camera_018",
            regions=[
                RegionData(
                    "Bottom",
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.LabTeleporterW,
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Grapple Block"),
                            access_rule=can_climb_wall | can_climb_elevated_shaft,
                        ),
                    ],
                ),
                RegionData(
                    "Grapple Block",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Bottom"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Center"),
                            access_rule=can_climb_shaft,
                        ),
                    ],
                ),
                RegionData(
                    "Center",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Grapple Block"),
                        ),
                        ExitData(
                            Door.Charge,
                            Area7.SpiderBoostTunnelS.subregion("Northwest"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Left Exit"),
                            access_rule=can_climb_shaft,
                        ),
                    ],
                ),
                RegionData(
                    "Left Exit",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Center"),
                        ),
                        ExitData(
                            Door.Normal,
                            Area7.OmegaNAccess.subregion("Right"),
                        ),
                        ExitData(
                            Door.Open,
                            Subregion("Top"),
                            access_rule=Or(
                                can_ibj(IBJ.option_double),
                                can_bomb_block & can_spider,
                                can_bomb_block & can_shorter_shaft,  # Midair morph bomb
                            ),
                        ),
                    ],
                ),
                RegionData(
                    "Top",
                    exits=[
                        ExitData(
                            Door.Open,
                            Subregion("Left Exit"),
                            access_rule=can_bomb_block,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.SpiderBoostTunnelN.subregion("Puzzle"),
                            access_rule=can_bomb_block,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.SpiderBoostTunnelN.subregion("Tunnel"),
                            access_rule=can_bomb_block & can_short_shaft,
                        ),
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.SpiderBoostTunnelN,
            id="collision_camera_019",
            regions=[
                RegionData(
                    "Tunnel",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Area7.RobotRetreat.subregion("Top"),
                            access_rule=can_spider_boost,
                        ),
                        ExitData(
                            Door.MorphTunnel,
                            Area7.RobotRegime.subregion("Upper"),
                            access_rule=And(
                                can_spider_boost,
                                can_escape_robot_regime_bottom | can_movement(Movement.option_simple),
                            ),
                        ),
                    ],
                ),
                RegionData(
                    "Puzzle",
                    exits=[
                        ExitData(
                            Door.MorphTunnel,
                            Area7.RobotRetreat.subregion("Top"),
                            access_rule=can_bomb_block,
                        )
                    ],
                    pickups=[
                        PickupData(
                            access_rule=And(
                                Has(ItemName.MorphBall),
                                Has(ItemName.PhaseDrift) | can_spider_boost,
                                can_thorns(250),
                            )
                        )
                    ],
                ),
            ],
        ),
        RoomData(
            Area7.TransportArea8,
            id="collision_camera_021",
            regions=[
                RegionData(
                    exits=[
                        ExitData(
                            Door.Normal,
                            Area7.GrapplePuzzleFoyer.subregion("Top"),
                            access_rule=can_combat_to_area_8 & Has(ItemName.MorphBall),
                        ),
                        ExitData(
                            Door.Elevator,
                            Area8.TransportArea7,
                            access_rule=And(
                                can_combat_to_area_8,
                                Has(ItemName.MorphBall),
                                can_climb_shaft,
                            ),
                        ),
                    ]
                )
            ],
        ),
    ],
)

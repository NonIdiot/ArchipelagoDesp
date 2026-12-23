from dataclasses import dataclass
from Options import Choice, DeathLink, PerGameCommonOptions, Toggle, DefaultOnToggle, Range, OptionSet, OptionGroup


class Mods(OptionSet):
    """
    Which content mods to be played with.
    Valid options are Calamity and Fargo.
    If both are enabled, it is expected to be played with the Fargo's Souls DLC Mod.
    Playing with Fargo's Mutant Mod may add recipes or shop items that allow for out-of-logic skips if Fargo
    is not enabled here.
    """
    display_name = "Mods"
    valid_keys = {
        "Calamity",
        "Fargo"
    }

class Getfixedboi(Toggle):
    """
    Generation accomodates the secret, very difficult "getfixedboi" seed

    FOR THE BETA: Getfixedboi is not compatible with the following settings:
    - Princess goal enabled
    - NPC Rando enabled
    - Fargo's Souls enabled
    - Depth Randomization enabled
    - Researchsanity enabled
    If any of these apply, Getfixedboi will automatically be disabled during generation.
    """

    display_name = "getfixedboi Seed"


class Goal(Choice):
    """
    The victory condition for your run. Stuff after the goal will not be shuffled (if Shuffle Up To is default).
    Primordial Wyrm and Boss Rush are accessible relatively early, so consider "Items" or
    "Locations" accessibility to avoid getting stuck on the goal.

    FOR THE BETA: Note that the Wall of Flesh goal is intended to be played with NPC Rando or Depth Rando on.
    Otherwise, the generated game will be immediately goal-able.
    Deviantt goal can be goaled in sphere 1, it is intended to be played in very short syncs.
    """

    display_name = "Goal"
    option_deviantt = 0
    option_wall_of_flesh = 1
    option_mechanical_bosses = 2
    option_calamitas_clone = 3
    option_plantera = 4
    option_princess = 5
    option_golem = 6
    option_empress_of_light = 7
    option_lunatic_cultist = 8
    option_astrum_deus = 9
    option_moon_lord = 10
    option_providence_the_profaned_goddess = 11
    option_devourer_of_gods = 12
    option_eridanus_champion_of_cosmos = 13
    option_yharon_dragon_of_rebirth = 14
    option_zenith = 15
    option_abominationn = 16
    option_calamity_final_bosses = 17
    option_primordial_wyrm = 18
    option_mutant = 19
    option_boss_rush = 20
    option_soul_of_eternity = 21
    default = 1


class ShuffleUpTo(Choice):
    """
    Allows you to randomize checks past the set goal.
    Note that certain configurations may result in some checks only being accessible post-goal.
    """
    display_name = "Shuffle Up To"
    default = 0
    option_disable = 0
    option_mechanical_bosses = 2
    option_plantera = 4
    option_golem = 6
    option_lunatic_cultist = 8
    option_moon_lord = 10
    option_providence_the_profaned_goddess = 11
    option_devourer_of_gods = 12
    option_eridanus_champion_of_cosmos = 13
    option_yharon_dragon_of_rebirth = 14
    option_abominationn = 16
    option_calamity_final_bosses = 17
    option_mutant = 19
    option_all = -1

class RandomizeNPCs(DefaultOnToggle):
    """
    Randomizes all vanilla NPCs (other than Pets), putting them into the item pool. Fulfilling a certain NPC's recruit criteria rewards a check.
    """
    display_name = "Randomize NPCs"


class RandomizeDepth(Choice):
    """
    Randomizes the maximum depth you are able to traverse, initially restricting you to the Surface and Space layers.
    Receiving "Progressive Depth" items increments how many layers you can traverse downward, through the Underground, Cavern and Underworld respectively.
    Adds checks upon collecting the achievements "Into Orbit", "It's Getting Hot in Here" and "Rock Bottom".

    Use the gen safety option if you want structures and items that vary in spawn depth to require their deepest
    possible layer to be accessible.
    If you plan on playing on a small world, consider enabling gen_safety_small.
    """

    display_name = "Randomize Maximum Depth"
    option_off = 0
    option_on = 1
    option_gen_safety = 2
    option_gen_safety_small = 3
    default = 0


class EarlyAchievements(DefaultOnToggle):
    """If Normal Achievements are enabled, adds checks upon collecting early Pre-Hardmode achievements. Adds many sphere 1 checks."""

    display_name = "Early Pre-Hardmode Achievements"


class NormalAchievements(DefaultOnToggle):
    """
    Adds checks upon collecting achievements not covered by the other options. Achievements for
    clearing bosses and events are excluded.
    """

    display_name = "Normal Achievements"


class RareAchievements(Toggle):
    """
    If Normal Achievements are enabled, adds checks upon collecting grindy achievements involving rare enemies/drops.
    Additionally, (regardless of Normal Achievements), enabling this option allows for more grindy methods of obtaining existing checks.
    """

    display_name = "Rare Achievements"


class TimeAchievements(Toggle):
    """
    If Normal Achievements are enabled, adds checks upon collecting grindy achievements based on random time-based events, such as windy weather
    """

    display_name = "Time-based Achievements"


class CraftingAchievements(Toggle):
    """If Normal Achievements are enabled, adds checks upon collecting grindy achievements dedicated to crafting complex items"""

    display_name = "Crafting Achievements"


class GrindyAchievements(Toggle):
    """If Normal Achievements are enabled, adds checks upon collecting grindy achievements that otherwise require a lot of repetitive work"""

    display_name = "Grindy Achievements"


class FishingAchievements(Toggle):
    """
    Adds checks upon collecting fishing quest achievements (which requires 200 Fishing Quests to be completed).
    If enabled, will also enable fishing skips.
    """

    display_name = "Fishing Quest Achievements"


class Researchsanity(Range):
    """
    If set to a number above 0, this makes researching certain ingame items be AP locations.
    They are randomly selected out of a curated list, with a certain percentage guaranteed to be
    in Sphere 1. If set to a value above the amount of potential AP locations, it is reduced to
    however many are possible.
    
    Note that with some settings combinations, the total amount of Researchsanity locations may be
    slightly below the chosen value due to no possible item combination making a given location possible to get.
    (For instance, Princess Fish is removed if Fishing Skips are disabled, due to no possible way of
    obtaining it.)
    """
    display_name = "Researchsanity"
    range_start = 0
    range_end = 1000
    default = 0


class ResearchsanitySeed(Range):
    """
    If Researchsanity is enabled, this is the random seed that determines which ingame items are
    chosen to be AP locations. If set to 0, it will choose a random number.
    """
    display_name = "Researchsanity Seed"
    range_start = 0
    range_end = 999999
    default = 0

class ResearchLockedBehindItems(Choice):
    """
    If Researchsanity is enabled, this locks the ability to research certain types of ingame items behind AP items.
    The more AP items restrict research, the more multiworld spheres there may be.
    If there are not enough locations to account for them, the amount is reduced in order to allow for all progression.
    (These items are prioritized over the "Fill Extra Checks With" below.)
    """
    display_name = "Research Locked Behind Items"
    option_off = 0
    option_one_item_max = 1
    option_four_items_max = 2
    option_most_possible = 3
    default = 3


class FillExtraChecksWith(Choice):
    """
    Applies if you have achievements enabled. "Useful Items" helps to make the early game less grindy.
    Items are rewarded to all players in your Terraria world.
    """

    display_name = "Fill Extra Checks With"
    option_coins = 0
    option_useful_items = 1
    default = 1


class ShimmerSkips(Toggle):
    """
    Enables sequence breaks in logic requiring the use of Shimmer to transmute/uncraft items.
    """

    display_name = "Shimmer Skips"


class HealthLogic(DefaultOnToggle):
    """
    Guarantees you will not have to fight a boss/event without access to prior health upgrades.
    For each boss, the amount of health required is based on how much health the player is expected to have before fighting them.
    Mainly alters Calamity logic, and is based off the health recommendations made by the official wiki.
    """
    display_name = "Health Logic"


class HealthLogicHandicap(Range):
    """
    If health logic is on, this option allows you to reduce how many types of health consumables are needed before a boss.
    For example, if set to 0, Moon Lord will require Life Crystals/Fruits, Sanguine Tangerine, and Miracle Fruit.
    If set to -1, you only need Sanguine Tangerine or Miracle Fruit. If set to -2, neither are required.
    """
    display_name = "Health Handicap"
    range_start = -6
    range_end = 0
    default = 0


class FishingSkips(Toggle):
    """
    Considers fishing for obtaining certain resources. Automatically enabled if fishing_advancements is enabled.
    If disabled, certain achievements (like Black Mirror) may become inaccessible.
    """

    display_name = "Fishing Skips"


class CompressedPlaythrough(DefaultOnToggle):
    """
    (Mainly relevant for multiworld hosts, not players)
    Turn this on if you want the playthrough in the spoiler log to be compressed so it only shows the locations.
    Turn this off if you want the playthrough in the spoiler log to show both locations and events. 
    """
    display_name = "Compressed Playthrough"


ter_option_groups = [
    OptionGroup("Gamemode and Content", [
        Mods,
        Getfixedboi,
        Goal,
        ShuffleUpTo,
    ]),
    OptionGroup("Checks", [
        RandomizeNPCs,
        RandomizeDepth,
        EarlyAchievements,
        NormalAchievements,
        RareAchievements,
        TimeAchievements,
        CraftingAchievements,
        GrindyAchievements,
        FishingAchievements,
        Researchsanity,
        ResearchsanitySeed,
        ResearchLockedBehindItems,
    ]),
    OptionGroup("Items", [
        FillExtraChecksWith,
    ]),
    OptionGroup("Logic", [
        ShimmerSkips,
        HealthLogic,
        HealthLogicHandicap,
        FishingSkips,
    ]),
]

@dataclass
class TerrariaOptions(PerGameCommonOptions):
    mods: Mods
    getfixedboi: Getfixedboi
    goal: Goal
    shuffle_to: ShuffleUpTo
    randomize_npcs: RandomizeNPCs
    randomize_depth: RandomizeDepth
    early_achievements: EarlyAchievements
    normal_achievements: NormalAchievements
    rare_achievements: RareAchievements
    time_achievements: TimeAchievements
    crafting_achievements: CraftingAchievements
    grindy_achievements: GrindyAchievements
    fishing_achievements: FishingAchievements
    researchsanity: Researchsanity
    researchsanity_seed: ResearchsanitySeed
    research_locked_behind_items: ResearchLockedBehindItems
    fill_extra_checks_with: FillExtraChecksWith
    shimmer_skips: ShimmerSkips
    health_logic: HealthLogic
    health_logic_handicap: HealthLogicHandicap
    fishing_skips: FishingSkips
    compressed_playthrough: CompressedPlaythrough
    death_link: DeathLink

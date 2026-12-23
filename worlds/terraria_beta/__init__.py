# Look at `Rules.dsv` first to get an idea for how this works

import copy
import dataclasses
import logging
import math
import random
from typing import Union, Tuple, List, Dict, Set, override

from Options import NumericOption
from rule_builder.cached_world import CachedRuleBuilderWorld
from rule_builder.field_resolvers import FromWorldAttr
from worlds.AutoWorld import WebWorld, World
from BaseClasses import Region, ItemClassification, Tutorial, CollectionState, Spoiler, MultiWorld, ThreadBarrierProxy
from rule_builder.options import OptionFilter
from rule_builder.rules import Has, HasAny, HasAll, True_, False_, And, Or, Rule, TWorld, HasFromList, Filtered, \
    HasAnyCount, NestedRule
from .Flags import (
    invalid_flag,
    is_location_is_item, list_flags, tuple_list_flags
)
from .Checks import (
    TerrariaItem,
    TerrariaLocation,
    Condition,
    goals,
    entries,
    entry_indices,
    labels,
    rewards,
    item_name_to_id,
    location_name_to_id,
    loc_to_item,
    flag_to_items,
    COND_ITEM,
    COND_LOC,
    COND_FN,
    COND_GROUP, OUT_OF_LOGIC,
)
from .Options import TerrariaOptions, Goal, ter_option_groups, RandomizeNPCs, Mods, RareAchievements, \
    TimeAchievements, HealthLogic, Getfixedboi, ShimmerSkips, FishingSkips, Researchsanity, \
    ResearchLockedBehindItems, RandomizeDepth


class TerrariaWeb(WebWorld):
    tutorials = [
        Tutorial(
            "Multiworld Setup Guide",
            "A guide to setting up the Terraria randomizer connected to an Archipelago Multiworld.",
            "English",
            "setup_en.md",
            "setup/en",
            ["Seldom"],
        )
    ]
    option_groups = ter_option_groups


class TerrariaSpoiler(Spoiler):
    def hidden_locations(self) -> Set[str]:
        hidden = set()

        for loc in self.multiworld.get_filled_locations():
            if self.multiworld.game[loc.player] != "Terraria Beta":
                continue

            options = self.multiworld.worlds[loc.player].options
            if not options.compressed_playthrough.value or not loc.is_event:
                continue

            entry = entries[entry_indices[loc.name]]
            if options.health_logic.value and ("Health" in entry.flags or "Quarter Fruit" in entry.flags):
                continue

            hidden.add(loc.name + f" ({self.multiworld.get_player_name(loc.player)})" if self.multiworld.players > 1 else loc.name)

        return hidden

    def create_playthrough(self, create_paths: bool = True) -> None:
        super().create_playthrough(create_paths)

        hidden_locs = self.hidden_locations()

        visible_spheres = []

        for sphere in sorted(int(num) for num in self.playthrough if num != "0"):
            sphere = self.playthrough[str(sphere)]
            visible = {
                loc: item
                for loc, item in sphere.items()
                if loc not in hidden_locs
            }

            if visible:
                visible_spheres.append(visible)

        self.playthrough = {
            "0": self.playthrough.get("0", []),
            **{
                str(num): sphere
                for num, sphere in enumerate(visible_spheres, start=1)
            },
        }

        if create_paths:
            self.paths = {
                location: path
                for location, path in self.paths.items()
                if location not in hidden_locs
            }


class TerrariaWorld(CachedRuleBuilderWorld):
    """
    Terraria is a 2D multiplayer sandbox game featuring mining, building, exploration, and combat.
    Features 18 bosses and 4 classes.
    """
    game = Checks.game_name
    web = TerrariaWeb()
    options_dataclass = TerrariaOptions
    options: TerrariaOptions

    item_name_to_id = item_name_to_id
    location_name_to_id = location_name_to_id

    item_name_groups = {
        "Flags": set(flag_to_items["Item"]),
        "NPCs": set(flag_to_items["Npc"]),
        "Rewards": set(rewards.keys()),
    }

    location_name_groups = {
        "Bosses and Events": set(flag_to_items["Location"]),
        "Achievements": set(flag_to_items["Achievement"]).union(set(flag_to_items["Depth Achievement"])),
        "NPCs": set(flag_to_items["Npc"]),
        "Researchsanity Locations": set(flag_to_items["Research"]),
    }

    entries = entries
    entry_indices = entry_indices

    calamity = False
    fargo = False
    getfixedboi = False

    is_ut = False
    ut_can_gen_without_yaml = True

    required_client_version = (0, 6, 210)

    def __init__(self, multiworld: MultiWorld, player: int):
        super().__init__(multiworld, player)
        self.progression = set()
        self.useful_if_not_progression = set()
        self.npcs_to_randomize = set()

        self.ter_items: List[str]
        self.ter_locations: List[str]
        self.bad_events = set()
        self.ter_rules = dict()

        self.ter_goals: Dict[str, str]
        self.goal_items: Set[str]
        self.goal_locations: Set[str]

    # Yamlless UT Support
    @staticmethod
    def interpret_slot_data(slot_data: Dict[str, object]) -> Dict[str, object]:
        return {
            "goal": slot_data["goal_option"],
            "shuffle_to": slot_data["shuffle_to_option"],
            "death_link": slot_data["deathlink"],
            "mods": slot_data["mods"],
            "getfixedboi": slot_data["getfixedboi"],
            "randomize_npcs": slot_data["npc_rando"],
            "randomize_depth": slot_data["depth_rando"],
            "early_achievements": slot_data["early_achievements"],
            "normal_achievements": slot_data["normal_achievements"],
            "rare_achievements": slot_data["rare_achievements"],
            "time_achievements": slot_data["time_achievements"],
            "crafting_achievements": slot_data["crafting_achievements"],
            "grindy_achievements": slot_data["grindy_achievements"],
            "fishing_achievements": slot_data["fishing_achievements"],
            "fishing_skips": slot_data["fishing_skips"],
            #region Researchsanity4
            "researchsanity": slot_data["researchsanity"],
            "researchsanity_seed": slot_data["researchsanity_seed"],
            "research_locked_behind_items": slot_data["research_locked_behind_items"],
            #endregion
            "fill_extra_checks_with": slot_data["fill_extra_checks_with"],
            "shimmer_skips": slot_data["shimmer_skips"],
            "health_logic": slot_data["health_logic"],
            "health_logic_handicap": slot_data["health_logic_handicap"],
        }
    
    def generate_early(self) -> None:
        self.is_ut = getattr(self.multiworld, "generation_is_fake", False)
        
        # UT passes the connected slot's options through re_gen_passthrough when
        # generating the world without a YAML. Restore those options before generation.
        passthrough = getattr(self.multiworld, "re_gen_passthrough", {})
        
        if self.game in passthrough:
            slot_data = passthrough[self.game]

            for option_name, value in slot_data.items():
                if option_name not in self.options_dataclass.type_hints:
                    continue
                
                option_type = self.options_dataclass.type_hints[option_name]
                setattr(self.options, option_name, option_type.from_any(value))
        
        if not isinstance(self.multiworld.spoiler, TerrariaSpoiler):
            self.multiworld.spoiler = TerrariaSpoiler(self.multiworld)
        
        self.glitches_item_name = OUT_OF_LOGIC
        
        #region Researchsanity5
        for gole in goals:
            logging.warning("Terraria (Beta) says (Code NonIdiot006): "+str(gole))
        logging.warning("Terraria (Beta) says (Code NonIdiot007): "+str(goals[self.options.goal.value]))
        #endregion

        goal, goal_locations = goals[self.options.goal.value]
        slot_name = self.multiworld.player_name[self.player]
        match self.options.shuffle_to.value:
            case 0:
                pass
            case -1:
                goal = 0
            case _:
                if self.options.shuffle_to.value < self.options.goal.value:
                    logging.warning(f"SLOT {slot_name}: \"Shuffle To\" value ({Goal.name_lookup[self.options.shuffle_to.value]}) was set earlier than the goal ({Goal.name_lookup[self.options.goal.value]}); ignoring")
                else:
                    goal, _ = goals[self.options.shuffle_to.value]
        ter_goals = {}
        goal_items = set()

        for location in goal_locations:
            if location == "Wall of Flesh" and not self.options.randomize_npcs.value:
                logging.warning(
                    f"SLOT {slot_name}: goal 'Wall of Flesh' was enabled was selected with NPC Randomization disabled. The resulting game will be goalable from Sphere 1."
                )
            flags = entries[entry_indices[location]].flags
            if "Calamity" not in self.options.mods.value and "Calamity" in flags:
                logging.warning(
                    f"SLOT {slot_name}: goal `{Goal.name_lookup[self.options.goal.value]}`, which requires Calamity, was selected with Calamity disabled; enabling Calamity"
                )
                self.options.mods.value.add("Calamity")
            if "Fargo" not in self.options.mods.value and "Fargo" in flags:
                logging.warning(
                    f"SLOT {slot_name}: goal `{Goal.name_lookup[self.options.goal.value]}`, which requires Fargo, was selected with Fargo disabled; enabling Fargo"
                )
                self.options.mods.value.add("Fargo")
            if location == "Soul of Eternity" and not self.options.fishing_skips.value:
                logging.warning(
                    f"SLOT {slot_name}: goal 'Soul of Eternity' was enabled was selected with Fishing Logic disabled; enabling "
                )
                self.options.fishing_skips.value = 1

            if "Npc" in flags:
                event = location
            else:
                #region Researchsanity6
                if ("Research" in flags or "ResearchItem" in flags):
                    event = location
                else:
                    event = flags.get("Item") or f"Post-{location}"
                #logging.warning("Terraria (Beta) says (Code NonIdiot030_3): "+str(event)+" "+str(location))
                #endregion
            ter_goals[event] = location
            goal_items.add(event)
            
        if self.options.fishing_achievements.value and not self.options.fishing_skips.value:
            logging.warning(
                f"SLOT {slot_name}: Fishing Advancements are enabled but not Fishing Skips; enabling Fishing Skips"
            )
            self.options.fishing_skips.value = 1

        if self.options.getfixedboi:
            incompatible_options = []
            if "Princess" in goal_items:
                incompatible_options.append("Princess goal")
            if self.options.randomize_npcs:
                incompatible_options.append("NPC Randomization")
            if "Fargo" in self.options.mods.value:
                incompatible_options.append("Fargo")
            if self.options.randomize_depth:
                incompatible_options.append("Depth Randomization")
            #region Researchsanity7
            if self.options.researchsanity.value > 0:
                incompatible_options.append("Researchsanity")
            #endregion

            if incompatible_options:
                logging.warning(f"SLOT {slot_name}: getfixedboi mode is enabled with the following incompatible options:\n"
                                f" - {'\n - '.join(incompatible_options)}\n"
                                f"Disabling getfixedboi.")
                self.options.getfixedboi.value = 0

        valid_entries = entries[:goal] if goal != 0 else entries

        location_count = 0
        locations = []
        item_count = 0
        items = []

        events = []

        for entry in valid_entries:

            if invalid_flag(entry.flags, self.options) and entry.name not in goal_locations:
                continue

            #region Researchsanity18
            if entry.flags.__contains__("ResearchGroup"):#entry.flags.__contains__("ResearchItem") or 
                self.useful_if_not_progression.update({entry.name})
            #endregion

            built_rule = entry.rule.resolve(self)
            self.ter_rules[entry.name] = built_rule

            is_loc, is_item = is_location_is_item(entry.flags, self.options)

            # useful for logging what is and isn't an item/location. fills up the generation log a TON though.
            #logging.info("Terraria (Beta) says (Code NonIdiot002) "+rule.name+": Is a location? "+str(is_loc)+" Is an item?"+str(is_item))

            if is_loc:
                location_count += 1
                locations.append(entry.name)
                if "Npc" in entry.flags:
                    self.npcs_to_randomize.add(entry.name)
            if is_item and not ("Achievement" in entry.flags and entry.name not in goal_locations):
                # Item
                item_amount = next((amount for item, amount in flag_to_items["Progressive Item"] if item == entry.name), 1)
                for i in range(item_amount):
                    item_count += 1
                    if entry.name not in goal_locations:
                        items.append(entry.name)
            elif not is_loc and not is_item:
                # Event
                #logging.info("Terraria (Beta) says (Code NonIdiot027) "+entry.name+" "+str("Research" in entry.flags)+" "+str("Item" in entry.flags))
                locations.append(entry.name)
                events.append(entry.name)
                items.append(entry.name)
                
        
        #region Researchsanity17 i just moved this here try ctrl zto move under while True
        # this is here to make sure all items fit. totalChecksThere is set to location_count minus the amount of non-"Can Research" items.
        totalChecksThere = location_count-(item_count-20)
        rules_set_progression = 0
        removable_researchsanity_items = []
        self.useful_if_not_progression = set()
        bad_items = set()
        for entry in valid_entries:
            if invalid_flag(entry.flags, self.options) and entry.name not in goal_locations:
                # very buggy. dont use this log -NonIdiot
                #logging.info("Terraria (Beta) says (Code NonIdiot004): "+entry.name+" is invalid.")
                continue
            is_loc, is_item = is_location_is_item(entry.flags, self.options)

            if entry.flags.__contains__("ResearchItem"):
                if not is_loc and is_item:
                    removable_researchsanity_items.append(entry)
        # Note: if you modify what the "Can Research X" items do, modify the "totalChecksThere<X"s, "do_progression_instead=[X]"s, and "remove_these_items=[X]" accordingly. Also be sure to change it in the client too in "Systems/Data/SlotData.cs". -NonIdiot
        if (totalChecksThere<18 or self.options.research_locked_behind_items.value < 3):
            # if there are less than enough for the FULL list of categories, it is truncated to 3 of the somewhat-biggest, and a combination of the rest, totalling 4.
            do_progression_instead = ["Can Research Stackable Items","Can Research 1-To-Research Accessories","Can Research 1-To-Research Weapons","Can Research 1-To-Research Other Items"]
            if (totalChecksThere<4 or self.options.research_locked_behind_items.value < 2):
                # however, if theres not even enough for those 4, it just packs everything into one item. it's not like it'll bring a bunch of locations in logic at once, right?
                do_progression_instead = ["Can Research All Items"]
                if (totalChecksThere<1 or self.options.research_locked_behind_items.value == 0):
                    # and if it specifically doesn't want ANY researching locked, it does THIS.
                    do_progression_instead = []
            # then its removal time
            for num in range(0,len(removable_researchsanity_items)):
                if (removable_researchsanity_items[num].name in do_progression_instead):
                    self.useful_if_not_progression.update({removable_researchsanity_items[num].name})
                else:
                    bad_items.update({removable_researchsanity_items[num].name})
            rules_set_progression = -1*len(do_progression_instead)
        else:
            remove_these_items = ["Can Research All Items","Can Research Stackable Items"]
            # but if there IS enough room, just go as usual.
            for entry in valid_entries:
    
                if invalid_flag(entry.flags, self.options) and entry.name not in goal_locations:
                    continue

                # disables these two items, as the other 18 items are present
                if entry.name in remove_these_items:
                    bad_items.update({entry.name})
                    logging.info("Terraria (Beta) says (Code NonIdiot021) "+entry.name)
                    continue

                if entry.flags.__contains__("ResearchItem"):
                    self.useful_if_not_progression.update({entry.name})
                    rules_set_progression += 1
                    logging.info("Terraria (Beta) says (Code NonIdiot022) "+entry.name)
                # make sure the item isn't removed by pointless_events,
                #if rule.flags.__contains__("ResearchGroup"):#rule.flags.__contains__("Research") or 
                #    mark_progression(rule.conditions,"A03_"+entry.name)
                #    # then only TRULY mark the items as progression or useful.
        # useful for debugging how many items are removed by the above function -NonIdiot
        #logging.info("Terraria (Beta) says (Code NonIdiot005) "+str(totalChecksThere)+" "+str(self.options.research_locked_behind_items.value)+" "+str(rules_set_progression))
        #endregion

        # This block evaluates for bad events, or events that will always be false
        # given the current option configuration.
        # See also: The custom HasValid rule
        while True:
            new_baddies = set()
            for name in self.ter_rules.keys():
                if name in self.bad_events:
                    continue
                item_dependents = self.ter_rules[name].item_dependencies().keys()
                if self.bad_events.intersection(item_dependents):
                    self.ter_rules[name] = entries[entry_indices[name]].rule.resolve(self)
                if self.ter_rules[name].always_false:
                    new_baddies.add(name)
            if not new_baddies:
                break
            self.bad_events.update(new_baddies)

        #region Researchsanity8
        # percentageOfSphereOne is an unchanging variable. Probably pretty easy to make this an option, but I figure I'll keep it this way for now. -NonIdiot
        # to note, the "sphereOne" is not actually looking at requirements, but rather if it is tagged with the "SphereOneResearch" flag, which is only placed on locations that are GUARANTEED to be Sphere One (ignoring "Can Research") no matter the options. If added as an option, be sure to mention this in the YAML. -NonIdiot
        percentageOfSphereOne = 15

        # this for loop basically just fills the "potential_researchsanity_entries" list with non-"Item" Rules that are researchsanity ones.
        potential_researchsanity_entries = []
        for entry in valid_entries:
            if entry.name in self.bad_events or entry.name in bad_items:
                continue

            if invalid_flag(entry.flags, self.options) and entry.name not in goal_locations:
                # very buggy. dont use this log -NonIdiot
                #logging.info("Terraria (Beta) says (Code NonIdiot004): "+entry.name+" is invalid.")
                continue
            is_loc, is_item = is_location_is_item(entry.flags, self.options)

            if entry.flags.__contains__("Research"):
                if is_loc and not is_item:
                    potential_researchsanity_entries.append(entry)
        #endregion

        bad_locs = set()
        #region Researchsanity9
        # can i use "self.options.researchsanity" instead of "self.options.researchsanity.value > 0"? the world may never know... -NonIdiot
        if self.options.researchsanity.value > 0:
            # if seed is 0, make it not 0. hopefully this never occurs during UT fake gen, but if it does and it causes errors, i can just self.is_ut.
            if self.options.researchsanity_seed.value == 0:
                self.options.researchsanity_seed.value = self.random.randrange(1,999999)

            # then it gets shuffled via the function
            potential_researchsanity_entries = self.shuffle_with_seed(potential_researchsanity_entries,self.options.researchsanity_seed.value)

            # and it is split between two Lists
            potential_researchsanity_sphereone_entries = []
            potential_researchsanity_nonsphereone_entries = []
            for rule in potential_researchsanity_entries:
                if "SphereOneResearch" in rule.flags:
                    potential_researchsanity_sphereone_entries.append(rule)
                else:
                    potential_researchsanity_nonsphereone_entries.append(rule)
            
            # sphere one is removed first (to note, ceil is used on sphereOne and floor is used on nonSphereOne)
            sphereOneWanted = math.ceil(self.options.researchsanity.value*(percentageOfSphereOne/100))
            sphereOnePossible = len(potential_researchsanity_sphereone_entries)
            sphereOneRemoved = 0
            sphereOneToPutInLog = []
            if (sphereOneWanted < sphereOnePossible):
                for num in range(0,sphereOneWanted):
                    sphereOneToPutInLog.append(str(potential_researchsanity_sphereone_entries[num].name).removeprefix("Researchsanity - "))
                for num in range(sphereOneWanted,sphereOnePossible):
                    sphereOneRemoved += 1
                    bad_locs.update({potential_researchsanity_sphereone_entries[num].name})
            else:
                for num in range(0,sphereOnePossible):
                    sphereOneToPutInLog.append(str(potential_researchsanity_sphereone_entries[num].name).removeprefix("Researchsanity - "))

            # then non-sphere one
            nonSphereOneWanted = math.floor(self.options.researchsanity.value*((100-percentageOfSphereOne)/100))
            nonSphereOnePossible = len(potential_researchsanity_nonsphereone_entries)
            nonSphereOneRemoved = 0
            nonSphereOneToPutInLog = []
            if (nonSphereOneWanted < nonSphereOnePossible):
                for num in range(0,nonSphereOneWanted):
                    nonSphereOneToPutInLog.append(str(potential_researchsanity_nonsphereone_entries[num].name).removeprefix("Researchsanity - "))
                for num in range(nonSphereOneWanted,nonSphereOnePossible):
                    nonSphereOneRemoved += 1
                    bad_locs.update({potential_researchsanity_nonsphereone_entries[num].name})
            else:
                for num in range(0,nonSphereOnePossible):
                    nonSphereOneToPutInLog.append(str(potential_researchsanity_nonsphereone_entries[num].name).removeprefix("Researchsanity - "))

            # now, we classify all the AP items
            # never mind, that's done right before pointless_events now
            #rules_set_progression = 0
            #totalChecksThere = min(sphereOneWanted,sphereOnePossible)+min(nonSphereOneWanted,nonSphereOnePossible)


            # this is used to debug the Researchsanity functionality. uncomment if you are working on something researchsanity-related. -NonIdiot
            logging.info("Terraria (Beta) says (Code NonIdiot001):"\
                         +"\nFor Researchsanity"\
                         +"\nPotential Locations: "+str(len(potential_researchsanity_entries))\
                         +"\nRemovable Items: "+str(len(removable_researchsanity_items))\
                         +"\nAmount of Sphere One that YAML wants: "+str(sphereOneWanted)\
                         +"\nAmount of possible Sphere One Locations: "+str(sphereOnePossible)\
                         +"\nAmount of Sphere One Locations Disabled: "+str(sphereOneRemoved)\
                         +"\nAmount of Non-Sphere One that YAML wants: "+str(nonSphereOneWanted)\
                         +"\nAmount of possible Non-Sphere One Locations: "+str(nonSphereOnePossible)\
                         +"\nAmount of Non-Sphere One Locations Disabled: "+str(nonSphereOneRemoved)\
                         +"\nSeed Used: "+str(self.options.researchsanity_seed.value)\
                         +"\nBad Items: "+str(len(bad_items))\
                         +"\nrules_set_progression: "+str(rules_set_progression)\
                         +"\nAll Sphere One Locations Allowed (Length "+str(len(sphereOneToPutInLog))+"): "+str(", ".join(sphereOneToPutInLog))\
                         +"\nAll Non-Sphere One Locations Allowed (Length "+str(len(nonSphereOneToPutInLog))+"): "+str(", ".join(nonSphereOneToPutInLog))\
                         )
        #endregion

        bad_locs_researchsanity = set()
        bad_locs_researchsanity_two = set()
        for loc in locations:
            if loc not in events:
                self.ter_rules[loc] = entries[entry_indices[loc]].rule.resolve(self)
                if loc in bad_locs:
                    bad_locs_researchsanity_two.add(loc)
                elif self.ter_rules[loc].always_false:
                    bad_locs.add(loc)
                    if str(loc).startswith("Researchsanity - "):
                        bad_locs_researchsanity.add(loc) # this is here in case i don't wanna spam the log with researchsanity-disabled stuff
        bad_locs_shown = bad_locs.difference(bad_locs_researchsanity).difference(bad_locs_researchsanity_two)
        if bad_locs_shown:
            logging.warning(f"SLOT {slot_name}: The following locations are inaccessible due to your config, and will be removed:\n"
                            f" - {'\n - '.join(bad_locs_shown)}")
        if bad_locs_researchsanity:
            if True: # set to True if you want a full list
                logging.warning(f"SLOT {slot_name}: The following locations are inaccessible due to Researchsanity plus your config, and will be removed:\n"
                                f" - {'\n - '.join(bad_locs_researchsanity)}")
            else:
                logging.warning(f"SLOT {slot_name}: Additionally, {len(bad_locs_researchsanity)} locations are inaccessible from Researchsanity plus your config.")
        if bad_locs_researchsanity_two:
            logging.info(f"SLOT {slot_name}: Also, {len(bad_locs_researchsanity_two)} Researchsanity locations were not randomly included. This is normal.")

        # marking items referenced in events_to_evaluate as progression (in case "marking locations as progression" misses it)
        def mark_progression(rule: Rule.Resolved, name: str):
            item_deps = list(rule.item_dependencies().keys())
            while item_deps:
                next_item = item_deps.pop(0)
                #logging.info("Terraria (Beta) says (Code NonIdiot029) "+next_item+" added to self.progression from "+name)
                if next_item in self.progression:
                    continue
                self.progression.add(next_item)
                if next_item in events:
                    for itm in self.ter_rules[next_item].item_dependencies().keys():
                        item_deps.append(itm)

        for name in goal_locations:
            self.progression.add(loc_to_item[name])
            mark_progression(self.ter_rules[name],"A01_"+name)

        # culling bad locations, marking locations as progression
        removed_locs = [loc for loc in locations if (loc in bad_locs)]# or loc in self.bad_events
        location_count -= len(removed_locs)
        locations = [loc for loc in locations if (loc not in removed_locs)]
        for loc in locations:
            #logging.info("Terraria (Beta) says (Code NonIdiot026) "+loc+" is Location, Is Event?: "+str(loc in events))
            if loc not in events:
                self.progression.add(loc_to_item[loc])
                mark_progression(self.ter_rules[loc],"A02_"+loc)
        # culling bad events
        #removed_events = [i for i in events if (i in self.bad_events and event not in self.useful_if_not_progression)]
        #location_count -= len(removed_events)
        #item_count -= len(removed_events)
        #events = [i for i in events if (i not in removed_events)]
        # culling bad items
        removed_items = [i for i in items if (i in bad_items)]
        item_count -= len(removed_items)
        items = [i for i in items if (i not in removed_items)]

        # culling events
        pointless_events = [event for event in events if ((loc_to_item[event] not in self.progression or event in self.bad_events) and event not in self.useful_if_not_progression)]
        for event in pointless_events:
            locations.remove(event)
            items.remove(loc_to_item[event])
            location_count -= 1
            item_count -= 1

        # rewards filling in the rest of the unfilled locations
        ordered_rewards = [
            reward
            for reward in labels["ordered"]
            if ("Calamity" in self.options.mods.value or "Calamity" not in rewards[reward])
            and ("Fargo" in self.options.mods.value or "Fargo" not in rewards[reward])
        ]
        while (
                self.options.fill_extra_checks_with.value == 1
                and item_count < location_count
                and ordered_rewards
        ):
            items.append(ordered_rewards.pop(0))
            item_count += 1
        random_rewards = [
            reward
            for reward in labels["random"]
            if ("Calamity" in self.options.mods.value or "Calamity" not in rewards[reward])
            and ("Fargo" in self.options.mods.value or "Fargo" not in rewards[reward])
        ]
        # better to have this as self.random instead of self.multiworld.random -NonIdiot
        self.random.shuffle(random_rewards)
        while (
                self.options.fill_extra_checks_with.value == 1
                and item_count < location_count
                and random_rewards
        ):
            items.append(random_rewards.pop(0))
            item_count += 1
        while item_count < location_count:
            items.append("Reward: Coins")
            item_count += 1

        # final setting of things
        self.ter_items = items
        self.ter_locations = locations

        self.ter_goals = ter_goals
        self.goal_items = goal_items
        self.goal_locations = goal_locations

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)

        for location in self.ter_locations:
            entry = entries[entry_indices[location]]
            is_location, is_item = is_location_is_item(entry.flags, self.options)
            if is_location:
                location_id = location_name_to_id.get(location)
            else:
                location_id = None

            menu.locations.append(
                TerrariaLocation(
                    self.player, location, location_id, menu
                )
            )

        self.multiworld.regions.append(menu)

    def create_item(self, name: str) -> TerrariaItem:
        if name in self.progression:
            logging.info("Terraria (Beta) says (Code NonIdiot025_0) "+name+" is Progression")
            classification = ItemClassification.progression
        elif name in self.useful_if_not_progression: # reason this doesnt work is because self.progression is instantiated BEFORE stuff is removed, so if it's used in ANYTHING (regardless if that location is in the final multiworld) it is Progression. i think??
            logging.info("Terraria (Beta) says (Code NonIdiot025_1) "+name+" is Useful")
            classification = ItemClassification.useful
        else:
            logging.info("Terraria (Beta) says (Code NonIdiot025_2) "+name+" is Filler")
            classification = ItemClassification.filler

        return TerrariaItem(name, classification, item_name_to_id[name], self.player)

    def create_items(self) -> None:
        for item in self.ter_items:
            if (entry_index := entry_indices.get(item)) is not None:
                entry = entries[entry_index]
                _, is_item = is_location_is_item(entry.flags, self.options)
                if "Item" in entry.flags:
                    if ("Research" in entry.flags or "ResearchItem" in entry.flags):
                        name = item
                    else:
                        name = entry.flags.get("Item") or f"Post-{item}"
                    #logging.warning("Terraria (Beta) says (Code NonIdiot030_4): "+str(item)+" "+str(name))
                elif is_item:
                    name = item
                else:
                    continue
            else:
                name = item

            self.multiworld.itempool.append(self.create_item(name))

        locked_items = {}

        for location in self.ter_locations:
            entry = entries[entry_indices[location]]
            #if "Location" not in entry.flags and "Achievement" not in entry.flags \
            #        and not ("Research" in entry.flags and self.options.researchsanity.value) \
            #        and not ("Npc" in entry.flags and self.options.randomize_npcs.value):
            is_loc, _ = is_location_is_item(entry.flags, self.options)
            if not is_loc:
                if location in self.progression:
                    classification = ItemClassification.progression
                else:
                    classification = ItemClassification.useful

                locked_items[location] = TerrariaItem(
                    location, classification, None, self.player
                )

        for item, location in self.ter_goals.items():
            locked_items[location] = self.create_item(item)
        for location, item in locked_items.items():
            self.multiworld.get_location(location, self.player).place_locked_item(item)

    def set_rules(self) -> None:
        for location_name in self.ter_locations:
            location = self.multiworld.get_location(location_name, self.player)
            self.set_rule(location, entries[entry_indices[location_name]].rule)
        
        # UT won't recognize you're in go mode because it checks if you have the Post-Boss flags.
        # To fix this we check if we can reach the goal locations.
        if self.is_ut:
            self.set_completion_rule(lambda state: all(state.can_reach_location(loc, self.player) for loc in self.goal_locations))
        else:
            self.set_completion_rule(HasAll(*self.goal_items))

    def fill_slot_data(self) -> Dict[str, object]:
        return {
            "goal": list(self.goal_locations),
            "deathlink": bool(self.options.death_link),
            "version": list(self.required_client_version),
            "mods": list(self.options.mods.value),
            "calamity": int("Calamity" in self.options.mods.value),
            "fargo": int("Fargo" in self.options.mods.value),
            "getfixedboi": self.options.getfixedboi.value,
            "npc_rando": self.options.randomize_npcs.value,
            "depth_rando": self.options.randomize_depth.value,
            "randomize_npcs": list(self.npcs_to_randomize),
            "goal_option": self.options.goal.value,
            "shuffle_to_option": self.options.shuffle_to.value,
            "early_achievements": self.options.early_achievements.value,
            "normal_achievements": self.options.normal_achievements.value,
            "rare_achievements": self.options.rare_achievements.value,
            "time_achievements": self.options.time_achievements.value,
            "crafting_achievements": self.options.crafting_achievements.value,
            "grindy_achievements": self.options.grindy_achievements.value,
            "fishing_achievements": self.options.fishing_achievements.value,
            "fishing_skips": self.options.fishing_skips.value,
            #region Researchsanity12
            "researchsanity": self.options.researchsanity.value,
            "researchsanity_seed": self.options.researchsanity_seed.value,
            "research_locked_behind_items": self.options.research_locked_behind_items.value,
            #endregion
            "fill_extra_checks_with": self.options.fill_extra_checks_with.value,
            "shimmer_skips": self.options.shimmer_skips.value,
            "health_logic": self.options.health_logic.value,
            "health_logic_handicap": self.options.health_logic_handicap.value,
        }

    #region Researchsanity15
    def shuffle_with_seed(self, array: list, seed: int = None) -> list:
        if seed is None:
            seed = random.randint(1, 0xFFFE)

        randome = ThreadBarrierProxy(random.Random(seed))
        shuffled = array
        randome.shuffle(array)
        return shuffled

        #length_ = len(array)
        #shuffled = [0]*length_
        #seed_pos = seed ^ 0xFFFF

        #for i in list(reversed(range(length_))):
        #    index = seed_pos % (i + 1)
        #    shuffled[i] = array.pop(index)

        #return shuffled
    #endregion
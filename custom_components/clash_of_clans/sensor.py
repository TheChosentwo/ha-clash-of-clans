from datetime import datetime, timezone

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN

import logging

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]

    entities = []
    for player_tag in coordinator.player_tags:
        entities.extend(
            [
                ClashPlayerInfoSensor(coordinator, player_tag),
                ClashPlayerTrophiesSensor(coordinator, player_tag),
                ClashPlayerTownHallLevelSensor(coordinator, player_tag),
                ClashPlayerBuilderHallLevelSensor(coordinator, player_tag),
                ClashPlayerExperienceLevelSensor(coordinator, player_tag),
                ClashPlayerDonationsSensor(coordinator, player_tag),
                ClashPlayerDonationsReceivedSensor(coordinator, player_tag),
                ClashTroopProgressionSensor(coordinator, player_tag),
                ClashSpellProgressionSensor(coordinator, player_tag),
                ClashHeroProgressionSensor(coordinator, player_tag),
                ClashCurrentWarAttacksRemainingSensor(coordinator, player_tag),
                ClashCurrentWarEndTimeSensor(coordinator, player_tag),
                ClashCurrentWarStartTimeSensor(coordinator, player_tag),
                ClashCurrentWarStateSensor(coordinator, player_tag),
                ClashCapitalRaidStateSensor(coordinator, player_tag),
                ClashCapitalRaidAttacksCompletedSensor(coordinator, player_tag),
                ClashCapitalRaidCapitalResourcesLootedSensor(coordinator, player_tag),
                ClashCapitalRaidStartedAttacksSensor(coordinator, player_tag),
                ClashClanLevelSensor(coordinator, player_tag),
                ClashClanMembersSensor(coordinator, player_tag),
                ClashClanPointsSensor(coordinator, player_tag),
                ClashClanWarWinsSensor(coordinator, player_tag),
                ClashClanWarLeagueSensor(coordinator, player_tag),
            ]
        )
    
    created_clans = set()

    for player_tag in coordinator.player_tags:
        player = coordinator.data.get("players", {}).get(player_tag, {})
        clan = player.get("clan")

        if not clan:
            continue

        clan_tag = clan.get("tag")

        if not clan_tag or clan_tag in created_clans:
            continue

        entities.append(ClashClanSensor(coordinator, clan_tag))
        entities.append(ClashClanRaidWeekendSensor(coordinator, clan_tag))

        entities.extend(
            [
                ClashClanRaidWeekendStatusSensor(coordinator, clan_tag),
                ClashClanRaidWeekendStartTimeSensor(coordinator, clan_tag),
                ClashClanRaidWeekendEndTimeSensor(coordinator, clan_tag),
                ClashClanRaidWeekendCapitalLootSensor(coordinator, clan_tag),
                ClashClanRaidWeekendRaidsCompletedSensor(coordinator, clan_tag),
                ClashClanRaidWeekendTotalAttacksSensor(coordinator, clan_tag),
                ClashClanRaidWeekendEnemyDistrictsDestroyedSensor(coordinator, clan_tag),
                ClashClanRaidWeekendOffensiveRewardSensor(coordinator, clan_tag),
                ClashClanRaidWeekendDefensiveRewardSensor(coordinator, clan_tag),
                ClashClanRaidWeekendMemberCountSensor(coordinator, clan_tag),
                ClashClanRaidWeekendUsedAttacksSensor(coordinator, clan_tag),
                ClashClanRaidWeekendRemainingAttacksSensor(coordinator, clan_tag),
                ClashClanRaidWeekendAvailableAttacksSensor(coordinator, clan_tag),
            ]
        )

        created_clans.add(clan_tag)

    _LOGGER.warning("Clash of Clans entities created: %s", len(entities))
    _LOGGER.warning("Clash of Clans clans loaded: %s", coordinator.data.get("clans"))

    async_add_entities(entities)


class ClashPlayerBaseSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator)
        self._player_tag = player_tag

    @property
    def _player(self):
        return self.coordinator.data.get("players", {}).get(self._player_tag, {})

    @property
    def _clan(self):
        clan_tag = self._player.get("clan", {}).get("tag")

        if not clan_tag:
            return {}

        return self.coordinator.data.get("clans", {}).get(clan_tag, {})

    @property
    def device_info(self):
        player_name = self._player.get("name")
        device_name = player_name or f"Clash of Clans ({self._player_tag})"

        return DeviceInfo(
            identifiers={(DOMAIN, self._player_tag)},
            name=device_name,
            manufacturer="Supercell",
            model="Clash of Clans",
        )

    @property
    def _war(self):
        return self.coordinator.data.get("wars", {}).get(self._player_tag) or {}

    @property
    def _capital_raid(self):
        return self.coordinator.data.get("capital_raids", {}).get(self._player_tag) or {}

    def _capital_raid_member(self):
        raid = self._capital_raid
        members = raid.get("members", []) if isinstance(raid, dict) else []
        if not isinstance(members, list):
            return None
        member = next((m for m in members if isinstance(m, dict) and m.get("tag") == self._player_tag), None)
        return member

    @property
    def extra_state_attributes(self):
        player_name = self._player.get("name")
        return {
            "player_tag": self._player_tag,
            "player_name": player_name,
        }

    def _parse_coc_time(self, value: str | None):
        if not value:
            return None

        try:
            return datetime.strptime(value, "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc)
        except ValueError:
            return None

    def _progression(
        self,
        key: str,
        *,
        village: str | None = "home",
        exclude_names: set[str] | None = None,
        exclude_name_contains: set[str] | None = None,
    ):
        items = self._player.get(key, [])
        if not isinstance(items, list):
            return None, {}

        current_total = 0
        max_total = 0
        item_count = 0
        maxed_count = 0

        for item in items:
            if not isinstance(item, dict):
                continue
            if village is not None and item.get("village") != village:
                continue

            name = item.get("name")
            if isinstance(name, str):
                name_lower = name.lower()
                if exclude_names and name_lower in exclude_names:
                    continue
                if exclude_name_contains and any(s in name_lower for s in exclude_name_contains):
                    continue

            level = item.get("level")
            max_level = item.get("maxLevel")
            if not isinstance(level, int) or not isinstance(max_level, int) or max_level <= 0:
                continue

            item_count += 1
            current_total += level
            max_total += max_level
            if level >= max_level:
                maxed_count += 1

        if max_total <= 0 or item_count == 0:
            return None, {
                "village": village,
                "items": item_count,
                "items_maxed": maxed_count,
                "current_total": current_total,
                "max_total": max_total,
            }

        percent = (current_total / max_total) * 100
        return round(percent, 2), {
            "village": village,
            "items": item_count,
            "items_maxed": maxed_count,
            "current_total": current_total,
            "max_total": max_total,
        }


class ClashPlayerInfoSensor(ClashPlayerBaseSensor):
    """Sensor for Clash of Clans player info."""

    _attr_name = "Info"
    _attr_icon = "mdi:information"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_info"

    @property
    def native_value(self):
        return self._player.get("name")
    
    @property
    def extra_state_attributes(self):
        player = self._player

        return {
            **super().extra_state_attributes,
            "league": player.get("leagueTier", {}).get("name"),
            "best_trophies": player.get("bestTrophies"),
            "experience_level": player.get("expLevel"),
            "clan_capital_contributions": player.get("clanCapitalContributions"),
            "clan_tag": player.get("clan", {}).get("tag"),
            "clan_name": player.get("clan", {}).get("name"),
        }

class ClashPlayerTrophiesSensor(ClashPlayerBaseSensor):
    """Sensor for Clash of Clans player trophies."""

    _attr_name = "Trophies"
    _attr_icon = "mdi:trophy"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_trophies"

    @property
    def native_value(self):
        return self._player.get("trophies")

class ClashPlayerTownHallLevelSensor(ClashPlayerBaseSensor):
    _attr_name = "Town Hall Level"
    _attr_icon = "mdi:home"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_town_hall_level"

    @property
    def native_value(self):
        return self._player.get("townHallLevel")


class ClashPlayerBuilderHallLevelSensor(ClashPlayerBaseSensor):
    _attr_name = "Builder Hall Level"
    _attr_icon = "mdi:home-variant"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_builder_hall_level"

    @property
    def native_value(self):
        return self._player.get("builderHallLevel")


class ClashPlayerExperienceLevelSensor(ClashPlayerBaseSensor):
    _attr_name = "Experience Level"
    _attr_icon = "mdi:star"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_xp_level"

    @property
    def native_value(self):
        return self._player.get("expLevel")


class ClashPlayerDonationsSensor(ClashPlayerBaseSensor):
    _attr_name = "Donations"
    _attr_icon = "mdi:hand-coin"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_donations"

    @property
    def native_value(self):
        return self._player.get("donations")


class ClashPlayerDonationsReceivedSensor(ClashPlayerBaseSensor):
    _attr_name = "Donations Received"
    _attr_icon = "mdi:hand-heart"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_donations_received"

    @property
    def native_value(self):
        return self._player.get("donationsReceived")


class ClashTroopProgressionSensor(ClashPlayerBaseSensor):
    _attr_name = "Troop/Pet Progression"
    _attr_icon = "mdi:sword"
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = "measurement"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_troop_progression"

    @property
    def native_value(self):
        exclude_names = {
            "ice hound",
            "inferno dragon",
            "rocket balloon",
            "sneaky goblin",
        }
        value, _attrs = self._progression(
            "troops",
            village="home",
            exclude_names=exclude_names,
            exclude_name_contains={"super"},
        )
        return value

    @property
    def extra_state_attributes(self):
        exclude_names = {
            "ice hound",
            "inferno dragon",
            "rocket balloon",
            "sneaky goblin",
        }
        _value, attrs = self._progression(
            "troops",
            village="home",
            exclude_names=exclude_names,
            exclude_name_contains={"super"},
        )
        return {
            **super().extra_state_attributes,
            **attrs,
        }


class ClashSpellProgressionSensor(ClashPlayerBaseSensor):
    _attr_name = "Spell Progression"
    _attr_icon = "mdi:magic-staff"
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = "measurement"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_spell_progression"

    @property
    def native_value(self):
        value, _attrs = self._progression("spells", village="home")
        return value

    @property
    def extra_state_attributes(self):
        _value, attrs = self._progression("spells", village="home")
        return {
            **super().extra_state_attributes,
            **attrs,
        }


class ClashHeroProgressionSensor(ClashPlayerBaseSensor):
    _attr_name = "Hero Progression"
    _attr_icon = "mdi:shield-sword"
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = "measurement"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_hero_progression"

    @property
    def native_value(self):
        value, _attrs = self._progression("heroes", village="home")
        return value

    @property
    def extra_state_attributes(self):
        _value, attrs = self._progression("heroes", village="home")
        return {
            **super().extra_state_attributes,
            **attrs,
        }


class ClashCurrentWarAttacksRemainingSensor(ClashPlayerBaseSensor):
    _attr_name = "War Attacks Remaining"
    _attr_icon = "mdi:sword-cross"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_war_attacks_remaining"

    @property
    def native_value(self):
        if self._war.get("state") != "inWar":
            return None

        attacks_per_member = self._war.get("attacksPerMember")
        if not isinstance(attacks_per_member, int):
            return None

        members = self._war.get("clan", {}).get("members", [])
        if not isinstance(members, list):
            return None

        member = next((m for m in members if m.get("tag") == self._player_tag), None)
        if not member:
            return None

        completed_attacks = member.get("attacks")
        if completed_attacks is None:
            completed_count = 0
        elif isinstance(completed_attacks, list):
            completed_count = len(completed_attacks)
        else:
            return None

        remaining = attacks_per_member - completed_count
        return max(0, remaining)


class ClashCurrentWarEndTimeSensor(ClashPlayerBaseSensor):
    _attr_name = "Current War End Time"
    _attr_icon = "mdi:flag-checkered"
    _attr_device_class = "timestamp"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_current_war_end_time"

    @property
    def native_value(self):
        return self._parse_coc_time(self._war.get("endTime"))

class ClashCurrentWarStartTimeSensor(ClashPlayerBaseSensor):
    _attr_name = "Current War Start Time"
    _attr_icon = "mdi:calendar-clock"
    _attr_device_class = "timestamp"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_current_war_start_time"

    @property
    def native_value(self):
        return self._parse_coc_time(self._war.get("startTime"))

class ClashCurrentWarStateSensor(ClashPlayerBaseSensor):
    _attr_name = "Current War State"
    _attr_icon = "mdi:sword"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_current_war_state"

    @property
    def native_value(self):
        return self._war.get("state")


class ClashCapitalRaidStateSensor(ClashPlayerBaseSensor):
    _attr_name = "Capital Raid Status"
    _attr_icon = "mdi:bank"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_capital_raid_status"

    @property
    def native_value(self):
        raid = self._capital_raid
        if not isinstance(raid, dict) or not raid:
            return None
        return raid.get("state")


class ClashCapitalRaidAttacksCompletedSensor(ClashPlayerBaseSensor):
    _attr_name = "Capital Raid Attacks Completed"
    _attr_icon = "mdi:sword"
    _attr_state_class = "measurement"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_capital_raid_attacks_completed"

    @property
    def native_value(self):
        member = self._capital_raid_member()
        if not member:
            return 0
        attacks = member.get("attacks")
        if isinstance(attacks, int):
            return attacks
        return 0


class ClashCapitalRaidCapitalResourcesLootedSensor(ClashPlayerBaseSensor):
    _attr_name = "Capital Raid Capital Resources Looted"
    _attr_icon = "mdi:treasure-chest"
    _attr_state_class = "total_increasing"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_capital_raid_capital_resources_looted"

    @property
    def native_value(self):
        member = self._capital_raid_member()
        if not member:
            return 0
        looted = member.get("capitalResourcesLooted")
        if isinstance(looted, int):
            return looted
        return 0


class ClashCapitalRaidStartedAttacksSensor(ClashPlayerBaseSensor):
    _attr_name = "Capital Raid Started Attacks"
    _attr_icon = "mdi:checkbox-marked-circle-outline"

    def __init__(self, coordinator, player_tag: str):
        super().__init__(coordinator, player_tag)
        self._attr_unique_id = f"{DOMAIN}_{player_tag}_capital_raid_started_attacks"

    @property
    def native_value(self):
        raid = self._capital_raid
        if not isinstance(raid, dict) or not raid:
            return None
        return self._capital_raid_member() is not None

class ClashClanLevelSensor(ClashPlayerBaseSensor):
    _attr_name = "Clan Level"
    _attr_icon = "mdi:shield"

    @property
    def native_value(self):
        return self._clan.get("clanLevel")

class ClashClanMembersSensor(ClashPlayerBaseSensor):
    _attr_name = "Clan Members"
    _attr_icon = "mdi:account-group"

    @property
    def native_value(self):
        return self._clan.get("members")

class ClashClanPointsSensor(ClashPlayerBaseSensor):
    _attr_name = "Clan Points"
    _attr_icon = "mdi:trophy"

    @property
    def native_value(self):
        return self._clan.get("clanPoints")

class ClashClanWarWinsSensor(ClashPlayerBaseSensor):
    _attr_name = "Clan War Wins"
    _attr_icon = "mdi:sword-cross"

    @property
    def native_value(self):
        return self._clan.get("warWins")

class ClashClanWarLeagueSensor(ClashPlayerBaseSensor):
    _attr_name = "Clan War League"

    @property
    def native_value(self):
        league = self._clan.get("warLeague")

        if isinstance(league, dict):
            return league.get("name")

        return None

class ClashClanSensor(CoordinatorEntity, SensorEntity):
    """Main clan sensor."""

    def __init__(self, coordinator, clan_tag):
        super().__init__(coordinator)
        self._clan_tag = clan_tag
        self._attr_unique_id = f"clash_of_clans_{clan_tag.replace('#', '').lower()}_clan"

    @property
    def device_info(self):
        return {
            "identifiers": {
                ("clash_of_clans", self._clan_tag)
            },
            "name": self._clan.get("name", "Clash of Clans Clan"),
            "manufacturer": "Supercell",
            "model": "Clan",
        }

    @property
    def _clan(self):
        return self.coordinator.data.get("clans", {}).get(self._clan_tag, {})

    @property
    def name(self):
        clan_name = self._clan.get("name", self._clan_tag)
        return f"{clan_name} Clan"

    @property
    def native_value(self):
        return self._clan.get("name")

    @property
    def entity_picture(self):
        return self._clan.get("badgeUrls", {}).get("large")

    @property
    def extra_state_attributes(self):
        clan = self._clan

        return {
            "tag": clan.get("tag"),
            "description": clan.get("description"),
            "members": clan.get("members"),
            "clan_level": clan.get("clanLevel"),
            "clan_points": clan.get("clanPoints"),
            "builder_points": clan.get("clanBuilderBasePoints"),
            "required_trophies": clan.get("requiredTrophies"),
            "war_frequency": clan.get("warFrequency"),
            "war_wins": clan.get("warWins"),
            "war_losses": clan.get("warLosses"),
            "war_ties": clan.get("warTies"),
            "war_win_streak": clan.get("warWinStreak"),
            "war_league": clan.get("warLeague", {}).get("name"),
            "capital_league": clan.get("capitalLeague", {}).get("name"),
            "capital_points": clan.get("clanCapitalPoints"),
            "capital_hall": clan.get("clanCapital", {}).get("capitalHallLevel"),
            "location": clan.get("location", {}).get("name"),
            "type": clan.get("type"),
            "is_family_friendly": clan.get("isFamilyFriendly"),
            "badge_url": clan.get("badgeUrls", {}).get("large"),
        }

class ClashClanRaidWeekendSensor(CoordinatorEntity, SensorEntity):
    """Main clan capital raid weekend sensor."""

    _attr_name = "Raid Weekend"
    _attr_icon = "mdi:bank"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator)
        self._clan_tag = clan_tag
        clean_tag = clan_tag.replace("#", "").lower()
        self._attr_unique_id = f"{DOMAIN}_{clean_tag}_raid_weekend"

    @property
    def _clan(self):
        return self.coordinator.data.get("clans", {}).get(self._clan_tag, {})

    @property
    def _raid(self):
        return self.coordinator.data.get("clan_capital_raids", {}).get(self._clan_tag) or {}

    @property
    def name(self):
        clan_name = self._clan.get("name", self._clan_tag)
        return f"{clan_name} Raid Weekend"

    @property
    def native_value(self):
        return self._raid.get("state")

    @property
    def entity_picture(self):
        return self._clan.get("badgeUrls", {}).get("large")

    @property
    def device_info(self):
        clan_name = self._clan.get("name", "Clash of Clans Clan")

        return DeviceInfo(
            identifiers={(DOMAIN, self._clan_tag)},
            name=clan_name,
            manufacturer="Supercell",
            model="Clash of Clans Clan",
        )

    @property
    def extra_state_attributes(self):
        raid = self._raid

        members = raid.get("members", [])
        if not isinstance(members, list):
            members = []

        sorted_members = sorted(
            members,
            key=lambda member: member.get("capitalResourcesLooted", 0),
            reverse=True,
        )

        return {
            "clan_tag": self._clan_tag,
            "clan_name": self._clan.get("name"),
            "state": raid.get("state"),
            "start_time": self._parse_coc_time_string(raid.get("startTime")),
            "end_time": self._parse_coc_time_string(raid.get("endTime")),
            "capital_total_loot": raid.get("capitalTotalLoot"),
            "raids_completed": raid.get("raidsCompleted"),
            "total_attacks": raid.get("totalAttacks"),
            "enemy_districts_destroyed": raid.get("enemyDistrictsDestroyed"),
            "offensive_reward": raid.get("offensiveReward"),
            "defensive_reward": raid.get("defensiveReward"),
            "member_count": len(sorted_members),
            "members": [
                {
                    "name": member.get("name"),
                    "tag": member.get("tag"),
                    "attacks": member.get("attacks"),
                    "attack_limit": member.get("attackLimit"),
                    "bonus_attack_limit": member.get("bonusAttackLimit"),
                    "capital_resources_looted": member.get("capitalResourcesLooted"),
                }
                for member in sorted_members
                if isinstance(member, dict)
            ],
            "attack_log": raid.get("attackLog"),
            "defense_log": raid.get("defenseLog"),
        }

    def _parse_coc_time_string(self, value):
        if not value:
            return None

        try:
            return datetime.strptime(
                value,
                "%Y%m%dT%H%M%S.%fZ"
            ).replace(tzinfo=timezone.utc).isoformat()
        except ValueError:
            return value

class ClashClanRaidWeekendBaseSensor(CoordinatorEntity, SensorEntity):
    """Base sensor for clan capital raid weekend metrics."""

    _attr_icon = "mdi:bank"

    def __init__(self, coordinator, clan_tag: str, key: str, name_suffix: str):
        super().__init__(coordinator)
        self._clan_tag = clan_tag
        self._key = key
        self._name_suffix = name_suffix

        clean_tag = clan_tag.replace("#", "").lower()
        clean_key = key.lower()

        self._attr_unique_id = f"{DOMAIN}_{clean_tag}_raid_weekend_{clean_key}"

    @property
    def _clan(self):
        return self.coordinator.data.get("clans", {}).get(self._clan_tag, {})

    @property
    def _raid(self):
        return self.coordinator.data.get("clan_capital_raids", {}).get(self._clan_tag) or {}

    @property
    def name(self):
        clan_name = self._clan.get("name", self._clan_tag)
        return f"{clan_name} Raid Weekend {self._name_suffix}"

    @property
    def native_value(self):
        return self._raid.get(self._key)

    @property
    def entity_picture(self):
        return self._clan.get("badgeUrls", {}).get("large")

    @property
    def device_info(self):
        return DeviceInfo(
            identifiers={(DOMAIN, self._clan_tag)},
            name=self._clan.get("name", "Clash of Clans Clan"),
            manufacturer="Supercell",
            model="Clash of Clans Clan",
        )

class ClashClanRaidWeekendTimeSensor(ClashClanRaidWeekendBaseSensor):
    """Base sensor for clan capital raid weekend time metrics."""

    _attr_icon = "mdi:clock-outline"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        value = self._raid.get(self._key)

        if not value:
            return None

        try:
            return datetime.strptime(
                value,
                "%Y%m%dT%H%M%S.%fZ"
            ).replace(tzinfo=timezone.utc)
        except ValueError:
            return None

class ClashClanRaidWeekendStatusSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend state sensor."""

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "state", "Status")


class ClashClanRaidWeekendCapitalLootSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend capital loot sensor."""

    _attr_icon = "mdi:gold"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "capitalTotalLoot", "Capital Loot")


class ClashClanRaidWeekendRaidsCompletedSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend completed raids sensor."""

    _attr_icon = "mdi:flag-checkered"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "raidsCompleted", "Raids Completed")


class ClashClanRaidWeekendTotalAttacksSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend total attacks sensor."""

    _attr_icon = "mdi:sword-cross"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "totalAttacks", "Total Attacks")


class ClashClanRaidWeekendEnemyDistrictsDestroyedSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend destroyed districts sensor."""

    _attr_icon = "mdi:home-remove"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(
            coordinator,
            clan_tag,
            "enemyDistrictsDestroyed",
            "Enemy Districts Destroyed",
        )


class ClashClanRaidWeekendOffensiveRewardSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend offensive reward sensor."""

    _attr_icon = "mdi:cash-plus"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "offensiveReward", "Offensive Reward")


class ClashClanRaidWeekendDefensiveRewardSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend defensive reward sensor."""

    _attr_icon = "mdi:shield-star"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "defensiveReward", "Defensive Reward")


class ClashClanRaidWeekendMemberCountSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend member count sensor."""

    _attr_icon = "mdi:account-group"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "members", "Member Count")

    @property
    def native_value(self):
        members = self._raid.get("members", [])

        if isinstance(members, list):
            return len(members)

        return 0

class ClashClanRaidWeekendStartTimeSensor(ClashClanRaidWeekendTimeSensor):
    """Raid weekend start time sensor."""

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "startTime", "Start Time")


class ClashClanRaidWeekendEndTimeSensor(ClashClanRaidWeekendTimeSensor):
    """Raid weekend end time sensor."""

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "endTime", "End Time")

class ClashClanRaidWeekendUsedAttacksSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend used attacks sensor."""

    _attr_icon = "mdi:sword-cross"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "used_attacks", "Used Attacks")

    @property
    def native_value(self):
        members = self._raid.get("members", [])

        if not isinstance(members, list):
            return 0

        return sum(
            int(member.get("attacks", 0) or 0)
            for member in members
            if isinstance(member, dict)
        )


class ClashClanRaidWeekendRemainingAttacksSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend remaining attacks sensor."""

    _attr_icon = "mdi:sword-cross"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(coordinator, clan_tag, "remaining_attacks", "Remaining Attacks")

    @property
    def native_value(self):
        members = self._raid.get("members", [])

        if not isinstance(members, list):
            return 0

        remaining = 0

        for member in members:
            if not isinstance(member, dict):
                continue

            attacks = int(member.get("attacks", 0) or 0)
            attack_limit = int(member.get("attackLimit", 0) or 0)
            bonus_attack_limit = int(member.get("bonusAttackLimit", 0) or 0)

            remaining += max(
                attack_limit + bonus_attack_limit - attacks,
                0,
            )

        return remaining

    @property
    def extra_state_attributes(self):
        members = self._raid.get("members", [])

        if not isinstance(members, list):
            members = []

        players_with_remaining_attacks = []

        for member in members:
            if not isinstance(member, dict):
                continue

            attacks = int(member.get("attacks", 0) or 0)
            attack_limit = int(member.get("attackLimit", 0) or 0)
            bonus_attack_limit = int(member.get("bonusAttackLimit", 0) or 0)

            remaining = max(
                attack_limit + bonus_attack_limit - attacks,
                0,
            )

            if remaining > 0:
                players_with_remaining_attacks.append(
                    {
                        "name": member.get("name"),
                        "tag": member.get("tag"),
                        "attacks": attacks,
                        "attack_limit": attack_limit,
                        "bonus_attack_limit": bonus_attack_limit,
                        "remaining_attacks": remaining,
                        "capital_resources_looted": member.get(
                            "capitalResourcesLooted"
                        ),
                    }
                )

        return {
            "players_with_remaining_attacks": sorted(
                players_with_remaining_attacks,
                key=lambda player: player["remaining_attacks"],
                reverse=True,
            )
        }

class ClashClanRaidWeekendAvailableAttacksSensor(ClashClanRaidWeekendBaseSensor):
    """Raid weekend available attacks sensor."""

    _attr_icon = "mdi:sword"

    def __init__(self, coordinator, clan_tag: str):
        super().__init__(
            coordinator,
            clan_tag,
            "available_attacks",
            "Available Attacks",
        )

    @property
    def native_value(self):
        members = self._raid.get("members", [])

        if not isinstance(members, list):
            return 0

        available = 0

        for member in members:
            if not isinstance(member, dict):
                continue

            attack_limit = int(member.get("attackLimit", 0) or 0)
            bonus_attack_limit = int(member.get("bonusAttackLimit", 0) or 0)

            available += attack_limit + bonus_attack_limit

        return available
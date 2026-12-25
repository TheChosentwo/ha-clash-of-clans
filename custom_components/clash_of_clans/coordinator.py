from datetime import timedelta
import logging
import aiohttp

API_BASE = "https://api.clashofclans.com/v1"
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import ClashOfClansApi

from .const import (
    DOMAIN,
    CONF_API_TOKEN,
    CONF_PLAYER_TAG,
    CONF_PLAYER_TAGS,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class ClashOfClansCoordinator(DataUpdateCoordinator):
    """Coordinator for Clash of Clans data."""


    def __init__(self, hass, entry):
        self.api = ClashOfClansApi(entry.data[CONF_API_TOKEN])

        scan_interval = entry.options.get(
            CONF_SCAN_INTERVAL,
            DEFAULT_SCAN_INTERVAL,
        )

        player_tags = entry.data.get(CONF_PLAYER_TAGS)

        if player_tags is None:
            player_tag = entry.data.get(CONF_PLAYER_TAG)
            player_tags = [player_tag] if player_tag else []

        self.player_tags = [t for t in player_tags if t]

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=scan_interval),
        )


    async def _async_update_data(self):
        """Fetch data from Clash of Clans API."""
        try:
            players: dict[str, dict] = {}
            wars: dict[str, dict | None] = {}
            capital_raids: dict[str, dict | None] = {}
            clans: dict[str, dict] = {}
            clan_capital_raids: dict[str, dict | None] = {}

            for player_tag in self.player_tags:
                try:
                    player = await self.api.get_player(player_tag)
                except aiohttp.ClientResponseError as err:
                    # Player data is public, so 403 means the token is wrong
                    # or not allowed for the current IP address
                    if err.status == 403:
                        raise ConfigEntryAuthFailed(
                            "API token rejected, a new token is needed"
                        ) from err
                    raise

                players[player_tag] = player

                clan_tag = player.get("clan", {}).get("tag")

                # Clan data
                if clan_tag and clan_tag not in clans:
                    try:
                        clans[clan_tag] = await self.api.get_clan(clan_tag)
                    except aiohttp.ClientResponseError as err:
                        if err.status not in (403, 404):
                            raise

                # Current war
                war = None

                if clan_tag:
                    try:
                        war = await self.api.get_current_war(clan_tag)
                    except aiohttp.ClientResponseError as err:
                        if err.status not in (403, 404):
                            raise

                wars[player_tag] = war

                # Capital Raid Weekend
                raid_season = None

                if clan_tag and clan_tag not in clan_capital_raids:
                    try:
                        raids = await self.api.get_capital_raid_seasons(clan_tag)

                        items = (
                            raids.get("items")
                            if isinstance(raids, dict)
                            else None
                        )

                        if isinstance(items, list) and items:
                            first = items[0]

                            if isinstance(first, dict):
                                raid_season = first

                    except aiohttp.ClientResponseError as err:
                        if err.status not in (403, 404):
                            raise

                    clan_capital_raids[clan_tag] = raid_season

                # Player-specific capital raid data
                capital_raids[player_tag] = raid_season

            return {
                "players": players,
                "wars": wars,
                "capital_raids": capital_raids,
                "clans": clans,
                "clan_capital_raids": clan_capital_raids,
            }

        except ConfigEntryAuthFailed:
            raise
        except Exception as err:
            raise UpdateFailed(
                f"Error fetching Clash of Clans data: {err}"
            ) from err
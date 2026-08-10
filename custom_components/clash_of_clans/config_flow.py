from homeassistant import config_entries
import voluptuous as vol

from .const import (
    DOMAIN,
    CONF_API_TOKEN,
    CONF_PLAYER_TAG,
    CONF_PLAYER_TAGS,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    MAX_SCAN_INTERVAL,
)
from .api import ClashOfClansApi


def _parse_player_tags(value: str) -> list[str]:
    """Parse player tags from comma/newline separated input."""
    raw = value.replace("\n", ",")
    return [tag.strip() for tag in raw.split(",") if tag.strip()]


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for Clash of Clans."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Handle the initial setup."""
        errors = {}

        if user_input is not None:
            tags = _parse_player_tags(user_input[CONF_PLAYER_TAGS])

            if not tags:
                errors["base"] = "cannot_connect"
            else:
                # Prevent duplicate configurations
                unique_id = ",".join(sorted(tags))
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                token = user_input[CONF_API_TOKEN].strip()
                api = ClashOfClansApi(token)

                try:
                    # Validate player tags
                    for tag in tags:
                        await api.get_player(tag)

                except Exception:
                    errors["base"] = "cannot_connect"

                if not errors:
                    return self.async_create_entry(
                        title="Clash of Clans",
                        data={
                            CONF_API_TOKEN: token,
                            CONF_PLAYER_TAGS: tags,
                        },
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_TOKEN): str,
                    vol.Required(CONF_PLAYER_TAGS): str,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Handle reconfiguration of Clash of Clans."""
        errors = {}

        entry = self._get_reconfigure_entry()

        if user_input is not None:
            token = user_input[CONF_API_TOKEN].strip()
            tags = _parse_player_tags(user_input[CONF_PLAYER_TAGS])
            scan_interval = user_input[CONF_SCAN_INTERVAL]

            if not tags:
                errors["base"] = "cannot_connect"
            else:
                api = ClashOfClansApi(token)

                try:
                    for tag in tags:
                        await api.get_player(tag)

                except Exception:
                    errors["base"] = "cannot_connect"

                if not errors:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            CONF_API_TOKEN: token,
                            CONF_PLAYER_TAGS: tags,
                        },
                        options_updates={
                            CONF_SCAN_INTERVAL: scan_interval,
                        },
                    )

        current_interval = entry.options.get(
            CONF_SCAN_INTERVAL,
            DEFAULT_SCAN_INTERVAL,
        )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_API_TOKEN,
                        default=entry.data.get(CONF_API_TOKEN, ""),
                    ): str,

                    vol.Required(
                        CONF_PLAYER_TAGS,
                        default=",".join(
                            entry.data.get(CONF_PLAYER_TAGS, [])
                        ),
                    ): str,

                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=current_interval,
                    ): vol.All(
                        vol.Coerce(int),
                        vol.Range(
                            min=MIN_SCAN_INTERVAL,
                            max=MAX_SCAN_INTERVAL,
                        ),
                    ),
                }
            ),
            errors=errors,
        )
import aiohttp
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


async def _validate(token: str, tags: list[str]) -> str | None:
    """Return an error key if the token or a player tag does not work."""
    api = ClashOfClansApi(token)

    try:
        for tag in tags:
            await api.get_player(tag)
    except aiohttp.ClientResponseError as err:
        # 403: token is wrong or not allowed for the current IP address
        return "invalid_auth" if err.status == 403 else "cannot_connect"
    except Exception:
        return "cannot_connect"

    return None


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
                error = await _validate(token, tags)

                if error:
                    errors["base"] = error
                else:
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
            # An empty token field keeps the current token
            token = (
                user_input.get(CONF_API_TOKEN, "").strip()
                or entry.data[CONF_API_TOKEN]
            )
            tags = _parse_player_tags(user_input[CONF_PLAYER_TAGS])
            scan_interval = user_input[CONF_SCAN_INTERVAL]

            if not tags:
                errors["base"] = "cannot_connect"
            else:
                error = await _validate(token, tags)

                if error:
                    errors["base"] = error
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            CONF_API_TOKEN: token,
                            CONF_PLAYER_TAGS: tags,
                        },
                        options={
                            **entry.options,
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
                    vol.Optional(CONF_API_TOKEN): str,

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

    async def async_step_reauth(self, entry_data):
        """Start asking for a new token after the API rejected the old one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        """Ask only for a new token and keep everything else."""
        errors = {}
        entry = self._get_reauth_entry()

        if user_input is not None:
            token = user_input[CONF_API_TOKEN].strip()
            tags = entry.data.get(CONF_PLAYER_TAGS) or [
                entry.data[CONF_PLAYER_TAG]
            ]
            error = await _validate(token, tags)

            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_API_TOKEN: token},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_TOKEN): str}),
            errors=errors,
        )

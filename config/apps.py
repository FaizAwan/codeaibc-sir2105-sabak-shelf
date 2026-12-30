from django.apps import AppConfig


class ConfigConfig(AppConfig):
    name = "config"

    def ready(self):
        # Every request runs in one transaction. CodeAIBC replaces DATABASES with its own,
        # which would silently drop this, so it is switched on here as well.
        from django.conf import settings
        from django.db import connections

        settings.DATABASES["default"]["ATOMIC_REQUESTS"] = True
        connections["default"].settings_dict["ATOMIC_REQUESTS"] = True

"""Réglages propres au projet, communs à toutes les installations.

Ils surchargent `df_config.config.defaults`. Les réglages propres à une installation
(base de données, URL publique…) vont dans l'environnement ou dans `local_settings.py`.
"""

DF_INDEX_VIEW = "ciponius.views.IndexView"

LANGUAGE_CODE = "fr"
TIME_ZONE = "Europe/Paris"

# Par défaut, df_config stocke les sessions dans le cache, ce qui impose Redis dès qu'il y a
# plusieurs processus. La base de données suffit ici.
SESSION_ENGINE = "django.contrib.sessions.backends.db"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

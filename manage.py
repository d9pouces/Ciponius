#!/usr/bin/env python
"""Point d'entrée des commandes Django, avec les réglages fournis par df_config."""

from df_config.manage import manage, set_env

set_env(module_name="ciponius")

if __name__ == "__main__":
    manage()

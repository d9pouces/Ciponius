# Ciponius

Site Django configuré avec [df_config](https://github.com/d9pouces/df_config).

## Développement

Avec [uv](https://docs.astral.sh/uv/) :

```bash
uv sync
cp local_settings.example.py local_settings.py
uv run python manage.py collectstatic --noinput
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

`collectstatic` passe avant `migrate` : il crée le dossier de données (`django_data`), où se trouve
la base SQLite.

Le site est sur <http://localhost:8000/>, l'admin sur <http://localhost:8000/admin/>.

Tests et style :

```bash
uv run python manage.py test
uv run ruff check . && uv run ruff format --check .
```

## Configuration

- `ciponius/defaults.py` : réglages du projet, communs à toutes les installations ;
- `local_settings.py` : réglages de la machine de développement ;
- variables d'environnement en production, par exemple `SERVER_URL`, `DATABASE_URL`,
  `LOCAL_PATH` et `EMAIL_HOST_URL`.

Pour voir les réglages obtenus et leur origine :

```bash
uv run python manage.py config python -v 2
```

## Production

L'extra `prod` ajoute gunicorn et le pilote PostgreSQL. Une fois le paquet installé
(`pip install '.[prod]'`) et les variables d'environnement définies :

```bash
ciponius-ctl collectstatic --noinput
ciponius-ctl migrate
ciponius-ctl server
```

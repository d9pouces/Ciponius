# Ciponius

Petite application Django, sans base de données ni cache :

- `/` : informations sur l'IP du client et paramètres SSL de la connexion, transmis par nginx ;
- `/ip/` : les mêmes informations pour une IP quelconque (version, type, IPv4 encapsulée, réseau
  et opérateur, nom associé pour les IP publiques) ;
- `/domain/` : recherche sur un nom de domaine, saisi seul ou dans une URL (enregistrements DNS) ;
- `/download/` : fichier de test généré à la volée, de la taille demandée.

## Utilisation

Télécharger les données locales (environ 11 Mo, dans `data/`), avant le premier lancement puis
régulièrement, par exemple chaque jour avec cron. L'application les recharge sans redémarrage :

```bash
uv run manage.py update_data
```

Lancer le serveur de développement, puis les tests :

```bash
DEBUG=1 uv run manage.py runserver
```

```bash
uv run manage.py test
```

## Configuration (variables d'environnement)

- `DEBUG` : `1` pour activer le mode de développement (désactivé par défaut) ;
- `ALLOWED_HOSTS` : noms d'hôte autorisés, séparés par des virgules (par défaut, la machine locale) ;
- `DATA_DIR` : dossier des données locales (par défaut, `data/`) ;
- `DNS_RESOLVER` : adresse IP du résolveur DNS interrogé par l'application, ou plusieurs séparées par
  des virgules (par défaut, `8.8.8.8`, celui de Google) ;
- `DNS_SERVER` : FQDN d'un serveur DNS (par exemple `dns.example.net`), cité dans les exemples de
  commandes de la page `/domain/`. Ses adresses IPv4 et IPv6 sont calculées au lancement. Sans lui, rien ne s'affiche ;
- `LINKS` : liens affichés à gauche de la page d'accueil, dans l'ordre, sous forme d'objet JSON :
  `{"Documentation": "https://doc.example.net/", "Wiki": "https://wiki.example.net/"}` ;
- `DOWNLOAD_MAX_SIZE` : taille maximale des fichiers de test, en octets (par défaut, 1 Go) ;
- `LOG_LEVEL` : niveau des journaux, écrits sur la sortie d'erreur (par défaut, `INFO`) ;
- `SECRET_KEY` : facultative, aléatoire à chaque démarrage sinon.

Le point d'entrée WSGI est `ciponius.wsgi:application`.

## Image Docker

L'image s'appuie sur [dhi.io/python](https://dhi.io/catalog/python) (Docker Hardened Images) : pas de
shell ni de gestionnaire de paquets, utilisateur non privilégié. Les données IP y sont incluses.
La construction demande un compte Docker (`docker login dhi.io`) et un accès à Internet :

```bash
docker build --pull -t ciponius \
  --build-arg VERSION="$(uv version --short)" \
  --build-arg REVISION="$(git rev-parse --verify -q HEAD || echo unknown)" \
  --build-arg CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)" .
```

Les arguments renseignent les labels de l'image (version, commit et date) ; ils sont facultatifs.

```bash
docker run -d --name ciponius --restart unless-stopped \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  -p 127.0.0.1:8000:8000 -v ciponius-data:/data \
  -e ALLOWED_HOSTS=ip.example.net -e DNS_SERVER=dns.example.net \
  ciponius
```

L'application écoute en HTTP sur le port 8000, à placer derrière nginx. Pour actualiser les données
IP sans redémarrer, par exemple chaque jour avec cron :

```bash
docker exec ciponius python manage.py update_data
```

## Configuration de nginx

La page d'accueil n'affiche que ces en-têtes (« non transmis » s'ils sont absents ou vides).
Sans `X-Real-IP`, l'adresse affichée est celle de la connexion TCP (`REMOTE_ADDR`) :

```nginx
proxy_set_header Host                  $host;
proxy_set_header X-Real-IP             $remote_addr;
proxy_set_header X-Forwarded-Proto     $scheme;
proxy_set_header X-Forwarded-Protocol  $server_protocol;
proxy_set_header X-TLS-Cipher          $ssl_cipher;
proxy_set_header X-TLS-Early-Data      $ssl_early_data;
proxy_set_header X-TLS-Protocol        $ssl_protocol;
proxy_set_header X-TLS-Server-Name     $ssl_server_name;
proxy_set_header X-TLS-Session-Reused  $ssl_session_reused;
```

La feuille de style ([Pico CSS](https://picocss.com/), licence MIT) est servie par Django grâce à
[WhiteNoise](https://whitenoise.readthedocs.io/) : ni `collectstatic` ni règle nginx particulière.

Django envoie lui-même les en-têtes de sécurité (CSP, Referrer-Policy, Cross-Origin-*…) : ne les
redéfinissez pas dans nginx. Seul HSTS reste à y ajouter, une fois le site entièrement en HTTPS.

`Host` et `X-Forwarded-Proto` sont indispensables : sans eux, la protection CSRF refuse les formulaires
en HTTPS.

L'application ne doit être joignable qu'à travers nginx : sinon, un client peut falsifier ces valeurs.

## Traduction

Les textes sont en anglais dans le code et traduits en français dans
`ciponius/locale/fr/LC_MESSAGES/django.po`. La langue suit celle du navigateur ; s'il n'accepte ni
l'anglais ni le français, les pages sont en français. Après avoir modifié un texte, mettre à jour
puis compiler la traduction (avec les outils gettext), depuis le dossier `ciponius/` :

```bash
uv run ../manage.py makemessages -l fr --no-location
```

```bash
uv run ../manage.py compilemessages
```

## Sources

- Réseau et opérateur : [iptoasn.com](https://iptoasn.com/) (domaine public), en local.
- DNS (domaines et DNS inverse) : résolveur défini par `DNS_RESOLVER`, qui reçoit donc les domaines et
  les IP publiques recherchés. Ne pas y mettre un résolveur qui connaît des noms internes : les
  visiteurs pourraient les interroger.

## Licence

Ciponius est distribué sous licence [CeCILL-B](LICENSE)
([version française](https://cecill.info/licences/Licence_CeCILL-B_V1-fr.html)). Le fichier
`ciponius/static/pico.classless.min.css` vient de [Pico CSS](https://picocss.com/), sous licence MIT.

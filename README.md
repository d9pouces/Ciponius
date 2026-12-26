# Ciponius

[Version française](README.fr.md)

A small Django application, without any database or cache:

- `/`: information about the IP address of the client and the TLS parameters of the connection, sent by
  nginx;
- `/ip/`: the same information about any IP address (version, type, embedded IPv4, network and operator,
  associated name for public addresses);
- `/api/ip/<IP>`: the same information in JSON (see [API](#api));
- `/api/ip/`: the API for the IP address of the client;
- `/domain/`: lookup of a domain name, entered alone or in a URL (DNS records);
- `/download/`: test file of the requested size, generated on the fly.

## Usage

Download the local data (about 11 MB, in `data/`) before the first start, then regularly, for example
every day with cron. The application reloads it without restarting:

```bash
uv run manage.py update_data
```

Start the development server, then run the tests:

```bash
DEBUG=1 uv run manage.py runserver
```

```bash
uv run manage.py test
```

## API

`GET /api/ip/<IP>` returns in JSON all the information displayed by the `/ip/` page, without
authentication:

```bash
curl https://ip.example.net/api/ip/8.8.8.8
```

```json
{
  "ip": "8.8.8.8",
  "version": 4,
  "encapsulation": null,
  "original_ipv4": null,
  "type": "public",
  "ptr": ["dns.google"],
  "network": {
    "announced": true,
    "first_ip": "8.8.8.0",
    "last_ip": "8.8.8.255",
    "asn": 15169,
    "operator": "GOOGLE - Google LLC",
    "country": "US",
    "data_date": "2026-12-25"
  },
  "errors": {}
}
```

- `type`: `public`, `private`, `cgnat`, `loopback`, `link-local`, `multicast` or `reserved`;
- `encapsulation`: `mapped`, `6to4`, `teredo` or `nat64` for an IPv4 address embedded in an IPv6 one. In
  this case, `type`, `ptr` and `network` are about `original_ipv4`;
- `ptr` and `network`: `null` if the IP address is not public or in case of error;
- `errors`: errors about `ptr` or `network`, if any (`nxdomain`, `timeout`, `server_error`,
  `missing_data` or `unavailable`).

An invalid IP address gives a 400 response: `{"error": "invalid_ip"}`.

`GET /api/ip/` gives the same answer about the IP address of the client.

## Configuration (environment variables)

- `DEBUG`: `1` to enable the development mode (disabled by default);
- `ALLOWED_HOSTS`: allowed host names, separated by commas (by default, the local machine);
- `DATA_DIR`: directory of the local data (by default, `data/`);
- `DNS_RESOLVER`: IP address of the DNS resolver queried by the application, or several ones separated by
  commas (by default, `8.8.8.8`, run by Google);
- `DNS_SERVER`: FQDN of a DNS server (for example `dns.example.net`), used in the example commands of the
  `/domain/` page. Its IPv4 and IPv6 addresses are resolved at startup. Without it, no command is
  displayed;
- `IPV4_INFO_URL` and `IPV6_INFO_URL`: see [IPv4 and IPv6 addresses](#ipv4-and-ipv6-addresses);
- `LINKS`: links displayed on the left of the home page, in this order, as a JSON object:
  `{"Documentation": "https://doc.example.net/", "Wiki": "https://wiki.example.net/"}`;
- `DOWNLOAD_MAX_SIZE`: maximum size of the test files, in bytes (by default, 1 GB);
- `LOG_LEVEL`: level of the logs, written to the standard error (by default, `INFO`);
- `SECRET_KEY`: optional, random at each start otherwise.

### IPv4 and IPv6 addresses

A visitor connects either in IPv4 or in IPv6. To display both addresses on the home page, the browser
calls two URLs, each one being reachable with a single protocol:

```
IPV4_INFO_URL=https://ipv4.example.net/api/ip/
IPV6_INFO_URL=https://ipv6.example.net/api/ip/
ALLOWED_HOSTS=ip.example.net,ipv4.example.net,ipv6.example.net
```

- In the DNS, `ipv4.example.net` must only have an A record and `ipv6.example.net` an AAAA one. They can
  lead to the same instance as `ip.example.net`.
- The URLs must answer like `/api/ip/`, and use HTTPS if the site does.
- `/api/ip/` only allows (CORS) the pages opened with a name listed in its `ALLOWED_HOSTS`. Another server
  must send `Access-Control-Allow-Origin: https://ip.example.net`.
- With a single URL, a single column is displayed. Without any, the home page describes the address of the
  connection, without JavaScript.

The WSGI entry point is `ciponius.wsgi:application`.

## Docker image

The image is based on [dhi.io/python](https://dhi.io/catalog/python) (Docker Hardened Images): no shell,
no package manager, unprivileged user. The IP data is included.
Building it requires a Docker account (`docker login dhi.io`) and Internet access:

```bash
docker build --pull -t ciponius \
  --build-arg VERSION="$(uv version --short)" \
  --build-arg REVISION="$(git rev-parse --verify -q HEAD || echo unknown)" \
  --build-arg CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)" .
```

The arguments fill in the labels of the image (version, commit and date); they are optional.

```bash
docker run -d --name ciponius --restart unless-stopped \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  -p 127.0.0.1:8000:8000 -v ciponius-data:/data \
  -e ALLOWED_HOSTS=ip.example.net -e DNS_SERVER=dns.example.net \
  ciponius
```

The application listens in HTTP on port 8000, and must be placed behind nginx. To update the IP data
without restarting, for example every day with cron:

```bash
docker exec ciponius python manage.py update_data
```

### Publication on Docker Hub

The [docker.yml](.github/workflows/docker.yml) GitHub action runs the tests, builds the image (amd64 and
arm64), pushes it to Docker Hub and signs it with [cosign](https://docs.sigstore.dev/). It is started by
each update of `master`. The image tags come from the version in `pyproject.toml`: `1.2.3`, `1.2` and
`latest`. As long as this version does not change, each publication replaces the previous image. The action
can also be started manually on another branch (tag named after the branch).

In the settings of the GitHub repository (*Secrets and variables* > *Actions*), it requires:

- the variable `DOCKERHUB_USERNAME`: name of the Docker account;
- the secret `DOCKERHUB_TOKEN`: access token of this account, with read and write permissions.

There is no signing key: the signature certifies that the image comes from this action. To check it:

```bash
cosign verify docker.io/<USER>/ciponius:latest \
  --certificate-identity-regexp '^https://github.com/d9pouces/Ciponius/\.github/workflows/docker\.yml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

## nginx configuration

The home page only displays these headers (“not provided” if they are missing or empty).
Without `X-Real-IP`, the displayed address is the one of the TCP connection (`REMOTE_ADDR`):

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

The stylesheet ([Pico CSS](https://picocss.com/), MIT license) is served by Django thanks to
[WhiteNoise](https://whitenoise.readthedocs.io/): neither `collectstatic` nor a specific nginx rule is
needed.

Django itself sends the security headers (CSP, Referrer-Policy, Cross-Origin-*…): do not redefine them in
nginx. Only HSTS remains to be added there, once the whole site uses HTTPS.

`Host` and `X-Forwarded-Proto` are essential: without them, the CSRF protection rejects the forms in HTTPS.

The application must only be reachable through nginx: otherwise, a client can forge these values.

## Translation

The texts are in English in the code and translated into French in
`ciponius/locale/fr/LC_MESSAGES/django.po`. The language is the one of the browser; if it accepts neither
English nor French, the pages are in French. After changing a text, update then compile the translation
(with the gettext tools), from the `ciponius/` directory:

```bash
uv run ../manage.py makemessages -l fr --no-location
```

```bash
uv run ../manage.py compilemessages
```

## Sources

- Network and operator: [iptoasn.com](https://iptoasn.com/) (public domain), locally.
- DNS (domains and reverse DNS): resolver defined by `DNS_RESOLVER`, which therefore receives the domains
  and the public IP addresses that are looked up. Do not use a resolver that knows internal names:
  visitors could query them.

## License

Ciponius is distributed under the [CeCILL-B](LICENSE) license
([French version](https://cecill.info/licences/Licence_CeCILL-B_V1-fr.html)). The file
`ciponius/static/pico.classless.min.css` comes from [Pico CSS](https://picocss.com/), under the MIT license.

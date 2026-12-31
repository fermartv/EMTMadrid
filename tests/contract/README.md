# How the EMT API really behaves

The [official documentation](https://apidocs.emtmadrid.es/) is incomplete and, in
some points, wrong. These tests are the reference: each one states a fact about the
API and what the library does with it. They use the public client against a local
HTTP server, so only the network is fake.

Read them by topic:

| File | Topic |
|---|---|
| `test_login.py` | Login codes, token lifetime and renewal |
| `test_stop_detail.py` | Name, location, lines and schedules of a stop |
| `test_nearby_stops.py` | Search of stops around a point |
| `test_arrivals.py` | Upcoming buses |
| `test_incidents.py` | Service alerts |
| `test_bicimad.py` | BiciMAD stations |
| `test_failures.py` | Result codes, HTTP errors and network failures |

## Result codes

The code is in the body. The HTTP status is almost always 200, even for errors.

| Endpoint | OK | No data | Does not exist | Token rejected | Limit |
|---|---|---|---|---|---|
| login | `00` new token, `01` token extended | | `92` user, `89` password | | `98` |
| `detail` | `00` | `81` no schedule today | `90` | `80` | `98` |
| `arroundstop` | `00` | | `01` | `80` | `98` |
| `arroundxy` | `00` | `01` no stops nearby | | `80` | `98` |
| `arrives` | `00` | `01` no estimations | `80` | HTTP 401 + `80` | `98` |
| `incidents/all` | `00` | | | `80` | `98` |
| BiciMAD stations | `00` | | | HTTP 401 + `80` | `98` |

## Where the responses come from

- `detail_*`, `arrives_*`, `arroundstop_ok`, `login_*`, `limit_exceeded` and
  `token_rejected` were captured from the API in 2023.
- `arroundxy_ok` has the first two stops of a response captured on 2026-12-30.
- `incidents_ok` and `bicimad_stations_ok` are written by hand: the fields come from
  the official documentation and the values reproduce what was observed on
  2026-12-30.
- The `98` code has only been seen in the login; the rest of the endpoints are
  expected to use it too.

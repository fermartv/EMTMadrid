# EMTMadrid

[![PyPI](https://img.shields.io/pypi/v/emt-madrid)](https://pypi.org/project/emt-madrid/)
[![License](https://img.shields.io/pypi/l/emt-madrid)](https://github.com/fermartv/EMTMadrid/blob/main/LICENSE)
[![Python Version](https://img.shields.io/pypi/pyversions/emt-madrid)](https://pypi.org/project/emt-madrid/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

A modern, asynchronous Python wrapper for the Madrid EMT (Empresa Municipal de Transportes) API, providing easy access to real-time public transportation data in Madrid, Spain.

## Features

- Real-time bus arrival information
- Stop information and details
- Any number of stops with a single login
- Search for the stops around a point
- Service alerts of the bus network
- BiciMAD stations with their bikes and free docks
- A single family of exceptions, with no need to handle `aiohttp` errors
- Simple and intuitive interface
- Asynchronous API client using `aiohttp`
- Type hints for better development experience
- Modern Python 3.13+ codebase
- Comprehensive test suite
- Code quality tools pre-configured

## Installation

### Using pip

Install the package from PyPI:

```bash
pip install emt-madrid
```

### Development Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/fermartv/EMTMadrid.git
   cd EMTMadrid
   ```

2. Set up the development environment:
   ```bash
   make local-setup
   source .venv/bin/activate
   ```
   This will:
   - Install Python 3.13.2 using uv
   - Set up the git hooks
   - Install all dependencies
   - Activate the virtual environment

## Usage

### Prerequisites

1. Python 3.13.2 or higher
2. An active EMT MobilityLabs account

### Authentication

To use the EMT MobilityLabs API, you need to register on their [official website](https://mobilitylabs.emtmadrid.es/). After registration:

1. Complete the email verification process
2. Note your login credentials (email and password)

### Basic Example

```python
import asyncio

from aiohttp import ClientSession
from emt_madrid import EMTAccountClient


async def main():
    async with ClientSession() as session:
        account = EMTAccountClient("your-email@example.com", "your-password", session)

        stop = await account.get_arrivals(72)
        print(stop.stop_name)
        for line in stop.stop_lines:
            print(line.line_number, line.destination, line.arrival, line.next_arrival)


if __name__ == "__main__":
    asyncio.run(main())
```

More examples can be found in the [example](example) directory. Run the basic one with:

```bash
make run-example
```

### Available Methods

#### EMTAccountClient

One instance serves everything an account gives access to. It logs in when needed and
every method returns new objects.

| Method | Returns |
|---|---|
| `validate_credentials()` | Nothing; raises `InvalidCredentialsError` if they are wrong |
| `get_stop(stop_id, lines=None, *, refresh=False)` | `Stop` without arrivals. Requested once a day unless `refresh` is set |
| `get_arrivals(stop_id, lines=None)` | `Stop` with its upcoming buses |
| `get_stops_near(*, latitude, longitude, radius=300)` | List of `NearbyStop` within that many meters, the closest first |
| `get_incidents(lines=None, status=IncidentStatus.ACTIVE)` | List of `Incident`. Use `status=None` for all of them |
| `get_bike_stations()` | List of `BikeStation` |
| `get_bike_station(number)` | `BikeStation` with that public number, such as `5` or `"25A"` |

#### EMTClient

The original interface, for a single stop: `EMTClient(email, password, stop_id, session,
lines=None)`. It still works in the same way.

- `get_arrivals()`: Returns the stop with its upcoming buses
- `get_stop_info()`: Returns the stop information, always asking the API

### Errors

Every exception inherits from `EMTError` and can be imported from `emt_madrid`.

| Exception | When | Retry? |
|---|---|---|
| `EMTConnectionError` | No connection, timeout (10 seconds) or HTTP 5xx | Yes, later |
| `APILimitExceededError` | Too many requests | Yes, much later |
| `InvalidCredentialsError` | Wrong email or password | No |
| `InvalidTokenError` | The API rejects a token it has just issued | Yes, later |
| `AuthenticationError` | Any other authentication failure. Base class of the previous two | Yes, later |
| `StopNotFoundError` | The stop does not exist | No |
| `LinesNotFoundError` | Some requested lines do not serve the stop; see its `lines` attribute | No |
| `BikeStationNotFoundError` | No BiciMAD station has that number | No |
| `APIResponseError` | Any other unexpected response. Base class of the previous ones, except the connection and authentication errors | Depends |

A stop without upcoming buses is not an error: `bus_arrivals` is empty and the `arrival`
of its lines is `None`.

### Data Models

The models are read-only: assigning a value to a field raises `FrozenInstanceError`. Use
`dataclasses.replace()` to get a modified copy.

#### BusArrival
Real-time bus arrival information including:
- `line`: Bus line number
- `bus_id`: Unique bus identifier
- `destination`: Bus destination
- `coordinates`: Bus GPS coordinates `[longitude, latitude]`, or `[]` if unknown
- `estimate_arrive_sec`: Estimated arrival time in seconds. `999999`, or `888888` for night lines, means that the bus is too far away
- `estimate_arrive_min`: The same in minutes, or `None` if the bus is too far away
- `is_beyond_horizon`: Whether the bus is more than 45 minutes away (90 for night lines)
- `distance_bus`: Distance to stop in meters
- `is_head`: Whether this is the head bus
- `deviation`: Route deviation in seconds
- `position_type_bus`: Bus position type indicator

#### Stop
Bus stop information including:
- `stop_id`: Unique stop identifier
- `stop_name`: Stop name
- `stop_address`: Stop address
- `stop_coordinates`: Stop GPS coordinates `[longitude, latitude]`
- `stop_lines`: List of `Line` objects serving this stop
- `bus_arrivals`: List of `BusArrival` objects with real-time arrival data and coordinates

#### Line
Line information at a stop: `line_number`, `origin`, `destination`, `start_time`,
`end_time`, `min_frequency`, `max_frequency`, `day_type`, and the minutes until the next
two buses, `arrival` and `next_arrival`. The schedule is `None` when the API does not
provide it. The arrivals are `None` when there is no bus or it is too far away to have an
estimate: check `is_beyond_horizon` in the `bus_arrivals` of the stop to tell them apart.

#### NearbyStop
Stop found around a point: `stop`, whose lines have no schedule, and its `distance` in
meters.

#### Incident
Service alert: `incident_id`, `title`, `description` (without HTML), `lines`, `start`,
`end`, `cause`, `effect` and `url`.

#### BikeStation
BiciMAD station: `station_id`, `number`, `name`, `address`, `coordinates`, `bikes`,
`free_bases`, `total_bases` and `is_available`.

### How the API behaves

The official documentation has gaps and mistakes. The
[contract tests](tests/contract/README.md) describe, one by one, the facts found out by
trying the API, and what this library does with them.

## Development

### Project Structure

```
EMTMadrid/
├── emt_madrid/      # Main package source code
├── tests/           # Test files
├── example/         # Example scripts
├── pyproject.toml   # Project configuration
└── Makefile         # Development commands
```

### Available Commands

- `make install`: Install all dependencies
- `make update`: Update dependencies
- `make test`: Run tests
- `make test-coverage`: Run tests with coverage report
- `make check-typing`: Run static type checking
- `make check-lint`: Check code style
- `make check-format`: Check code formatting
- `make check-secrets`: Look for credentials in the commits of the current branch
- `make lint`: Fix code style issues
- `make format`: Format code
- `make checks`: Run the typing, style and format checks
- `make pre-commit`: Run the style and format checks (used by the git hook)
- `make run-example`: Run the basic example

### Credentials Check

Before each push, a git hook looks for credentials in the new commits with [gitleaks](https://github.com/gitleaks/gitleaks#installing), which has to be installed, and cancels the push if it finds any. It also looks for the exact values of your `.env` files. The rules and the false positives are in `.gitleaks.toml`.

### Adding Dependencies

- For development dependencies:
  ```bash
  make add-dev-package package=package-name
  ```
  
- For production dependencies:
  ```bash
  make add-package package=package-name
  ```

## Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

Before submitting your PR, please make sure to:
- Run all tests with `make test` and all checks with `make checks`
- Ensure code style is consistent with `make lint` and `make format`
- Update the documentation if needed

## License

This project is licensed under the GPLv3 - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- [EMT Madrid MobilityLabs](https://mobilitylabs.emtmadrid.es/) for providing the API
- [API Documentation](https://apidocs.emtmadrid.es/)

# ♠️ Blackjack App Repo

Source code of the Blackjack game: a terminal version and a FastAPI REST API.

> 📖 **This is one of three repositories.** For the architecture and full deployment guide, start at **[blackjack-infra](https://github.com/srueda99/blackjack-infra)**.

## Quick start

Play in the terminal (Python 3.10+, no dependencies; in-game text is in Spanish):

```bash
python3 app/main.py
```

Run the API:

```bash
docker build -t blackjack:v1.1 .
```

```bash
docker run --rm -p 8000:8000 blackjack:v1.1
```

Then open `http://localhost:8000/docs`.

## Configuration

All optional. Without them the API keeps state in memory and does not store history.

| Variable                                                  | Purpose                                                   |
| --------------------------------------------------------- | --------------------------------------------------------- |
| `REDIS_HOST`, `REDIS_PORT`                                | Shared game state across replicas                         |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | PostgreSQL hand history (`GET /bd`)                       |
| `DB_SSLMODE`                                              | Defaults to `require`; use `disable` for a local database |

## Pipeline

A push to `main` builds the image, scans it with Trivy, pushes it to Amazon ECR and opens a pull request in [blackjack-deploy](https://github.com/srueda99/blackjack-deploy) with the new tag.

There is also a strategy simulator: `python3 app/simulate.py`.

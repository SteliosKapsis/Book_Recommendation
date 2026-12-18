# Book Recommendation API

A Django REST backend that recommends books by combining fuzzy logic, content-based affinity and user-based collaborative filtering. It is built on the [goodbooks-10k](https://github.com/zygmuntz/goodbooks-10k) dataset: 10,000 books and about 6 million ratings.

**Stack:** Python, Django, Django REST Framework, PostgreSQL, scikit-fuzzy, JWT authentication

## How recommendations are scored

For each candidate book the API computes four signals:

- **Popularity:** number of ratings, log-scaled to 0–1
- **Mean rating:** average user rating, 1–5
- **Affinity (content-based):** overlap between the user's onboarding choices (favourite books, authors and tags) and those of similar users
- **Collaborative score:** rating predicted from the 30 most similar users (cosine similarity over shared ratings)

These feed a Mamdani fuzzy inference system (scikit-fuzzy, 31 rules) that outputs a recommendation strength. The final score blends the fuzzy output with a weighted sum of the signals, using per-user weights and a `blend` parameter. Each result includes an `explain` object showing every component, so the score can be traced.

## API

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Create an account |
| POST | `/api/auth/token` | Get a JWT access/refresh pair |
| POST | `/api/auth/token/refresh` | Refresh the access token |
| GET | `/api/me` | Current user |
| GET | `/api/onboard/options` | Books, authors and tags to choose from |
| POST | `/api/onboard/submit` | Save the user's onboarding choices |
| GET | `/api/onboarding/status` | Whether the user has finished onboarding |
| GET | `/api/onboarding/choices` | The user's saved choices |
| GET/POST | `/api/recommend?limit=20&blend=0.5` | Ranked recommendations (authenticated) |

## Running locally

Requires Python 3 and PostgreSQL.

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then set DJANGO_SECRET_KEY and the DB credentials

# Create a PostgreSQL database named "goodbooks", then:
python manage.py migrate
python manage.py load_goodbooks       # import the goodbooks-10k CSVs
python manage.py compute_bookstats    # precompute popularity and mean rating
python manage.py runserver
```

## Project structure

```
accounts/                    Registration and current-user endpoints
catalog/
  models.py                  Books, authors, tags, ratings, user preferences
  reco/fuzzy.py              Fuzzy inference system
  reco/affinity.py           Content-based affinity
  reco/collab.py             User-based collaborative filtering
  recomendation_views.py     /api/recommend
  onboarding_views.py        Onboarding endpoints
  management/commands/       Dataset import and stats commands, plus the CSVs
goodbooks_backend/           Django settings and URLs
```

Configuration (secret key, debug mode, allowed hosts, database) is read from `.env`; see `.env.example`.

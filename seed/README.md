# seed/

Demo data for local development, tests, documentation and screenshots.

**Everything in this folder is made up.** No real people, workouts, ratings or watch history.

Rules:
- Only fictional data goes here: invented user names, sample movies, a sample training program, generated workout logs.
- Real data for import lives in `private/`, which is excluded from Git, and is loaded only into the server database.
- Data here may be in English or Russian, so the bilingual interface can be demonstrated in both languages.
- Never copy anything from a real database, export or backup into this folder.

Files:
- `watchlist.json`: demo people, watchlists, entries (well-known films with their public TMDB IDs), labels and ratings.

Load into the local database (from the repository root, after applying migrations; demo people cannot sign in, so `--member` adds your own local account to the demo watchlists):

```powershell
.\.venv\Scripts\python.exe scripts\load_demo.py --member you@example.test
```

The script refuses to run with `APP_ENV=production` and refuses to load the data twice. Workout demo data comes with the workouts stage.

# Strava & Garmin Activity Hub

Local Python/Flask web dashboard to synchronize and analyze running, trail, and cycling activities from **Strava** and **Garmin Connect**, with automated Excel export.

## Setup
1. Copy `.env.example` to `.env` and fill in your local credentials (never committed).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the local dashboard:
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000/`.

## Author
Valentin Lillié — [Portfolio](https://valentinlillie.github.io/port-folio/sport.html)

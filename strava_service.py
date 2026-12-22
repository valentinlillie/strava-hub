import re
import requests
from datetime import datetime

STRAVA_TRAINING_URL = "https://www.strava.com/athlete/training_activities"

TRADUCTION_SPORTS = {
    "Run": "Course à pied",
    "TrailRun": "Trail",
    "Ride": "Cyclisme",
    "MountainBikeRide": "VTT",
    "GravelRide": "Gravel",
    "EBikeRide": "Vélo électrique",
    "VirtualRide": "Home-trainer / Vélo virtuel",
    "Walk": "Marche",
    "Hike": "Randonnée",
    "Swim": "Natation",
    "WeightTraining": "Musculation",
    "Workout": "Entraînement",
    "Crossfit": "Crossfit",
    "Yoga": "Yoga",
    "Pilates": "Pilates",
    "Elliptical": "Vélo elliptique",
    "Rowing": "Rameur",
    "StairStepper": "Stepper",
    "InlineSkate": "Roller",
    "NordicSki": "Ski de fond",
    "AlpineSki": "Ski alpin",
    "Snowboard": "Snowboard",
    "Canoeing": "Canoë / Kayak",
}

def clean_cookie(raw_cookie):
    cookie = raw_cookie.strip().strip('"').strip("'")
    if "_strava4_session=" in cookie:
        match = re.search(r"_strava4_session=([^;\s]+)", cookie)
        if match:
            return f"_strava4_session={match.group(1)}"
        return cookie
    return f"_strava4_session={cookie}"


def parse_date_et_iso(model):
    start_time = model.get("start_time") or ""
    if start_time and len(start_time) >= 10:
        date_iso = start_time[:10]
        date_heure = start_time[:16].replace("T", " ")
        return date_iso, date_heure

    ts = model.get("start_date_local_raw")
    if ts:
        try:
            dt = datetime.fromtimestamp(int(ts))
            return dt.strftime("%Y-%m-%d"), dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            pass

    raw_sd = str(model.get("start_date") or "").strip()
    match = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", raw_sd)
    if match:
        m, d, y = match.groups()
        date_iso = f"{y}-{int(m):02d}-{int(d):02d}"
        return date_iso, date_iso

    return "1970-01-01", "1970-01-01"


def completer_fc_activite(session_cookie, act_id):
    """
    Récupère la fréquence cardiaque moyenne réelle depuis la page de détails ou la page d'analyse Strava.
    Sur les sorties vélo, Strava masque la FC sur l'aperçu principal mais l'affiche dans l'onglet 'analysis'.
    """
    formatted_cookie = clean_cookie(session_cookie)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Cookie": formatted_cookie,
    }

    # 1. Tentative sur la page principale
    try:
        url = f"https://www.strava.com/activities/{act_id}"
        resp = requests.get(url, headers=headers, timeout=12)
        if resp.status_code == 200:
            m = re.search(r"avg_hr:\s*([0-9.]+)", resp.text)
            if m:
                return round(float(m.group(1)))
            m_table = re.search(r"<th[^>]*>(?:Heart Rate|Fréquence cardiaque|Cardio|FC)</th>\s*<td[^>]*>([0-9.]+)", resp.text, re.IGNORECASE)
            if m_table:
                return round(float(m_table.group(1)))
    except Exception:
        pass

    # 2. Si non trouvée (cas typique du cyclisme sur Strava), vérification de la page /analysis
    try:
        url_analysis = f"https://www.strava.com/activities/{act_id}/analysis"
        resp_an = requests.get(url_analysis, headers=headers, timeout=12)
        if resp_an.status_code == 200:
            m = re.search(r"avg_hr:\s*([0-9.]+)", resp_an.text)
            if m:
                return round(float(m.group(1)))
            m_table = re.search(r"<th[^>]*>(?:Heart Rate|Fréquence cardiaque|Cardio|FC)</th>\s*<td[^>]*>([0-9.]+)", resp_an.text, re.IGNORECASE)
            if m_table:
                return round(float(m_table.group(1)))
    except Exception:
        pass

    return ""


def formater_activite_strava(model):
    act_id = str(model.get("id") or "").strip()
    name = model.get("name") or model.get("title") or "Activité Strava"
    
    date_iso, date_affiche = parse_date_et_iso(model)

    raw_sport = model.get("sport_type") or model.get("display_type") or model.get("type") or "Autre"
    sport = TRADUCTION_SPORTS.get(raw_sport, raw_sport)

    dist_raw = model.get("distance_raw")
    if dist_raw is not None:
        try:
            distance_km = round(float(dist_raw) / 1000.0, 2)
        except Exception:
            distance_km = 0.0
    else:
        try:
            distance_km = round(float(model.get("distance", 0)), 2)
        except Exception:
            distance_km = 0.0

    sec_raw = model.get("moving_time_raw")
    if sec_raw is not None:
        try:
            moving_time = int(float(sec_raw))
        except Exception:
            moving_time = 0
    else:
        time_str = str(model.get("moving_time") or "").strip()
        parts = time_str.split(":")
        try:
            if len(parts) == 3:
                moving_time = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
            elif len(parts) == 2:
                moving_time = int(parts[0]) * 60 + int(parts[1])
            else:
                moving_time = int(float(time_str))
        except Exception:
            moving_time = 0

    hrs = moving_time // 3600
    mins = (moving_time % 3600) // 60
    secs = moving_time % 60
    temps_str = f"{hrs:02d}:{mins:02d}:{secs:02d}" if hrs > 0 else f"{mins:02d}:{secs:02d}"

    vitesse_kmh = 0.0
    allure_str = "-"
    if distance_km > 0 and moving_time > 0:
        vitesse_kmh = round(distance_km / (moving_time / 3600.0), 2)
        sport_lower = sport.lower()
        is_running_or_walking = any(w in sport_lower for w in ["course", "run", "marche", "walk", "hike", "randonnée", "trail"])
        is_swimming = any(w in sport_lower for w in ["natation", "swim"])

        if is_running_or_walking:
            pace_sec_total = moving_time / distance_km
            p_min = int(pace_sec_total // 60)
            p_sec = int(pace_sec_total % 60)
            allure_str = f"{p_min}:{p_sec:02d} /km"
        elif is_swimming:
            pace_100m = moving_time / (distance_km * 10.0)
            p_min = int(pace_100m // 60)
            p_sec = int(pace_100m % 60)
            allure_str = f"{p_min}:{p_sec:02d} /100m"
        else:
            allure_str = f"{vitesse_kmh:.1f} km/h"

    elev_raw = model.get("elevation_gain_raw") or model.get("elevation_gain") or 0
    try:
        denivele = round(float(elev_raw))
    except Exception:
        denivele = 0

    fc = model.get("average_heartrate") or model.get("avg_hr") or ""
    try:
        fc = round(float(fc)) if fc else ""
    except Exception:
        fc = ""

    calories = model.get("calories") or ""
    try:
        calories = round(float(calories)) if calories else ""
    except Exception:
        calories = ""

    description = model.get("description") or model.get("notes") or ""

    return {
        "id": act_id,
        "date_iso": date_iso,
        "date": date_affiche,
        "titre": name,
        "sport": sport,
        "distance_km": distance_km,
        "temps": temps_str,
        "allure": allure_str,
        "vitesse_kmh": vitesse_kmh,
        "denivele_m": denivele,
        "fc_moyenne": fc,
        "calories": calories,
        "description": description,
    }


def recuperer_activites_session(session_cookie, date_limite="2026-09-12"):
    formatted_cookie = clean_cookie(session_cookie)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.strava.com/athlete/training",
        "Cookie": formatted_cookie,
    }

    all_activities = []
    page = 1
    per_page = 20
    stop_reached = False

    while not stop_reached:
        params = {
            "keywords": "",
            "activity_type": "",
            "workout_type": "",
            "commute": "",
            "private_activities": "",
            "trainer": "",
            "gear": "",
            "new_activity_only": "false",
            "page": page,
            "per_page": per_page,
        }

        try:
            resp = requests.get(
                STRAVA_TRAINING_URL,
                headers=headers,
                params=params,
                timeout=25,
                allow_redirects=False,
            )
        except requests.RequestException as e:
            raise Exception(f"Erreur de connexion à Strava : {e}")

        if resp.status_code in (401, 403, 302):
            raise ValueError(
                "Le cookie de session Strava est invalide ou expiré. "
                "Connectez-vous sur strava.com et copiez à nouveau la valeur du cookie '_strava4_session'."
            )

        if resp.status_code != 200:
            raise Exception(f"Strava a retourné un code d'erreur HTTP {resp.status_code}")

        try:
            data = resp.json()
        except Exception:
            raise ValueError("Strava n'a pas renvoyé de données JSON.")

        models = data.get("models", [])
        if not models:
            break

        for model in models:
            act = formater_activite_strava(model)
            if act["date_iso"] >= date_limite:
                all_activities.append(act)
            else:
                stop_reached = True
                break

        page += 1
        if page > 50:
            break

    # Récupération de la FC moyenne détaillée pour chaque activité
    for act in all_activities:
        if not act.get("fc_moyenne"):
            fc_val = completer_fc_activite(session_cookie, act["id"])
            if fc_val:
                act["fc_moyenne"] = fc_val

    return all_activities

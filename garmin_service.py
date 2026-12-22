from datetime import datetime
from garminconnect import Garmin

GARMIN_SPORTS = {
    "running": "Course à pied",
    "trail_running": "Trail",
    "treadmill_running": "Tapis de course",
    "cycling": "Cyclisme",
    "mountain_biking": "VTT",
    "gravel_cycling": "Gravel",
    "virtual_ride": "Vélo virtuel",
    "indoor_cycling": "Home-trainer",
    "walking": "Marche",
    "hiking": "Randonnée",
    "swimming": "Natation",
    "lap_swimming": "Natation en bassin",
    "open_water_swimming": "Eau libre",
    "strength_training": "Musculation",
    "cardio_training": "Cardio",
    "yoga": "Yoga",
    "pilates": "Pilates",
    "elliptical": "Vélo elliptique",
    "rowing": "Rameur",
    "stair_climbing": "Escaliers",
}

def formater_activite_garmin(act):
    act_id = str(act.get("activityId") or "")
    name = act.get("activityName") or "Activité Garmin"
    
    start_time = act.get("startTimeLocal") or ""
    date_str = start_time[:16]
    
    # Type de sport
    type_info = act.get("activityType") or {}
    type_key = type_info.get("typeKey", "autre") if isinstance(type_info, dict) else str(type_info)
    sport = GARMIN_SPORTS.get(type_key, type_key.replace("_", " ").capitalize())
    
    # Distance en kilomètres
    dist_m = act.get("distance") or 0.0
    distance_km = round(float(dist_m) / 1000.0, 2)
    
    # Temps
    moving_time = act.get("movingDuration") or act.get("duration") or 0.0
    moving_time = int(float(moving_time))
    
    hrs = moving_time // 3600
    mins = (moving_time % 3600) // 60
    secs = moving_time % 60
    temps_str = f"{hrs:02d}:{mins:02d}:{secs:02d}" if hrs > 0 else f"{mins:02d}:{secs:02d}"
    
    # Vitesse et Allure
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

    # Dénivelé
    denivele = round(float(act.get("elevationGain") or 0))
    
    # FC Moyenne
    fc = round(float(act.get("averageHR") or 0)) if act.get("averageHR") else ""
    
    # Calories
    calories = round(float(act.get("calories") or 0)) if act.get("calories") else ""
    
    # Description / Remarques
    description = act.get("description") or ""

    return {
        "id": act_id,
        "date": date_str,
        "raw_date": start_time,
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


def recuperer_activites_garmin(email, password, date_limite="2026-09-12"):
    """
    Se connecte à Garmin Connect et récupère toutes les sorties depuis date_limite.
    """
    try:
        client = Garmin(email.strip(), password.strip())
        client.login()
    except Exception as e:
        raise Exception(f"Échec de connexion à Garmin Connect : {e}")

    today_str = datetime.today().strftime("%Y-%m-%d")
    try:
        raw_list = client.get_activities_by_date(date_limite, today_str, "")
    except Exception as e:
        raise Exception(f"Erreur lors de la récupération des activités Garmin : {e}")

    return [formater_activite_garmin(a) for a in raw_list]

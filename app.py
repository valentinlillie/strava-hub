import json
import os
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv, set_key
from flask import Flask, redirect, render_template, request, url_for, send_file, flash

from excel_manager import save_activities_to_excel, EXCEL_LOCAL_PATH
from strava_service import recuperer_activites_session
from garmin_service import recuperer_activites_garmin
from pedagogique_service import reformuler_pour_professeur

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, ".env")
LAST_SYNC_FILE = os.path.join(BASE_DIR, "last_sync.json")
MANUAL_ACTIVITIES_FILE = os.path.join(BASE_DIR, "manual_activities.json")
DATE_DEBUT_DEFAUT = "2026-09-12"

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")


def lire_config():
    load_dotenv(ENV_FILE, override=True)
    return {
        "strava_cookie": os.getenv("STRAVA_COOKIE", "").strip(),
        "garmin_email": os.getenv("GARMIN_EMAIL", "").strip(),
        "garmin_password": os.getenv("GARMIN_PASSWORD", "").strip(),
        "date_debut": os.getenv("DATE_DEBUT", DATE_DEBUT_DEFAUT).strip(),
    }


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def load_manual_activities():
    return load_json(MANUAL_ACTIVITIES_FILE, [])


def save_manual_activities(data):
    save_json(MANUAL_ACTIVITIES_FILE, data)


def rassembler_toutes_activites(activites_strava=None):
    """
    Rassemble sans doublon les activités Strava et les séances manuelles libres.
    """
    if activites_strava is None:
        sync_data = load_json(LAST_SYNC_FILE, {})
        existantes = sync_data.get("activites", [])
        # Filtrer pour isoler les vraies activités Strava / Garmin
        activites_strava = [
            a for a in existantes
            if not a.get("is_manual") and not a.get("is_enseeiht") and not str(a.get("id", "")).startswith("enseeiht_")
        ]

    manuelles = load_manual_activities()

    par_id = {}
    for a in activites_strava:
        par_id[str(a.get("id"))] = a
    for m in manuelles:
        par_id[str(m.get("id"))] = m

    toutes = list(par_id.values())
    toutes.sort(
        key=lambda a: (
            str(a.get("date_iso") or a.get("date", ""))[:10],
            str(a.get("temps", ""))
        ),
        reverse=False,
    )
    return toutes



@app.route("/")
def accueil():
    config = lire_config()
    sync_data = load_json(LAST_SYNC_FILE, {})
    activites = sync_data.get("activites", [])
    activites = sorted(
        activites,
        key=lambda a: (
            str(a.get("date_iso") or a.get("date", ""))[:10],
            str(a.get("temps", ""))
        ),
        reverse=False,
    )
    derniere_sync = sync_data.get("derniere_sync", "")
    source_utilisee = sync_data.get("source", "")

    # Statistiques rapides
    total_km = round(sum(float(a.get("distance_km") or 0.0) for a in activites), 2)
    nb_sorties = len(activites)

    excel_existe = os.path.exists(EXCEL_LOCAL_PATH)
    excel_path = EXCEL_LOCAL_PATH

    # Date du jour par défaut
    date_du_jour = datetime.now().strftime("%Y-%m-%d")

    # Dictionnaire des séances manuelles pour l'édition dynamique
    manuelles = load_manual_activities()
    manual_activities_dict = {str(m.get("id")): m for m in manuelles}

    return render_template(
        "index.html",
        config=config,
        activites=activites,
        nb_sorties=nb_sorties,
        total_km=total_km,
        derniere_sync=derniere_sync,
        source_utilisee=source_utilisee,
        excel_existe=excel_existe,
        excel_path=excel_path,
        date_du_jour=date_du_jour,
        manual_activities_dict=manual_activities_dict,
        message=request.args.get("message", ""),
        erreur=request.args.get("erreur", ""),
    )


@app.route("/sauvegarder-config", methods=["POST"])
def sauvegarder_config():
    strava_cookie = request.form.get("strava_cookie", "").strip()
    garmin_email = request.form.get("garmin_email", "").strip()
    garmin_password = request.form.get("garmin_password", "").strip()
    date_debut = request.form.get("date_debut", DATE_DEBUT_DEFAUT).strip()

    if not os.path.exists(ENV_FILE):
        with open(ENV_FILE, "w", encoding="utf-8") as f:
            f.write("# Strava Hub Configuration\n")

    set_key(ENV_FILE, "STRAVA_COOKIE", strava_cookie)
    set_key(ENV_FILE, "GARMIN_EMAIL", garmin_email)
    set_key(ENV_FILE, "GARMIN_PASSWORD", garmin_password)
    set_key(ENV_FILE, "DATE_DEBUT", date_debut)

    return redirect(url_for("accueil", message="Configuration enregistrée avec succès."))


@app.route("/synchroniser", methods=["GET", "POST"])
def synchroniser():
    config = lire_config()
    date_limite = config.get("date_debut") or DATE_DEBUT_DEFAUT
    cookie = config.get("strava_cookie", "")
    garmin_email = config.get("garmin_email", "")
    garmin_password = config.get("garmin_password", "")

    if request.method == "POST":
        form_cookie = request.form.get("strava_cookie", "").strip()
        if form_cookie:
            cookie = form_cookie
            set_key(ENV_FILE, "STRAVA_COOKIE", cookie)

    activites = []
    source = ""
    erreur_strava = None

    # 1. Tentative avec Strava Session Cookie
    if cookie:
        try:
            activites = recuperer_activites_session(cookie, date_limite=date_limite)
            source = "Strava"
        except Exception as e:
            erreur_strava = str(e)

    # 2. Si Strava échoue, tentative Garmin Connect
    if not activites and garmin_email and garmin_password:
        try:
            activites = recuperer_activites_garmin(garmin_email, garmin_password, date_limite=date_limite)
            source = "Garmin Connect"
        except Exception as e:
            msg_err = f"Strava a échoué ({erreur_strava}) et Garmin a échoué ({e})" if erreur_strava else f"Erreur Garmin : {e}"
            return redirect(url_for("accueil", erreur=msg_err))

    if not activites and not source:
        msg = erreur_strava or "Veuillez renseigner votre cookie de session Strava (ou vos identifiants Garmin) ci-dessous."
        return redirect(url_for("accueil", erreur=msg))

    # 3. Enrichissement pédagogique des titres et ressentis
    for act in activites:
        titre_p, ressenti_p = reformuler_pour_professeur(act)
        act["titre_prof"] = titre_p
        act["ressenti_prof"] = ressenti_p

    # 4. Fusion avec les séances manuelles
    toutes_activites = rassembler_toutes_activites(activites_strava=activites)

    # 5. Création / Mise à jour du fichier Excel
    try:
        saved_file = save_activities_to_excel(toutes_activites, target_path=EXCEL_LOCAL_PATH)
    except PermissionError as pe:
        return redirect(url_for("accueil", erreur=str(pe)))
    except Exception as e:
        return redirect(url_for("accueil", erreur=f"Erreur lors de la génération de l'Excel : {e}"))

    # 6. Sauvegarde de l'historique
    save_json(
        LAST_SYNC_FILE,
        {
            "derniere_sync": datetime.now().strftime("%d/%m/%Y à %H:%M:%S"),
            "source": source,
            "nb_activites": len(toutes_activites),
            "activites": toutes_activites,
            "excel_path": saved_file,
        },
    )

    msg_ok = f"Succès : {len(toutes_activites)} activité(s) synchronisée(s) depuis le {date_limite} via {source}. Fichier Excel mis à jour sur votre Bureau !"
    return redirect(url_for("accueil", message=msg_ok))



def preparer_donnees_seance_manuelle(form_data, existing_id=None):
    date_val = form_data.get("date_manuelle", "").strip()
    heure_val = form_data.get("heure_manuelle", "12:00").strip()
    sport = form_data.get("sport_manuelle", "Course à pied").strip()
    titre_utilisateur = form_data.get("titre_manuelle", "").strip()

    if not date_val:
        return None, "Veuillez renseigner une date pour la séance."

    config = lire_config()
    date_limite = config.get("date_debut") or DATE_DEBUT_DEFAUT
    if date_val < date_limite:
        return None, f"La date de la séance ({date_val}) est antérieure à la date de début ({date_limite})."

    # Durée
    try:
        heures = int(form_data.get("duree_heures", 0) or 0)
        minutes = int(form_data.get("duree_minutes", 0) or 0)
        secondes = int(form_data.get("duree_secondes", 0) or 0)
    except ValueError:
        heures, minutes, secondes = 0, 0, 0

    moving_time = heures * 3600 + minutes * 60 + secondes
    if moving_time <= 0:
        return None, "La durée de la séance doit être supérieure à zéro."

    temps_str = f"{heures:02d}:{minutes:02d}:{secondes:02d}" if heures > 0 else f"{minutes:02d}:{secondes:02d}"

    # Distance
    try:
        distance_km = round(float(form_data.get("distance_km", 0.0) or 0.0), 2)
    except ValueError:
        distance_km = 0.0

    # Dénivelé
    try:
        denivele = int(form_data.get("denivele_m", 0) or 0)
    except ValueError:
        denivele = 0

    # Fréquence cardiaque
    fc_val = str(form_data.get("fc_moyenne", "")).strip()
    try:
        fc = int(fc_val) if fc_val else ""
    except ValueError:
        fc = ""

    # Calcul vitesse et allure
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

    act_id = existing_id or f"manuelle_{int(time.time())}"
    act_temp = {
        "id": act_id,
        "sport": sport,
        "titre": titre_utilisateur or f"Séance de {sport}",
        "distance_km": distance_km,
        "vitesse_kmh": vitesse_kmh,
        "allure": allure_str,
        "fc_moyenne": fc,
        "description": "",
    }
    titre_prof_auto, ressenti_prof = reformuler_pour_professeur(act_temp)
    if titre_utilisateur:
        if titre_utilisateur.lower().startswith(sport.lower()):
            titre_prof = titre_utilisateur
        else:
            titre_prof = f"{sport} - {titre_utilisateur}"
    else:
        titre_prof = titre_prof_auto

    date_heure_str = f"{date_val} {heure_val}".strip() if heure_val else date_val

    activite = {
        "id": act_id,
        "is_manual": True,
        "date_iso": date_val,
        "date": date_heure_str,
        "titre": titre_utilisateur or f"Séance de {sport}",
        "titre_prof": titre_prof,
        "ressenti_prof": ressenti_prof,
        "sport": sport,
        "distance_km": distance_km,
        "temps": temps_str,
        "allure": allure_str,
        "vitesse_kmh": vitesse_kmh,
        "denivele_m": denivele,
        "fc_moyenne": fc,
        "calories": "",
        "description": "",
    }
    return activite, None


@app.route("/ajouter-seance-manuelle", methods=["POST"])
def ajouter_seance_manuelle():
    nouvelle_activite, erreur = preparer_donnees_seance_manuelle(request.form)
    if erreur:
        return redirect(url_for("accueil", erreur=erreur))

    # 1. Sauvegarde dans manual_activities.json
    manuelles = load_manual_activities()
    manuelles.append(nouvelle_activite)
    save_manual_activities(manuelles)

    # 2. Reconstitution de toutes les activités
    toutes_activites = rassembler_toutes_activites()

    try:
        saved_file = save_activities_to_excel(toutes_activites, target_path=EXCEL_LOCAL_PATH)
    except PermissionError as pe:
        return redirect(url_for("accueil", erreur=str(pe)))
    except Exception as e:
        return redirect(url_for("accueil", erreur=f"Erreur Excel : {e}"))

    sync_data = load_json(LAST_SYNC_FILE, {})
    sync_data["activites"] = toutes_activites
    sync_data["nb_activites"] = len(toutes_activites)
    sync_data["excel_path"] = saved_file
    save_json(LAST_SYNC_FILE, sync_data)

    return redirect(url_for("accueil", message=f"Séance manuelle '{nouvelle_activite['titre_prof']}' ajoutée et intégrée dans l'Excel avec succès !"))


@app.route("/editer-seance-manuelle/<act_id>", methods=["POST"])
def editer_seance_manuelle(act_id):
    manuelles = load_manual_activities()
    idx = next((i for i, m in enumerate(manuelles) if str(m.get("id")) == str(act_id)), None)
    if idx is None:
        return redirect(url_for("accueil", erreur="Séance manuelle introuvable."))

    act_mise_a_jour, erreur = preparer_donnees_seance_manuelle(request.form, existing_id=str(act_id))
    if erreur:
        return redirect(url_for("accueil", erreur=erreur))

    manuelles[idx] = act_mise_a_jour
    save_manual_activities(manuelles)

    toutes_activites = rassembler_toutes_activites()

    try:
        saved_file = save_activities_to_excel(toutes_activites, target_path=EXCEL_LOCAL_PATH)
    except PermissionError as pe:
        return redirect(url_for("accueil", erreur=str(pe)))
    except Exception as e:
        return redirect(url_for("accueil", erreur=f"Erreur Excel : {e}"))

    sync_data = load_json(LAST_SYNC_FILE, {})
    sync_data["activites"] = toutes_activites
    sync_data["nb_activites"] = len(toutes_activites)
    sync_data["excel_path"] = saved_file
    save_json(LAST_SYNC_FILE, sync_data)

    return redirect(url_for("accueil", message=f"Séance manuelle '{act_mise_a_jour['titre_prof']}' modifiée et fichier Excel mis à jour !"))



@app.route("/supprimer-seance-manuelle/<act_id>", methods=["POST", "GET"])
def supprimer_seance_manuelle(act_id):
    manuelles = load_manual_activities()
    manuelles = [m for m in manuelles if str(m.get("id")) != str(act_id)]
    save_manual_activities(manuelles)

    toutes_activites = rassembler_toutes_activites()

    try:
        saved_file = save_activities_to_excel(toutes_activites, target_path=EXCEL_LOCAL_PATH)
    except PermissionError as pe:
        return redirect(url_for("accueil", erreur=str(pe)))
    except Exception as e:
        return redirect(url_for("accueil", erreur=f"Erreur Excel : {e}"))

    sync_data = load_json(LAST_SYNC_FILE, {})
    sync_data["activites"] = toutes_activites
    sync_data["nb_activites"] = len(toutes_activites)
    sync_data["excel_path"] = saved_file
    save_json(LAST_SYNC_FILE, sync_data)

    return redirect(url_for("accueil", message="Séance manuelle supprimée et fichier Excel mis à jour."))


@app.route("/ouvrir-excel")
def ouvrir_excel():
    excel_path = EXCEL_LOCAL_PATH
    if not os.path.exists(excel_path):
        return redirect(url_for("accueil", erreur="Le fichier Excel n'a pas encore été généré. Cliquez d'abord sur Synchroniser."))

    try:
        os.startfile(excel_path)
        return redirect(url_for("accueil", message=f"Fichier ouvert dans Excel : {excel_path}"))
    except Exception as e:
        return redirect(url_for("accueil", erreur=f"Impossible d'ouvrir le fichier : {e}"))


@app.route("/telecharger-excel")
def telecharger_excel():
    excel_path = EXCEL_LOCAL_PATH
    if not os.path.exists(excel_path):
        return redirect(url_for("accueil", erreur="Le fichier Excel n'existe pas encore."))

    return send_file(excel_path, as_attachment=True, download_name="activites_strava.xlsx")


@app.route("/favicon.ico")
def favicon():
    fav_path = os.path.join(BASE_DIR, "strava_hub.ico")
    if os.path.exists(fav_path):
        return send_file(fav_path, mimetype="image/x-icon")
    return ("", 204)


def lancer_navigateur():
    """
    Ouvre l'interface web dans une NOUVELLE fenêtre de navigateur dédiée sur le bureau
    virtuel actif courant (évite de basculer sur un autre bureau virtuel où Chrome est déjà ouvert).
    """
    time.sleep(1.2)
    url = "http://127.0.0.1:5000/"

    # Recherche de Google Chrome pour forcer --new-window
    chrome_paths = [
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
    ]
    for cp in chrome_paths:
        if os.path.exists(cp):
            try:
                import subprocess
                subprocess.Popen([cp, "--new-window", url])
                return
            except Exception:
                pass

    # Fallback Edge avec nouvelle fenêtre
    edge_paths = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
    ]
    for ep in edge_paths:
        if os.path.exists(ep):
            try:
                import subprocess
                subprocess.Popen([ep, "--new-window", url])
                return
            except Exception:
                pass

    import webbrowser
    webbrowser.open_new(url)


if __name__ == "__main__":
    import threading
    threading.Thread(target=lancer_navigateur, daemon=True).start()
    app.run(debug=True, use_reloader=False, host="127.0.0.1", port=5000)

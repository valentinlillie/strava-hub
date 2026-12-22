import re

# Dictionnaire de reformulation académique sur-mesure pour les activités existantes
REFORMULATIONS_SPECIFIQUES = {
    "20347579291": {
        "titre": "Cyclisme sur route - Sortie d'endurance et travail de vélocité",
        "ressenti": "Sortie d'endurance aérobie de 40.8 km avec 218m de dénivelé positif (vitesse moyenne de 20.1 km/h, FC moy. 133 bpm). Excellente régularité du pédalage, travail en aisance cardiovasculaire et bonne gestion de l'effort sur plus de deux heures.",
    },
    "20327100327": {
        "titre": "Course à pied - Sortie longue en endurance active",
        "ressenti": "Séance exigeante d'endurance sur longue distance. Allure moyenne soutenue et régulière à 5'20/km. Gestion de l'effort satisfaisante, maintien d'un rythme constant malgré la fatigue musculaire sur les deux derniers kilomètres.",
    },
    "20300852799": {
        "titre": "Course à pied - Sortie en groupe et variations d'allures",
        "ressenti": "Séance d'endurance fondamentale en groupe puis travail d'allure progressive (relance ciblée à 5'30/km sur la seconde partie). Bonne adaptation cardiorespiratoire aux changements de rythme et récupération active satisfaisante.",
    },
    "20285684645": {
        "titre": "Course à pied - Footing d'endurance fondamentale",
        "ressenti": "Séance d'endurance aérobie en rythme régulier (allure stable à 6'00/km). Travail en aisance respiratoire. Légère fatigue musculaire post-effort, bonne assimilation globale du travail d'impact.",
    },
    "20254984499": {
        "titre": "Cyclisme sur route - Sortie longue d'endurance et dénivelé",
        "ressenti": "Travail de volume aérobie conséquent (près de 3h d'effort et 424m de dénivelé positif). Bonne gestion de l'effort et du braquet dans les montées. Fin de sortie plus exigeante musculairement ; objectif de développement de l'endurance atteint.",
    },
    "20230972893": {
        "titre": "Course à pied - Séance d'endurance aérobie à allure rythmée",
        "ressenti": "Séance dynamique de reprise sur distance moyenne (7 km). Allure fluide et constante maintenue à 5'38/km. Excellente aisance respiratoire, fréquence cardiaque bien contrôlée et foulée efficace.",
    },
    "20189810687": {
        "titre": "Cyclisme - Récupération active et travail de vélocité",
        "ressenti": "Séance légère de décrassage et vélocité à faible intensité cardiaque. Pédalage souple favorisant l'élimination des toxines et la régénération musculaire active.",
    },
}


def nettoyer_texte_familier(texte):
    """Retire les tournures familières, émojis et tics de langage informels."""
    if not texte:
        return ""
    
    t = str(texte)
    # Nettoyage des émojis
    t = re.sub(r"[\U00010000-\U0010ffff]", "", t)
    # Nettoyage des tics de langage informels courants
    remplacements = [
        (r"(?i)\beh beh\b", ""),
        (r"(?i)\by'a rien qui va\b", "séance difficile"),
        (r"(?i)\bdescente aux enfer\b", "séance très exigeante"),
        (r"(?i)\bhalala\b", ""),
        (r"(?i)\bbon bah\b", "donc"),
        (r"(?i)\bbref\b", "en conclusion"),
        (r"(?i)\bvachement\b", "particulièrement"),
        (r"(?i)\bgalère\b", "difficile"),
        (r"(?i)\bnickel\b", "satisfaisant"),
        (r"(?i)\bmerde\b", "difficulté"),
        (r"(?i)\bchier\b", "difficile"),
        (r"(?i)\bputain\b", "difficile"),
    ]
    for pattern, repl in remplacements:
        t = re.sub(pattern, repl, t)

    return " ".join(t.split()).strip()


def est_un_titre_academique(titre):
    """
    Vérifie si un titre possède déjà une structure académique / pédagogique formelle
    (ex: contient des termes spécifiques d'entraînement comme fractionné, seuil, vma, etc.).
    """
    if not titre:
        return False
    t_lower = titre.lower()
    # Si le titre contient des mots informels ou par défaut de Strava -> toujours reformuler
    mots_informels = [
        "balade", "sortie", "morning", "matin", "soir", "midi", "afternoon", "lunch", "evening",
        "dimanche", "samedi", "vendredi", "jeudi", "mercredi", "mardi", "lundi",
        "eh beh", "enfer", "rien qui va", "reprise", "avion", "run and ride", "run7", "cool"
    ]
    if any(w in t_lower for w in mots_informels):
        return False
    
    # Termes académiques précis
    termes_academiques = [
        "fractionné", "vma", "seuil", "fartlek", "côtes", "ppg", "tempo",
        "endurance fondamentale", "endurance active", "récupération active"
    ]
    return any(t in t_lower for t in termes_academiques)


def retirer_km_du_titre(titre):
    """
    Retire toute mention de distance en kilomètres dans un intitulé de séance
    (ex: '(8 km)', '(10.0 km)', '(7.9 km)', '- 8 km').
    """
    if not titre:
        return ""
    t = re.sub(r"\s*\(\s*\d+(?:[\.,]\d+)?\s*km\s*\)", "", str(titre), flags=re.IGNORECASE)
    t = re.sub(r"\s*-\s*\d+(?:[\.,]\d+)?\s*km\s*$", "", t, flags=re.IGNORECASE)
    return " ".join(t.split()).strip()


def reformuler_pour_professeur(act):
    """
    Reformule les intitulés et les ressentis d'une séance pour les rendre
    parfaitement pédagogiques, sportifs et adaptés à un enseignant d'EPS.
    Les distances (km) sont omises de l'intitulé car elles figurent dans la colonne dédiée.
    """
    act_id = str(act.get("id") or "").strip()

    # 1. Si une reformulation sur-mesure existe pour cette séance
    if act_id in REFORMULATIONS_SPECIFIQUES:
        custom = REFORMULATIONS_SPECIFIQUES[act_id]
        return retirer_km_du_titre(custom["titre"]), custom["ressenti"]

    sport = act.get("sport", "Sport")
    titre_brut = str(act.get("titre") or "").strip()
    desc_brute = str(act.get("description") or "").strip()
    dist_km = float(act.get("distance_km") or 0.0)
    allure = str(act.get("allure") or "")
    vitesse = float(act.get("vitesse_kmh") or 0.0)
    fc = act.get("fc_moyenne")
    deniv = int(act.get("denivele_m") or 0)

    # 2. Détermination de l'intitulé pédagogique (sans rappel des km redondant)
    if est_un_titre_academique(titre_brut):
        titre_nettoye = nettoyer_texte_familier(titre_brut)
        titre_prof = f"{sport} - {titre_nettoye}" if not titre_nettoye.lower().startswith(sport.lower()) else titre_nettoye
    else:
        # Génération systématique d'un titre pédagogique clair et valorisant
        sport_lower = sport.lower()
        if "course" in sport_lower or "run" in sport_lower or "trail" in sport_lower:
            if "trail" in sport_lower or deniv > 150:
                titre_prof = "Trail - Course en terrain varié et gestion du relief"
            elif dist_km >= 12:
                titre_prof = "Course à pied - Sortie longue en endurance fondamentale"
            elif dist_km >= 8:
                titre_prof = "Course à pied - Sortie d'endurance active"
            elif dist_km >= 6:
                titre_prof = "Course à pied - Séance d'endurance aérobie à allure rythmée"
            elif dist_km > 0:
                titre_prof = "Course à pied - Footing d'entretien et aisance respiratoire"
            else:
                titre_prof = "Course à pied - Séance d'entraînement"

        elif "cycl" in sport_lower or "vélo" in sport_lower or "velo" in sport_lower or "ride" in sport_lower:
            if "vtt" in sport_lower or "vtt" in titre_brut.lower():
                if dist_km >= 25:
                    titre_prof = "VTT - Sortie tout-terrain d'endurance et dénivelé"
                else:
                    titre_prof = "VTT - Séance technique tout-terrain et relances"
            else:
                if dist_km >= 50:
                    titre_prof = "Cyclisme sur route - Sortie longue d'endurance et volume foncier"
                elif dist_km >= 30:
                    titre_prof = "Cyclisme sur route - Sortie d'endurance et travail de vélocité"
                elif dist_km >= 15:
                    titre_prof = "Cyclisme - Séance d'endurance aérobie sur route"
                elif dist_km > 0:
                    titre_prof = "Cyclisme - Récupération active et travail de vélocité"
                else:
                    titre_prof = "Cyclisme - Séance d'entraînement sur route"

        elif "natation" in sport_lower or "swim" in sport_lower:
            if dist_km > 0:
                titre_prof = "Natation - Entraînement aérobie et technique de nage"
            else:
                titre_prof = "Natation - Séance d'endurance et technique aquatique"

        elif "marche" in sport_lower or "randonnée" in sport_lower or "walk" in sport_lower or "hike" in sport_lower:
            if dist_km >= 10:
                titre_prof = "Randonnée pédestre - Endurance de longue durée"
            else:
                titre_prof = "Marche sportive - Développement de l'endurance aérobie"

        elif "musculation" in sport_lower or "force" in sport_lower or "gainage" in sport_lower:
            titre_prof = "Musculation - Renforcement musculaire général et gainage"

        else:
            titre_prof = f"{sport} - Séance d'entraînement physique et aérobie"

    titre_prof = retirer_km_du_titre(titre_prof)

    # 3. Génération d'un bilan d'effort sérieux adapté à l'enseignant
    desc_nettoyee = nettoyer_texte_familier(desc_brute)
    mots_redhibitoires = ["vachement", "galère", "nickel", "merde", "putain", "perdre", "sac", "tel"]
    a_mots_informels = any(m in desc_brute.lower() for m in mots_redhibitoires)

    if desc_nettoyee and len(desc_nettoyee) > 30 and not a_mots_informels:
        ressenti_prof = desc_nettoyee
    else:
        # Bilan objectif chiffré
        fc_part = f" (FC moyenne : {fc} bpm)" if fc else ""
        if "course" in sport.lower():
            ressenti_prof = f"Séance d'endurance aérobie de {dist_km:.1f} km réalisée à une allure moyenne de {allure}{fc_part}. Bonne régularité du rythme et foulée constante."
        elif "cycl" in sport.lower():
            ressenti_prof = f"Sortie cycliste de {dist_km:.1f} km à vitesse moyenne de {vitesse:.1f} km/h{fc_part}. Travail régulier axé sur l'endurance aérobie et la vélocité."
        else:
            ressenti_prof = f"Séance d'activité physique de {dist_km:.1f} km{fc_part}. Bon engagement régulier et objectif de volume atteint."

    return titre_prof, ressenti_prof

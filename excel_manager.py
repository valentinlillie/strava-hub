import os
import openpyxl
from datetime import datetime, timedelta
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from pedagogique_service import reformuler_pour_professeur, retirer_km_du_titre

EXCEL_LOCAL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "activites_strava.xlsx")
EXCEL_PATH = EXCEL_LOCAL_PATH
EXCEL_DESKTOP_PATH = EXCEL_LOCAL_PATH  # Rétrocompatibilité : conservé dans le dossier projet pour garder le bureau propre


# Palette de couleurs par sport
SPORT_STYLES = {
    "Course à pied": {
        "fill": PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid"),
        "font": Font(name="Calibri", size=10, bold=True, color="8A2E16"),
    },
    "Trail": {
        "fill": PatternFill(start_color="FADBD8", end_color="FADBD8", fill_type="solid"),
        "font": Font(name="Calibri", size=10, bold=True, color="78281F"),
    },
    "Cyclisme": {
        "fill": PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid"),
        "font": Font(name="Calibri", size=10, bold=True, color="1F4E78"),
    },
    "VTT": {
        "fill": PatternFill(start_color="D4E6F1", end_color="D4E6F1", fill_type="solid"),
        "font": Font(name="Calibri", size=10, bold=True, color="1B4F72"),
    },
    "Natation": {
        "fill": PatternFill(start_color="D1F2EB", end_color="D1F2EB", fill_type="solid"),
        "font": Font(name="Calibri", size=10, bold=True, color="0E6251"),
    },
    "Marche": {
        "fill": PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid"),
        "font": Font(name="Calibri", size=10, bold=True, color="375623"),
    },
    "Randonnée": {
        "fill": PatternFill(start_color="D5F5E3", end_color="D5F5E3", fill_type="solid"),
        "font": Font(name="Calibri", size=10, bold=True, color="1E8449"),
    },
    "Musculation": {
        "fill": PatternFill(start_color="EDE7F6", end_color="EDE7F6", fill_type="solid"),
        "font": Font(name="Calibri", size=10, bold=True, color="4A148C"),
    },
}

STYLE_DEFAUT = {
    "fill": PatternFill(start_color="EAECEE", end_color="EAECEE", fill_type="solid"),
    "font": Font(name="Calibri", size=10, bold=True, color="2C3E50"),
}


def get_sport_style(sport_nom):
    if not sport_nom:
        return STYLE_DEFAUT
    for cle, style in SPORT_STYLES.items():
        if cle.lower() in sport_nom.lower():
            return style
    if any(w in sport_nom.lower() for w in ["cycl", "velo", "vélo"]):
        return SPORT_STYLES["Cyclisme"]
    if any(w in sport_nom.lower() for w in ["run", "course", "jogging"]):
        return SPORT_STYLES["Course à pied"]
    return STYLE_DEFAUT


def parse_temps_secondes(temps_str):
    parts = str(temps_str).strip().split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        elif len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        return int(float(temps_str))
    except Exception:
        return 0


def format_secondes_vers_heures(total_sec):
    h = total_sec // 3600
    m = (total_sec % 3600) // 60
    return f"{h:02d}h{m:02d}"


def grouper_par_semaine(activities):
    """
    Groupe les activités par semaine civile (du Lundi au Dimanche).
    Calcule les totaux de mesures : volume, distance, dénivelé.
    """
    semaines = {}
    today = datetime.now().date()

    for act in activities:
        d_str = act.get("date_iso") or str(act.get("date", ""))[:10]
        try:
            dt = datetime.strptime(d_str, "%Y-%m-%d")
        except Exception:
            dt = datetime.now()

        year, week_num, weekday = dt.isocalendar()
        key = (year, week_num)

        if key not in semaines:
            lundi = dt.date() - timedelta(days=weekday - 1)
            dimanche = dt.date() + timedelta(days=7 - weekday)
            semaines[key] = {
                "annee": year,
                "semaine_num": week_num,
                "lundi": lundi,
                "dimanche": dimanche,
                "label": f"Semaine {week_num} (du {lundi.strftime('%d/%m')} au {dimanche.strftime('%d/%m/%Y')})",
                "activites": [],
                "total_sec": 0,
                "total_km": 0.0,
                "total_denivele": 0,
                "sports": set(),
                "est_en_cours": (lundi <= today <= dimanche),
            }

        sec = parse_temps_secondes(act.get("temps", "00:00"))
        semaines[key]["activites"].append(act)
        semaines[key]["total_sec"] += sec
        semaines[key]["total_km"] += float(act.get("distance_km") or 0.0)
        semaines[key]["total_denivele"] += int(act.get("denivele_m") or 0)
        sport_nom = act.get("sport")
        if sport_nom:
            semaines[key]["sports"].add(sport_nom)

    return dict(sorted(semaines.items(), key=lambda item: (item[0][0], item[0][1]), reverse=False))


def save_activities_to_excel(activities, target_path=EXCEL_DESKTOP_PATH):
    """
    Génère un classeur Excel axé sur les mesures objectives (volumes, distances, allures, dénivelés) :
    - Feuille 1 (en premier) : '🏃 Journal des Séances' avec séparations hebdomadaires claires
    - Feuille 2 (en second) : '📊 Synthèse Hebdomadaire' avec volumes, moyennes et totaux mesurés
    """
    wb = openpyxl.Workbook()

    # Couleurs sobres et professionnelles
    navy_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    dark_blue_fill = PatternFill(start_color="2F5597", end_color="2F5597", fill_type="solid")
    light_blue_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    week_sep_fill = PatternFill(start_color="203764", end_color="203764", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

    title_font = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
    subtitle_font = Font(name="Calibri", size=11, italic=True, color="FFFFFF")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    week_sep_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=11, bold=True)
    regular_font = Font(name="Calibri", size=10)

    thin_side = Side(border_style="thin", color="D9D9D9")
    thick_bottom_side = Side(border_style="medium", color="1F4E78")
    border_standard = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    border_header = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thick_bottom_side)

    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    # ---------------------------------------------------------------------------------
    # FEUILLE 1 : JOURNAL DE BORD DES SÉANCES (Ordre chronologique + Séparations Hebdo)
    # ---------------------------------------------------------------------------------
    ws_detail = wb.active
    ws_detail.title = "🏃 Journal des Séances"
    ws_detail.views.sheetView[0].showGridLines = True

    headers_detail = [
        ("N°", 6),
        ("Date & Heure", 18),
        ("Discipline", 18),
        ("Intitulé Pédagogique de la Séance", 48),
        ("Durée d'Effort", 16),
        ("Distance (km)", 15),
        ("Allure / Vitesse", 16),
        ("Vitesse Moy. (km/h)", 18),
        ("Dénivelé + (m)", 15),
        ("FC Moyenne", 14),
    ]

    for col_idx, (name, width) in enumerate(headers_detail, start=1):
        c = ws_detail.cell(row=1, column=col_idx, value=name)
        c.fill = navy_fill
        c.font = header_font
        c.alignment = align_center
        c.border = border_header
        col_letter = get_column_letter(col_idx)
        ws_detail.column_dimensions[col_letter].width = width

    ws_detail.row_dimensions[1].height = 28

    # Tri chronologique (du plus ancien au plus récent)
    sorted_activities = sorted(
        activities,
        key=lambda a: (
            str(a.get("date_iso") or a.get("date", ""))[:10],
            str(a.get("temps", ""))
        ),
        reverse=False,
    )

    semaines_dict = grouper_par_semaine(sorted_activities)

    current_row = 2
    derniere_semaine = None
    numero_seance = 1

    for act in sorted_activities:
        d_str = act.get("date_iso") or str(act.get("date", ""))[:10]
        try:
            dt = datetime.strptime(d_str, "%Y-%m-%d")
            year, week_num, _ = dt.isocalendar()
            cle_semaine = (year, week_num)
        except Exception:
            cle_semaine = (2026, 1)

        # Insertion du bandeau de mesure hebdomadaire (sans mentions subjectives)
        if cle_semaine != derniere_semaine:
            derniere_semaine = cle_semaine
            s_info = semaines_dict.get(cle_semaine)
            if s_info:
                nb_s = len(s_info["activites"])
                vol_str = format_secondes_vers_heures(s_info["total_sec"])
                dist_str = f"{s_info['total_km']:.2f} km"
                deniv_str = f"{s_info['total_denivele']} m"
                bandeau_titre = f"📅 SEMAINE {s_info['semaine_num']} (du {s_info['lundi'].strftime('%d/%m')} au {s_info['dimanche'].strftime('%d/%m/%Y')})  —  {nb_s} séances  |  Volume : {vol_str}  |  Distance : {dist_str}  |  Dénivelé : {deniv_str}"
            else:
                bandeau_titre = "📅 SEMAINE"

            ws_detail.merge_cells(f"A{current_row}:J{current_row}")
            bandeau_cell = ws_detail[f"A{current_row}"]
            bandeau_cell.value = bandeau_titre
            bandeau_cell.fill = week_sep_fill
            bandeau_cell.font = week_sep_font
            bandeau_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
            ws_detail.row_dimensions[current_row].height = 28

            for col in range(1, 11):
                ws_detail.cell(row=current_row, column=col).border = border_standard

            current_row += 1

        # Ligne de la séance
        ws_detail.row_dimensions[current_row].height = 26
        is_even = (numero_seance % 2 == 0)
        row_base_fill = white_fill if is_even else zebra_fill

        if act.get("is_manual") and act.get("titre_prof"):
            titre_prof = act.get("titre_prof")
        else:
            titre_prof, _ = reformuler_pour_professeur(act)
        titre_prof = retirer_km_du_titre(titre_prof)

        dist_val = float(act.get("distance_km") or 0.0)
        vit_val = float(act.get("vitesse_kmh") or 0.0)
        deniv_val = int(act.get("denivele_m") or 0)
        fc_val = int(act.get("fc_moyenne")) if act.get("fc_moyenne") else None

        sport_nom = act.get("sport", "Sport")
        sport_badge_style = get_sport_style(sport_nom)
        date_affichee = act.get("date", "")

        row_data = [
            (numero_seance, align_center, row_base_fill, regular_font, None),
            (date_affichee, align_center, row_base_fill, regular_font, None),
            (sport_nom, align_center, sport_badge_style["fill"], sport_badge_style["font"], None),
            (titre_prof, align_left, row_base_fill, Font(name="Calibri", size=10, bold=True), None),
            (act.get("temps", ""), align_center, row_base_fill, bold_font, None),
            (dist_val, align_right, row_base_fill, regular_font, "0.00"),
            (act.get("allure", ""), align_center, row_base_fill, bold_font, None),
            (vit_val, align_right, row_base_fill, regular_font, "0.0"),
            (deniv_val, align_right, row_base_fill, regular_font, "#,##0"),
            (f"{fc_val} bpm" if fc_val else "-", align_center, row_base_fill, bold_font if fc_val else regular_font, None),
        ]

        for col_idx, (val, alignment, fill, font, num_format) in enumerate(row_data, start=1):
            cell = ws_detail.cell(row=current_row, column=col_idx, value=val)
            cell.fill = fill
            cell.border = border_standard
            cell.alignment = alignment
            cell.font = font
            if num_format:
                cell.number_format = num_format

        numero_seance += 1
        current_row += 1

    ws_detail.freeze_panes = "A2"

    # ---------------------------------------------------------------------------------
    # FEUILLE 2 : SYNTHÈSE HEBDOMADAIRE (Mesures, Volumes et Moyennes)
    # ---------------------------------------------------------------------------------
    ws_synthese = wb.create_sheet(title="📊 Synthèse Hebdomadaire")
    ws_synthese.views.sheetView[0].showGridLines = True

    # Bandeau Titre
    ws_synthese.merge_cells("A1:H1")
    cell_titre = ws_synthese["A1"]
    cell_titre.value = "SUIVI DES ACTIVITÉS PHYSIQUES & SPORTIVES"
    cell_titre.fill = navy_fill
    cell_titre.font = title_font
    cell_titre.alignment = align_center
    ws_synthese.row_dimensions[1].height = 36

    ws_synthese.merge_cells("A2:H2")
    cell_sub = ws_synthese["A2"]
    cell_sub.value = "Relevé hebdomadaire des volumes horaires, distances et dénivelés (Depuis le 12/09/2026)"
    cell_sub.fill = dark_blue_fill
    cell_sub.font = subtitle_font
    cell_sub.alignment = align_center
    ws_synthese.row_dimensions[2].height = 24

    ws_synthese.row_dimensions[3].height = 12

    headers_synthese = [
        ("Période / Semaine", 32),
        ("Nb Séances", 14),
        ("Volume Total", 16),
        ("Distance Totale (km)", 20),
        ("Dénivelé Cumulé (m)", 20),
        ("Disciplines Pratiquées", 28),
        ("Moyenne Distance / Séance", 24),
        ("Moyenne Durée / Séance", 22),
    ]

    for col_idx, (name, width) in enumerate(headers_synthese, start=1):
        c = ws_synthese.cell(row=4, column=col_idx, value=name)
        c.fill = navy_fill
        c.font = header_font
        c.alignment = align_center
        c.border = border_header
        col_letter = get_column_letter(col_idx)
        ws_synthese.column_dimensions[col_letter].width = width

    ws_synthese.row_dimensions[4].height = 28

    current_s_row = 5
    total_global_sec = 0
    total_global_seances = 0
    total_global_km = 0.0
    total_global_deniv = 0

    for (year, w_num), s_data in semaines_dict.items():
        ws_synthese.row_dimensions[current_s_row].height = 26
        nb_seances = len(s_data["activites"])
        total_sec = s_data["total_sec"]
        total_km = round(s_data["total_km"], 2)
        total_deniv = s_data["total_denivele"]
        volume_str = format_secondes_vers_heures(total_sec)
        sports_str = ", ".join(sorted(s_data["sports"])) or "Sport"

        moy_dist = round(total_km / nb_seances, 2) if nb_seances > 0 else 0.0
        moy_sec = int(total_sec / nb_seances) if nb_seances > 0 else 0
        moy_duree_str = format_secondes_vers_heures(moy_sec)

        total_global_sec += total_sec
        total_global_seances += nb_seances
        total_global_km += total_km
        total_global_deniv += total_deniv

        row_vals = [
            (s_data["label"], align_left, white_fill, regular_font, None),
            (nb_seances, align_center, white_fill, bold_font, "0"),
            (volume_str, align_center, white_fill, bold_font, None),
            (total_km, align_right, white_fill, regular_font, "0.00"),
            (total_deniv, align_right, white_fill, regular_font, "#,##0"),
            (sports_str, align_left, white_fill, regular_font, None),
            (moy_dist, align_right, white_fill, regular_font, "0.00"),
            (moy_duree_str, align_center, white_fill, regular_font, None),
        ]

        for col_idx, (val, alignment, fill, font, num_fmt) in enumerate(row_vals, start=1):
            cell = ws_synthese.cell(row=current_s_row, column=col_idx, value=val)
            cell.alignment = alignment
            cell.fill = fill
            cell.font = font
            cell.border = border_standard
            if num_fmt:
                cell.number_format = num_fmt

        current_s_row += 1

    # Ligne des Totaux Généraux
    ws_synthese.row_dimensions[current_s_row].height = 28
    tot_vol = format_secondes_vers_heures(total_global_sec)
    moy_glob_dist = round(total_global_km / total_global_seances, 2) if total_global_seances > 0 else 0.0
    moy_glob_sec = int(total_global_sec / total_global_seances) if total_global_seances > 0 else 0
    moy_glob_str = format_secondes_vers_heures(moy_glob_sec)

    totaux_cells = [
        ("TOTAL CUMULÉ", align_left, bold_font, None),
        (total_global_seances, align_center, bold_font, "0"),
        (tot_vol, align_center, bold_font, None),
        (round(total_global_km, 2), align_right, bold_font, "0.00"),
        (total_global_deniv, align_right, bold_font, "#,##0"),
        (f"{len(semaines_dict)} semaines enregistrées", align_left, regular_font, None),
        (moy_glob_dist, align_right, bold_font, "0.00"),
        (moy_glob_str, align_center, bold_font, None),
    ]

    for col_idx, (val, alignment, font, num_fmt) in enumerate(totaux_cells, start=1):
        c = ws_synthese.cell(row=current_s_row, column=col_idx, value=val)
        c.fill = light_blue_fill
        c.alignment = alignment
        c.font = font
        c.border = border_standard
        if num_fmt:
            c.number_format = num_fmt

    ws_synthese.freeze_panes = "A5"

    errors = []
    saved_paths = []
    try:
        wb.save(target_path)
        saved_paths.append(target_path)
    except PermissionError:
        errors.append("Le fichier Excel est actuellement ouvert dans un autre programme. Veuillez le fermer avant de synchroniser.")
    except Exception as e:
        errors.append(f"Erreur d'enregistrement Excel : {e}")

    if target_path != EXCEL_LOCAL_PATH:
        try:
            wb.save(EXCEL_LOCAL_PATH)
            saved_paths.append(EXCEL_LOCAL_PATH)
        except Exception:
            pass

    if not saved_paths and errors:
        raise PermissionError(errors[0])

    return saved_paths[0] if saved_paths else EXCEL_LOCAL_PATH

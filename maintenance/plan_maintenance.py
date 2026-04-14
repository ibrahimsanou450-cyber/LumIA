"""
lumia/maintenance/plan_maintenance.py
Générateur de plans de maintenance PV — LumIA
SANOU Ibrahim — 2iE 2026
"""
from typing import Dict, List, Optional
import logging

logger = logging.getLogger("LumIA.Maintenance")


class PlanMaintenance:
    """Génère des plans de maintenance préventive et corrective."""

    # Calendrier de maintenance (tâche, fréquence, durée, priorité)
    TACHES_PREVENTIVES = [
        # Hebdomadaires
        ("Inspection visuelle panneaux (poussière, ombre, dégâts)", "Hebdomadaire", "10 min", "HAUTE"),
        ("Vérification voyants régulateur (charge OK, pas d'alarme)", "Hebdomadaire", "5 min", "HAUTE"),
        # Mensuelles
        ("Nettoyage panneaux à l'eau propre + chiffon doux", "Mensuelle", "30 min", "HAUTE"),
        ("Mesure tension batteries en circuit ouvert (12.6V = plein)", "Mensuelle", "15 min", "HAUTE"),
        ("Vérification serrage borniers et connecteurs", "Mensuelle", "20 min", "HAUTE"),
        ("Lecture compteurs : énergie produite vs consommée", "Mensuelle", "10 min", "MOYENNE"),
        ("Contrôle température boîtiers (main — pas brûlant)", "Mensuelle", "5 min", "MOYENNE"),
        # Trimestrielles
        ("Mesure densité électrolyte batteries (hydromètre) si AGM ouvert", "Trimestrielle", "20 min", "HAUTE"),
        ("Vérification étanchéité toiture / supports panneaux", "Trimestrielle", "30 min", "HAUTE"),
        ("Inspection câbles : signes d'usure, rongeurs, surchauffe", "Trimestrielle", "30 min", "HAUTE"),
        ("Test disjoncteurs et fusibles (ouverture/fermeture)", "Trimestrielle", "15 min", "HAUTE"),
        ("Nettoyage intérieur armoire électrique (poussière)", "Trimestrielle", "20 min", "MOYENNE"),
        # Semestrielles
        ("Mesure courant de court-circuit Isc chaque panneau (clamp)", "Semestrielle", "60 min", "HAUTE"),
        ("Vérification orientation optimale panneaux (ajustement si nécessaire)", "Semestrielle", "30 min", "MOYENNE"),
        ("Test capacité batteries (décharge contrôlée et mesure)", "Semestrielle", "120 min", "HAUTE"),
        # Annuelles
        ("Contrôle complet thermographie panneaux (caméra infrarouge)", "Annuelle", "60 min", "HAUTE"),
        ("Vérification conformité installation aux normes IEC", "Annuelle", "120 min", "HAUTE"),
        ("Rapport performance annuelle : production vs prévision", "Annuelle", "60 min", "HAUTE"),
        ("Remplacement fusibles si vieillissement détecté", "Annuelle", "30 min", "MOYENNE"),
        ("Contrôle et resserrage de TOUTES les connexions", "Annuelle", "90 min", "HAUTE"),
    ]

    # Arbre de diagnostic : symptôme → causes → solutions
    DIAGNOSTICS = {
        "batteries_ne_chargent_plus": {
            "symptomes": ["Voyant charge toujours rouge","Tension batterie < 11V (12V sys.)","Autonomie réduite de 50%+"],
            "causes": ["Batteries sulfatées (DOD dépassé régulièrement)","Régulateur défectueux","Connexions oxydées","Panneau sous-performant (ombre, saleté)"],
            "solutions": ["Mesurer tension batterie à vide et en charge","Tester régulateur avec multimètre","Nettoyer et resserrer connexions","Vérifier production panneau (Isc, Voc)","Remplacer batteries si < 5 ans et tension < 10.5V"],
        },
        "panneau_sous_performant": {
            "symptomes": ["Production inférieure de >20% au calcul","Panneau visuellement intact mais Isc faible"],
            "causes": ["Ombrage partiel (branche, poussière, excrément oiseau)","Cellule cassée internement","Délamination","Point chaud (hot spot)"],
            "solutions": ["Nettoyer panneau soigneusement","Mesurer Isc et Voc de chaque panneau séparément","Inspecter à contre-jour (cellules fissurées)","Si hot spot : thermographie infrarouge","Remplacer panneau défectueux"],
        },
        "regulateur_en_alarme": {
            "symptomes": ["Alarme rouge fixe ou clignotante","LED d'erreur allumée","Batterie non chargée"],
            "causes": ["Surcharge (trop d'appareils)","Court-circuit batterie","Température excessive","Polarité inversée"],
            "solutions": ["Lire le code d'erreur dans le manuel","Réduire la charge totale","Vérifier ventilation autour du régulateur","Couper l'alimentation 10 min et rallumer","Vérifier polarité des connexions"],
        },
        "onduleur_en_defaut": {
            "symptomes": ["Onduleur s'éteint seul","Pas de 230V en sortie","Beep d'alarme"],
            "causes": ["Batterie trop déchargée (< 10.5V)","Surcharge instantanée (démarrage moteur)","Température excessive","Dysfonctionnement interne"],
            "solutions": ["Vérifier tension batterie — recharger si < 11V","Réduire la charge (éteindre certains appareils)","Améliorer ventilation","Faire reset (extinction 30 sec puis rallumage)","Contacter technicien si problème persiste"],
        },
        "cable_chaud": {
            "symptomes": ["Câble chaud au toucher","Odeur de brûlé","Disjoncteur déclenché"],
            "causes": ["Connexion mal serrée (résistance de contact)","Section de câble insuffisante","Surcharge","Court-circuit partiel"],
            "solutions": ["⚠️ COUPER L'ALIMENTATION IMMÉDIATEMENT","Identifier le câble concerné","Vérifier et resserrer toutes les connexions","Mesurer résistance de contact (< 0.1 Ω)","Remplacer câble si section insuffisante","Ne JAMAIS remettre sous tension sans vérification complète"],
        },
    }

    def generer_resume(self, res: Optional[Dict] = None) -> List[str]:
        """Retourne un résumé des tâches de maintenance (liste de strings)."""
        lignes = [
            "HEBDOMADAIRE : Inspection visuelle panneaux + voyants régulateur",
            "MENSUELLE    : Nettoyage panneaux + mesure tension batteries + serrage borniers",
            "TRIMESTRIELLE: Densité électrolyte + inspection câbles + test fusibles",
            "SEMESTRIELLE : Mesure Isc/Voc panneaux + test capacité batteries",
            "ANNUELLE     : Thermographie + rapport performance + conformité IEC",
        ]
        if res:
            nb_bat = res.get("nb_batteries", 0)
            lignes.append(f"Votre installation : {nb_bat} batteries — vérification densité critique !")
        return lignes

    def generer_plan_complet(self, res: Optional[Dict] = None) -> str:
        """Génère le plan de maintenance complet en texte formaté."""
        tension = res.get("tension",24) if res else 24
        nb_bat  = res.get("nb_batteries",4) if res else 4
        lieu    = res.get("lieu","Ouagadougou") if res else "Ouagadougou"
        v_bat   = "12.6" if tension == 12 else "25.2" if tension == 24 else "50.4"

        texte = (
            f"🔧 PLAN DE MAINTENANCE — LumIA SolarDim Pro\n"
            f"{'─'*50}\n"
            f"Installation : {tension}V | {nb_bat} batteries | {lieu}\n\n"
            f"📅 PLANNING HEBDOMADAIRE\n"
            f"   ✓ Inspection visuelle panneaux (poussière, ombres, dégâts)\n"
            f"   ✓ Vérification voyants régulateur (aucune alarme)\n"
            f"   ✓ Contrôle niveau de charge batteries (≥ 50%)\n\n"
            f"📅 PLANNING MENSUEL\n"
            f"   ✓ Nettoyage panneaux à l'eau + chiffon doux (matin tôt)\n"
            f"   ✓ Mesure tension batteries à vide : doit être {v_bat}V (plein)\n"
            f"   ✓ Vérification serrage de tous les borniers et connecteurs\n"
            f"   ✓ Relevé des compteurs : énergie produite vs consommée\n"
            f"   ✓ Contrôle température boîtiers (pas brûlants)\n\n"
            f"📅 PLANNING TRIMESTRIEL\n"
            f"   ✓ Mesure densité électrolyte batteries (hydromètre)\n"
            f"   ✓ Inspection câbles : usure, rongeurs, surchauffe\n"
            f"   ✓ Test disjoncteurs et fusibles (ouverture/fermeture)\n"
            f"   ✓ Nettoyage armoire électrique (anti-poussière)\n"
            f"   ✓ Vérification étanchéité supports et toiture\n\n"
            f"📅 PLANNING SEMESTRIEL\n"
            f"   ✓ Mesure Isc et Voc de chaque panneau (clamp mètre)\n"
            f"   ✓ Test capacité réelle batteries (décharge contrôlée)\n"
            f"   ✓ Ajustement orientation panneaux si nécessaire\n\n"
            f"📅 PLANNING ANNUEL\n"
            f"   ✓ Thermographie infrarouge panneaux (hot spots)\n"
            f"   ✓ Rapport de performance annuelle complet\n"
            f"   ✓ Resserrage COMPLET de toutes les connexions\n"
            f"   ✓ Vérification conformité IEC 62548 + IEC 60364\n\n"
            f"⚠️  ALERTES CRITIQUES\n"
            f"   → Tension batterie < 11V (sys.12V) ou < 22V (sys.24V) : recharger en urgence\n"
            f"   → Câble chaud au toucher : COUPER L'ALIMENTATION IMMÉDIATEMENT\n"
            f"   → Odeur de soufre/brûlé : vérifier batteries et connexions\n"
            f"   → Alarme régulateur rouge fixe : consulter le manuel + contacter technicien\n\n"
            f"💡 Voulez-vous les conseils d'optimisation de votre installation ?"
        )
        return texte

    def generer_conseils_optimisation(self, res: Optional[Dict] = None) -> str:
        """Génère des conseils d'optimisation personnalisés."""
        energie  = res.get("energie_wh",2000)  if res else 2000
        tension  = res.get("tension",24)        if res else 24
        lieu     = res.get("lieu","Ouagadougou")if res else "Ouagadougou"
        nb_pan   = res.get("nb_panneaux",3)     if res else 3
        nb_bat   = res.get("nb_batteries",4)    if res else 4

        return (
            f"📈 CONSEILS D'OPTIMISATION — LumIA\n"
            f"{'─'*50}\n"
            f"Installation analysée : {energie:.0f} Wh/j | {tension}V | {lieu}\n\n"
            f"☀️  OPTIMISATION DES PANNEAUX\n"
            f"   • Orientation idéale : plein Sud (hémisphère Nord) | Inclinaison = latitude ± 10°\n"
            f"   • Nettoyage préventif chaque lundi matin (avant forte chaleur)\n"
            f"   • Éviter toute ombre portée — même 1 cellule ombrée réduit tout le panneau\n"
            f"   • Espacement entre rangées : ≥ 1.5× hauteur panneau (éviter auto-ombrage)\n\n"
            f"🔋  OPTIMISATION DES BATTERIES\n"
            f"   • Maintenir DOD < 50% (batteries AGM) pour tripler leur durée de vie\n"
            f"   • Température idéale de stockage : 15-25°C (éviter soleil direct)\n"
            f"   • Égalisation mensuelle : charge à 14.4V/batterie 12V pendant 2-3h\n"
            f"   • Ne jamais mélanger batteries de marques ou d'âges différents\n\n"
            f"⚡  OPTIMISATION DE LA CONSOMMATION\n"
            f"   • Planifier les charges lourdes entre 10h-15h (forte production)\n"
            f"   • En période nuageuse : éteindre réfrigérateur 2h/j si charge < 30%\n"
            f"   • Remplacer ampoules incandescentes par LED (économie 80% éclairage)\n"
            f"   • Débrancher appareils en veille (TV, box, chargeurs) : -5 à 10% conso\n\n"
            f"📊  EXTENSION DU SYSTÈME\n"
            f"   • Ajouter un panneau : vérifier que le régulateur actuel supporte ({nb_pan+1} panneaux)\n"
            f"   • Ajouter des batteries : toujours en parallèle, même marque/capacité\n"
            f"   • Passez en {tension*2}V si énergie > {int(energie*1.5):.0f} Wh/j (pertes câbles réduites)\n\n"
            f"🔢  INDICATEURS À SURVEILLER\n"
            f"   • Production réelle ÷ Production théorique > 85% ✓ (sinon : nettoyer panneaux)\n"
            f"   • Tension batterie 7h matin > 12.2V (sys.12V) ou 24.4V (sys.24V) ✓\n"
            f"   • Autonomie réelle ≥ 2 jours ✓ (sinon : batteries à vérifier)"
        )

    def generer_arbre_diagnostic(self, symptome: str) -> str:
        """Retourne le diagnostic pour un symptôme donné."""
        s = symptome.lower()
        for cle, data in self.DIAGNOSTICS.items():
            if any(mot in s for mot in cle.split("_")):
                causes_txt   = "\n".join(f"   → {c}" for c in data["causes"])
                solutions_txt= "\n".join(f"   ✓ {s}" for s in data["solutions"])
                symptomes_txt= "\n".join(f"   • {sy}" for sy in data["symptomes"])
                return (
                    f"🔍 DIAGNOSTIC — {cle.replace('_',' ').upper()}\n"
                    f"{'─'*45}\n"
                    f"Symptômes observés :\n{symptomes_txt}\n\n"
                    f"Causes probables :\n{causes_txt}\n\n"
                    f"Solutions recommandées :\n{solutions_txt}"
                )
        return "Symptôme non reconnu. Décrivez plus précisément le problème observé."

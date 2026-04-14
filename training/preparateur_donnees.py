"""
lumia/training/preparateur_donnees.py
Préparation des données d'entraînement pour fine-tuning LumIA.
SANOU Ibrahim — 2iE 2026

Format : JSONL — paires instruction/réponse pour fine-tuning LLM.
Compatible : HuggingFace Transformers, LLaMA-Factory, Unsloth.
"""
import json
import random
import logging
from pathlib import Path
from typing import List, Dict
from lumia.core.calculs_pv import CalculsPV, HPSH

logger = logging.getLogger("LumIA.Training")

SYSTEM_PROMPT = (
    "Tu es LumIA, un assistant IA expert en énergie solaire photovoltaïque (PV) autonome, "
    "spécialisé pour l'Afrique francophone. Tu appliques les normes IEC 62548 et IEC 60364. "
    "Tu réponds toujours en français, avec précision technique et exemples concrets terrain."
)


class PreparateurDonnees:
    """
    Génère des données d'entraînement synthétiques et formate
    les données réelles pour le fine-tuning du modèle LumIA.
    """

    def __init__(self, output_dir: str = "lumia/data"):
        self.output = Path(output_dir)
        self.output.mkdir(parents=True, exist_ok=True)
        self.calc = CalculsPV()

    # ── GÉNÉRATION SYNTHÉTIQUE ───────────────────────────────────
    def generer_exemples_dimensionnement(self, n: int = 500) -> List[Dict]:
        """Génère n exemples de dimensionnement avec calculs réels validés."""
        exemples = []
        appareils_pool = [
            ("Ampoule LED",    10,  6),
            ("Ventilateur",    50,  5),
            ("Téléviseur",     80,  4),
            ("Réfrigérateur",  150, 10),
            ("Pompe à eau",    200,  3),
            ("Ordinateur",     60,   8),
            ("Chargeur tel.",  10,   3),
            ("Climatiseur",    1200, 4),
        ]

        for _ in range(n):
            # Sélection aléatoire d'appareils
            nb_app = random.randint(2, 6)
            sélection = random.sample(appareils_pool, nb_app)
            appareils = []
            for nom, p, h in sélection:
                qte = random.randint(1, 4)
                # Variation ±20% de la puissance
                p_vary = p * random.uniform(0.8, 1.2)
                h_vary = random.uniform(max(1, h-2), min(12, h+2))
                appareils.append({"nom":nom,"quantite":qte,"puissance":round(p_vary),"heures":round(h_vary,1)})

            lieu = random.choice(list(HPSH.keys()))
            tension = random.choice([12, 24, 48])

            # Calcul réel
            res = self.calc.dimensionner_complet(appareils, tension=tension, lieu=lieu)

            # Formater la question
            app_str = ", ".join(
                f"{a['quantite']} {a['nom']} {a['puissance']:.0f}W/{a['heures']:.0f}h"
                for a in appareils
            )
            question = f"Dimensionner une installation solaire à {lieu} en {tension}V avec : {app_str}."

            # Formater la réponse
            reponse = (
                f"Voici le dimensionnement complet pour {lieu} ({tension}V) :\n\n"
                f"Énergie totale : {res['energie_wh']:.0f} Wh/j\n"
                f"Panneaux PV : {res['nb_panneaux']} × {res['puissance_panneau']:.0f} Wc = {res['puissance_pv_wc']:.0f} Wc\n"
                f"Régulateur : {res['calibre_reg']}A {res['type_reg']} / {tension}V\n"
                f"Batteries : {res['capacite_bat']:.0f} Ah — {res['nb_batteries']} unités ({res['config_bat']})\n"
                f"Onduleur : {res['calibre_ond']}W — {res['type_ond']}\n"
                f"Câbles PV→Rég : {res['cables']['pv_regulateur']:.0f} mm²\n"
                f"Coût estimé : {res['cout_total_fcfa']:,.0f} FCFA\n\n"
                f"Formules utilisées (IEC 62548) :\n"
                f"E_total = Σ(P×Qté×t) = {res['energie_wh']:.0f} Wh/j\n"
                f"P_PV = (E/η×H_psh)×Marge = {res['puissance_pv_wc']:.0f} Wc\n"
                f"C_bat = (E×N_auto)/(DOD×V×η_bat) = {res['capacite_bat']:.0f} Ah"
            )

            exemples.append({
                "messages": [
                    {"role":"system","content":SYSTEM_PROMPT},
                    {"role":"user","content":question},
                    {"role":"assistant","content":reponse}
                ]
            })

        logger.info(f"{len(exemples)} exemples dimensionnement générés")
        return exemples

    def generer_exemples_qa_technique(self) -> List[Dict]:
        """Génère des paires Q&A sur les concepts techniques solaires."""
        qa_pairs = [
            ("Quelle est la différence entre MPPT et PWM ?",
             "Le MPPT (Maximum Power Point Tracking) est plus efficace : il trouve et maintient le point de puissance maximale du panneau, offrant 15-30% de rendement supplémentaire. Le PWM (Pulse Width Modulation) est plus simple et moins cher mais limite la tension d'entrée à la tension batterie. Recommandation : MPPT pour tout système ≥ 24V ou > 300 Wc."),
            ("Qu'est-ce que le DOD et pourquoi est-il important ?",
             "Le DOD (Depth of Discharge) est la profondeur de décharge maximale admissible d'une batterie. Pour batteries AGM/GEL : DOD max = 50% (ne jamais dépasser pour ne pas sulfater les plaques). Pour batteries Lithium LiFePO4 : DOD = 80%. Dépasser le DOD réduit la durée de vie de 40-70%."),
            ("Comment choisir la tension système : 12V, 24V ou 48V ?",
             "Règle IEC 62548 : < 600 Wh/j → 12V ; 600-4000 Wh/j → 24V (standard maison rurale Afrique) ; > 4000 Wh/j → 48V. Le 24V réduit les pertes par effet Joule dans les câbles et permet l'utilisation de régulateurs plus puissants. Le 48V est recommandé pour les gros sites (pompage, école, hôpital)."),
            ("Pourquoi multiplier le courant par 1.25 pour le régulateur ?",
             "Le facteur 1.25 est imposé par la norme IEC 62548 §4.4. Il correspond au courant de court-circuit Isc des panneaux, qui peut être supérieur au courant nominal lors d'irradiation exceptionnelle (effet de réflexion nuages, neige). Ce facteur protège le régulateur contre les surcharges transitoires."),
            ("Comment calculer la section d'un câble ?",
             "Formule IEC 60364 : S (mm²) = (ρ × 2L × I) / ΔU_max. Où ρ = 0.0175 Ω·mm²/m (cuivre), L = longueur du câble (m), I = courant (A), ΔU_max = tension × 3% (chute de tension admissible). La section normalisée supérieure est toujours choisie. Exemple : câble 5m, 30A, 24V → S = (0.0175×10×30)/0.72 = 7.3 mm² → choisir 10 mm²."),
            ("Quelles sont les H_psh moyennes en Afrique de l'Ouest ?",
             "Données NASA SSE (heures de pic solaire par jour) : Ouagadougou 5.8, Bamako 5.9, Niamey 6.1, Agadez 7.0, Dakar 5.7, Abidjan 5.0, Lomé 5.1. Ces valeurs sont des moyennes annuelles. En saison sèche, les valeurs sont 10-15% plus élevées. La valeur H_psh est cruciale : une erreur de 10% se traduit par 10% d'erreur sur la puissance PV."),
            ("Comment entretenir les batteries AGM ?",
             "Plan de maintenance batteries AGM : Hebdomadaire : vérifier tension à vide (12.6V = plein, 12.0V = 50%, 11.5V = vide). Mensuel : mesure densité électrolyte si AGM ouvert (1.265 = plein). Trimestriel : égalisation à 14.4V pendant 2-3h. Annuel : test capacité par décharge contrôlée. Toujours maintenir DOD < 50%. Température idéale : 15-25°C."),
            ("Quelle est l'autonomie recommandée pour une installation solaire ?",
             "L'autonomie (jours sans soleil) dépend du contexte : Zone Sahel (Burkina, Niger, Mali) : 2 jours (ensoleillement très fiable). Zone humide (Côte d'Ivoire, Bénin côtier) : 3 jours. Équipements critiques (pompe, hôpital) : 3-4 jours minimum. L'autonomie se calcule par : C_bat = (E_total × N_auto) / (DOD × V_sys × η_bat)."),
        ]

        exemples = []
        for question, reponse in qa_pairs:
            exemples.append({
                "messages": [
                    {"role":"system","content":SYSTEM_PROMPT},
                    {"role":"user","content":question},
                    {"role":"assistant","content":reponse}
                ]
            })
        return exemples

    def generer_exemples_maintenance(self) -> List[Dict]:
        """Génère des exemples de dialogue maintenance."""
        ex = [
            {"user":"Ma batterie ne charge plus depuis 2 jours.",
             "assistant":"Ce symptôme peut avoir plusieurs causes. Procédure de diagnostic :\n1. Mesurez la tension batterie à vide (sans charge) → doit être 12.6V (plein) à 11.5V (vide en 12V)\n2. Si tension < 11V : batterie profondément déchargée ou sulfatée. Tentez une charge lente à 13.8V pendant 24h.\n3. Vérifiez le régulateur : voyants d'état, connexions panneaux.\n4. Mesurez la production panneaux (Isc avec clamp-mètre).\n5. Nettoyez les connexions oxydées avec de la graisse anti-oxydation.\nSi la batterie ne remonte pas au-dessus de 12.2V après charge complète : elle est à remplacer."},
            {"user":"Mon panneau produit beaucoup moins que prévu.",
             "assistant":"Causes fréquentes de sous-production et solutions :\n1. Saleté/poussière : nettoyez le panneau avec de l'eau et un chiffon doux (gain souvent 10-20%)\n2. Ombrage partiel : vérifiez qu'aucun obstacle (branche, bâtiment, antenne) ne fait d'ombre entre 9h-16h\n3. Connexions dégradées : mesurez Voc et Isc séparément sur chaque panneau\n4. Orientation incorrecte : le panneau doit faire face au Sud (en Afrique), inclinaison = latitude ± 10°\n5. Panneau défectueux : si Isc < 80% de la valeur nominale malgré nettoyage → remplacement"},
        ]
        return [{"messages":[{"role":"system","content":SYSTEM_PROMPT},
                              {"role":"user","content":e["user"]},
                              {"role":"assistant","content":e["assistant"]}]} for e in ex]

    # ── EXPORT JSONL ─────────────────────────────────────────────
    def exporter_jsonl(self, exemples: List[Dict], filename: str) -> str:
        """Exporte les exemples au format JSONL pour HuggingFace."""
        path = self.output / filename
        with open(path, "w", encoding="utf-8") as f:
            for ex in exemples:
                f.write(json.dumps(ex, ensure_ascii=False) + "\n")
        logger.info(f"{len(exemples)} exemples exportés → {path}")
        return str(path)

    def generer_tout(self, n_dim: int = 500) -> Dict[str, str]:
        """Génère et exporte TOUTES les données d'entraînement."""
        all_data = []
        all_data.extend(self.generer_exemples_dimensionnement(n_dim))
        all_data.extend(self.generer_exemples_qa_technique())
        all_data.extend(self.generer_exemples_maintenance())

        random.shuffle(all_data)
        n = len(all_data)
        train = all_data[:int(n*0.85)]
        val   = all_data[int(n*0.85):int(n*0.95)]
        test  = all_data[int(n*0.95):]

        paths = {
            "train": self.exporter_jsonl(train, "train.jsonl"),
            "val":   self.exporter_jsonl(val,   "val.jsonl"),
            "test":  self.exporter_jsonl(test,  "test.jsonl"),
        }
        logger.info(f"Dataset : {len(train)} train | {len(val)} val | {len(test)} test")
        return paths

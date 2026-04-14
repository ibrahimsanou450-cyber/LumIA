"""
lumia/core/moteur_ia.py
Moteur IA principal — Orchestration des modules LumIA.
SANOU Ibrahim — 2iE 2026

Architecture hybride :
  1. Détection d'intention (règles + LLM optionnel)
  2. Extraction d'entités (NLP regex + LLM)
  3. Sélection du module approprié
  4. Génération de la réponse enrichie
"""
import re, logging
from typing import Dict, List, Optional
from enum import Enum

from lumia.core.calculs_pv import CalculsPV
from lumia.core.config import Config

logger = logging.getLogger("LumIA.MoteurIA")


class Intention(Enum):
    DIMENSIONNEMENT    = "dimensionnement"
    SCHEMA_PV          = "schema_pv"
    MAINTENANCE        = "maintenance"
    OPTIMISATION       = "optimisation"
    QUESTION_TECH      = "question_technique"
    BONJOUR            = "bonjour"
    AIDE               = "aide"
    INCONNU            = "inconnu"


class Session:
    """Gère le contexte d'une conversation."""
    def __init__(self, session_id: str = "default"):
        self.session_id = session_id
        self._historique: List[Dict] = []
        self._resultats:  Optional[Dict] = None
        self._appareils:  List[Dict] = []
        self._lieu:       str = "Ouagadougou"
        self._tension:    Optional[int] = None

    def ajouter_message(self, role: str, texte: str):
        self._historique.append({"role": role, "texte": texte})

    def sauvegarder_resultats(self, res: Dict):
        self._resultats = res
        self._appareils = res.get("appareils", [])
        self._lieu      = res.get("lieu", "Ouagadougou")
        self._tension   = res.get("tension")

    def get_resultats(self) -> Optional[Dict]: return self._resultats
    def get_historique(self) -> List[Dict]:    return self._historique
    def get_appareils(self) -> List[Dict]:     return self._appareils
    def get_lieu(self) -> str:                 return self._lieu


class MoteurIA:
    """
    Orchestrateur principal de LumIA.
    Analyse les requêtes et délègue aux modules spécialisés.
    """
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config()
        self.calc   = CalculsPV()
        self.llm    = self._init_llm()
        logger.info(f"MoteurIA initialisé [mode={self.config.mode_ia}]")

    def _init_llm(self):
        """Initialise le LLM selon la configuration."""
        mode = self.config.mode_ia
        if mode == "rule_based":
            return None
        elif mode == "api_openai" and self.config.openai_api_key:
            try:
                from openai import OpenAI
                logger.info("LLM: OpenAI API")
                return {"type":"openai", "client":OpenAI(api_key=self.config.openai_api_key)}
            except ImportError:
                logger.warning("openai non installé → mode règles")
        elif mode == "api_anthropic" and self.config.anthropic_api_key:
            try:
                import anthropic
                logger.info("LLM: Anthropic API")
                return {"type":"anthropic","client":anthropic.Anthropic(api_key=self.config.anthropic_api_key)}
            except ImportError:
                logger.warning("anthropic non installé → mode règles")
        elif mode in ("local_llm","hybride") and self.config.chemin_modele_local:
            try:
                from transformers import pipeline
                logger.info(f"LLM: modèle local {self.config.chemin_modele_local}")
                return {"type":"local","pipeline":pipeline(
                    "text-generation", model=self.config.chemin_modele_local,
                    max_new_tokens=512, do_sample=True,
                    temperature=self.config.temperature)}
            except Exception as e:
                logger.warning(f"Modèle local indisponible : {e} → mode règles")
        return None

    # ── DÉTECTION D'INTENTION ────────────────────────────────────
    def analyser_intention(self, texte: str) -> Intention:
        t = texte.lower()
        if any(w in t for w in ["bonjour","salut","bonsoir","hello","coucou"]):
            return Intention.BONJOUR
        if any(w in t for w in ["aide","help","comment utiliser","que peux-tu"]):
            return Intention.AIDE
        if any(w in t for w in ["schéma","schema","dessin","câblage","cablage","plan électrique","connexion"]):
            return Intention.SCHEMA_PV
        if any(w in t for w in ["maintenance","entretien","nettoyage","inspection","vérif","contrôle"]):
            return Intention.MAINTENANCE
        if any(w in t for w in ["optim","améliorer","performance","rendement","économ","agrandir","ajouter appareil"]):
            return Intention.OPTIMISATION
        if any(w in t for w in ["dimension","calcul","panneau","batterie","régulateur","watt","kwh","wh/j",
                                  "alimenter","maison","ampoule","frigo","ventilateur","pompe","télé","tv"]):
            return Intention.DIMENSIONNEMENT
        if any(w in t for w in ["comment","pourquoi","qu'est","expliqu","norme","iec","mppt","pwm","dod","hpsh"]):
            return Intention.QUESTION_TECH
        return Intention.INCONNU

    # ── EXTRACTION APPAREILS ─────────────────────────────────────
    def extraire_appareils(self, texte: str) -> List[Dict]:
        """Extrait les appareils depuis le texte en langage naturel."""
        appareils = []
        t = texte.lower()

        # Dictionnaire de patterns (nom_brut → nom_propre)
        catalogue = {
            "ampoule|lampe|led|luminaire":       "Ampoule LED",
            "ventilateur|brasseur|fan":          "Ventilateur",
            "réfrigérateur|frigo|réfrig":        "Réfrigérateur",
            "télévision|téléviseur|tv|tele":     "Téléviseur",
            "pompe":                             "Pompe à eau",
            "ordinateur|pc|laptop|portable":     "Ordinateur",
            "chargeur|charge|telephone|portable":"Chargeur téléphone",
            "climatiseur|clim|climatisation":    "Climatiseur",
            "congélateur|congelateur":           "Congélateur",
            "fer à repasser|fer":                "Fer à repasser",
            "radio":                             "Radio",
        }

        # Pattern : [qté] [appareil] [P]W [t]h
        tpl = r"(\d+)\s*(?:{})\s*(?:de\s*)?(\d+(?:\.\d+)?)\s*[wW]\s*(?:pendant\s*|/\s*|durant\s*)?(\d+(?:\.\d+)?)\s*h"
        for pattern_nom, nom_propre in catalogue.items():
            pat = tpl.format(pattern_nom)
            for m in re.finditer(pat, t):
                appareils.append({
                    "nom":      nom_propre,
                    "quantite": int(m.group(1)),
                    "puissance":float(m.group(2)),
                    "heures":   float(m.group(3)),
                })

        # Pattern sans quantité explicite : [appareil] [P]W [t]h
        tpl2 = r"(?<!\d\s)(?:{})\s*(?:de\s*)?(\d+(?:\.\d+)?)\s*[wW]\s*(?:pendant\s*|/\s*)?(\d+(?:\.\d+)?)\s*h"
        for pattern_nom, nom_propre in catalogue.items():
            pat2 = tpl2.format(pattern_nom)
            for m in re.finditer(pat2, t):
                # Éviter les doublons
                if not any(a["nom"]==nom_propre and a["puissance"]==float(m.group(1)) for a in appareils):
                    appareils.append({
                        "nom":      nom_propre,
                        "quantite": 1,
                        "puissance":float(m.group(1)),
                        "heures":   float(m.group(2)),
                    })
        return appareils

    def extraire_lieu(self, texte: str) -> Optional[str]:
        t = texte.title()
        for ville in self.calc.lister_villes():
            if ville in t: return ville
        return None

    def extraire_tension(self, texte: str) -> Optional[int]:
        t = texte.lower()
        for v in [48, 24, 12]:
            if f"{v}v" in t or f"{v} v" in t or f"{v} volts" in t:
                return v
        return None

    # ── APPEL LLM (si disponible) ────────────────────────────────
    def _appel_llm(self, prompt: str, system: str = "") -> Optional[str]:
        """Appelle le LLM configuré et retourne la réponse."""
        if not self.llm: return None
        try:
            if self.llm["type"] == "openai":
                msgs = []
                if system: msgs.append({"role":"system","content":system})
                msgs.append({"role":"user","content":prompt})
                r = self.llm["client"].chat.completions.create(
                    model=self.config.modele_api, messages=msgs,
                    temperature=self.config.temperature, max_tokens=self.config.max_tokens)
                return r.choices[0].message.content
            elif self.llm["type"] == "anthropic":
                r = self.llm["client"].messages.create(
                    model="claude-3-haiku-20240307",
                    max_tokens=self.config.max_tokens,
                    system=system or "Tu es LumIA, assistant IA spécialisé en énergie solaire PV.",
                    messages=[{"role":"user","content":prompt}])
                return r.content[0].text
            elif self.llm["type"] == "local":
                full_prompt = f"{system}\n\n{prompt}" if system else prompt
                out = self.llm["pipeline"](full_prompt)
                return out[0]["generated_text"][len(full_prompt):]
        except Exception as e:
            logger.error(f"Erreur LLM : {e}")
        return None

    # ── POINT D'ENTRÉE PRINCIPAL ─────────────────────────────────
    def repondre(self, texte: str, session: Optional[Session] = None) -> Dict:
        """
        Génère une réponse à une requête utilisateur.
        Retourne : {texte, type_reponse, calculs?, actions?, fichiers?}
        """
        if session: session.ajouter_message("user", texte)
        intention = self.analyser_intention(texte)
        logger.info(f"Intention: {intention.value}")

        if intention == Intention.BONJOUR:
            rep = self._bonjour()
        elif intention == Intention.AIDE:
            rep = self._aide()
        elif intention == Intention.DIMENSIONNEMENT:
            rep = self._dimensionner(texte, session)
        elif intention == Intention.SCHEMA_PV:
            rep = self._schema(texte, session)
        elif intention == Intention.MAINTENANCE:
            rep = self._maintenance(texte, session)
        elif intention == Intention.OPTIMISATION:
            rep = self._optimisation(texte, session)
        elif intention == Intention.QUESTION_TECH:
            rep = self._question_tech(texte)
        else:
            rep = self._inconnu(texte)

        if session: session.ajouter_message("assistant", rep.get("texte",""))
        return rep

    # ── RÉPONSES SPÉCIALISÉES ────────────────────────────────────
    def _bonjour(self) -> Dict:
        return {"texte":(
            "Bonjour ! Je suis LumIA 🌟 — votre assistant IA spécialisé en énergie solaire PV.\n\n"
            "Je peux vous aider à :\n"
            "  ⚡ Dimensionner votre installation solaire (panneaux, batteries, régulateur, câbles)\n"
            "  📐 Générer des schémas d'installation complets exportés en PDF terrain\n"
            "  🔧 Créer des plans de maintenance préventive et corrective personnalisés\n"
            "  📈 Optimiser les performances de votre système existant\n"
            "  💡 Répondre à toutes vos questions techniques (IEC 62548, MPPT, DOD...)\n\n"
            "Décrivez votre projet ou posez votre question — je suis là !"
        ),"type_reponse":"accueil","actions":["Commencer dimensionnement","Voir démo","Poser une question"]}

    def _aide(self) -> Dict:
        return {"texte":(
            "Comment utiliser LumIA :\n\n"
            "1️⃣  DIMENSIONNEMENT — décrivez vos appareils :\n"
            "   '4 ampoules LED 10W 6h, 1 ventilateur 50W 5h, 1 frigo 150W 10h à Ouagadougou'\n\n"
            "2️⃣  SCHÉMA PDF — demandez après le calcul :\n"
            "   'Génère le schéma complet de mon installation avec les composants réels'\n\n"
            "3️⃣  MAINTENANCE — demandez le plan :\n"
            "   'Crée le plan de maintenance mensuel pour mon installation'\n\n"
            "4️⃣  OPTIMISATION — demandez des conseils :\n"
            "   'Comment optimiser les performances de mon système solaire ?'\n\n"
            "5️⃣  QUESTIONS TECH — posez librement :\n"
            "   'Quelle est la différence entre MPPT et PWM ?'"
        ),"type_reponse":"aide"}

    def _dimensionner(self, texte: str, session: Optional[Session]) -> Dict:
        appareils = self.extraire_appareils(texte)
        lieu      = self.extraire_lieu(texte) or (session.get_lieu() if session else "Ouagadougou")
        tension   = self.extraire_tension(texte)

        # Si LLM dispo et appareils non détectés, tenter extraction LLM
        if not appareils and self.llm:
            prompt_ext = (
                f"Extrait les appareils électriques de ce texte en JSON: {texte}\n"
                "Format: [{\"nom\":\"...\",\"quantite\":N,\"puissance\":W,\"heures\":H}]"
            )
            rep_llm = self._appel_llm(prompt_ext)
            if rep_llm:
                try:
                    import json
                    appareils = json.loads(rep_llm.strip())
                except: pass

        if not appareils:
            return {"texte":(
                "Pour dimensionner votre installation, précisez vos appareils avec :\n"
                "nom · puissance en Watts · heures d'utilisation par jour\n\n"
                "Exemple : '4 ampoules LED 10W pendant 6h, 1 réfrigérateur 150W pendant 10h, "
                "1 ventilateur 50W pendant 5h à Ouagadougou en 24V'"
            ),"type_reponse":"demande_info","champs_manquants":["appareils (nom, P watts, durée h)"]}

        res = self.calc.dimensionner_complet(appareils, tension=tension, lieu=lieu)
        if session: session.sauvegarder_resultats(res)

        # Enrichissement LLM si disponible
        commentaire_llm = ""
        if self.llm:
            system_pv = (
                "Tu es LumIA, expert en dimensionnement PV autonome pour l'Afrique. "
                "Donne des conseils pratiques très courts (2-3 phrases max)."
            )
            prompt_com = (
                f"Installation {res['puissance_pv_wc']:.0f}Wc à {lieu}, "
                f"{res['nb_batteries']} batteries {res['capacite_bat']:.0f}Ah, "
                f"régulateur {res['calibre_reg']}A. "
                "Donne un conseil pratique terrain en 2 phrases."
            )
            com = self._appel_llm(prompt_com, system_pv)
            if com: commentaire_llm = f"\n\n💡 Conseil expert : {com.strip()}"

        texte_rep = (
            f"✅ DIMENSIONNEMENT COMPLET — {lieu}\n"
            f"{'─'*45}\n"
            f"📊 Énergie totale        : {res['energie_wh']:.0f} Wh/j\n"
            f"📍 Tension système       : {res['tension']} V\n"
            f"☀️  H_psh ({lieu:<14}) : {res['hpsh']} h/j\n\n"
            f"🔆 PANNEAUX PV\n"
            f"   {res['nb_panneaux']} panneaux × {res['puissance_panneau']:.0f} Wc = {res['puissance_pv_wc']:.0f} Wc\n\n"
            f"⚙️  RÉGULATEUR : {res['calibre_reg']}A — {res['type_reg']}\n"
            f"   {res['ref_reg']}\n\n"
            f"🔋 BATTERIES : {res['capacite_bat']:.0f} Ah — {res['nb_batteries']} unités ({res['config_bat']})\n"
            f"   {res['ref_bat']}\n\n"
            f"⚡ ONDULEUR : {res['calibre_ond']}W — {res['type_ond']}\n\n"
            f"🔌 CÂBLES :\n"
            f"   PV→Rég : {res['cables']['pv_regulateur']:.0f}mm² | "
            f"Rég→Bat : {res['cables']['regulateur_batterie']:.0f}mm² | "
            f"Bat→Ond : {res['cables']['batterie_onduleur']:.0f}mm²\n\n"
            f"💰 COÛT ESTIMÉ : {res['cout_total_fcfa']:,.0f} FCFA"
            f"{commentaire_llm}\n\n"
            f"→ Voulez-vous le schéma PDF complet ?"
        )
        return {
            "texte": texte_rep,
            "type_reponse": "dimensionnement",
            "calculs": res,
            "actions": ["Générer schéma PDF","Plan de maintenance","Modifier paramètres"],
        }

    def _schema(self, texte: str, session: Optional[Session]) -> Dict:
        res = session.get_resultats() if session else None
        if not res:
            return {"texte":"Lancez d'abord un dimensionnement pour générer le schéma.","type_reponse":"demande_info"}
        try:
            from lumia.schemas.generateur_schema import GenerateurSchema
            gen = GenerateurSchema()
            sid = session.session_id if session else "standalone"
            pdf = gen.generer_schema_complet(
                res.get("appareils",[]), res,
                output_path=f"lumia_schema_{sid}.pdf")
            return {
                "texte":(
                    f"✅ Schéma PDF généré avec succès !\n"
                    f"📄 Fichier : {pdf}\n\n"
                    f"Le PDF contient :\n"
                    f"  • Schéma électrique complet normalisé\n"
                    f"  • Images réelles de chaque composant\n"
                    f"  • Sections de câbles et couleurs normalisées\n"
                    f"  • Tableau des charges et résultats de dimensionnement\n"
                    f"  • Liste des matériaux avec prix FCFA\n"
                    f"  • Notes d'installation et consignes de sécurité"
                ),
                "type_reponse":"schema","fichiers":[pdf],
                "actions":["Télécharger le PDF","Plan de maintenance"],
            }
        except Exception as e:
            logger.error(f"Erreur schéma : {e}")
            return {"texte":f"Erreur génération schéma : {e}","type_reponse":"erreur"}

    def _maintenance(self, texte: str, session: Optional[Session]) -> Dict:
        from lumia.maintenance.plan_maintenance import PlanMaintenance
        plan = PlanMaintenance()
        res  = session.get_resultats() if session else None
        return {
            "texte": plan.generer_plan_complet(res),
            "type_reponse": "maintenance",
            "actions": ["Exporter plan PDF","Planifier prochaine visite"],
        }

    def _optimisation(self, texte: str, session: Optional[Session]) -> Dict:
        from lumia.maintenance.plan_maintenance import PlanMaintenance
        res = session.get_resultats() if session else None
        return {
            "texte": PlanMaintenance().generer_conseils_optimisation(res),
            "type_reponse": "optimisation",
        }

    def _question_tech(self, texte: str) -> Dict:
        # Base de connaissances intégrée
        faq = {
            "mppt":("Le régulateur MPPT (Maximum Power Point Tracking) est plus efficace que le PWM. "
                    "Il maximise la puissance extraite du panneau : gain de 15-30%. "
                    "Recommandé pour tout système ≥ 24V ou > 300 Wc."),
            "pwm":("Le régulateur PWM (Pulse Width Modulation) est moins cher mais moins efficace. "
                   "Il convient aux petites installations < 300 Wc en 12V."),
            "dod":("Le DOD (Depth of Discharge) est la profondeur de décharge max admissible. "
                   "Batteries AGM/GEL : DOD = 50%. Batteries Lithium : DOD = 80%. "
                   "Dépasser le DOD réduit la durée de vie de 30 à 70%."),
            "hpsh":("Les Heures de Pic Solaire (H_psh) = ensoleillement journalier moyen exprimé en heures équivalentes. "
                    "Ouagadougou : 5.8 h/j | Bamako : 5.9 | Dakar : 5.7 | Agadez : 7.0."),
            "iec 62548":("IEC 62548 est la norme internationale de référence pour la conception "
                          "des systèmes PV autonomes. Elle couvre : dimensionnement, protections, câblage."),
            "autonomie":("L'autonomie = nombre de jours sans soleil que le système peut soutenir. "
                         "2 jours en zone ensoleillée (Sahel), 3-4 jours en zone pluvieuse."),
            "agm":("Les batteries AGM (Absorbed Glass Mat) sont des batteries plomb scellées, "
                   "sans entretien. DOD max 50%. Durée de vie : 3-5 ans selon utilisation."),
            "lithium":("Les batteries Lithium (LiFePO4) ont un DOD de 80%, une durée de vie "
                        "de 8-15 ans, mais un coût initial 3× plus élevé que l'AGM."),
        }
        t = texte.lower()
        for mot, rep in faq.items():
            if mot in t:
                return {"texte":rep,"type_reponse":"question_technique"}

        # Tentative LLM si disponible
        if self.llm:
            system = ("Tu es LumIA, expert en énergie solaire PV pour l'Afrique. "
                      "Réponds en français, de façon précise et pratique, en 3-5 phrases max.")
            llm_rep = self._appel_llm(texte, system)
            if llm_rep:
                return {"texte":llm_rep.strip(),"type_reponse":"question_technique"}

        return {"texte":(
            "Je n'ai pas trouvé de réponse précise à cette question dans ma base de connaissances. "
            "Je maîtrise : dimensionnement PV, MPPT/PWM, batteries (AGM/Li), câblage, "
            "normes IEC 62548, H_psh, DOD, autonomie, maintenance. "
            "Reformulez ou précisez votre question !"
        ),"type_reponse":"question_technique"}

    def _inconnu(self, texte: str) -> Dict:
        return {"texte":(
            "Je n'ai pas bien compris votre demande. Je suis spécialisé en :\n"
            "• Dimensionnement d'installations solaires PV autonomes\n"
            "• Génération de schémas électriques PDF exploitables terrain\n"
            "• Plans de maintenance et d'optimisation\n"
            "• Questions techniques solaires (IEC 62548, MPPT, batteries...)\n\n"
            "Essayez : 'Je veux alimenter 4 ampoules et un réfrigérateur avec du solaire.'"
        ),"type_reponse":"inconnu"}

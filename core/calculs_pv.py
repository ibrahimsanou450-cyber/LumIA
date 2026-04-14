"""
lumia/core/calculs_pv.py
Moteur de calcul PV complet — IEC 62548 + IEC 60364
SANOU Ibrahim — 2iE 2026

Héritage direct de SolarDim Pro avec extensions LumIA.
Toutes les formules de dimensionnement PV autonome.
"""
import math
from typing import List, Dict, Tuple, Optional

# ── Constantes physiques ────────────────────────────────────────
RHO_CUIVRE     = 0.0175   # Ω·mm²/m — résistivité cuivre 20°C
FACTEUR_SEC    = 1.25     # IEC 62548 §4.4 — facteur sécurité régulateur
CHUTE_TENSION  = 0.03     # 3% chute tension max par tronçon

CALIBRES_REG   = [10, 20, 30, 40, 50, 60, 80, 100]
SECTIONS_STD   = [1.5, 2.5, 4.0, 6.0, 10.0, 16.0, 25.0, 35.0, 50.0, 70.0]
CALIBRES_OND   = [300, 500, 700, 1000, 1500, 2000, 3000, 5000]

# Heures de pic solaire (NASA SSE) — 30+ villes africaines
HPSH = {
    "Ouagadougou":5.8,"Bobo-Dioulasso":5.6,"Koudougou":5.7,"Banfora":5.5,"Dédougou":5.8,
    "Bamako":5.9,"Sikasso":5.6,"Ségou":6.0,"Mopti":6.2,"Tombouctou":6.8,
    "Niamey":6.1,"Zinder":6.3,"Agadez":7.0,"Tahoua":6.5,
    "Dakar":5.7,"Saint-Louis":5.9,"Ziguinchor":5.5,"Thiès":5.8,
    "Abidjan":5.0,"Yamoussoukro":5.2,"Bouaké":5.3,
    "Lomé":5.1,"Sokodé":5.3,
    "Cotonou":5.0,"Parakou":5.4,
    "Accra":5.2,"Kumasi":5.0,
    "Lagos":4.9,"Abuja":5.4,"Kano":5.8,
    "Nairobi":5.5,"Mombasa":5.6,
    "Addis Abeba":5.6,"Dire Dawa":5.8,
}

# Prix marché Afrique Ouest 2026 (FCFA)
PRIX = {
    "panneau_wc": 350, "reg_base": 25000, "reg_amp": 1200,
    "bat_ah": 2200, "cables_forfait": 30000, "ond_w": 150,
}


class CalculsPV:
    """
    Moteur de calcul photovoltaïque — SolarDim Pro / LumIA.
    Toutes les formules IEC 62548 et IEC 60364 intégrées.
    """

    # ── ÉNERGIE JOURNALIÈRE ─────────────────────────────────────
    def calculer_energie(self, appareils: List[Dict]) -> Tuple[float, float]:
        """
        E_total = Σ(P × Qté × t)   [Wh/j]
        P_total = Σ(P × Qté)       [W]
        """
        e = sum(a.get("puissance",0)*a.get("quantite",1)*a.get("heures",0) for a in appareils)
        p = sum(a.get("puissance",0)*a.get("quantite",1) for a in appareils)
        return round(e, 1), round(p, 1)

    # ── TENSION SYSTÈME ─────────────────────────────────────────
    def choisir_tension(self, energie_wh: float) -> int:
        """Recommande la tension selon l'énergie totale."""
        if energie_wh < 600: return 12
        elif energie_wh < 4000: return 24
        else: return 48

    # ── PUISSANCE PV ────────────────────────────────────────────
    def calculer_puissance_pv(
        self, e_wh: float, hpsh: float = 5.8,
        eta: float = 0.75, marge: float = 1.15,
        p_panneau: float = 300.0
    ) -> Dict:
        """
        P_PV = (E_total / (η_sys × H_psh)) × Marge   [IEC 62548 §4.2]
        """
        if eta <= 0 or hpsh <= 0:
            return {"p_calc":0,"p_choisie":0,"nb":0,"p_panneau":p_panneau}
        p_calc = (e_wh / (eta * hpsh)) * marge
        nb     = math.ceil(p_calc / p_panneau)
        return {"p_calc":round(p_calc,1),"p_choisie":nb*p_panneau,"nb":nb,"p_panneau":p_panneau}

    # ── RÉGULATEUR ──────────────────────────────────────────────
    def calculer_regulateur(self, p_pv: float, tension: int) -> Dict:
        """
        I_cc = (P_PV / V_sys) × 1.25   [IEC 62548 §4.4]
        """
        i_calc  = (p_pv / tension) * FACTEUR_SEC
        calibre = next((c for c in CALIBRES_REG if c >= i_calc), CALIBRES_REG[-1])
        typ     = "MPPT" if p_pv >= 300 or tension >= 24 else "PWM"
        return {
            "i_calc":round(i_calc,2), "calibre":calibre, "type":typ,
            "reference":f"Victron SmartSolar MPPT {calibre}A/{tension}V"
        }

    # ── BATTERIES ───────────────────────────────────────────────
    def calculer_batteries(
        self, e_wh: float, tension: int,
        autonomie: float = 2.0, dod: float = 0.50,
        eta_bat: float = 0.90, cap_unit: float = 200.0
    ) -> Dict:
        """
        C_bat = (E_total × N_auto) / (DOD × V_sys × η_bat)   [IEC 62548 §5]
        """
        c_calc  = (e_wh * autonomie) / (dod * tension * eta_bat)
        nb_ser  = max(1, tension // 12)
        nb_par  = math.ceil(c_calc / cap_unit)
        nb_tot  = nb_ser * nb_par
        c_chose = nb_par * cap_unit
        return {
            "c_calc":round(c_calc,1),"c_choisie":round(c_chose,1),
            "nb_total":nb_tot,"nb_serie":nb_ser,"nb_parallele":nb_par,
            "cap_unitaire":cap_unit,
            "config":f"{nb_ser}s × {nb_par}p",
            "reference":f"{nb_tot}× Batterie AGM {cap_unit:.0f}Ah/12V",
        }

    # ── CÂBLES ──────────────────────────────────────────────────
    def section_cable(self, I: float, L: float, V: float) -> float:
        """
        S = (ρ × 2L × I) / ΔU_max   [IEC 60364-5-52]
        ΔU_max = V × 3%
        """
        du = V * CHUTE_TENSION
        if du <= 0 or I <= 0: return 1.5
        s = (RHO_CUIVRE * 2 * L * I) / du
        return next((x for x in SECTIONS_STD if x >= s), SECTIONS_STD[-1])

    def calculer_cables(self, p_pv: float, calibre: int, tension: int, p_sortie: float = 0) -> Dict:
        """Calcule les sections pour chaque tronçon du système."""
        return {
            "pv_regulateur":       self.section_cable(p_pv/tension, 5.0, tension),
            "regulateur_batterie": self.section_cable(calibre, 1.5, tension),
            "batterie_onduleur":   self.section_cable(p_sortie*1.2/tension, 1.5, tension) if p_sortie else 10.0,
            "onduleur_tableau":    self.section_cable(p_sortie/230, 10.0, 230) if p_sortie else 6.0,
        }

    # ── ONDULEUR ────────────────────────────────────────────────
    def calculer_onduleur(self, p_totale: float, tension: int) -> Dict:
        """P_ond = (P_totale / η_ond) × 1.25 (pointes démarrage)"""
        p_calc  = (p_totale / 0.90) * 1.25
        calibre = next((c for c in CALIBRES_OND if c >= p_calc), CALIBRES_OND[-1])
        typ     = "Pur sinus" if calibre >= 500 else "Modifié"
        return {
            "p_calc":round(p_calc,1),"calibre":calibre,"type":typ,
            "reference":f"Onduleur {typ} {calibre}W/{tension}V→230VAC"
        }

    # ── COÛT ────────────────────────────────────────────────────
    def estimer_cout(self, p_pv: float, calibre_reg: int, nb_bat: int, cap_bat: float, p_ond: float = 0) -> Dict:
        """Estimation du coût total en FCFA — marché Afrique Ouest 2026."""
        pv  = p_pv * PRIX["panneau_wc"]
        reg = PRIX["reg_base"] + calibre_reg * PRIX["reg_amp"]
        bat = nb_bat * cap_bat * PRIX["bat_ah"]
        ond = p_ond * PRIX["ond_w"] if p_ond else 0
        cab = PRIX["cables_forfait"]
        tot = pv + reg + bat + ond + cab
        return {"panneaux":round(pv),"regulateur":round(reg),"batteries":round(bat),
                "onduleur":round(ond),"cables":round(cab),"total":round(tot)}

    # ── DIMENSIONNEMENT COMPLET ─────────────────────────────────
    def dimensionner_complet(
        self, appareils: List[Dict],
        tension: Optional[int] = None,
        lieu: str = "Ouagadougou",
        p_panneau: float = 300.0,
        autonomie: float = 2.0,
        eta_sys: float = 0.75,
        marge: float = 1.15,
        dod: float = 0.50,
    ) -> Dict:
        """
        Lance le dimensionnement COMPLET d'une installation PV autonome.
        Retourne un dict avec TOUS les résultats.
        """
        hpsh = HPSH.get(lieu, 5.5)
        e_wh, p_tot = self.calculer_energie(appareils)
        if tension is None: tension = self.choisir_tension(e_wh)

        pv  = self.calculer_puissance_pv(e_wh, hpsh, eta_sys, marge, p_panneau)
        reg = self.calculer_regulateur(pv["p_choisie"], tension)
        bat = self.calculer_batteries(e_wh, tension, autonomie, dod)
        ond = self.calculer_onduleur(p_tot, tension)
        cab = self.calculer_cables(pv["p_choisie"], reg["calibre"], tension, p_tot)
        cou = self.estimer_cout(pv["p_choisie"], reg["calibre"], bat["nb_total"], bat["cap_unitaire"], ond["calibre"])

        return {
            "energie_wh":    e_wh,   "puissance_totale": p_tot,
            "tension":       tension, "hpsh":             hpsh,  "lieu": lieu,
            "puissance_pv_wc":pv["p_choisie"], "nb_panneaux": pv["nb"],
            "puissance_panneau":pv["p_panneau"],
            "calibre_reg":   reg["calibre"], "type_reg": reg["type"],
            "ref_reg":       reg["reference"],
            "capacite_bat":  bat["c_choisie"], "nb_batteries": bat["nb_total"],
            "config_bat":    bat["config"],    "ref_bat":      bat["reference"],
            "calibre_ond":   ond["calibre"],   "type_ond":     ond["type"],
            "cables":        cab,
            "cout_total_fcfa": cou["total"],   "detail_cout":  cou,
            "appareils":     appareils,
        }

    def get_hpsh(self, lieu: str) -> float: return HPSH.get(lieu, 5.5)
    def lister_villes(self) -> List[str]:   return sorted(HPSH.keys())

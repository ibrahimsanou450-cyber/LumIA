"""
lumia/schemas/generateur_schema.py
Générateur de schémas PV complets + PDF exploitables sur le terrain.
SANOU Ibrahim — 2iE 2026

Technologies : Matplotlib + Schemdraw + ReportLab + Pillow
"""
import os, math, logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger("LumIA.Schema")

# ReportLab
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, Image as RLImage
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT

# Matplotlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch

# ── Palette ─────────────────────────────────────────────────────
NAVY   = "#0B1F35"; NAVYM  = "#1A3A5C"; NAVYL  = "#2E5C8A"
SOLAR  = "#F5A623"; GREEN  = "#27AE60"; SKY    = "#2980B9"
WHITE  = "#FFFFFF"; GRAY   = "#7F8C8D"; DARK   = "#2C3E50"
TEAL   = "#16A085"; PURPLE = "#8E44AD"; RED    = "#E74C3C"


class GenerateurSchema:
    """
    Génère des schémas PV complets exploitables terrain.
    Output : PDF avec schéma électrique + résultats + matériaux.
    """
    def __init__(self, dossier_assets: Optional[str] = None):
        self.assets = Path(dossier_assets or Path(__file__).parent.parent.parent / "assets")
        self.assets.mkdir(parents=True, exist_ok=True)

    # ── SCHÉMA ÉLECTRIQUE (Matplotlib) ─────────────────────────
    def generer_schema_electrique(self, res: Dict, output: str = "schema.png") -> str:
        """
        Dessine le schéma électrique complet de l'installation.
        Inclut : panneaux, régulateur, batteries, onduleur, charges.
        """
        fig, ax = plt.subplots(figsize=(22, 10), dpi=100)
        ax.set_xlim(0, 22); ax.set_ylim(0, 10)
        ax.set_facecolor(NAVY); fig.patch.set_facecolor(NAVY); ax.axis("off")

        # ── Titre ─────────────────────────────────────────────
        ax.text(11, 9.5,
            f"SCHÉMA ÉLECTRIQUE — LumIA / SolarDim Pro\n"
            f"Installation {res.get('puissance_pv_wc',0):.0f} Wc | {res.get('tension',24)}V | {res.get('lieu','')}",
            ha="center", va="top", fontsize=11, color=SOLAR,
            fontweight="bold", linespacing=1.5)

        # ── Composants ────────────────────────────────────────
        comps = [
            {"x":0.5, "y":5.5,"w":2.8,"h":3.5,"col":NAVYL,  "bc":SKY,   "lbl":"PANNEAUX PV",
             "inf":f"{res.get('nb_panneaux',3)}× {res.get('puissance_panneau',300):.0f}Wc\n(image réelle)"},
            {"x":4.8, "y":5.5,"w":2.2,"h":2.5,"col":TEAL,   "bc":TEAL,  "lbl":"RÉGULATEUR\n"+res.get('type_reg','MPPT'),
             "inf":f"{res.get('calibre_reg',50)}A / {res.get('tension',24)}V"},
            {"x":9.0, "y":5.0,"w":2.2,"h":3.0,"col":NAVYM,  "bc":SOLAR, "lbl":"BATTERIES",
             "inf":f"{res.get('nb_batteries',4)}× 200Ah/12V\n{res.get('config_bat','2s×2p')}"},
            {"x":13.2,"y":5.5,"w":2.2,"h":2.5,"col":PURPLE, "bc":PURPLE,"lbl":"ONDULEUR",
             "inf":f"{res.get('calibre_ond',1000)}W\n{res.get('type_ond','Pur sinus')}"},
            {"x":17.4,"y":5.5,"w":2.2,"h":2.5,"col":RED,    "bc":RED,   "lbl":"TABLEAU AC",
             "inf":"Disjoncteur\n+ Protections"},
        ]

        for c in comps:
            r = FancyBboxPatch((c["x"],c["y"]),c["w"],c["h"],
                boxstyle="round,pad=0.12",facecolor=c["col"],edgecolor=c["bc"],linewidth=2.5)
            ax.add_patch(r)
            ax.text(c["x"]+c["w"]/2, c["y"]+c["h"]-0.35,
                c["lbl"], ha="center", va="top", fontsize=9, color=SOLAR,
                fontweight="bold", linespacing=1.3)
            ax.text(c["x"]+c["w"]/2, c["y"]+0.45,
                c["inf"], ha="center", va="bottom", fontsize=8, color=WHITE, linespacing=1.3)

        # ── Câbles et connexions ───────────────────────────────
        cab = res.get("cables", {})
        cxs = [(3.3,7.0,4.8,6.8,SKY,   f"DC {cab.get('pv_regulateur',10):.0f}mm²"),
               (7.0,6.8,9.0,6.5,SKY,   f"DC {cab.get('regulateur_batterie',4):.0f}mm²"),
               (11.2,6.5,13.2,6.8,SKY, f"DC {cab.get('batterie_onduleur',10):.0f}mm²"),
               (15.4,6.8,17.4,6.8,GREEN,f"AC {cab.get('onduleur_tableau',6):.0f}mm²")]
        for x1,y1,x2,y2,col,lbl in cxs:
            ax.annotate("",xy=(x2,y2),xytext=(x1,y1),
                arrowprops=dict(arrowstyle="-|>",color=col,lw=2.5,mutation_scale=15))
            ax.text((x1+x2)/2,(y1+y2)/2+0.3,lbl,ha="center",fontsize=8,color=col,
                fontweight="bold",bbox=dict(boxstyle="round,pad=0.15",fc=NAVYM,alpha=0.85))

        # ── Charges côté AC ───────────────────────────────────
        charges_sym = [(20.2,8.2,"💡","Éclairage"),(20.2,7.2,"🌀","Ventilateurs"),
                       (20.2,6.2,"📺","TV/Électronique"),(20.2,5.2,"❄️","Réfrigérateur")]
        for cx,cy,ico,lbl in charges_sym:
            ax.text(cx,cy,ico,ha="center",va="center",fontsize=16)
            ax.text(cx+0.5,cy,lbl,ha="left",va="center",fontsize=8,color=WHITE)

        # Ligne de distribution AC
        ax.annotate("",xy=(19.6,8.2),xytext=(19.6,5.2),
            arrowprops=dict(arrowstyle="-",color=GREEN,lw=2))
        ax.annotate("",xy=(20.1,6.8),xytext=(19.6,6.8),
            arrowprops=dict(arrowstyle="-",color=GREEN,lw=1.5))
        for cy in [8.2,7.2,6.2,5.2]:
            ax.annotate("",xy=(20.1,cy),xytext=(19.6,cy),
                arrowprops=dict(arrowstyle="-",color=GREEN,lw=1))

        # ── Soleil ────────────────────────────────────────────
        soleil = plt.Circle((1.9,9.0),0.52,facecolor=SOLAR,edgecolor=SOLAR,linewidth=2,zorder=5)
        ax.add_patch(soleil)
        ax.text(1.9,9.0,"☀",ha="center",va="center",fontsize=20,zorder=6)
        for i in range(8):
            ang = i*math.pi/4
            ax.annotate("",xy=(1.9+0.82*math.cos(ang),9.0+0.82*math.sin(ang)),
                xytext=(1.9+0.56*math.cos(ang),9.0+0.56*math.sin(ang)),
                arrowprops=dict(arrowstyle="-",color=SOLAR,lw=1.5))
        # Flèche soleil→panneaux
        ax.annotate("",xy=(1.9,5.5),xytext=(1.9,8.48),
            arrowprops=dict(arrowstyle="-|>",color=SOLAR,lw=1.5,linestyle="dashed",mutation_scale=12))

        # ── Mise à la terre ───────────────────────────────────
        ax.text(10.1,4.6,"⏚ MASSE / TERRE",ha="center",fontsize=9,color=GREEN,fontweight="bold")
        for cx in [1.9,5.9,10.1,14.3]:
            ax.annotate("",xy=(cx,4.8),xytext=(cx,5.0),
                arrowprops=dict(arrowstyle="-",color=GREEN,lw=1.5,linestyle="dotted"))

        # ── Légende ───────────────────────────────────────────
        legende = [(SKY,"Câbles DC (courant continu)"),(GREEN,"Câbles AC / Mise à la terre"),
                   (SOLAR,"Rayonnement solaire"),(RED,"Câbles protection / disjoncteur")]
        for i,(col,lbl) in enumerate(legende):
            ax.plot([0.3,1.0],[1.4-i*0.38,1.4-i*0.38],color=col,linewidth=2.5)
            ax.text(1.2,1.4-i*0.38,lbl,va="center",fontsize=8,color=WHITE)

        # ── Signature ────────────────────────────────────────
        ax.text(11,0.22,"Schéma généré par LumIA — SANOU Ibrahim — SolarDim Pro — © 2026",
            ha="center",fontsize=8.5,color=GRAY,style="italic")

        plt.tight_layout(pad=0)
        plt.savefig(output,dpi=150,bbox_inches="tight",facecolor=NAVY)
        plt.close()
        logger.info(f"Schéma PNG généré : {output}")
        return output

    # ── PDF COMPLET ──────────────────────────────────────────────
    def generer_schema_complet(
        self, appareils: List[Dict], res: Dict,
        output_path: str = "lumia_schema.pdf"
    ) -> str:
        """
        Génère le PDF complet :
        1. En-tête + résultats du dimensionnement
        2. Schéma électrique complet
        3. Tableau des charges détaillé
        4. Sections de câbles + couleurs normalisées
        5. Liste des matériaux avec références et prix FCFA
        6. Notes d'installation et consignes de sécurité
        """
        # Générer le schéma PNG
        schema_png = output_path.replace(".pdf","_schema.png")
        self.generer_schema_electrique(res, schema_png)

        doc = SimpleDocTemplate(output_path, pagesize=A4,
            topMargin=14*mm, bottomMargin=18*mm,
            leftMargin=14*mm, rightMargin=14*mm,
            title=f"LumIA Schéma PV — {res.get('lieu','')}")

        def S(name, **kw):
            d = dict(fontName="Helvetica", fontSize=10, leading=14,
                     textColor=colors.HexColor(DARK))
            d.update(kw); return ParagraphStyle(name, **d)

        S_TITLE = S("t",fontName="Helvetica-Bold",fontSize=20,
                    textColor=colors.HexColor(SOLAR),alignment=TA_CENTER)
        S_H2    = S("h2",fontName="Helvetica-Bold",fontSize=12,
                    textColor=colors.HexColor(NAVYM),spaceBefore=6,spaceAfter=4)
        S_BODY  = S("b",fontSize=9.5,leading=14)
        S_FOOT  = S("f",fontSize=8,textColor=colors.HexColor(GRAY),alignment=TA_CENTER)

        def tbl(data, cw, hbg=None):
            hc = hbg or NAVYM
            t  = Table(data, colWidths=cw)
            t.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.HexColor(hc)),
                ("TEXTCOLOR",(0,0),(-1,0),colors.white),
                ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
                ("FONTSIZE",(0,0),(-1,-1),9),
                ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#ECF0F1")]),
                ("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#C8CDD1")),
                ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
                ("LEFTPADDING",(0,0),(-1,-1),6),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
            ])); return t

        story = []

        # ── En-tête ───────────────────────────────────────────
        story.append(Paragraph("SCHÉMA D'INSTALLATION SOLAIRE PV", S_TITLE))
        story.append(Paragraph(
            f"Généré par LumIA · {res.get('lieu','')} · {res.get('tension',24)}V · "
            f"{res.get('puissance_pv_wc',0):.0f} Wc",
            S("sub",fontSize=11,textColor=colors.HexColor(NAVYM),alignment=TA_CENTER)))
        story.append(HRFlowable(width="100%",thickness=2,color=colors.HexColor(SOLAR),spaceAfter=8))

        # ── Résultats ─────────────────────────────────────────
        story.append(Paragraph("1. RÉSULTATS DU DIMENSIONNEMENT", S_H2))
        det = res.get("detail_cout",{})
        data_res = [
            ["Paramètre","Valeur","Paramètre","Valeur"],
            ["Énergie totale",   f"{res.get('energie_wh',0):.0f} Wh/j",
             "Tension système",  f"{res.get('tension',24)} V"],
            ["Puissance PV",     f"{res.get('puissance_pv_wc',0):.0f} Wc",
             "H_psh",            f"{res.get('hpsh',5.8)} h/j"],
            ["Panneaux",         f"{res.get('nb_panneaux',0)} × {res.get('puissance_panneau',300):.0f}Wc",
             "Régulateur",       f"{res.get('calibre_reg',50)}A {res.get('type_reg','MPPT')}"],
            ["Batteries",        f"{res.get('capacite_bat',0):.0f} Ah",
             "Config batteries", res.get("config_bat","—")],
            ["Nb batteries",     f"{res.get('nb_batteries',0)} unités",
             "Onduleur",         f"{res.get('calibre_ond',0)}W {res.get('type_ond','')}"],
            ["Coût estimé",      f"{res.get('cout_total_fcfa',0):,.0f} FCFA",
             "Lieu",             res.get("lieu","—")],
        ]
        story.append(tbl(data_res,[42*mm,38*mm,42*mm,38*mm]))
        story.append(Spacer(1,6*mm))

        # ── Schéma électrique ────────────────────────────────
        story.append(Paragraph("2. SCHÉMA ÉLECTRIQUE COMPLET", S_H2))
        if os.path.exists(schema_png):
            story.append(RLImage(schema_png, width=178*mm, height=82*mm))
        story.append(Spacer(1,5*mm))

        # ── Tableau des charges ───────────────────────────────
        story.append(Paragraph("3. TABLEAU DES CHARGES", S_H2))
        tc = [["Appareil","Qté","P(W)","η","P_abs(W)","t(h/j)","E(Wh/j)"]]
        et = 0.0
        for a in appareils:
            e = a.get("puissance",0)*a.get("quantite",1)*a.get("heures",0)
            et += e
            tc.append([a.get("nom",""),str(a.get("quantite",1)),
                f"{a.get('puissance',0):.0f}","1.00",
                f"{a.get('puissance',0)*a.get('quantite',1):.0f}",
                f"{a.get('heures',0):.0f}",f"{e:.0f}"])
        tc.append(["TOTAL","—","—","—","—","—",f"{et:.0f}"])
        story.append(tbl(tc,[42*mm,14*mm,18*mm,14*mm,22*mm,18*mm,22*mm],GREEN))
        story.append(Spacer(1,5*mm))

        # ── Câbles ────────────────────────────────────────────
        story.append(Paragraph("4. SECTIONS DE CÂBLES RECOMMANDÉES", S_H2))
        cab = res.get("cables",{})
        data_cab = [
            ["Tronçon","Section","Type","Couleurs normalisées IEC"],
            ["Panneaux → Régulateur", f"{cab.get('pv_regulateur',10):.0f} mm²",
             "DC","Rouge (+) / Noir (−) / Vert-Jaune (PE)"],
            ["Régulateur → Batteries",f"{cab.get('regulateur_batterie',4):.0f} mm²",
             "DC","Rouge (+) / Noir (−)"],
            ["Batteries → Onduleur",  f"{cab.get('batterie_onduleur',10):.0f} mm²",
             "DC","Rouge (+) / Noir (−)"],
            ["Onduleur → Tableau AC", f"{cab.get('onduleur_tableau',6):.0f} mm²",
             "AC 230V","Marron (L) / Bleu (N) / Vert-Jaune (PE)"],
        ]
        story.append(tbl(data_cab,[55*mm,22*mm,18*mm,65*mm]))
        story.append(Spacer(1,5*mm))

        # ── Liste matériaux ───────────────────────────────────
        story.append(Paragraph("5. LISTE DES MATÉRIAUX ET PRIX ESTIMÉS", S_H2))
        c = res.get("detail_cout",{})
        data_mat = [
            ["Équipement","Désignation","Quantité","Coût (FCFA)"],
            ["Panneaux PV",       f"{res.get('puissance_panneau',300):.0f}Wc monocristallin",
             f"{res.get('nb_panneaux',0)}"     ,f"{c.get('panneaux',0):,.0f}"],
            ["Régulateur MPPT",   f"{res.get('calibre_reg',50)}A / {res.get('tension',24)}V",
             "1"                              ,f"{c.get('regulateur',0):,.0f}"],
            ["Batteries",         f"200Ah/12V AGM (ou LiFePO4)",
             f"{res.get('nb_batteries',0)}"   ,f"{c.get('batteries',0):,.0f}"],
            ["Onduleur",          f"{res.get('calibre_ond',0)}W {res.get('type_ond','')}",
             "1"                              ,f"{c.get('onduleur',0):,.0f}"],
            ["Câbles + Accessoires","Section selon tableau ci-dessus",
             "Selon mesures"                  ,f"{c.get('cables',30000):,.0f}"],
            ["TOTAL","","",f"{c.get('total',0):,.0f}"],
        ]
        story.append(tbl(data_mat,[42*mm,70*mm,22*mm,26*mm]))
        story.append(Spacer(1,5*mm))

        # ── Consignes ─────────────────────────────────────────
        story.append(Paragraph("6. NOTES D'INSTALLATION ET CONSIGNES DE SÉCURITÉ", S_H2))
        consignes = [
            "⚠️  Couper toute alimentation avant intervention. Vérifier l'absence de tension au voltmètre.",
            "Utiliser des câbles solaires certifiés TÜV (résistance UV, température, humidité).",
            "Installer un fusible DC entre panneaux et régulateur (calibre = I_cc × 1.25).",
            "Ne jamais déconnecter les batteries sous charge — risque d'arc électrique grave.",
            "Mettre à la terre la structure porteuse des panneaux (IEC 62548, section 8).",
            "Vérifier le couple de serrage des borniers (2-4 Nm) — connexions mal serrées = incendie.",
            "Protéger les câbles contre les rongeurs, la chaleur et les contraintes mécaniques.",
            "Ce document a été généré par LumIA — Faire vérifier par un électricien qualifié avant exécution.",
        ]
        for c2 in consignes:
            story.append(Paragraph(f"• {c2}", S_BODY))

        story.append(Spacer(1,8*mm))
        story.append(HRFlowable(width="100%",thickness=1,color=colors.HexColor(SOLAR),spaceAfter=4))
        story.append(Paragraph(
            "Généré par LumIA — SANOU Ibrahim — 2iE — SolarDim Pro — © 2026 — Tous droits réservés",
            S_FOOT))

        doc.build(story)
        logger.info(f"PDF schéma complet : {output_path}")
        return output_path

"""
lumia/interfaces/chat_console.py
Interface Chat en mode Terminal pour LumIA.
SANOU Ibrahim — 2iE 2026
"""
import sys
import logging
from lumia.core.moteur_ia import MoteurIA, Session
from lumia.core.config import Config

logger = logging.getLogger("LumIA.Console")


class ChatConsole:
    """Interface de chat en ligne de commande — mode terminal."""

    def __init__(self, config: Config = None):
        self.config  = config or Config()
        self.moteur  = MoteurIA(self.config)
        self.session = Session("console_session")

    def lancer(self):
        """Lance la boucle principale du chat console."""
        self._afficher_bienvenue()
        while True:
            try:
                utilisateur = input("\n  👤 Vous : ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n\n  À bientôt ! — LumIA\n")
                break

            if not utilisateur: continue

            # Commandes spéciales
            if utilisateur.lower() in ["/quitter", "/exit", "/quit", "au revoir", "bye"]:
                print("\n  👋 Au revoir ! Bonne installation solaire — LumIA\n")
                break
            if utilisateur.lower() in ["/reset", "/nouveau"]:
                self.session = Session("console_session")
                print("  🔄 Session réinitialisée.")
                continue
            if utilisateur.lower() == "/historique":
                hist = self.session.get_historique()
                print(f"\n  📜 {len(hist)} messages dans l'historique.")
                continue
            if utilisateur.lower() == "/aide":
                utilisateur = "aide"

            # Réponse IA
            print()
            rep = self.moteur.repondre(utilisateur, self.session)
            print(f"  🤖 LumIA : {rep['texte']}")

            if rep.get("actions"):
                print("\n  💡 Actions disponibles :")
                for i, action in enumerate(rep["actions"], 1):
                    print(f"     {i}. {action}")

            if rep.get("fichiers"):
                print("\n  📁 Fichiers générés :")
                for f in rep["fichiers"]:
                    print(f"     → {f}")

    def _afficher_bienvenue(self):
        print("""
  ╔═══════════════════════════════════════════════════════════╗
  ║   LumIA — Chat IA Spécialisé Énergie Solaire PV          ║
  ║   © 2026 SANOU Ibrahim — 2iE — SolarDim Pro              ║
  ╚═══════════════════════════════════════════════════════════╝

  Tapez votre question en français.
  Commandes : /quitter · /reset · /historique · /aide
  ─────────────────────────────────────────────────────────""")
        rep = self.moteur.repondre("bonjour", self.session)
        print(f"\n  🤖 LumIA : {rep['texte']}")

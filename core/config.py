"""
lumia/core/config.py — Configuration centrale de LumIA
SANOU Ibrahim — 2iE 2026
"""
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

ROOT = Path(__file__).parent.parent.parent

@dataclass
class Config:
    # Chemins
    racine:       Path = ROOT
    dossier_data: Path = ROOT / "lumia" / "data"
    dossier_assets:  Path = ROOT / "assets"
    dossier_logs:    Path = ROOT / "logs"
    dossier_schemas: Path = ROOT / "schemas_generes"

    # Mode IA : "rule_based" | "api_openai" | "api_anthropic" | "local_llm" | "hybride"
    mode_ia: str = "rule_based"

    # API
    openai_api_key:    str = os.getenv("OPENAI_API_KEY", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    modele_api:        str = "gpt-4o-mini"

    # Modèle local (fine-tuné sur données solaires)
    chemin_modele_local: Optional[str] = None
    modele_base: str = "mistralai/Mistral-7B-Instruct-v0.2"
    quantisation: bool = True

    # RAG
    utiliser_rag:  bool = True
    chemin_index:  str  = str(ROOT / "lumia" / "data" / "index_vectoriel")
    nb_docs_rag:   int  = 5

    # Génération
    temperature: float = 0.3
    max_tokens:  int   = 1024
    langue:      str   = "fr"

    # Calculs PV par défaut
    hpsh_defaut:    float = 5.8
    eta_sys_defaut: float = 0.75
    marge_defaut:   float = 1.15
    dod_defaut:     float = 0.50
    tension_defaut: int   = 24

    # Interfaces
    port_web: int  = 5000
    port_api: int  = 8000
    debug:    bool = False

    def __post_init__(self):
        for d in [self.dossier_logs, self.dossier_schemas, self.dossier_data, self.dossier_assets]:
            d.mkdir(parents=True, exist_ok=True)


_cfg: Optional[Config] = None
def get_config() -> Config:
    global _cfg
    if _cfg is None: _cfg = Config()
    return _cfg

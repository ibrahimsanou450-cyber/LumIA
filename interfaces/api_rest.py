"""
lumia/interfaces/api_rest.py
API REST FastAPI pour LumIA.
SANOU Ibrahim — 2iE 2026
"""
from typing import List, Optional, Dict, Any
from lumia.core.moteur_ia import MoteurIA, Session
from lumia.core.calculs_pv import CalculsPV
from lumia.core.config import Config

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel
    FASTAPI_OK = True
except ImportError:
    FASTAPI_OK = False


if FASTAPI_OK:
    class ChatRequest(BaseModel):
        message: str
        session_id: str = "default"

    class DimensionnementRequest(BaseModel):
        appareils: List[Dict[str, Any]]
        lieu: str = "Ouagadougou"
        tension: Optional[int] = None
        puissance_panneau: float = 300.0
        autonomie: float = 2.0

    _sessions: Dict[str, Session] = {}
    _moteur:   Optional[MoteurIA] = None
    _calc:     Optional[CalculsPV]= None


def creer_api(config: Config = None) -> Any:
    """Crée et retourne l'application FastAPI."""
    if not FASTAPI_OK:
        raise ImportError("Installez : pip install fastapi pydantic")

    global _moteur, _calc
    cfg    = config or Config()
    _moteur= MoteurIA(cfg)
    _calc  = CalculsPV()

    app = FastAPI(
        title="LumIA API",
        description="API REST — Chat IA Spécialisé Énergie Solaire PV — SANOU Ibrahim 2iE 2026",
        version="1.0.0",
        docs_url="/docs",
    )

    app.add_middleware(CORSMiddleware, allow_origins=["*"],
                       allow_methods=["*"], allow_headers=["*"])

    @app.get("/")
    def root():
        return {"service":"LumIA","version":"1.0.0","auteur":"SANOU Ibrahim","doc":"/docs"}

    @app.get("/health")
    def health():
        return {"status":"ok","service":"LumIA"}

    from flask import send_file
    @app.post("/chat")
    def chat(req: ChatRequest):
        if req.session_id not in _sessions:
            _sessions[req.session_id] = Session(req.session_id)

        rep = _moteur.repondre(req.message, _sessions[req.session_id])

        # 🔴 SI UN PDF EST PRODUIT
        if isinstance(rep, dict) and "pdf_path" in rep:
            return send_file(rep["pdf_path"], as_attachment=True)

        return rep


    @app.post("/dimensionner")
    def dimensionner(req: DimensionnementRequest):
        try:
            res = _calc.dimensionner_complet(
                req.appareils, tension=req.tension, lieu=req.lieu,
                p_panneau=req.puissance_panneau, autonomie=req.autonomie)
            return res
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.post("/schema")
    def schema(req: DimensionnementRequest):
        try:
            res = _calc.dimensionner_complet(
                req.appareils, tension=req.tension, lieu=req.lieu)
            from lumia.schemas.generateur_schema import GenerateurSchema
            gen = GenerateurSchema()
            pdf = gen.generer_schema_complet(req.appareils, res, "lumia_api_schema.pdf")
            return {"fichier": pdf, "resultats": res}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/villes")
    def villes():
        return {"villes": _calc.lister_villes()}

    return app

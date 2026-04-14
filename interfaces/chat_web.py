"""
lumia/interfaces/chat_web.py
Interface Web Flask pour LumIA.
SANOU Ibrahim — 2iE 2026
"""
import logging
from flask import Flask, render_template_string, request, jsonify, session
from lumia.core.moteur_ia import MoteurIA, Session as LumIASession
from lumia.core.config import Config

logger = logging.getLogger("LumIA.Web")

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1.0">
  <title>LumIA — Chat IA Solaire</title>
  <style>
    *{margin:0;padding:0;box-sizing:border-box;}
    body{font-family:'Segoe UI',sans-serif;background:#0B1F35;color:#fff;height:100vh;display:flex;flex-direction:column;}
    .header{background:#1A3A5C;padding:14px 24px;border-bottom:2px solid #8E44AD;display:flex;align-items:center;gap:12px;}
    .header h1{font-size:22px;color:#F5A623;} .header p{font-size:12px;color:#BDC3C7;}
    .dot{width:10px;height:10px;background:#27AE60;border-radius:50%;}
    .chat{flex:1;overflow-y:auto;padding:20px;display:flex;flex-direction:column;gap:12px;}
    .msg{max-width:80%;padding:12px 16px;border-radius:12px;font-size:14px;line-height:1.6;white-space:pre-wrap;}
    .user{background:#2E5C8A;align-self:flex-end;border-radius:12px 12px 2px 12px;}
    .assistant{background:#1A3A5C;border-left:3px solid #8E44AD;align-self:flex-start;border-radius:2px 12px 12px 12px;}
    .assistant .name{font-size:11px;color:#8E44AD;font-weight:bold;margin-bottom:4px;}
    .actions{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;}
    .action-btn{padding:5px 12px;background:#8E44AD;border:none;border-radius:16px;color:#fff;font-size:12px;cursor:pointer;}
    .action-btn:hover{background:#7D3C98;}
    .input-area{display:flex;gap:10px;padding:16px 20px;background:#1A3A5C;border-top:1px solid #2E5C8A;}
    #msg-input{flex:1;padding:11px 16px;border-radius:24px;border:1px solid #2E5C8A;background:#0B1F35;color:#fff;font-size:14px;outline:none;}
    #msg-input:focus{border-color:#8E44AD;}
    #send-btn{padding:11px 24px;background:#8E44AD;border:none;border-radius:24px;color:#fff;font-size:14px;cursor:pointer;font-weight:bold;}
    #send-btn:hover{background:#7D3C98;}
    .typing{color:#8E44AD;font-style:italic;font-size:13px;padding:4px 16px;}
  </style>
</head>
<body>
  <div class="header">
    <div class="dot"></div>
    <div><h1>LumIA ☀ Chat IA Solaire</h1><p>© 2026 SANOU Ibrahim — SolarDim Pro</p></div>
  </div>
  <div class="chat" id="chat"></div>
  <div class="input-area">
    <input id="msg-input" type="text" placeholder="Posez votre question en français..." autocomplete="off"/>
    <button id="send-btn" onclick="envoyer()">Envoyer ↗</button>
  </div>
<script>
const chat = document.getElementById('chat');
const inp  = document.getElementById('msg-input');

function ajouterMsg(role, texte, actions=[]) {
  const div = document.createElement('div');
  div.className = 'msg ' + (role==='user'?'user':'assistant');
  if(role!=='user') div.innerHTML = '<div class="name">🤖 LumIA</div>';
  const txt = document.createElement('div');
  txt.textContent = texte;
  div.appendChild(txt);
  if(actions.length){
    const act = document.createElement('div'); act.className='actions';
    actions.forEach(a=>{
      const btn=document.createElement('button'); btn.className='action-btn';
      btn.textContent=a; btn.onclick=()=>{inp.value=a;envoyer();};
      act.appendChild(btn);
    });
    div.appendChild(act);
  }
  chat.appendChild(div);
  chat.scrollTop=chat.scrollHeight;
}

function envoyer() {
  const texte = inp.value.trim();
  if(!texte) return;
  ajouterMsg('user', texte);
  inp.value='';
  const typing=document.createElement('div');
  typing.className='typing'; typing.id='typing'; typing.textContent='LumIA réfléchit...';
  chat.appendChild(typing); chat.scrollTop=chat.scrollHeight;
  fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({message:texte})})
    .then(r=>r.json()).then(d=>{
      document.getElementById('typing')?.remove();
      ajouterMsg('assistant', d.texte, d.actions||[]);
      if(d.fichiers) d.fichiers.forEach(f=>{
        ajouterMsg('assistant','📄 Fichier disponible : '+f);
      });
    }).catch(e=>{document.getElementById('typing')?.remove();ajouterMsg('assistant','Erreur : '+e);});
}
inp.addEventListener('keypress', e=>{if(e.key==='Enter')envoyer();});

// Message de bienvenue
fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({message:'bonjour'})}).then(r=>r.json())
  .then(d=>ajouterMsg('assistant',d.texte,d.actions||[]));
</script>
</body>
</html>
"""

_moteur = None
_sessions = {}


def creer_app(config: Config = None) -> Flask:
    """Crée et configure l'application Flask."""
    global _moteur
    cfg     = config or Config()
    _moteur = MoteurIA(cfg)
    app     = Flask(__name__)
    app.secret_key = "lumia_solaire_2026_sanou"

    @app.route("/")
    def index():
        return render_template_string(HTML_TEMPLATE)

    @app.route("/chat", methods=["POST"])
    def chat():
        data    = request.get_json()
        message = data.get("message","").strip()
        sid     = request.remote_addr

        if sid not in _sessions:
            _sessions[sid] = LumIASession(sid)

        rep = _moteur.repondre(message, _sessions[sid])
        return jsonify(rep)

    @app.route("/health")
    def health():
        return jsonify({"status":"ok","version":"1.0.0","service":"LumIA"})

    return app

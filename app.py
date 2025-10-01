# app.py — Mini Assistente de Programação com Avatar Falante
from flask import Flask, request, jsonify, Response
import os, json, re, unicodedata

app = Flask(__name__)

NOTES_FILE = "notas.json"

# ---------------------------
# Utilitários de texto
# ---------------------------
PT_STOPWORDS = {
    "a","o","os","as","um","uma","uns","umas","de","do","da","dos","das","no","na","nos","nas",
    "e","ou","mas","por","para","com","sem","em","entre","sobre","até","após","antes","ao","aos",
    "que","quem","qual","quais","porque","porquê","por que","se","como","quando","onde","qualquer",
    "é","são","ser","está","estão","foi","eram","era","sua","seu","suas","seus","há","haver","tem","têm",
    "depois","então","também","muito","muita","muitos","muitas","pouco","pouca","poucos","poucas",
    "não","sim","já","mais","menos","mesmo","mesma","mesmos","mesmas","isso","isto","aquilo","ela","ele",
    "elas","eles","nós","vocês","você","eu","meu","minha","meus","minhas","teu","tua","teus","tuas"
}

def normalize(s: str) -> str:
    s = s.lower()
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s

def tokens(s: str):
    s = normalize(s)
    return re.findall(r"\b[a-z0-9]{2,}\b", s)

def jaccard(a_tokens, b_tokens):
    A = set(w for w in a_tokens if w not in PT_STOPWORDS)
    B = set(w for w in b_tokens if w not in PT_STOPWORDS)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)

def sentencas(texto: str):
    parts = re.split(r"(?<=[\.!\?])\s+", texto.strip())
    return [p.strip() for p in parts if p.strip()]

def palavras_chave(texto: str, k=6):
    toks = [t for t in tokens(texto) if t not in PT_STOPWORDS and len(t) >= 6]
    uniq = sorted(set(toks), key=lambda x: (-len(x), x))
    return uniq[:k] or (sorted(set(tokens(texto)), key=len, reverse=True)[:k])

SEED = {
    "Variáveis e Tipos (Python)": (
        "Variáveis são nomes que referenciam valores em memória. Em Python o tipo é dinâmico: "
        "um mesmo nome pode referenciar inteiros, floats, strings, listas, etc. Boas práticas: "
        "usar nomes descritivos e snake_case. Exemplos de tipos: int, float, str, bool, list, dict, tuple."
    ),
    "Funções (Python)": (
        "Funções encapsulam um bloco reutilizável de código. São definidas com def nome(parâmetros): "
        "e podem retornar valores com return. Boas práticas: pequena responsabilidade, nomes verbais, docstring."
    ),
    "Estruturas de Dados": (
        "Estruturas de dados organizam informações para acesso/atualização eficientes. Comuns: lista (array), "
        "fila (queue), pilha (stack), conjunto (set), dicionário/mapa (hash map), árvore e grafo. Escolha impacta a complexidade."
    ),
    "Complexidade Big-O": (
        "Big-O descreve o crescimento do tempo/memória conforme o tamanho da entrada n. Exemplos: O(1), O(log n), "
        "O(n), O(n log n), O(n^2). Útil para comparar algoritmos e prever escalabilidade."
    ),
    "POO (Conceitos)": (
        "Programação Orientada a Objetos organiza software em objetos com estado e comportamento. Conceitos: "
        "encapsulamento, herança, polimorfismo e abstração. Ajuda a modelar domínios complexos e reutilizar código."
    ),
    "HTTP e REST": (
        "HTTP é o protocolo da Web (métodos GET, POST, PUT, DELETE, etc.). REST é um estilo arquitetural para APIs "
        "com recursos e representações. Boas práticas: endpoints claros, verbos corretos, códigos de status, idempotência."
    ),
    "Git (Básico)": (
        "Git é um sistema de controle de versão distribuído. Fluxo comum: git init/clone, criar branch, commit, push, pull/merge. "
        "Commits pequenos e mensagens claras ajudam no histórico."
    ),
    "SQL (JOINs)": (
        "JOIN combina linhas de duas tabelas por uma coluna relacionada. Tipos: INNER (interseção), LEFT (tudo da esquerda), "
        "RIGHT (tudo da direita), FULL (união). Filtre com ON e WHERE."
    ),
    "JavaScript Assíncrono": (
        "JS usa event loop. Promises representam operações futuras; async/await simplifica o encadeamento. "
        "Trate erros com try/catch. Evite bloquear a thread única do JS."
    ),
    "Ambiente Python (venv)": (
        "Ambientes virtuais isolam dependências por projeto. Use python -m venv .venv e ative. "
        "Depois pip install libs sem sujar o sistema global."
    )
}

EXEMPLOS = {
    "Variáveis e Tipos (Python)": '''python
x = 42
pi = 3.14
nome = "Ana"
ok = True
nums = [1, 2, 3]
pessoa = {"nome": "Ana", "idade": 21}
print(type(x), type(pi), type(nome))
''',
    "Funções (Python)": '''python
def soma(a, b):
    return a + b
print(soma(2, 3))
''',
    "Estruturas de Dados": """python
from collections import deque
pilha = []
pilha.append(1)
fila = deque()
fila.append(1)
s = {1,2,2,3}
print(s)
""",
    "POO (Conceitos)": """python
class Conta:
    def __init__(self, dono, saldo=0):
        self.dono = dono
        self._saldo = saldo
    def depositar(self, valor):
        self._saldo += valor
c = Conta("Ana", 100)
""",
}

def load_notas():
    if not os.path.exists(NOTES_FILE):
        with open(NOTES_FILE, "w", encoding="utf-8") as f:
            json.dump(SEED, f, ensure_ascii=False, indent=2)
    with open(NOTES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_notas(notas):
    with open(NOTES_FILE, "w", encoding="utf-8") as f:
        json.dump(notas, f, ensure_ascii=False, indent=2)

def melhor_tema(alvo: str, notas: dict):
    alvo_toks = tokens(alvo)
    best = (None, 0.0)
    for tema, texto in notas.items():
        score = max(jaccard(alvo_toks, tokens(tema)), jaccard(alvo_toks, tokens(texto)))
        if score > best[1]:
            best = (tema, score)
    return best

def explica(tema: str, notas: dict):
    t, s = melhor_tema(tema, notas)
    if t and s > 0:
        return f"*{t}* — {notas[t]}"
    return "Não encontrei esse tema. Você pode adicionar com: adicionar: Tema = sua explicação."

def resumir(tema: str, notas: dict):
    t, s = melhor_tema(tema, notas)
    if t and s > 0:
        frs = sentencas(notas[t])
        curto = " ".join(frs[:2]) if frs else notas[t]
        return f"*Resumo de {t}:* {curto}"
    return "Não encontrei esse tema para resumir."

def gerar_flashcards(tema: str, notas: dict):
    t, s = melhor_tema(tema, notas)
    if not (t and s > 0):
        return "Não achei o tema para flashcards."
    texto = notas[t]
    frs = sentencas(texto)
    kws = palavras_chave(texto, k=4)
    cards = []
    cards.append(("Defina " + t, frs[0] if frs else texto))
    if len(kws) >= 2:
        cards.append((f"Cite 2 palavras-chave sobre {t}", ", ".join(kws[:2])))
    out = ["*Flashcards*"]
    for i, (q, a) in enumerate(cards, 1):
        out.append(f"{i}. *P:* {q}\n   *R:* {a}")
    return "\n".join(out)

def gerar_quiz(tema: str, notas: dict):
    t, s = melhor_tema(tema, notas)
    if not (t and s > 0):
        return "Não achei o tema para quiz."
    texto = notas[t]
    frs = sentencas(texto)
    kws = palavras_chave(texto, k=3)
    perguntas = []
    gabarito = []
    for i, kw in enumerate(kws[:3], 1):
        alvo = frs[0] if frs else texto
        visivel = re.sub(rf"(?i)\b{re.escape(kw)}\b", "___", alvo)
        perguntas.append(f"{i}) Complete: {visivel}")
        gabarito.append(f"{i}) {kw}")
    return "*Quiz (3 questões)*\n" + "\n".join(perguntas) + "\n\n*Gabarito*\n" + "\n".join(gabarito)

def listar_temas(notas: dict):
    if not notas:
        return "Sem temas ainda."
    return "Temas salvos: " + ", ".join(sorted(notas.keys()))

def remover_tema(tema: str, notas: dict):
    t, s = melhor_tema(tema, notas)
    if t and s > 0:
        del notas[t]
        save_notas(notas)
        return f"Removido: *{t}*."
    return "Não encontrei esse tema para remover."

def adicionar_tema(cmd: str, notas: dict):
    m = re.search(r"(?i)adicionar\s*:\s*([^=]+?)\s*=\s*(.+)", cmd)
    if not m:
        return "Use assim: adicionar: Tema = sua explicação resumida."
    tema = m.group(1).strip()
    texto = m.group(2).strip()
    if len(texto) < 10:
        return "Explique um pouco mais (pelo menos uma frase completa)."
    notas[tema] = texto
    save_notas(notas)
    return f"Adicionado: *{tema}*."

def gerar_exemplo(tema: str, notas: dict):
    t, s = melhor_tema(tema, notas)
    if t and s > 0:
        bloco = EXEMPLOS.get(t)
        if bloco:
            return f"*Exemplo de {t}:*\n{bloco}"
        return f"Sem exemplo cadastrado para *{t}*."
    return "Não achei o tema para exemplo."

def gerar_exercicios(tema: str, notas: dict):
    t, s = melhor_tema(tema, notas)
    if not (t and s > 0):
        return "Não achei o tema para exercícios."
    base = [
        f"Implemente um exemplo simples que demonstre o conceito central de *{t}*.",
        f"Crie 2 variações do exemplo e explique a diferença de comportamento/saída.",
    ]
    return "*Exercícios práticos*\n" + "\n".join([f"- {q}" for q in base])

def ajuda():
    return (
        "Eu sou um mini assistente de estudos de programação. Experimente:\n"
        "- *listar temas*\n"
        "- *explica [tema]*\n"
        "- *resumir [tema]*\n"
        "- *flashcards [tema]*\n"
        "- *quiz [tema]*\n"
        "- *exemplo [tema]*\n"
        "- *exercícios [tema]*\n"
        "- *adicionar: Tema = sua explicação*\n"
        "- *remover [tema]*\n"
    )

def agent_reply(msg: str):
    notas = load_notas()
    text = msg.strip()
    if not text:
        return "Diga um comando. Digite *ajuda* para ver exemplos."
    if re.search(r"(?i)\b(ajuda|help)\b", text):
        return ajuda()
    if re.search(r"(?i)\blistar\s+temas\b", text):
        return listar_temas(notas)
    if re.search(r"(?i)^adicionar\s*:", text):
        return adicionar_tema(text, notas)
    m_explica = re.search(r"(?i)\b(explica|o que e|defina)\b\s*(.+)", text)
    if m_explica:
        return explica(m_explica.group(2), notas)
    m_resumo = re.search(r"(?i)\b(resumo|resumir)\b\s*(.+)", text)
    if m_resumo:
        return resumir(m_resumo.group(2), notas)
    m_flash = re.search(r"(?i)\bflashcards?\b\s*(.+)", text)
    if m_flash:
        return gerar_flashcards(m_flash.group(1), notas)
    m_quiz = re.search(r"(?i)\bquiz\b\s*(.+)", text)
    if m_quiz:
        return gerar_quiz(m_quiz.group(1), notas)
    m_exemplo = re.search(r"(?i)\bexemplo\b\s+(.+)", text)
    if m_exemplo:
        return gerar_exemplo(m_exemplo.group(1), notas)
    m_exs = re.search(r"(?i)\bexerc[ií]cios?\b\s+(.+)", text)
    if m_exs:
        return gerar_exercicios(m_exs.group(1), notas)
    m_remove = re.search(r"(?i)\b(remover|apagar)\b\s+(.+)", text)
    if m_remove:
        return remover_tema(m_remove.group(2), notas)
    return explica(text, notas)

@app.route("/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json(force=True)
        msg = data.get("message", "")
        reply = agent_reply(msg)
        return jsonify({"reply": reply})
    except Exception as e:
        print(f"ERRO NO SERVIDOR: {e}")
        return jsonify({"reply": f"Erro no servidor: {str(e)}"}), 500

@app.route("/")
def home():
    html = '''<!doctype html>
<html lang="pt-br">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Assistente de Programação - Avatar Falante</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Segoe UI',Roboto,Arial,sans-serif;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px}
.container{width:min(1200px,100%);background:rgba(255,255,255,0.98);border-radius:24px;box-shadow:0 20px 60px rgba(0,0,0,0.3);overflow:hidden;display:grid;grid-template-columns:320px 1fr;height:90vh}
.avatar-panel{background:linear-gradient(180deg,#2c3e50 0%,#34495e 100%);padding:30px;display:flex;flex-direction:column;align-items:center;border-right:3px solid #3498db}
.avatar-container{position:relative;width:200px;height:200px;margin-bottom:20px}
.avatar{width:100%;height:100%;border-radius:50%;background:linear-gradient(135deg,#f8b500 0%,#fceabb 100%);border:5px solid #3498db;display:flex;align-items:center;justify-content:center;position:relative;box-shadow:0 10px 30px rgba(0,0,0,0.3)}
.avatar-face{width:100%;height:100%;position:relative}
.eyes{position:absolute;top:35%;width:100%;display:flex;justify-content:space-around;padding:0 30%}
.eye{width:12px;height:12px;background:#2c3e50;border-radius:50%;animation:blink 4s infinite}
@keyframes blink{0%,98%{transform:scaleY(1)}99%{transform:scaleY(0.1)}100%{transform:scaleY(1)}}
.mouth{position:absolute;top:60%;left:50%;transform:translateX(-50%);width:40px;height:20px;border:3px solid #2c3e50;border-top:none;border-radius:0 0 40px 40px;transition:all 0.1s}
.mouth.talking{animation:talk 0.3s infinite}
@keyframes talk{0%,100%{height:20px}50%{height:10px}}
.status{color:#ecf0f1;text-align:center;font-size:14px;margin-top:20px;padding:10px;background:rgba(255,255,255,0.1);border-radius:12px;min-height:60px}
.status.active{color:#2ecc71;font-weight:600}
.chat-panel{display:flex;flex-direction:column;background:#fff}
.header{background:linear-gradient(135deg,#3498db 0%,#2980b9 100%);padding:25px 30px;color:#fff;border-bottom:3px solid #2c3e50}
.header h1{font-size:28px;margin-bottom:8px}
.header small{opacity:0.95;font-size:13px;display:block;margin-top:8px}
.examples{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}
.example-tag{background:rgba(255,255,255,0.2);padding:6px 12px;border-radius:20px;font-size:11px;cursor:pointer;transition:all 0.2s}
.example-tag:hover{background:rgba(255,255,255,0.35);transform:translateY(-2px)}
.chat{flex:1;overflow-y:auto;padding:25px;background:linear-gradient(to bottom,#ecf0f1 0%,#fff 100%)}
.msg{padding:14px 18px;border-radius:18px;margin:12px 0;max-width:75%;animation:slideIn 0.3s;word-wrap:break-word;white-space:pre-wrap;line-height:1.5}
@keyframes slideIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
.user{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#fff;margin-left:auto;box-shadow:0 4px 15px rgba(102,126,234,0.4)}
.bot{background:#fff;border:2px solid #3498db;color:#2c3e50;box-shadow:0 4px 15px rgba(52,152,219,0.2)}
.input-area{padding:20px 30px;background:#f8f9fa;border-top:2px solid #e0e0e0;display:flex;gap:12px}
.input-area input{flex:1;padding:14px 20px;border:2px solid #3498db;border-radius:25px;font-size:15px;outline:none;transition:all 0.3s}
.input-area input:focus{border-color:#2980b9;box-shadow:0 0 0 3px rgba(52,152,219,0.1)}
.input-area button{padding:14px 32px;border:none;border-radius:25px;background:linear-gradient(135deg,#3498db 0%,#2980b9 100%);color:#fff;font-weight:600;cursor:pointer;transition:all 0.3s;box-shadow:0 4px 15px rgba(52,152,219,0.4)}
.input-area button:hover:not(:disabled){transform:translateY(-2px);box-shadow:0 6px 20px rgba(52,152,219,0.5)}
.input-area button:disabled{opacity:0.6;cursor:not-allowed;transform:none}
.footer{text-align:center;padding:12px;background:#ecf0f1;color:#7f8c8d;font-size:12px}
@media(max-width:768px){.container{grid-template-columns:1fr;height:auto}.avatar-panel{padding:20px}.avatar-container{width:120px;height:120px}}
</style>
</head>
<body>
<div class="container">
<div class="avatar-panel">
<div class="avatar-container">
<div class="avatar">
<div class="avatar-face">
<div class="eyes"><div class="eye"></div><div class="eye"></div></div>
<div class="mouth" id="mouth"></div>
</div>
</div>
</div>
<div class="status" id="status">🎤 Pronto para ajudar!</div>
</div>
<div class="chat-panel">
<div class="header">
<h1>💻 Assistente de Programação</h1>
<small>Seu tutor pessoal com avatar falante e síntese de voz em português</small>
<div class="examples">
<span class="example-tag" onclick="sendExample('listar temas')">📚 Listar temas</span>
<span class="example-tag" onclick="sendExample('explica poo')">🔍 Explica POO</span>
<span class="example-tag" onclick="sendExample('exemplo variáveis')">💡 Exemplo</span>
<span class="example-tag" onclick="sendExample('quiz git')">❓ Quiz</span>
</div>
</div>
<div id="chat" class="chat"></div>
<div class="input-area">
<input id="inp" placeholder="Digite sua pergunta... (ex: 'explica funções')">
<button id="btn">Enviar</button>
</div>
<div class="footer">🔊 Avatar com síntese de voz ativa • Roda 100% local</div>
</div>
</div>
<script>
const chat=document.getElementById('chat');
const inp=document.getElementById('inp');
const btn=document.getElementById('btn');
const status=document.getElementById('status');
const mouth=document.getElementById('mouth');
let synth=window.speechSynthesis;
let speaking=false;
function addMsg(text,who){
const div=document.createElement('div');
div.className='msg '+(who==='user'?'user':'bot');
div.textContent=text;
chat.appendChild(div);
chat.scrollTop=chat.scrollHeight;
}
function speakText(text){
if(speaking)synth.cancel();
const utterance=new SpeechSynthesisUtterance(text);
utterance.lang='pt-BR';
utterance.rate=0.95;
utterance.pitch=1.0;
const voices=synth.getVoices();
const ptVoice=voices.find(v=>v.lang.includes('pt-BR')||v.lang.includes('pt'));
if(ptVoice)utterance.voice=ptVoice;
utterance.onstart=()=>{
speaking=true;
mouth.classList.add('talking');
status.textContent='🗣️ Falando...';
status.classList.add('active');
};
utterance.onend=()=>{
speaking=false;
mouth.classList.remove('talking');
status.textContent='🎤 Pronto para ajudar!';
status.classList.remove('active');
};
synth.speak(utterance);
}
async function send(){
const text=inp.value.trim();
if(!text)return;
addMsg(text,'user');
inp.value='';
btn.disabled=true;
status.textContent='🤔 Pensando...';
try{
const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:text})});
if(!r.ok)throw new Error('Erro na resposta do servidor');
const j=await r.json();
const reply=j.reply||'(sem resposta)';
addMsg(reply,'bot');
const cleanText=reply.split('*').join('').replace(/\\n+/g,'. ');
speakText(cleanText);
}catch(e){
console.error('Erro:',e);
addMsg('Erro ao enviar mensagem. Verifique o console.','bot');
status.textContent='❌ Erro na comunicação';
}finally{
btn.disabled=false;
inp.focus();
}
}
function sendExample(text){inp.value=text;send();}
btn.onclick=()=>send();
inp.addEventListener('keydown',(e)=>{if(e.key==='Enter'){e.preventDefault();send();}});
if(synth.onvoiceschanged!==undefined){synth.onvoiceschanged=()=>synth.getVoices();}
setTimeout(()=>{
addMsg('Olá! Sou seu assistente de programação com voz. Digite "ajuda" para ver os comandos disponíveis.','bot');
speakText('Olá! Sou seu assistente de programação. Como posso ajudar você hoje?');
},500);
</script>
</body>
</html>'''
    return Response(html, mimetype="text/html")

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
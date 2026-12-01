"""Amigo Secreto da Família — aplicativo da Garota Programadora.

Execute com Python 3.8 ou mais recente. Usa apenas a biblioteca padrão.
    python amigo.py
O navegador abre automaticamente no computador.
Para jogar pelo celular na mesma rede Wi-Fi, use:
    python amigo.py --rede
O endereço para o celular aparece no terminal. Mantenha o programa aberto
até o fim da rodada. Encerre com Ctrl+C. Os resultados ficam só na memória.
"""
import argparse
import json
import secrets
import socket
import threading
import time
import unicodedata
import webbrowser
from http import HTTPStatus
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def preparar_nomes(entrada):
    if not isinstance(entrada, list) or not all(isinstance(n, str) for n in entrada):
        raise ValueError("Escreva um nome por linha.")
    nomes = [" ".join(unicodedata.normalize("NFC", n).split()) for n in entrada]
    nomes = [n for n in nomes if n]
    if len(nomes) < 2:
        raise ValueError("Inclua pelo menos duas pessoas.")
    if len({n.casefold() for n in nomes}) != len(nomes):
        raise ValueError("Há nomes repetidos. Use um apelido para diferenciá-los.")
    return nomes


def sortear(nomes):
    # As permutações sem autoatribuição são equiprováveis.
    gerador = secrets.SystemRandom()
    ordem = nomes.copy()
    while True:
        gerador.shuffle(ordem)
        if all(origem != destino for origem, destino in zip(nomes, ordem)):
            return ordem


class Rodada:
    def __init__(self, nomes):
        self.nomes = nomes
        self.destinos = sortear(nomes)
        self.indice = 0
        self.aberto = False
        self.versao = 0
        self.acesso = time.monotonic()

    def tela(self):
        total = len(self.nomes)
        if self.indice == total:
            return {"tela": "fim", "total": total, "versao": self.versao}
        estado = {"tela": "aberto" if self.aberto else "fechado",
                  "nome": self.nomes[self.indice], "numero": self.indice+1,
                  "total": total, "versao": self.versao}
        if self.aberto:
            estado["amigo"] = self.destinos[self.indice]
        return estado

    def mudar(self, acao, versao):
        if versao != self.versao or self.indice >= len(self.nomes):
            return self.tela()
        if acao == "revelar" and not self.aberto:
            self.aberto = True
        elif acao == "esconder" and self.aberto:
            self.destinos[self.indice] = None
            self.indice += 1
            self.aberto = False
        else:
            return self.tela()
        self.versao += 1
        return self.tela()


PAGINA = r'''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#173f35"><title>Amigo Secreto da Família</title>
<style>
*{box-sizing:border-box}html{min-height:100%;background:#f7eedc;color:#213e33}body{margin:0;font-family:"DM Sans","Trebuchet MS",Arial,sans-serif;
background:repeating-linear-gradient(98deg,transparent 0 12px,rgba(154,101,42,.023) 13px 14px),radial-gradient(ellipse at 90% 0%,#fff8e8,transparent 62%);min-height:100vh}
main{width:min(100%,500px);margin:0 auto;padding:21px 22px 32px}
header{display:flex;align-items:center;gap:11px;padding:4px 0 16px;border-bottom:2px solid #c7b99f;color:#234b3c;font-size:14px;font-weight:700;letter-spacing:.025em}
.star{width:27px;height:27px;background:#ab4239;clip-path:polygon(50% 0,60% 33%,88% 12%,70% 40%,100% 50%,69% 59%,88% 88%,59% 69%,50% 100%,40% 69%,12% 87%,31% 59%,0 50%,31% 40%,12% 12%,40% 32%)}
h1,h2{font-family:"DM Serif Text",Georgia,"Times New Roman",serif;font-weight:700;letter-spacing:-.045em;line-height:.98;margin:0;color:#183f34;overflow-wrap:anywhere}
h1{font-size:clamp(52px,13.5vw,75px);margin:23px 0 12px} h2{font-size:clamp(42px,10.8vw,66px);margin:16px 0}
.kicker{font-weight:800;text-transform:uppercase;letter-spacing:.14em;color:#9b3b32;font-size:12px;margin:24px 0 0}.lead{font-size:18px;line-height:1.37;margin:10px 0 18px;color:#374f44}
label{display:block;font-weight:700;font-size:16px;margin-bottom:8px}textarea{resize:vertical;min-height:139px;width:100%;border:1.5px solid #b9aa89;border-radius:15px;background:#fffaf0;color:#223f32;font:17px/1.45 "DM Sans",Arial,sans-serif;padding:13px 15px}
button{cursor:pointer;display:block;width:100%;min-height:54px;margin-top:17px;border:0;border-radius:15px;color:#fff9e8;background:#a23634;font-weight:800;font-size:18px;line-height:1.2;padding:13px 14px;box-shadow:0 3px 0 #702827}
button:active{transform:translateY(2px);box-shadow:none}button:disabled{opacity:.65}button:focus-visible,textarea:focus-visible{outline:3px solid #6255a3;outline-offset:2px}
.helper{font-size:14px;color:#465c4f;margin:8px 0 0}.recado{color:#902c29;font-weight:650;line-height:1.36;margin:8px 0}.recado:empty{display:none}
article{border:1px solid #c8b997;background:#fff9ec;border-radius:21px;padding:20px 18px;margin-top:22px;text-align:center;box-shadow:0 4px 0 #e6d8bd}
article p{margin:12px 0 1px;font-size:16px;line-height:1.35}.envelope{position:relative;width:145px;height:91px;margin:4px auto 12px;filter:drop-shadow(0 6px 3px #b89a714d)}
.envelope .back,.envelope .fold,.envelope .front,.envelope .seal{position:absolute;display:block}.back{top:0;right:0;bottom:0;left:0;background:#af413b;border-radius:7px}
.front{top:0;right:0;bottom:0;left:0;clip-path:polygon(0 0,50% 49%,100% 0,100% 100%,0 100%);background:linear-gradient(34deg,#c35043 0 49%,#cb5a49 50%)}
.fold{top:0;right:0;bottom:0;left:0;clip-path:polygon(0 0,100% 0,50% 62%);background:#e28a6a}.seal{height:25px;width:25px;left:calc(50% - 12.5px);top:42%;border-radius:50%;background:#d5ac5e;color:#694b28;font:700 15px/25px Georgia}
#aberto .envelope{margin-top:23px}#aberto .envelope .fold{top:-42%;right:0;bottom:58%;left:0;clip-path:polygon(0 58%,50% 0,100% 58%,100% 100%,0 100%);background:#b04a3e}
#aberto .envelope:after{content:"";position:absolute;left:13%;width:74%;height:50%;top:-12%;border-radius:3px;background:linear-gradient(#fff5d7 55%,#d8bc82 56%,#d8bc82 59%,#fff5d7 60%);border:1px solid #caa576;transform:rotate(-5deg);z-index:2}
#aberto .envelope .front{z-index:3}#aberto .envelope .seal{display:none}
.present{position:relative;margin:5px auto 16px;width:88px;height:70px;background:#205345;border-radius:6px;border-top:12px solid #2d6958;box-shadow:0 5px 0 #dccbaf}
.present:before{content:"";position:absolute;left:37px;top:-12px;width:13px;height:70px;background:#d6a459}
.present:after{content:"";position:absolute;left:20px;top:-32px;width:42px;height:22px;border:5px solid #af5247;border-radius:53% 52% 22% 22%;transform:rotate(-5deg)}
.revealed{color:#9c3434;font-size:clamp(37px,10vw,58px);font-family:"DM Serif Text",Georgia,serif;font-weight:bold;letter-spacing:-.035em;line-height:1.12;overflow-wrap:anywhere;margin:6px auto 2px}
h1[tabindex="-1"]:focus,h2[tabindex="-1"]:focus{outline:none}[hidden]{display:none!important}.green{background:#204f41;box-shadow:0 3px 0 #12372c}
@media(max-width:360px){main{padding:15px}article{margin-top:14px}}
</style></head><body><main><header><span class="star" aria-hidden="true"></span>Natal em família</header>
<section id="cadastro"><h1>Amigo<br>Secreto</h1><p class="lead">Quem vai participar?</p>
<form id="form"><label for="nomes">Nomes da família</label><textarea id="nomes" placeholder="Um nome por linha" rows="4" required></textarea>
<p class="helper">Escreva um nome por linha.</p><button id="sortear">Sortear nomes</button></form></section>
<section id="fechado" hidden><p class="kicker contador"></p><h2 id="vez"></h2><p class="lead">Pegue o celular para abrir seu bilhete.</p>
<article><div class="envelope" aria-hidden="true"><i class="back"></i><i class="front"></i><i class="fold"></i><i class="seal">✦</i></div><p>O nome está aqui dentro.</p></article><button id="revelar">Abrir meu bilhete</button></section>
<section id="aberto" hidden><p class="kicker contador"></p><h2>Você tirou…</h2><article><div class="envelope" aria-hidden="true"><i class="back"></i><i class="front"></i><i class="fold"></i><i class="seal">✦</i></div>
<div class="revealed" id="amigo"></div></article><p class="lead">Memorize o nome e feche o bilhete.</p><button id="esconder" class="green">Esconder e passar</button></section>
<section id="fim" hidden><p class="kicker">Sorteio concluído</p><h2>Até o Natal!</h2><article><div class="present" aria-hidden="true"></div><p>Todo mundo já abriu o próprio bilhete.</p></article><button id="outra" class="green">Começar outra rodada</button></section>
<p id="aviso" role="alert" class="recado"></p></main>
<script>
const $ = id => document.getElementById(id);
let versao=0, ocupado=false, telaAtual='cadastro';
function exibir(s){
 const chave=s.tela||'cadastro';
 const mudou=chave!==telaAtual; telaAtual=chave;
 $('amigo').textContent=chave==='aberto'?s.amigo:'';
 $('vez').textContent=chave==='fechado'?s.nome+', é sua vez.':'';
 document.querySelectorAll('.contador').forEach(el=>el.textContent=s.numero?'Bilhete '+s.numero+' de '+s.total:'');
 $('esconder').textContent=s.numero===s.total?'Esconder e concluir':'Esconder e passar';
 ['cadastro','fechado','aberto','fim'].forEach(x=>$(x).hidden=x!==chave);
 versao=s.versao||0;
 if(mudou){window.scrollTo(0,0); const h=document.querySelector('#'+chave+' h2, #'+chave+' h1'); if(h){h.tabIndex=-1;h.focus({preventScroll:true});}}
}
async function agir(acao,dados={}) {
 if(ocupado) return;
 ocupado=true;$('aviso').textContent='';document.querySelectorAll('button').forEach(b=>b.disabled=true);
 try{
  const r=await fetch('/api/'+acao,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...dados,versao}),cache:'no-store'});
  const s=await r.json();if(!r.ok)throw Error(s.erro||'Tente mais uma vez.');exibir(s);
 }catch(e){$('aviso').textContent=e.message;}
 finally{ocupado=false;document.querySelectorAll('button').forEach(b=>b.disabled=false);}
}
$('form').addEventListener('submit',e=>{e.preventDefault();agir('sortear',{nomes:$('nomes').value.split(/\r?\n/)})});
$('revelar').onclick=()=>agir('revelar');$('esconder').onclick=()=>agir('esconder');
$('outra').onclick=()=>{$('nomes').value='';exibir({tela:'cadastro'});$('nomes').focus()};
fetch('/api/rodada',{cache:'no-store'}).then(r=>r.json()).then(exibir).catch(()=>{$('aviso').textContent='Não foi possível abrir a rodada.'});
</script></body></html>'''


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, endereco):
        super().__init__(endereco, Atendimento)
        self.rodadas = {}
        self.trava = threading.Lock()


class Atendimento(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def responder(self, conteudo, status=HTTPStatus.OK, cookie=None, html=False):
        dados = (conteudo if html else json.dumps(conteudo, ensure_ascii=False)).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json")+"; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if cookie:
            self.send_header("Set-Cookie", "rodada="+cookie+"; HttpOnly; Path=/; SameSite=Strict")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def rodada_atual(self):
        chave = None
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
            if "rodada" in cookie:
                chave = cookie["rodada"].value
        except CookieError:
            pass
        return chave, self.server.rodadas.get(chave)

    def do_GET(self):
        if self.path == "/":
            return self.responder(PAGINA, html=True)
        if self.path == "/api/rodada":
            with self.server.trava:
                _, rodada = self.rodada_atual()
                if rodada:
                    rodada.acesso = time.monotonic()
                dados = rodada.tela() if rodada else {"tela": "cadastro"}
            return self.responder(dados)
        self.responder({"erro": "Página não encontrada."}, 404)

    def do_POST(self):
        if self.path not in ("/api/sortear", "/api/revelar", "/api/esconder"):
            return self.responder({"erro": "Página não encontrada."}, 404)
        acao = self.path[5:]
        if self.headers.get_content_type() != "application/json":
            return self.responder({"erro": "Envie os nomes pelo formulário."}, 415)
        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
            if not 0 < tamanho <= 65536:
                raise ValueError("Confira a lista de nomes.")
            corpo = json.loads(self.rfile.read(tamanho))
            if not isinstance(corpo, dict):
                raise ValueError("Confira os dados enviados.")
            with self.server.trava:
                chave, anterior = self.rodada_atual()
                if acao == "sortear":
                    nomes = preparar_nomes(corpo.get("nomes"))
                    rodada = Rodada(nomes)
                    agora = time.monotonic()
                    expiradas = [k for k,r in self.server.rodadas.items() if agora-r.acesso > 86400]
                    for k in expiradas:
                        del self.server.rodadas[k]
                    if chave:
                        self.server.rodadas.pop(chave, None)
                    chave = secrets.token_urlsafe(24)
                    self.server.rodadas[chave] = rodada
                    estado = rodada.tela()
                elif anterior:
                    anterior.acesso = time.monotonic()
                    estado = anterior.mudar(acao, corpo.get("versao"))
                else:
                    return self.responder({"erro": "A rodada terminou. Reabra o aplicativo."}, 409)
            self.responder(estado, cookie=chave if acao=="sortear" else None)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.responder({"erro": "Confira os dados e tente novamente."}, 400)
        except ValueError as exc:
            self.responder({"erro": str(exc)}, 400)


def ip_da_rede():
    for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
        if not ip.startswith("127."):
            return ip
    return None


def main():
    parser = argparse.ArgumentParser(description="Amigo Secreto da Família")
    parser.add_argument("--rede", action="store_true", help="permite abrir em um celular na mesma rede Wi-Fi")
    parser.add_argument("--porta", type=int, default=8077)
    parser.add_argument("--sem-navegador", action="store_true")
    op = parser.parse_args()
    try:
        servidor = Servidor(("0.0.0.0" if op.rede else "127.0.0.1", op.porta))
    except OSError as exc:
        parser.exit(1, f"Não foi possível abrir a porta {op.porta}. Tente --porta 8078.\n{exc}\n")
    porta = servidor.server_port
    local = f"http://127.0.0.1:{porta}/"
    print("No computador:", local, flush=True)
    if op.rede:
        try:
            ip = ip_da_rede()
        except OSError:
            ip = None
        print("No celular, na mesma rede:", f"http://{ip}:{porta}/" if ip else
              f"use o IP local do computador e a porta {porta}.", flush=True)
    if not op.sem_navegador:
        threading.Timer(0.3, webbrowser.open, args=(local,)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()

if __name__ == "__main__":
    main()
import concurrent.futures
import re
import urllib.request
from urllib.parse import urljoin

# Adicione quantos links M3U quiser (uma vírgula depois de cada um!)
M3U_URLS = [
    "https://iptv-org.github.io/iptv/countries/br.m3u",
    "https://gist.githubusercontent.com/sempreconceito/267043c96ac39ed5b1b9f3680b91974a/raw/f7cb4d3a34fb734cbec7a1c313822cd5aab72da9/CANAISJOABE.M3U",
    "https://raw.githubusercontent.com/Ramys/Iptv-Brasil-2026/refs/heads/master/Canais.m3u8",
]

OUTPUT_FILE = "lista_limpa.m3u"
TIMEOUT = 3        # segundos por requisição (mais ágil para curadoria)
MAX_WORKERS = 40   # canais testados ao mesmo tempo
TENTATIVAS = 1     # 1 na curadoria; pode subir para 2 na versão final do GitHub Actions
HEADERS = {"User-Agent": "VLC/3.0.18"}


def abrir(url, headers, timeout=TIMEOUT):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout)


def baixar_lista(url):
    with abrir(url, HEADERS, 30) as resp:
        return resp.read().decode("utf-8-sig", errors="ignore")


def parse_m3u(texto):
    canais, extinf, extras = [], None, []
    for linha in (l.strip() for l in texto.splitlines()):
        if linha.startswith("#EXTINF"):
            extinf, extras = linha, []
        elif linha.startswith("#EXTVLCOPT") and extinf:
            extras.append(linha)
        elif linha and not linha.startswith("#") and extinf:
            canais.append((extinf, extras, linha))
            extinf, extras = None, []
    return canais


def cabecalhos(extinf, extras):
    """Usa o referrer/user-agent que o próprio canal pede."""
    h = dict(HEADERS)
    texto = "\n".join([extinf] + extras)
    for chave, nome in (("user-agent", "User-Agent"), ("referrer", "Referer")):
        achado = (re.search(rf'http-{chave}="([^"]+)"', texto)
                  or re.search(rf"#EXTVLCOPT:http-{chave}=(.+)", texto))
        if achado:
            h[nome] = achado.group(1).strip()
    return h


def stream_funciona(url, headers, nivel=0):
    """Segue a playlist HLS até conseguir baixar um pedaço real de vídeo."""
    with abrir(url, headers) as resp:
        inicio = resp.read(1024)
        if not inicio:
            return False
        texto = inicio.lstrip(b"\xef\xbb\xbf \r\n\t")
        if not texto.startswith(b"#EXTM3U"):
            tipo = resp.headers.get("Content-Type", "").lower()
            return not (texto.startswith((b"<", b"{")) or "text/html" in tipo)
        conteudo = (inicio + resp.read(1_000_000)).decode("utf-8", errors="ignore")
        base = resp.geturl()

    itens = [l.strip() for l in conteudo.splitlines() if l.strip() and not l.startswith("#")]
    if not itens or nivel >= 3:
        return False
    proximo = itens[0] if "#EXT-X-STREAM-INF" in conteudo else itens[-1]
    return stream_funciona(urljoin(base, proximo), headers, nivel + 1)


def testar_canal(canal):
    extinf, extras, url = canal
    for _ in range(TENTATIVAS):
        try:
            if stream_funciona(url, cabecalhos(extinf, extras)):
                return canal
        except Exception:
            pass
    return None


def extrair_nome(extinf):
    achado = re.match(r'#EXTINF:[^,"]*(?:"[^"]*"[^,"]*)*,(.*)$', extinf)
    return achado.group(1).strip() if achado else extinf.split(",")[-1].strip()

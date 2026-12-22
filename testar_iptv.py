import concurrent.futures
import re
import urllib.request
from urllib.parse import urljoin

# Adicione quantos links M3U quiser (uma vírgula depois de cada um!)
M3U_URLS = [
    "https://iptv-org.github.io/iptv/countries/br.m3u",
    "http://iptv.pedrofracassi.me/lista.m3u",
    "https://gist.githubusercontent.com/sempreconceito/267043c96ac39ed5b1b9f3680b91974a/raw/f7cb4d3a34fb734cbec7a1c313822cd5aab72da9/CANAISJOABE.M3U",
    "https://raw.githubusercontent.com/Ramys/Iptv-Brasil-2026/refs/heads/master/Canais.m3u8",
    "https://raw.githubusercontent.com/Ramys/Iptv-Brasil-2026/refs/heads/master/CanaisBR01.m3u8",
    "https://raw.githubusercontent.com/Ramys/Iptv-Brasil-2026/refs/heads/master/CanaisBR02.m3u8",
    "https://raw.githubusercontent.com/Ramys/Iptv-Brasil-2026/refs/heads/master/CanaisBR03.m3u8",
    "https://raw.githubusercontent.com/Ramys/Iptv-Brasil-2026/refs/heads/master/CanaisBR04.m3u8",
    "https://raw.githubusercontent.com/Ramys/Iptv-Brasil-2026/refs/heads/master/Filmes-Series.m3u8",
    
]

OUTPUT_FILE = "lista_limpa.m3u"
TIMEOUT = 8        # segundos por requisição
MAX_WORKERS = 20   # canais testados ao mesmo tempo
TENTATIVAS = 2     # evita descartar canal por falha momentânea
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
            # página de erro em HTML/JSON não é vídeo
            tipo = resp.headers.get("Content-Type", "").lower()
            return not (texto.startswith((b"<", b"{")) or "text/html" in tipo)
        conteudo = (inicio + resp.read(1_000_000)).decode("utf-8", errors="ignore")
        base = resp.geturl()

    itens = [l.strip() for l in conteudo.splitlines() if l.strip() and not l.startswith("#")]
    if not itens or nivel >= 3:
        return False
    # playlist principal: primeira qualidade; playlist de mídia: segmento mais recente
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
    # Texto depois da primeira vírgula que está fora das aspas
    achado = re.match(r'#EXTINF:[^,"]*(?:"[^"]*"[^,"]*)*,(.*)$', extinf)
    return achado.group(1).strip() if achado else extinf.split(",")[-1].strip()


def chave_nome(extinf):
    # "Canal X (720p) [Not 24/7]" e "canal x (1080p)" são o mesmo canal
    nome = re.sub(r"\(\d{3,4}[pi]\)|\[[^\]]*\]", "", extrair_nome(extinf))
    return " ".join(nome.lower().split())


def qualidade(canal):
    achado = re.search(r"\((\d{3,4})[pi]\)", extrair_nome(canal[0]))
    return int(achado.group(1)) if achado else 0


def remover_duplicados(ativos):
    """Recebe SÓ canais que passaram no teste; mantém o de maior qualidade."""
    urls, nomes, escolhidos = set(), set(), set()
    for i in sorted(range(len(ativos)), key=lambda i: -qualidade(ativos[i])):
        extinf, _, url = ativos[i]
        nome = chave_nome(extinf) or url
        if url not in urls and nome not in nomes:
            urls.add(url)
            nomes.add(nome)
            escolhidos.add(i)
    return [c for i, c in enumerate(ativos) if i in escolhidos]  # ordem original


def main():
    todos = []
    for url in M3U_URLS:
        print(f"Baixando: {url}")
        try:
            canais = parse_m3u(baixar_lista(url))
            print(f"  -> {len(canais)} canais encontrados.")
            todos.extend(canais)
        except Exception as e:
            print(f"  -> Erro ao baixar lista: {e}")

    # 1) Testa TODOS os canais, inclusive os repetidos
    print(f"\nTestando {len(todos)} canais...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        ativos = [c for c in executor.map(testar_canal, todos) if c]
    print(f"Canais online: {len(ativos)}")

    # 2) Só depois remove os duplicados
    finais = remover_duplicados(ativos)
    print(f"Duplicados removidos: {len(ativos) - len(finais)}")

    if not finais:
        print("Nenhum canal online. O arquivo anterior foi mantido.")
        return

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for extinf, extras, url in finais:
            f.write("\n".join([extinf, *extras, url]) + "\n")
    print(f"Pronto! {len(finais)} canais salvos em: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

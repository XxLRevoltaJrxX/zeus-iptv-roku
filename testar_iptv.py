import urllib.request
import urllib.error
import concurrent.futures
import re

# Adicione quantos links M3U quiser aqui
M3U_URLS = [
    "https://iptv-org.github.io/iptv/countries/br.m3u",
    "http://iptv.pedrofracassi.me/lista.m3u"
    "https://gist.githubusercontent.com/sempreconceito/267043c96ac39ed5b1b9f3680b91974a/raw/f7cb4d3a34fb734cbec7a1c313822cd5aab72da9/CANAISJOABE.M3U"
    # "https://outro-link-aqui.m3u",
]

OUTPUT_FILE = "lista_limpa.m3u"
TIMEOUT = 5  # segundos de espera por canal
MAX_WORKERS = 20  # quantos canais testar ao mesmo tempo
HEADERS = {"User-Agent": "VLC/3.0.18"}

def baixar_lista(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="ignore")

def parse_m3u(texto):
    linhas = [l.strip() for l in texto.splitlines() if l.strip()]
    canais = []
    extinf = None
    for linha in linhas:
        if linha.startswith("#EXTINF"):
            extinf = linha
        elif not linha.startswith("#") and extinf:
            canais.append((extinf, linha))
            extinf = None
    return canais

def extrair_nome(extinf):
    # Pega o texto depois da última vírgula no #EXTINF
    nome = extinf.split(",")[-1].strip().lower()
    # Normaliza espaços extras para comparar melhor
    return re.sub(r"\s+", " ", nome)

def testar_canal(canal):
    extinf, url = canal
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status == 200:
                pedaco = resp.read(256)
                if pedaco:
                    return (extinf, url)
    except Exception:
        pass
    return None

def remover_duplicados(canais):
    urls_vistas = set()
    nomes_vistos = set()
    unicos = []

    for extinf, url in canais:
        url_norm = url.strip()
        nome_norm = extrair_nome(extinf)

        if url_norm in urls_vistas or nome_norm in nomes_vistos:
            continue

        urls_vistas.add(url_norm)
        nomes_vistos.add(nome_norm)
        unicos.append((extinf, url))

    return unicos

def main():
    todos_canais = []
    for url in M3U_URLS:
        print(f"Baixando: {url}")
        try:
            texto = baixar_lista(url)
            canais = parse_m3u(texto)
            print(f"  -> {len(canais)} canais encontrados.")
            todos_canais.extend(canais)
        except Exception as e:
            print(f"  -> Erro ao baixar lista: {e}")

    print(f"\nTotal acumulado: {len(todos_canais)} canais. Testando em paralelo...")

    ativos = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        resultados = list(executor.map(testar_canal, todos_canais))

    for res in resultados:
        if res:
            ativos.append(res)

    print(f"Canais online antes de remover duplicados: {len(ativos)}")

    finais = remover_duplicados(ativos)
    removidos = len(ativos) - len(finais)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for extinf, url in finais:
            f.write(f"{extinf}\n{url}\n")

    print(f"Duplicados removidos: {removidos}")
    print(f"Pronto! {len(finais)} canais únicos e online salvos em: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()

import urllib.request
import urllib.error
import concurrent.futures

M3U_URL = "https://iptv-org.github.io/iptv/countries/br.m3u"
OUTPUT_FILE = "lista_limpa.m3u"
TIMEOUT = 5  # segundos de espera por canal
MAX_WORKERS = 15  # quantos canais testar ao mesmo tempo
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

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

def testar_canal(canal):
    extinf, url = canal
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status == 200:
                # Lê só os primeiros bytes para confirmar que o stream não está vazio
                pedaco = resp.read(256)
                if pedaco:
                    return (extinf, url)
    except Exception:
        pass
    return None

def main():
    print("Baixando lista M3U...")
    texto = baixar_lista(M3U_URL)
    canais = parse_m3u(texto)
    print(f"Total encontrado: {len(canais)} canais. Testando em paralelo...\n")

    ativos = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        resultados = list(executor.map(testar_canal, canais))

    for res in resultados:
        if res:
            ativos.append(res)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for extinf, url in ativos:
            f.write(f"{extinf}\n{url}\n")

    print(f"Pronto! {len(ativos)} de {len(canais)} canais responderam online.")
    print(f"Lista salva em: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()

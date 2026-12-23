#!/usr/bin/env python3
"""GitHub kod aramasıyla açık plugin marketlerini bulur.

  python3 market_kesfet.py --onbellek DIZIN

Arama sorgu başına en çok 1000 sonuç verdiği için dosya boyutuna göre dilimler.
Dakikada 10 istek sınırına uyar, birkaç saat sürebilir; kesilirse kaldığı yerden
devam eder. Giriş yapılmış `gh` gerekir. Bulunanlar DIZIN/kesif.json'a yazılır ve
katalog_olustur.py aynı önbellekle çalışınca kataloğa eklenir.
"""
import argparse, json, subprocess, sys, time
from pathlib import Path

SORGU = "filename:marketplace.json path:.claude-plugin size:{}..{}"
YOL = ".claude-plugin/marketplace.json"
ARALIK = 6.3  # saniye; sınır dakikada 10 kod araması
UST = 400_000  # GitHub yaklaşık 384 KB'tan büyük dosyaları indekslemiyor

son = 0.0


def sor(a, b, sayfa):
    global son
    for deneme in range(8):
        time.sleep(max(0, son + ARALIK - time.time()))
        son = time.time()
        try:
            r = subprocess.run(["gh", "api", "-X", "GET", "search/code", "-f", "q=" + SORGU.format(a, b),
                                "-f", "per_page=100", "-f", f"page={sayfa}"],
                               capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired:
            continue
        if r.returncode == 0:
            return json.loads(r.stdout)
        print(f"  bekleniyor ({a}..{b} s{sayfa}): {r.stderr.strip()[:120]}", flush=True)
        time.sleep(min(20 * (deneme + 1), 90))
    sys.exit("GitHub araması üst üste başarısız oldu; aynı komutla devam edilebilir.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--onbellek", required=True, type=Path)
    dosya = p.parse_args().onbellek / "kesif.json"
    if dosya.exists():
        d = json.loads(dosya.read_text())
    else:
        sinir = [0, 150, 250, 300, 350, 400, 450, 500, 550, 600, 650, 700, 750, 800, 900, 1000,
                 1200, 1500, 2000, 3000, 5000, 10000, 30000, UST]
        d = dict(bekleyen=[[a, b - 1] for a, b in zip(sinir, sinir[1:])][::-1],
                 depolar=[], ic_ice=0, kesik=[], istek=0)
    depolar = set(d["depolar"])

    def al(c):
        for x in c["items"]:
            if x["repository"]["private"]:
                continue
            if x["path"] == YOL:
                depolar.add(x["repository"]["full_name"].lower())
            else:
                d["ic_ice"] += 1  # alt klasördeki market doğrudan eklenemez

    while d["bekleyen"]:
        a, b = d["bekleyen"][-1]
        c = sor(a, b, 1)
        d["istek"] += 1
        al(c)
        toplam = c["total_count"]
        if toplam > 1000 and a < b:
            orta = (a + b) // 2
            d["bekleyen"][-1:] = [[orta + 1, b], [a, orta]]
        else:
            for s in range(2, min(10, -(-toplam // 100)) + 1):
                c = sor(a, b, s)
                d["istek"] += 1
                al(c)
                if not c["items"]:
                    break
            if toplam > 1000:
                d["kesik"].append([a, toplam])
            d["bekleyen"].pop()
        d["depolar"] = sorted(depolar)
        gecici = dosya.with_suffix(".yeni")
        gecici.write_text(json.dumps(d))
        gecici.replace(dosya)
        print(f"{a}..{b} toplam={toplam} depo={len(depolar)} istek={d['istek']} kalan={len(d['bekleyen'])}", flush=True)
    print(f"BİTTİ: {len(depolar)} depo, {d['ic_ice']} iç içe market, 1000 sınırına takılan boyutlar: {d['kesik']}")


if __name__ == "__main__":
    main()

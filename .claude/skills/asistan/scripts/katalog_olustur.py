#!/usr/bin/env python3
"""Kataloğu herkese açık GitHub kaynaklarından yeniden oluşturur.

  python3 katalog_olustur.py --onbellek DIZIN            # indir + paketle
  python3 katalog_olustur.py --onbellek DIZIN --paketle  # yalnız paketle
  python3 katalog_olustur.py --onbellek DIZIN --sinir 20 # deneme

Yalnız marketplace.json ve SKILL.md dosyaları okunur; hiçbir üçüncü taraf kodu
çalıştırılmaz. Yarıda kesilirse aynı önbellekle kaldığı yerden devam eder.
"""
import argparse, collections, datetime, gzip, hashlib, json, lzma, os, re, shutil, subprocess, sys
import urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

VERI = Path(__file__).resolve().parent.parent / "data"
HAM = "https://raw.githubusercontent.com"
LISTELER = [  # README'lerinden GitHub bağlantısı toplanan listeler
    "VoltAgent/awesome-agent-skills", "quemsah/awesome-claude-plugins",
    "travisvn/awesome-claude-skills", "BehiSecc/awesome-claude-skills",
    "ComposioHQ/awesome-claude-skills", "ComposioHQ/awesome-claude-plugins",
    "hesreallyhim/awesome-claude-code", "GetBindu/awesome-claude-code-and-skills",
    "skillcreatorai/Awesome-Agent-Skills", "gmh5225/awesome-skills",
    "clnt2021/awesome-agent-extensions", "wanikua/agent-skills-index",
]
TOPLU = [HAM + "/Chat2AnyLLM/awesome-repo-configs/main/" + f
         for f in ("skill_repos.json", "plugin_repos.json")]
SITE_HARITASI = "https://claudemarketplaces.com/sitemaps/skills-0.xml"  # /skills/sahip/depo/ad
ARSIV = HAM + "/majiayu000/claude-skill-registry/HEAD"  # günlük güncellenen skill üst verisi
KORPUS = HAM + "/lawrence3699/agent-skills-corpus/HEAD/data/metadata.public.jsonl.gz"
EK = [  # listelerden bağımsız olarak her zaman taranan depolar
    "anthropics/skills", "anthropics/claude-plugins-official", "anthropics/claude-code",
    "anthropics/knowledge-work-plugins", "anthropics/financial-services",
    "anthropics/healthcare", "anthropics/life-sciences", "obra/superpowers",
    "obra/superpowers-marketplace", "trailofbits/skills", "vercel-labs/agent-skills",
    "wshobson/agents", "davila7/claude-code-templates", "sickn33/agentic-awesome-skills",
    "jeremylongshore/claude-code-plugins-plus-skills",
    "voltagent/awesome-claude-code-subagents",
]
DERLEME = {  # başkalarının skill'lerini kopyalayan depolar: asıl kaynak varsa o tercih edilir
    "davila7/claude-code-templates", "sickn33/agentic-awesome-skills",
    "jeremylongshore/claude-code-plugins-plus-skills", "aiskillstore/marketplace",
    "composiohq/awesome-claude-skills", "majiayu000/claude-skill-registry-data",
    "sickn33/antigravity-awesome-skills", "modbender/skill-library-mcp",
}
KAPANAN = {"anthropics/claude-plugins-community"}  # kapatılıyor, plugin'leri yüklenmeyebilir
# Claude Code bu market adlarını yalnız anthropics/ depolarından kabul eder (denendi); başkasınınki kurulamaz.
AYRILMIS = set("""agent-skills anthropic-agent-skills anthropic-marketplace anthropic-plugin-directory
anthropic-plugins claude-code-marketplace claude-code-plugins claude-community claude-for-financial-services
claude-for-legal claude-market-place claude-marketplace claude-plugins claude-plugins-community
claude-plugins-marketplace claude-plugins-official financial-services-plugins first-party-plugins healthcare
knowledge-work-plugins life-sciences official-claude-plugins""".split())
DEPO = re.compile(r"(?:github\.com|officialskills\.sh)/([A-Za-z0-9][\w-]*/[\w.-]+)")
SAHTE = {"sponsors", "orgs", "topics", "features", "user-attachments", "marketplace",
         "apps", "settings", "about", "login", "search"}


def getir(url, sure=60):
    with urllib.request.urlopen(url, timeout=sure) as r:
        return r.read()


def sade(depo):
    depo = depo.lower().rstrip(".")
    return depo[:-4] if depo.endswith(".git") else depo


def dosya_adi(depo):
    return depo.replace("/", "__", 1)


# ---------------------------------------------------------------- toplama

def depolari_topla():
    secili, hepsi = {sade(d) for d in EK + LISTELER}, set()
    for l in LISTELER:
        for ad in ("README.md", "readme.md"):
            try:
                metin = getir(f"{HAM}/{l}/HEAD/{ad}").decode("utf-8", "replace")
            except (urllib.error.URLError, OSError):
                continue
            secili |= {sade(d) for d in DEPO.findall(metin)
                       if d.split("/")[0].lower() not in SAHTE}
            break
        else:
            print(f"uyarı: {l} okunamadı", file=sys.stderr)
    for url in TOPLU:
        for v in json.loads(getir(url)).values():
            sahip, ad = v.get("owner") or v.get("repoOwner"), v.get("repoName") or v.get("name")
            if sahip and ad:
                hepsi.add(sade(f"{sahip}/{ad}"))
    try:  # bu site bazı bulut ortamlarında engelli olabilir; o durumda atlanır
        harita = getir(SITE_HARITASI).decode("utf-8", "replace")
        hepsi |= {sade(d) for d in re.findall(r"/skills/([\w-]+/[\w.-]+)/", harita)}
    except (urllib.error.URLError, OSError) as e:
        print(f"uyarı: claudemarketplaces.com okunamadı ({e})", file=sys.stderr)
    return secili, hepsi | secili


def arsiv_indir(kok, paralel):
    """Skill üst verisi arşivini, veri setini ve arşivin engel listesini indirir."""
    d = kok / "arsiv"
    d.mkdir(exist_ok=True)
    manifest = json.loads(getir(ARSIV + "/registry-manifest.json"))

    def parca(p):
        hedef = d / (p["id"] + ".json.gz")
        for _ in range(3):
            if hedef.exists() and hashlib.sha256(gzip.decompress(hedef.read_bytes())).hexdigest() == p["sha256"]:
                return True
            hedef.write_bytes(getir(f"{ARSIV}/{p['gzip_path']}"))
        hedef.unlink()
        return False
    with ThreadPoolExecutor(paralel) as h:
        eksik = list(h.map(parca, manifest["shards"])).count(False)
    if eksik:
        print(f"uyarı: arşivin {eksik} parçası doğrulanamadı, atlandı", file=sys.stderr)
    (d / "engel.json").write_bytes(getir(ARSIV + "/sources/security_blocklist.json"))
    (d / "korpus.jsonl.gz").write_bytes(getir(KORPUS, 180))


def arsiv_oku(kok):
    """(ad, açıklama, depo, yol, yıldız) kayıtları; yalnız GitHub kaynakları."""
    def yol_coz(y):
        y = str(y or "").strip("/")
        return re.sub(r"(^|/)SKILL\.md$", "", y, flags=re.I)
    for f in sorted((kok / "arsiv").glob("??.json.gz")):
        veri = json.loads(gzip.decompress(f.read_bytes()))
        for k in veri if isinstance(veri, list) else veri["skills"]:
            depo, yol = sade(str(k.get("repo") or "")), yol_coz(k.get("path"))
            if re.fullmatch(r"[\w-]+/[\w.-]+", depo) and "github.com" in str(k.get("source_url") or "github.com"):
                # arşiv, çakışan adlara sahip/depo eki koyuyor; klasör adı asıl ada daha yakın
                yield (yol or depo).rsplit("/", 1)[-1], k.get("description"), depo, yol, k.get("stars") or 0
    f = kok / "arsiv" / "korpus.jsonl.gz"
    if f.exists():
        with gzip.open(f, "rt", encoding="utf-8") as g:
            for satir in g:
                k = json.loads(satir)
                if k["platform"] == "github":
                    yol = yol_coz(k["path"])
                    yield (k.get("frontmatter_name") or (yol or k["repo"]).rsplit("/", 1)[-1],
                           k.get("frontmatter_description"), sade(k["repo"]), yol, k.get("stars") or 0)


def engelliler(kok):
    f = kok / "arsiv" / "engel.json"
    return {sade(x["repo"]) for x in json.loads(f.read_text())["blocked_repos"]} if f.exists() else set()


def manifest_indir(depo, kok):
    hedef = kok / "mk" / (dosya_adi(depo) + ".json")
    if hedef.exists():
        return "var"
    try:
        veri = getir(f"{HAM}/{depo}/HEAD/.claude-plugin/marketplace.json", 25)
    except urllib.error.HTTPError as e:
        return "yok" if e.code == 404 else "hata"
    except (urllib.error.URLError, OSError):
        return "hata"
    hedef.write_bytes(veri)
    return "yeni"


def skill_indir(depo, kok):
    d = kok / "sk" / dosya_adi(depo)
    if (d / ".ok").exists():
        return "var"
    shutil.rmtree(d, ignore_errors=True)
    ort = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")

    def git(*a, sure=60):
        return subprocess.run(["git", *a], cwd=d if d.exists() else kok, env=ort, check=True,
                              capture_output=True, text=True, errors="replace", timeout=sure).stdout
    try:
        git("clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout",
            f"https://github.com/{depo}", str(d))
        yollar = [y for y in git("ls-tree", "-r", "--name-only", "HEAD").splitlines()
                  if y == "SKILL.md" or y.endswith("/SKILL.md")]
        if yollar:
            git("sparse-checkout", "set", "--no-cone", "SKILL.md")
            git("checkout", "-q")
    except (subprocess.SubprocessError, OSError):
        return "hata"
    shutil.rmtree(d / ".git", ignore_errors=True)
    (d / ".ok").touch()
    return "yeni"


# ---------------------------------------------------------------- paketleme

def oncelik(depo, secili, yildiz):
    """Kopyalarda hangi deponun kaydı kalsın: bilinen asıl depolar, sonra çok yıldızlılar."""
    ek = [sade(d) for d in EK if sade(d) not in DERLEME]
    return (ek.index(depo) if depo in ek else len(ek), not depo.startswith("anthropics/"),
            depo in DERLEME, depo not in secili, -yildiz.get(depo, 0), depo)


def on_bilgi(metin):
    """SKILL.md başlığından name/description okur (YAML'ın gereken alt kümesi)."""
    m = re.match(r"\ufeff?\s*---\s*\r?\n(.*?)\r?\n---", metin, re.S)
    if not m:
        return {}
    sonuc, anahtar = {}, None
    for satir in m.group(1).splitlines():
        k = re.match(r"([A-Za-z_-]+):\s*(.*)$", satir)
        if k:
            anahtar = k.group(1).lower()
            deger = k.group(2).strip()
            sonuc[anahtar] = "" if re.fullmatch(r"[>|][+-]?\d?", deger) else deger
        elif anahtar and satir.strip():
            sonuc[anahtar] += " " + satir.strip()
    return {k: v.strip().strip("\"'") for k, v in sonuc.items()}


def kisalt(s, n=220):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def kaynak_coz(kaynak, market_deposu, kok=""):
    """marketplace 'source' alanını (depo, yol, sha) üçlüsüne çevirir."""
    if isinstance(kaynak, str):
        yol = os.path.normpath(os.path.join(kok or ".", kaynak))
        return market_deposu, "" if yol == "." else yol, None
    if not isinstance(kaynak, dict):
        return None
    adres = str(kaynak.get("repo") or kaynak.get("url") or "")
    m = re.search(r"(?:github\.com[/:])?([\w-]+/[\w.-]+?)(?:\.git)?/?$", adres)
    if not m or ("://" in adres and "github.com" not in adres):
        return None
    return m.group(1).lower(), str(kaynak.get("path") or "").strip("./"), kaynak.get("sha")


def plugin_depolari(kok):
    """Marketlerdeki plugin'lerin kaynak depoları (içlerindeki skill'ler de taranır)."""
    sonuc = set()
    for f in (kok / "mk").glob("*.json"):
        depo = f.stem.replace("__", "/", 1)
        sonuc.add(depo)
        try:
            for p in json.loads(f.read_text("utf-8-sig"))["plugins"]:
                c = kaynak_coz(p.get("source"), depo)
                if c:
                    sonuc.add(c[0])
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return sonuc


def plugin_paketle(kok, dizin, engel, yildiz):
    kayitlar, toplam = {}, 0

    def ekle(ad, acik, market, depo, coz, guven, kategori=None):
        nonlocal toplam
        if depo in engel or (coz and coz[0] in engel):
            return
        toplam += 1
        anahtar = (coz[0], coz[1], ad.lower()) if coz else (depo, market, ad.lower())
        eski = kayitlar.get(anahtar)
        if eski:
            eski["k"] += 1
            eski["d"] = eski["d"] or kisalt(acik)
            return
        kayitlar[anahtar] = {k: v for k, v in dict(
            n=ad, d=kisalt(acik), m=market, r=depo, g=guven, c=kategori, k=1,
            s=coz[0] if coz else None, p=coz[1] if coz else None,
            h=coz[2] if coz else None,
            y=yildiz.get(coz[0] if coz else depo)).items() if v or k in "dk"}

    for p in dizin:  # önce Anthropic dizini: aynı plugin'de bu kayıt kazanır
        ekle(p["name"], p.get("description"), p["marketplaceName"], "",
             kaynak_coz(p.get("source"), ""), "dizin")
    dosyalar = sorted((kok / "mk").glob("*.json"),
                      key=lambda f: oncelik(f.stem.replace("__", "/", 1), (), yildiz))
    for f in dosyalar:
        depo = f.stem.replace("__", "/", 1)
        try:
            m = json.loads(f.read_text("utf-8-sig"))
            ad, liste = m["name"], m["plugins"]
            ust = (m.get("metadata") or {}).get("pluginRoot") or ""
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if not isinstance(liste, list) or not isinstance(ad, str):
            continue
        if depo in KAPANAN or (ad in AYRILMIS and not depo.startswith("anthropics/")):
            continue
        for p in liste:
            if isinstance(p, dict) and isinstance(p.get("name"), str):
                coz = kaynak_coz(p.get("source"), depo, ust)
                guven = ("topluluk" if not depo.startswith("anthropics/")
                         else "anthropic" if coz and coz[0].startswith("anthropics/") else "liste")
                ekle(p["name"], p.get("description"), ad, depo, coz, guven,
                     p.get("category") if isinstance(p.get("category"), str) else None)
    sayi = collections.defaultdict(set)
    for k in kayitlar.values():
        sayi[k["n"], k["m"]].add(k.get("r"))
    for k in kayitlar.values():
        if k.get("r") and len(sayi[k["n"], k["m"]]) > 1:
            k["x"] = 1  # ad@market tek başına yetmiyor; kimliğe depo eklenir
    return list(kayitlar.values()), toplam


def skill_paketle(kok, secili, engel, yildiz):
    kayitlar, toplam, taranan = {}, 0, set()

    def ekle(ad, acik, depo, yol):
        nonlocal toplam
        toplam += 1
        ad, acik = kisalt(ad, 80), kisalt(acik)
        anahtar = (ad.lower(), acik.lower()[:160])
        if anahtar in kayitlar:
            kayitlar[anahtar]["k"] += 1
            return
        guven = ("anthropic" if depo.startswith("anthropics/")
                 else "liste" if depo in secili else "topluluk")
        k = kayitlar[anahtar] = dict(n=ad, d=acik, r=depo, p=yol, g=guven, k=1)
        if yildiz.get(depo):
            k["y"] = yildiz[depo]

    def sira(d):
        return oncelik(d.name.replace("__", "/", 1), secili, yildiz)
    for d in sorted((x for x in (kok / "sk").iterdir() if (x / ".ok").exists()), key=sira):
        depo = d.name.replace("__", "/", 1)
        taranan.add(depo)
        if depo in engel:
            continue
        for kokdizin, alt, dosyalar in os.walk(d):
            alt.sort()
            f = Path(kokdizin, "SKILL.md")
            if "SKILL.md" not in dosyalar or f.is_symlink():
                continue
            b = on_bilgi(f.read_text("utf-8", "replace"))
            yol = f.parent.relative_to(d).as_posix()
            yol = "" if yol == "." else yol
            ekle(b.get("name") or (yol or depo).rsplit("/", 1)[-1], b.get("description"), depo, yol)
    # Arşiv kayıtları: kendi taradığımız depolarda bizim sonucumuz günceldir, onlar atlanır.
    gorulen = set()
    for ad, acik, depo, yol, _ in sorted(arsiv_oku(kok), key=lambda k: (k[2] in DERLEME, -k[4], k[2], k[3])):
        if acik and depo not in taranan and depo not in engel and (depo, yol) not in gorulen:
            gorulen.add((depo, yol))
            ekle(ad, acik, depo, yol)
    return list(kayitlar.values()), toplam


def yaz(ad, kayitlar):
    kayitlar.sort(key=lambda k: (k["n"].lower(), k.get("r", ""), k.get("p", "")))
    gecici = VERI / (ad + ".yeni")  # yarıda kesilirse eski katalog bozulmasın
    with lzma.open(gecici, "wb", preset=6) as g:
        for k in kayitlar:
            g.write((json.dumps(k, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8", "replace"))
    gecici.replace(VERI / ad)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    a.add_argument("--onbellek", required=True, type=Path)
    a.add_argument("--paketle", action="store_true", help="indirme yapma")
    a.add_argument("--sinir", type=int, help="yalnız ilk N depo (deneme; veri yazılmaz)")
    a.add_argument("--paralel", type=int, default=14)
    o = a.parse_args()
    kok = o.onbellek.resolve()
    for alt in ("mk", "sk"):
        (kok / alt).mkdir(parents=True, exist_ok=True)

    liste = kok / "depolar.json"
    if o.paketle and liste.exists():
        secili, hepsi = map(set, json.loads(liste.read_text()))
    else:
        secili, hepsi = depolari_topla()
        liste.write_text(json.dumps([sorted(secili), sorted(hepsi)]))
        arsiv_indir(kok, o.paralel)
    if (kok / "kesif.json").exists():  # market_kesfet.py çıktısı
        hepsi_market = set(json.loads((kok / "kesif.json").read_text())["depolar"])
    else:
        hepsi_market = set()
    engel, yildiz = engelliler(kok), {}
    for _, _, depo, _, y in arsiv_oku(kok):
        yildiz[depo] = max(y, yildiz.get(depo, 0))

    def calistir(ad, islev, depolar):
        with ThreadPoolExecutor(o.paralel) as h:
            print(ad, dict(collections.Counter(h.map(lambda d: islev(d, kok), sorted(depolar)[:o.sinir]))))

    if not o.paketle:
        calistir("manifest", manifest_indir, (hepsi | set(yildiz) | hepsi_market) - engel)
    kaynak = plugin_depolari(kok)
    if not o.paketle:
        calistir("skill", skill_indir, (hepsi | kaynak) - engel)

    try:
        cikti = subprocess.run(["claude", "plugin", "list", "--available", "--json"],
                               capture_output=True, text=True, check=True, timeout=120).stdout
        dizin = [p for p in json.loads(cikti)["available"]
                 if p["marketplaceName"] == "anthropic-plugin-directory"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as e:
        sys.exit(f"Anthropic plugin dizini okunamadı ({e}); eski katalog korunuyor.")

    pluginler, pt = plugin_paketle(kok, dizin, engel, yildiz)
    skiller, st = skill_paketle(kok, secili, engel, yildiz)
    ozet = dict(tarih=datetime.date.today().isoformat(),
                plugin=len(pluginler), plugin_ham=pt, skill=len(skiller), skill_ham=st,
                anthropic_dizini=len(dizin),
                market=len(list((kok / "mk").glob("*.json"))),
                skill_deposu=len({k["r"] for k in skiller}), engelli_depo=len(engel))
    print(json.dumps(ozet, ensure_ascii=False, indent=1))
    if o.sinir:
        return print("deneme: veri dosyaları yazılmadı")
    VERI.mkdir(exist_ok=True)
    yaz("pluginler.jsonl.xz", pluginler)
    yaz("skiller.jsonl.xz", skiller)
    (VERI / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()

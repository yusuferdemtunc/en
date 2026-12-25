#!/usr/bin/env python3
"""Tek dilli akademik yayın sitesi üreticisi (Türkçe veya İngilizce).

Aynı build.py ve data/publications.yaml iki depoda da birebir aynıdır.
Siteyi belirleyen tek dosya data/site.yaml içindeki `dil` (tr | en) alanıdır.

Kullanım:
    python build.py            # yalnızca "durum: yayinda" özetleri gösterir
    python build.py --taslak   # taslakları da TASLAK/DRAFT etiketiyle gösterir
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

import markdown
import yaml

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
TASLAK = "--taslak" in sys.argv
BUGUN = dt.date.today().isoformat()

SITE = yaml.safe_load((ROOT / "data/site.yaml").read_text(encoding="utf-8"))
DIL = SITE["dil"]
EN = DIL == "en"
PUBS = [p for p in yaml.safe_load((ROOT / "data/publications.yaml").read_text(encoding="utf-8"))
        if p.get("yayinda", True)]
K = SITE["kisi"]
ID = SITE["kimlikler"]
BASE = SITE["base_url"].rstrip("/")
KARSI = SITE["karsi_site_url"].rstrip("/")
ORCID_URL = f"https://orcid.org/{ID['orcid']}"


def k(alan):
    """Kişi alanının site dilindeki değeri (örn. kurum / kurum_en)."""
    return K.get(f"{alan}_en", K[alan]) if EN else K[alan]


# --------------------------------------------------------------- arayüz metni
UI = {
    "tr": dict(
        nav=("Seçilmiş", "Yayınlar", "Veri ve atıf"), dil_ad="English", karsi_dil="en",
        tur_cogul={"makale": "Makaleler", "kitap": "Kitaplar", "bolum": "Kitap Bölümleri", "bildiri": "Bildiriler"},
        tur_tekil={"makale": "Makale", "kitap": "Kitap", "bolum": "Kitap bölümü", "bildiri": "Bildiri"},
        secilmis="Seçilmiş Çalışmalar",
        secilmis_acik="Seçilmiş çalışmaların genişletilmiş özetleri; araştırma problemi, yöntem, bulgular ve sosyal politika önerileriyle birlikte sunulmaktadır.",
        yayinlar="Yayınlar", indir="Tam liste {bib} ve {csl} olarak indirilebilir.",
        ara="Yayınlarda ara (başlık, dergi, yıl)", alanlar="Araştırma alanları",
        anabilim="Anabilim Dalı", genis="Genişletilmiş özet", bulgular="Ana bulgular", ozet="Özet",
        oku="Genişletilmiş özeti oku", hazirlaniyor="Genişletilmiş özet hazırlanmaktadır.",
        ayrinti="Ayrıntı", doi_btn="Yayıncı sayfası (DOI)", anahtar="Anahtar kelimeler", atif="Atıf",
        kopyala="Kopyala", kopyalandi="Kopyalandı", md="Markdown sürümü", ana="Ana sayfa",
        taslak="TASLAK: yayımlanmadı, yalnızca önizleme",
        guncel="Son güncelleme: {t}. Bu metin yayımlanmış çalışmanın yazar tarafından hazırlanan özetidir. Atıf için aşağıdaki künye kullanılmalıdır.",
        yok="Bu çalışma için özet henüz eklenmemiştir. Tam metne DOI veya yayınevi üzerinden ulaşılabilir.",
        veri="Veri ve atıf", veri_llms="Site haritası ve seçilmiş çalışmalar.",
        veri_full="Tüm künyeler ve yayımlanmış genişletilmiş özetler tek dosyada.",
        veri_bib="Zotero, Mendeley ve EndNote için atıf verileri.",
        makine="Makine okunabilir erişim", guncelleme="Son güncelleme", site_haritasi="Site haritası",
        ss="ss.", sayi="sayı", icinde="İçinde", ozet_bildiri="özet bildiri", ed="Ed.",
        bulunamadi="Sayfa bulunamadı", don="Ana sayfaya dön", ozgun="Özgün başlık",
        llms_not="Atıf yaparken her çalışmanın kalıcı adresinde verilen künye ve DOI kullanılmalıdır. Genişletilmiş özetler yazar tarafından hazırlanmıştır ve yayımlanmış çalışmanın yerine geçmez.",
        llms_sec="Seçilmiş çalışmalar", llms_tum="Tüm yayınlar", llms_veri="Veri",
        llms_karsi="Sitenin İngilizce sürümü", iletisim="İletişim", tarih_ay={},
    ),
    "en": dict(
        nav=("Selected", "Publications", "Data & citation"), dil_ad="Türkçe", karsi_dil="tr",
        tur_cogul={"makale": "Journal Articles", "kitap": "Books", "bolum": "Book Chapters", "bildiri": "Conference Papers"},
        tur_tekil={"makale": "Journal article", "kitap": "Book", "bolum": "Book chapter", "bildiri": "Conference paper"},
        secilmis="Selected Works",
        secilmis_acik="Extended abstracts of selected works, covering the research problem, method, findings and policy implications.",
        yayinlar="Publications", indir="The full list can be downloaded as {bib} and {csl}.",
        ara="Search publications (title, journal, year)", alanlar="Research interests",
        anabilim="Chair", genis="Extended abstract", bulgular="Key findings", ozet="Abstract",
        oku="Read the extended abstract", hazirlaniyor="Extended abstract in preparation.",
        ayrinti="Details", doi_btn="Publisher page (DOI)", anahtar="Keywords", atif="Citation",
        kopyala="Copy", kopyalandi="Copied", md="Markdown version", ana="Home",
        taslak="DRAFT: not published, preview only",
        guncel="Last updated: {t}. This is an author-written summary of the published work. Please cite the published version below.",
        yok="No abstract has been added for this work yet. The full text is available via the DOI or the publisher.",
        veri="Data & citation", veri_llms="Site map and selected works.",
        veri_full="All references and published extended abstracts in one file.",
        veri_bib="Citation data for Zotero, Mendeley and EndNote.",
        makine="Machine-readable access", guncelleme="Last updated", site_haritasi="Sitemap",
        ss="pp.", sayi="no.", icinde="In", ozet_bildiri="abstract", ed="Ed.",
        bulunamadi="Page not found", don="Back to home", ozgun="Original title",
        llms_not="When citing, use the reference and DOI given at each work's permanent address. Extended abstracts are written by the author and do not replace the published work.",
        llms_sec="Selected works", llms_tum="All publications", llms_veri="Data",
        llms_karsi="Turkish version of this site", iletisim="Contact",
        tarih_ay={"Ocak": "January", "Şubat": "February", "Mart": "March", "Nisan": "April", "Mayıs": "May",
                  "Haziran": "June", "Temmuz": "July", "Ağustos": "August", "Eylül": "September",
                  "Ekim": "October", "Kasım": "November", "Aralık": "December"},
    ),
}[DIL]
TUR_SIRA = ["makale", "kitap", "bolum", "bildiri"]


# ----------------------------------------------------------------- yardımcılar
def e(s) -> str:
    return html.escape(str(s or ""), quote=True)


TR_MAP = str.maketrans("çğıöşüÇĞİÖŞÜâîûÂÎÛ", "cgiosuCGIOSUaiuAIU")


def slugify(s: str, n: int = 70) -> str:
    s = re.sub(r"['’]", "", s).translate(TR_MAP).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > n:
        s = s[:n].rsplit("-", 1)[0]
    return s


def b_tr(p):
    return p.get("baslik_tr", p["baslik"]) if p.get("dil") == "en" else p["baslik"]


def b_en(p):
    return p["baslik"] if p.get("dil") == "en" else p.get("baslik_en", p["baslik"])


def b_site(p):
    """Sitenin dilindeki başlık."""
    return b_en(p) if EN else b_tr(p)


def ceviri_mi(p) -> bool:
    """Gösterilen başlık özgün başlığın çevirisi mi?"""
    return (p.get("dil", "tr") == "tr") == EN


def anahtar(p):
    return p.get("anahtar_en" if EN else "anahtar") or []


def ad_soyad(yazar: str) -> tuple[str, str]:
    soyad, _, ad = yazar.partition(",")
    return soyad.strip(), ad.strip()


def kendi_mi(yazar: str) -> bool:
    return ad_soyad(yazar)[0] == K["ad"].split()[-1]


def yazar_goster(yazarlar, vurgula=True) -> str:
    out = []
    for y in yazarlar:
        s, a = ad_soyad(y)
        t = e(f"{a} {s}".strip())
        out.append(f"<strong>{t}</strong>" if vurgula and kendi_mi(y) else t)
    return ", ".join(out)


def sayfalar(p):
    sf = str(p.get("sayfa", ""))
    if "-" in sf:
        a, b = sf.split("-", 1)
        return a.strip(), b.strip()
    return sf, ""


def tarih(t: str) -> str:
    for a, b in UI["tarih_ay"].items():
        t = t.replace(a, b)
    return t


def mekan(p) -> str:
    if p["tur"] == "makale":
        s = f"<em>{e(p['dergi'])}</em>"
        if p.get("cilt"):
            s += f", {e(p['cilt'])}" + (f"({e(p['sayi'])})" if p.get("sayi") else "")
        elif p.get("sayi"):
            s += f", {UI['sayi']} {e(p['sayi'])}"
        if p.get("sayfa"):
            s += f", {e(p['sayfa'])}"
        return s
    if p["tur"] == "bolum":
        ed = yazar_goster(p.get("editorler", []), vurgula=False)
        return (f"{UI['icinde']} {ed} ({UI['ed']}), <em>{e(p['kitap'])}</em>"
                + (f" ({UI['ss']} {e(p['sayfa'])})" if p.get("sayfa") else "")
                + f". {e(p.get('yer', ''))}: {e(p.get('yayinci', ''))}")
    if p["tur"] == "kitap":
        return f"{e(p.get('yer', ''))}: {e(p.get('yayinci', ''))}"
    s = e(p["konferans"])
    if p.get("yer"):
        s += f", {e(p['yer'])}"
    if p.get("tarih"):
        s += f", {e(tarih(p['tarih']))}"
    if p.get("sayfa"):
        s += f", {UI['ss']} {e(p['sayfa'])}"
    if p.get("ozet_bildiri"):
        s += f" ({UI['ozet_bildiri']})"
    return s


def atif_metni(p) -> str:
    """APA 7 benzeri atıf. Özgün başlık korunur, İngilizce sitede çeviri köşeli parantezle eklenir."""
    yz = ", ".join(f"{s}, {a}" for s, a in map(ad_soyad, p["yazarlar"]))
    baslik = p["baslik"] + (f" [{b_en(p)}]" if EN and p.get("dil", "tr") == "tr" else "")
    t = f"{yz} ({p['yil']}). "
    if p["tur"] == "kitap":
        t += f"{baslik}. {p.get('yayinci', '')}."
    elif p["tur"] == "bolum":
        eds = ", ".join(f"{a} {s}" for s, a in map(ad_soyad, p.get("editorler", [])))
        t += f"{baslik}. {UI['icinde']} {eds} ({UI['ed']}), {p['kitap']} ({UI['ss']} {p.get('sayfa', '')}). {p.get('yayinci', '')}."
    elif p["tur"] == "makale":
        t += f"{baslik}. {p['dergi']}"
        if p.get("cilt"):
            t += f", {p['cilt']}"
        if p.get("sayi"):
            t += f"({p['sayi']})" if p.get("cilt") else f", ({p['sayi']})"
        if p.get("sayfa"):
            t += f", {p['sayfa']}"
        t += "."
    else:
        t += f"{baslik}. {p['konferans']}" + (f", {p['yer']}" if p.get("yer") else "") + "."
    if p.get("doi"):
        t += f" https://doi.org/{p['doi']}"
    return t


def url(p, base=None, slug=None):
    return f"{base or BASE}/yayinlar/{slug or p['slug']}/"


def bibtex(p) -> str:
    tip = {"makale": "article", "bolum": "incollection", "kitap": "book", "bildiri": "inproceedings"}[p["tur"]]
    alan = {
        "author": " and ".join(p["yazarlar"]), "title": "{" + p["baslik"] + "}",
        "year": str(p["yil"]), "journal": p.get("dergi"),
        "booktitle": p.get("kitap") or p.get("konferans"),
        "editor": " and ".join(p["editorler"]) if p.get("editorler") else None,
        "volume": p.get("cilt"), "number": p.get("sayi"),
        "pages": str(p["sayfa"]).replace("-", "--") if p.get("sayfa") else None,
        "publisher": p.get("yayinci"),
        "address": p.get("yer") if p["tur"] != "makale" else None,
        "doi": p.get("doi"), "url": url(p),
        "langid": {"tr": "turkish", "en": "english"}.get(p.get("dil", "tr")),
    }
    if EN and p.get("dil", "tr") == "tr":
        alan["titleaddon"] = "[" + b_en(p) + "]"
    satir = [f"  {a} = {{{v}}}" for a, v in alan.items() if v]
    return f"@{tip}{{{p['bibkey']},\n" + ",\n".join(satir) + "\n}"


def csl(p) -> dict:
    tip = {"makale": "article-journal", "bolum": "chapter", "kitap": "book", "bildiri": "paper-conference"}[p["tur"]]
    d = {"id": p["bibkey"], "type": tip, "title": p["baslik"],
         "author": [{"family": s, "given": a} for s, a in map(ad_soyad, p["yazarlar"])],
         "issued": {"date-parts": [[p["yil"]]]}, "URL": url(p), "language": p.get("dil", "tr")}
    for src, dst in [("dergi", "container-title"), ("kitap", "container-title"), ("konferans", "event-title"),
                     ("cilt", "volume"), ("sayi", "issue"), ("sayfa", "page"), ("yayinci", "publisher"),
                     ("yer", "publisher-place"), ("doi", "DOI")]:
        if p.get(src):
            d[dst] = str(p[src])
    if p.get("editorler"):
        d["editor"] = [{"family": s, "given": a} for s, a in map(ad_soyad, p["editorler"])]
    if ceviri_mi(p):
        d["title-short"] = b_site(p)
    if p.get("genis") and p["genis"].get("kisa_ozet"):
        d["abstract"] = p["genis"]["kisa_ozet"]
    return d


def kisi_jsonld(tam=False) -> dict:
    d = {"@type": "Person", "@id": f"{BASE}/#kisi", "name": K["ad"], "url": f"{BASE}/", "identifier": ORCID_URL}
    if tam:
        d.update({
            "honorificPrefix": K["unvan"], "jobTitle": k("unvan"), "email": f"mailto:{K['eposta']}",
            "description": k("tanitim"),
            "affiliation": {"@type": "CollegeOrUniversity", "name": k("kurum"), "department": k("birim")},
            "knowsAbout": k("arastirma_alanlari"),
            "sameAs": [ORCID_URL, ID["google_scholar"],
                       f"https://www.scopus.com/authid/detail.uri?authorId={ID['scopus']}",
                       f"https://www.webofscience.com/wos/author/record/{ID['wos_researcherid']}",
                       ID["avesis"], ID["yoksis"], ID["researchgate"], f"{KARSI}/"],
        })
    return d


def yayin_jsonld(p) -> dict:
    tip = {"makale": "ScholarlyArticle", "bolum": "Chapter", "kitap": "Book", "bildiri": "ScholarlyArticle"}[p["tur"]]
    yazarlar = []
    for y in p["yazarlar"]:
        s, a = ad_soyad(y)
        yazarlar.append(kisi_jsonld() if kendi_mi(y) else {"@type": "Person", "familyName": s, "givenName": a})
    d = {"@context": "https://schema.org", "@type": tip, "@id": url(p), "url": url(p),
         "name": p["baslik"], "headline": p["baslik"][:110], "author": yazarlar,
         "datePublished": str(p["yil"]), "inLanguage": p.get("dil", "tr"),
         "sameAs": url(p, KARSI, p["karsi_slug"])}
    if ceviri_mi(p):
        d["alternativeHeadline"] = b_site(p)
    if p.get("doi"):
        d["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI", "value": p["doi"]}
        d["sameAs"] = [f"https://doi.org/{p['doi']}", url(p, KARSI, p["karsi_slug"])]
    if anahtar(p):
        d["keywords"] = anahtar(p)
    g = p.get("genis")
    if g and g.get("kisa_ozet"):
        d["abstract"] = g["kisa_ozet"]
    if g and g.get("ana_bulgular"):
        d["description"] = " ".join(g["ana_bulgular"])
    if p.get("sayfa"):
        a, b = sayfalar(p)
        d["pageStart"] = a
        if b:
            d["pageEnd"] = b
    if p.get("yayinci"):
        d["publisher"] = {"@type": "Organization", "name": p["yayinci"]}
    if p["tur"] == "makale":
        per = {"@type": "Periodical", "name": p["dergi"]}
        if p.get("cilt"):
            per = {"@type": "PublicationVolume", "volumeNumber": p["cilt"], "isPartOf": per}
        if p.get("sayi"):
            per = {"@type": "PublicationIssue", "issueNumber": p["sayi"], "isPartOf": per}
        d["isPartOf"] = per
    elif p["tur"] == "bolum":
        d["isPartOf"] = {"@type": "Book", "name": p["kitap"]}
    elif p["tur"] == "bildiri":
        d["isPartOf"] = {"@type": "Event", "name": p["konferans"], "location": p.get("yer", "")}
    return d


def scholar_meta(p) -> str:
    """Highwire Press etiketleri. Yalnızca yayımlanmış bir özet varsa üretilir, çünkü
    Google Scholar özetsiz ve yalnızca künye içeren sayfaları dizinden çıkarabilmektedir."""
    g = p.get("genis")
    if not (g and g["yayinda"]):
        return ""
    m = [("citation_title", p["baslik"])] + [("citation_author", y) for y in p["yazarlar"]]
    m.append(("citation_publication_date", str(p["yil"])))
    if p["tur"] == "makale":
        m.append(("citation_journal_title", p["dergi"]))
    elif p["tur"] == "bildiri":
        m.append(("citation_conference_title", p["konferans"]))
    elif p["tur"] == "bolum":
        m.append(("citation_inbook_title", p["kitap"]))
    for src, dst in [("cilt", "citation_volume"), ("sayi", "citation_issue"),
                     ("yayinci", "citation_publisher"), ("doi", "citation_doi")]:
        if p.get(src):
            m.append((dst, str(p[src])))
    if p.get("sayfa"):
        a, b = sayfalar(p)
        m.append(("citation_firstpage", a))
        if b:
            m.append(("citation_lastpage", b))
    m.append(("citation_language", p.get("dil", "tr")))
    if anahtar(p):
        m.append(("citation_keywords", "; ".join(anahtar(p))))
    if p.get("pdf"):
        m.append(("citation_pdf_url", f"{BASE}/{p['pdf']}"))
    m.append(("citation_abstract_html_url", url(p)))
    return "\n".join(f'<meta name="{a}" content="{e(v)}">' for a, v in m)


def jsonld_tag(d) -> str:
    return ('<script type="application/ld+json">'
            + json.dumps(d, ensure_ascii=False, indent=1).replace("</", "<\\/") + "</script>")


# ------------------------------------------------------------- veri hazırlığı
def ozet_oku(f: Path):
    if not f.exists():
        return None
    _, fm, govde = f.read_text(encoding="utf-8").split("---", 2)
    meta = yaml.safe_load(fm) or {}
    meta["yayinda"] = meta.get("durum") == "yayinda"
    if not (meta["yayinda"] or TASLAK):
        return None
    meta["govde_md"] = govde.strip()
    meta["govde_html"] = markdown.markdown(govde, extensions=["extra", "sane_lists"])
    return meta


for p in PUBS:
    p["slug"] = slugify(b_site(p))
    p["karsi_slug"] = slugify(b_tr(p) if EN else b_en(p))
    ilk = slugify(ad_soyad(p["yazarlar"][0])[0]).replace("-", "")
    p["bibkey"] = f"{ilk}{p['yil']}{slugify(p['baslik']).split('-')[0]}"
    p["genis"] = ozet_oku(ROOT / "content/ozetler" / f"{p['slug']}.md")

_say = {}
for p in PUBS:
    _say[p["slug"]] = _say.get(p["slug"], 0) + 1
assert all(v == 1 for v in _say.values()), f"Yinelenen slug: {[s for s, v in _say.items() if v > 1]}"

PUBS.sort(key=lambda p: (-p["yil"], TUR_SIRA.index(p["tur"]), b_site(p)))
ONE_CIKAN = [p for p in PUBS if p.get("one_cikan")]


# ------------------------------------------------------------------ şablonlar
def kok(yol: str) -> str:
    d = yol.strip("/").count("/") + (1 if yol.strip("/") else 0)
    return "../" * d


def sayfa(baslik, govde, aciklama, yol, ek_head="", karsi_yol="/") -> str:
    r = kok(yol)
    karsi = f"{KARSI}{karsi_yol}"
    n = UI["nav"]
    return f"""<!DOCTYPE html>
<html lang="{DIL}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(baslik)}</title>
<meta name="google-site-verification" content="yqfwXk6qcrNv792liUOY_SGHLFbCR74im_Hx4tNI2aA">
<meta name="description" content="{e(aciklama)}">
<link rel="canonical" href="{BASE}{yol}">
<link rel="alternate" hreflang="{DIL}" href="{BASE}{yol}">
<link rel="alternate" hreflang="{UI['karsi_dil']}" href="{karsi}">
<link rel="alternate" type="text/markdown" href="{BASE}{yol}index.md">
<link rel="describedby" type="text/markdown" href="{BASE}/llms.txt">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(baslik)}">
<meta property="og:description" content="{e(aciklama)}">
<meta property="og:url" content="{BASE}{yol}">
<meta property="og:locale" content="{'en_GB' if EN else 'tr_TR'}">
<link rel="stylesheet" href="{r}assets/style.css">
{ek_head}
</head>
<body>
<header class="ust"><div class="kap">
  <a class="logo" href="{r or './'}">{e(K['ad'])}</a>
  <nav><a href="{r}#secilmis">{n[0]}</a><a href="{r}#yayinlar">{n[1]}</a><a href="{r}#veri">{n[2]}</a><a class="dil" href="{karsi}" hreflang="{UI['karsi_dil']}" lang="{UI['karsi_dil']}">{UI['dil_ad']}</a></nav>
</div></header>
<main id="icerik" class="kap">
{govde}
</main>
<footer class="alt"><div class="kap">
<p>{e(k('unvan') if EN else K['unvan'])} {e(K['ad'])} · {e(k('kurum'))} · {e(K['eposta'])}</p>
<p class="kucuk">{UI['makine']}: <a href="{r}llms.txt">llms.txt</a> · <a href="{r}llms-full.txt">llms-full.txt</a> · <a href="{r}yayinlar.bib">BibTeX</a> · <a href="{r}yayinlar.json">CSL-JSON</a> · <a href="{r}sitemap.xml">{UI['site_haritasi']}</a> · {UI['guncelleme']} {BUGUN}</p>
</div></footer>
<script>
document.querySelectorAll('[data-kopyala]').forEach(function(b){{b.addEventListener('click',function(){{
 var t=document.getElementById(b.dataset.kopyala).innerText;navigator.clipboard.writeText(t).then(function(){{b.textContent='{UI['kopyalandi']}';setTimeout(function(){{b.textContent='{UI['kopyala']}'}},1500)}})}})}});
var q=document.getElementById('ara');if(q){{q.hidden=false;q.addEventListener('input',function(){{var v=q.value.toLocaleLowerCase('{DIL}');
 document.querySelectorAll('.yayin').forEach(function(li){{li.style.display=li.innerText.toLocaleLowerCase('{DIL}').indexOf(v)>-1?'':'none'}})}})}}
</script>
</body>
</html>
"""


def ozgun_baslik(p) -> str:
    if not ceviri_mi(p):
        return ""
    return f'<div class="ab">{UI["ozgun"]}: <span lang="{p.get("dil", "tr")}">{e(p["baslik"])}</span></div>'


def yayin_satiri(p) -> str:
    rozet = "".join(f'<span class="rozet">{e(i)}</span>' for i in p.get("indeks", []))
    if p.get("genis"):
        rozet += f'<span class="rozet vurgu">{UI["genis"] if p["genis"]["govde_md"].strip() else UI["ozet"]}</span>'
    bag = [f'<a href="yayinlar/{p["slug"]}/">{UI["ayrinti"]}</a>']
    if p.get("doi"):
        bag.append(f'<a href="https://doi.org/{e(p["doi"])}">DOI</a>')
    return f"""<li class="yayin">
<a class="yb" href="yayinlar/{p['slug']}/">{e(b_site(p))}</a>
{ozgun_baslik(p)}
<div class="yz">{yazar_goster(p['yazarlar'])} ({p['yil']})</div>
<div class="mk">{mekan(p)}</div>
<div class="bg">{rozet} {' · '.join(bag)}</div>
</li>"""


def ana_sayfa() -> str:
    kim = [("ORCID", ORCID_URL), ("Google Scholar", ID["google_scholar"]),
           ("Scopus", f"https://www.scopus.com/authid/detail.uri?authorId={ID['scopus']}"),
           ("Web of Science", f"https://www.webofscience.com/wos/author/record/{ID['wos_researcherid']}"),
           ("AVESİS", ID["avesis"]), ("YÖK Akademik", ID["yoksis"]), ("ResearchGate", ID["researchgate"])]
    kim_h = " ".join(f'<a class="kb" href="{e(u)}" rel="me">{e(a)}</a>' for a, u in kim)
    alanlar = "".join(f"<li>{e(a)}</li>" for a in k("arastirma_alanlari"))
    kartlar = []
    for p in ONE_CIKAN:
        g = p.get("genis")
        if g:
            bul = "<ul>" + "".join(f"<li>{e(b)}</li>" for b in g.get("ana_bulgular", [])[:2]) + "</ul>"
            if not g["yayinda"]:
                bul = f'<span class="taslak">{UI["taslak"].split(":")[0]}</span>' + bul
        else:
            bul = f'<p class="soluk">{UI["hazirlaniyor"]}</p>'
        kartlar.append(f"""<article class="kart">
<div class="tur">{UI['tur_tekil'][p['tur']]} · {p['yil']}</div>
<h3><a href="yayinlar/{p['slug']}/">{e(b_site(p))}</a></h3>
<div class="mk">{mekan(p)}</div>
{bul}
<a class="dev" href="yayinlar/{p['slug']}/">{UI['oku']}</a>
</article>""")
    gruplar, sayac = [], []
    for t in TUR_SIRA:
        ps = [p for p in PUBS if p["tur"] == t]
        if ps:
            ad = UI['tur_cogul'][t] if EN and len(ps) > 1 else UI['tur_tekil'][t]
            sayac.append(f"{len(ps)} {ad.lower()}")
            gruplar.append(f'<h3 id="{t}">{UI["tur_cogul"][t]} <span class="soluk">({len(ps)})</span></h3>'
                           f'<ol class="liste">{"".join(yayin_satiri(p) for p in ps)}</ol>')
    indir = UI["indir"].format(bib='<a href="yayinlar.bib">BibTeX</a>', csl='<a href="yayinlar.json">CSL-JSON</a>')
    govde = f"""
<section class="profil">
  <div>
    <p class="unvan">{e(k('unvan'))}</p>
    <h1>{e(K['ad'])}</h1>
    <p class="kurum">{e(k('kurum'))}<br>{e(k('birim'))}<br>{e(k('anabilim_dali'))} {UI['anabilim'] if not EN else ''}</p>
    <p class="tanitim">{e(k('tanitim'))}</p>
    <p class="kimlik">{kim_h}</p>
  </div>
  <aside><h2>{UI['alanlar']}</h2><ul class="etiket">{alanlar}</ul></aside>
</section>
<section id="secilmis">
  <h2>{UI['secilmis']}</h2>
  <p class="soluk">{UI['secilmis_acik']}</p>
  <div class="kartlar">{''.join(kartlar)}</div>
</section>
<section id="yayinlar">
  <h2>{UI['yayinlar']}</h2>
  <p class="soluk">{' · '.join(sayac)}. {indir}</p>
  <input id="ara" type="search" placeholder="{UI['ara']}" hidden>
  {''.join(gruplar)}
</section>
<section id="veri" class="veri">
  <h2>{UI['veri']}</h2>
  <ol>
    <li><a href="llms.txt">llms.txt</a>: {UI['veri_llms']}</li>
    <li><a href="llms-full.txt">llms-full.txt</a>: {UI['veri_full']}</li>
    <li><a href="yayinlar.bib">yayinlar.bib</a> · <a href="yayinlar.json">yayinlar.json</a>: {UI['veri_bib']}</li>
  </ol>
</section>"""
    ek = jsonld_tag({"@context": "https://schema.org", "@type": "ProfilePage", "inLanguage": DIL,
                     "dateModified": BUGUN, "mainEntity": kisi_jsonld(tam=True)})
    return sayfa(f"{k('unvan')} {K['ad']} | {k('kurum')}", govde, k("tanitim")[:160], "/", ek, "/")


def yayin_sayfasi(p) -> str:
    g = p.get("genis")
    if g:
        tas = "" if g["yayinda"] else f'<span class="taslak">{UI["taslak"]}</span>'
        bul = "".join(f"<li>{e(b)}</li>" for b in g.get("ana_bulgular", []))
        kisa = f'<h2>{UI["ozet"]}</h2><p>{e(g["kisa_ozet"])}</p>' if g.get("kisa_ozet") else ""
        # Yalnız kısa özeti olan yayınlarda bulgular ve genişletilmiş özet bölümleri basılmaz.
        bul_b = f'<h2>{UI["bulgular"]}</h2><ul class="bulgu">{bul}</ul>' if bul else ""
        gen_b = f'<h2>{UI["genis"]}</h2><div class="metin">{g["govde_html"]}</div>' if g["govde_md"].strip() else ""
        icerik = f"""<section class="genis">{tas}
{bul_b}
{kisa}
{gen_b}
<p class="soluk kucuk">{UI['guncel'].format(t=e(g.get('guncelleme', '')))}</p>
</section>"""
    else:
        icerik = f'<p class="soluk">{UI["yok"]}</p>'
    bag = f'<a class="dug" href="https://doi.org/{e(p["doi"])}">{UI["doi_btn"]}</a>' if p.get("doi") else ""
    kel = (f"<p class='kucuk'><strong>{UI['anahtar']}:</strong> {e(', '.join(anahtar(p)))}</p>"
           if anahtar(p) else "")
    rozet = "".join(f'<span class="rozet">{e(i)}</span>' for i in p.get("indeks", []))
    govde = f"""
<div class="iz kucuk"><a href="../../">{UI['ana']}</a> › <a href="../../#{p['tur']}">{UI['tur_cogul'][p['tur']]}</a></div>
<article class="yayin-sayfa">
<p class="tur">{UI['tur_tekil'][p['tur']]} · {p['yil']} {rozet}</p>
<h1>{e(b_site(p))}</h1>
{ozgun_baslik(p)}
<p class="yz buyuk">{yazar_goster(p['yazarlar'])}</p>
<p class="mk">{mekan(p)}</p>
<p>{bag}</p>
{kel}
{icerik}
<section class="atif"><h2>{UI['atif']}</h2>
<pre id="apa">{e(atif_metni(p))}</pre><button data-kopyala="apa">{UI['kopyala']}</button>
<details><summary>BibTeX</summary><pre id="bib">{e(bibtex(p))}</pre><button data-kopyala="bib">{UI['kopyala']}</button></details>
<p class="kucuk">{UI['md']}: <a href="index.md">index.md</a></p>
</section>
</article>"""
    acik = (g["ana_bulgular"][0] if g and g.get("ana_bulgular") else "") or atif_metni(p)
    ek = scholar_meta(p) + "\n" + jsonld_tag(yayin_jsonld(p))
    return sayfa(f"{b_site(p)} | {K['ad']}", govde, acik[:160], f"/yayinlar/{p['slug']}/", ek,
                 f"/yayinlar/{p['karsi_slug']}/")


# ------------------------------------------------------- Markdown ve llms.txt
def yayin_md(p) -> str:
    s = [f"# {b_site(p)}", ""]
    if ceviri_mi(p):
        s += [f"{UI['ozgun']}: {p['baslik']}", ""]
    s += [f"- {UI['tur_tekil'][p['tur']]}, {p['yil']}",
          f"- {'; '.join(p['yazarlar'])}",
          f"- {re.sub('<[^>]+>', '', mekan(p))}"]
    if p.get("doi"):
        s.append(f"- DOI: https://doi.org/{p['doi']}")
    if p.get("indeks"):
        s.append(f"- Index: {', '.join(p['indeks'])}")
    if anahtar(p):
        s.append(f"- {UI['anahtar']}: {', '.join(anahtar(p))}")
    s.append(f"- URL: {url(p)}")
    s += ["", f"## {UI['atif']}", "", atif_metni(p), ""]
    g = p.get("genis")
    if g:
        if not g["yayinda"]:
            s += [f"> {UI['taslak']}", ""]
        if g.get("ana_bulgular"):
            s += [f"## {UI['bulgular']}", ""] + [f"- {b}" for b in g["ana_bulgular"]] + [""]
        if g.get("kisa_ozet"):
            s += [f"## {UI['ozet']}", "", g["kisa_ozet"], ""]
        if g["govde_md"].strip():
            s += [f"## {UI['genis']}", "", g["govde_md"], ""]
    return "\n".join(s)


def llms_txt() -> str:
    s = [f"# {K['ad']}", "", f"> {k('unvan')}, {k('kurum')}, {k('birim')}. {k('tanitim')}", "",
         f"ORCID: {ORCID_URL}", f"Google Scholar: {ID['google_scholar']}",
         f"{UI['iletisim']}: {K['eposta']}", f"{UI['llms_karsi']}: {KARSI}/", "", UI["llms_not"], "",
         f"## {UI['llms_sec']}", ""]
    for p in ONE_CIKAN:
        g = p.get("genis")
        not_ = g["ana_bulgular"][0] if g and g["yayinda"] and g.get("ana_bulgular") else atif_metni(p)
        s.append(f"- [{b_site(p)}]({url(p)}index.md): {not_}")
    s += ["", f"## {UI['llms_tum']}", ""]
    for t in TUR_SIRA:
        for p in [x for x in PUBS if x["tur"] == t]:
            s.append(f"- [{b_site(p)}]({url(p)}index.md): {UI['tur_tekil'][t]}, {p['yil']}"
                     + (f", DOI {p['doi']}" if p.get("doi") else ""))
    s += ["", f"## {UI['llms_veri']}", "", f"- [BibTeX]({BASE}/yayinlar.bib)", f"- [CSL-JSON]({BASE}/yayinlar.json)",
          "", "## Optional", "", f"- [llms-full.txt]({BASE}/llms-full.txt)", f"- [AVESİS]({ID['avesis']})", ""]
    return "\n".join(s)


# ---------------------------------------------------------------------- CSS
CSS = """
:root{--zemin:#fbfaf7;--yazi:#1d1d1f;--soluk:#5f6368;--cizgi:#e3e0d8;--vurgu:#7a1f2b;--kart:#fff;--rozet:#efece4}
@media (prefers-color-scheme:dark){:root{--zemin:#15161a;--yazi:#e9e7e2;--soluk:#a3a6ad;--cizgi:#2c2e35;--vurgu:#e58b97;--kart:#1c1e23;--rozet:#2a2c33}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--zemin);color:var(--yazi);font:17px/1.65 "Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif}
.kap{max-width:980px;margin:0 auto;padding:0 22px}
a{color:var(--vurgu);text-underline-offset:3px}
h1,h2,h3,.logo,nav,.tur,.rozet,.kb,button,.dug,.dev,input{font-family:-apple-system,"Segoe UI",Inter,Roboto,sans-serif}
h1{font-size:2.3rem;line-height:1.15;margin:.2em 0 .3em;letter-spacing:-.01em}
h2{font-size:1.35rem;margin:2.2em 0 .5em;padding-bottom:.3em;border-bottom:1px solid var(--cizgi)}
h3{font-size:1.05rem;margin:1.6em 0 .4em}
.ust{border-bottom:1px solid var(--cizgi);background:var(--zemin);position:sticky;top:0;z-index:5}
.ust .kap{display:flex;justify-content:space-between;align-items:center;min-height:56px;gap:12px;flex-wrap:wrap}
.logo{font-weight:650;color:var(--yazi);text-decoration:none}
nav a{margin-left:18px;color:var(--soluk);text-decoration:none;font-size:.92rem}nav a:hover{color:var(--vurgu)}
nav a.dil{border:1px solid var(--cizgi);padding:3px 10px;border-radius:99px;color:var(--yazi)}
.profil{display:grid;grid-template-columns:2fr 1fr;gap:40px;padding:48px 0 8px}
@media (max-width:760px){.profil{grid-template-columns:1fr;gap:8px}h1{font-size:1.9rem}nav a{margin-left:12px}}
.profil aside h2{margin-top:2.6em;font-size:1rem}
.unvan{color:var(--vurgu);font-family:sans-serif;font-size:.85rem;letter-spacing:.06em;text-transform:uppercase;margin:0}
.kurum{color:var(--soluk);margin:0 0 1em}
.kimlik{display:flex;flex-wrap:wrap;gap:8px}
.kb{font-size:.82rem;border:1px solid var(--cizgi);padding:4px 10px;border-radius:99px;text-decoration:none;color:var(--yazi);background:var(--kart)}
.etiket{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:6px}
.etiket li{background:var(--rozet);padding:2px 10px;border-radius:6px;font-size:.88rem}
.soluk{color:var(--soluk)}.kucuk{font-size:.85rem}.buyuk{font-size:1.1rem}
.kartlar{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px;margin-top:14px}
.kart{background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;padding:20px;display:flex;flex-direction:column}
.kart h3{margin:.3em 0;font-size:1.08rem;line-height:1.35}.kart h3 a{color:var(--yazi);text-decoration:none}
.kart ul{padding-left:18px;font-size:.93rem}.kart .dev{margin-top:auto;font-size:.88rem;font-weight:600}
.tur{font-size:.78rem;color:var(--soluk);text-transform:uppercase;letter-spacing:.05em}
.mk{color:var(--soluk);font-size:.93rem}
.ab{color:var(--soluk);font-size:.9rem;margin:.1em 0 .3em}.ab span{font-style:italic}
.liste{list-style:none;padding:0;margin:0}
.yayin{padding:14px 0;border-bottom:1px solid var(--cizgi)}
.yb{font-weight:600;color:var(--yazi);text-decoration:none;font-size:1.02rem}.yb:hover{color:var(--vurgu)}
.yz{font-size:.95rem}.bg{font-size:.85rem;margin-top:4px}
.rozet{display:inline-block;background:var(--rozet);font-size:.72rem;padding:1px 7px;border-radius:5px;margin-right:4px;vertical-align:1px}
.rozet.vurgu{background:var(--vurgu);color:#fff}
.taslak{align-self:flex-start;display:inline-block;background:#c47f00;color:#fff;font:600 .72rem sans-serif;padding:2px 8px;border-radius:5px;margin:10px 0 6px}
#ara{width:100%;padding:10px 14px;border:1px solid var(--cizgi);border-radius:10px;background:var(--kart);color:var(--yazi);font-size:.95rem;margin:6px 0 4px}
.yayin-sayfa{max-width:740px;padding:24px 0 40px}.iz{margin-top:24px}
.bulgu li{margin:.4em 0}.metin h2{border:0;font-size:1.1rem;margin-top:1.6em}
.genis{background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;padding:6px 24px 14px;margin-top:22px}
.dug{display:inline-block;border:1px solid var(--vurgu);padding:6px 14px;border-radius:8px;text-decoration:none;font-size:.9rem}
pre{white-space:pre-wrap;background:var(--kart);border:1px solid var(--cizgi);border-radius:8px;padding:12px;font-size:.82rem;line-height:1.5}
button{font-size:.8rem;border:1px solid var(--cizgi);background:var(--kart);color:var(--yazi);border-radius:6px;padding:4px 10px;cursor:pointer}
details{margin-top:12px}summary{cursor:pointer;font-family:sans-serif;font-size:.9rem}
.veri ol{padding-left:20px}
.alt{border-top:1px solid var(--cizgi);margin-top:60px;padding:22px 0;color:var(--soluk);font-size:.9rem}
"""


# ---------------------------------------------------------------------- yaz
def yaz(yol: str, icerik: str):
    f = OUT / yol
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(icerik, encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    yaz("assets/style.css", CSS.strip())
    if (ROOT / "assets").exists():
        for f in (ROOT / "assets").rglob("*"):
            if f.is_file():
                h = OUT / "assets" / f.relative_to(ROOT / "assets")
                h.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, h)
    yaz("index.html", ana_sayfa())
    yaz("index.md", llms_txt())
    for p in PUBS:
        yaz(f"yayinlar/{p['slug']}/index.html", yayin_sayfasi(p))
        yaz(f"yayinlar/{p['slug']}/index.md", yayin_md(p))
    yaz("llms.txt", llms_txt())
    yaz("llms-full.txt", "\n".join([llms_txt(), "\n---\n"] + [yayin_md(p) + "\n---\n" for p in PUBS]))
    yaz("yayinlar.bib", "\n\n".join(bibtex(p) for p in PUBS) + "\n")
    yaz("yayinlar.json", json.dumps([csl(p) for p in PUBS], ensure_ascii=False, indent=1))
    kok = BASE.removesuffix("/en")
    # Tarayıcılar yalnızca kök adresteki robots.txt dosyasını okur, bu nedenle iki harita da yazılır.
    yaz("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {kok}/sitemap.xml\nSitemap: {kok}/en/sitemap.xml\n")
    sm = "".join(f"<url><loc>{BASE}{u}</loc><lastmod>{BUGUN}</lastmod></url>"
                 for u in ["/"] + [f"/yayinlar/{p['slug']}/" for p in PUBS])
    yaz("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    yaz("404.html", sayfa(UI["bulunamadi"], f'<h1>{UI["bulunamadi"]}</h1><p><a href="{BASE}/">{UI["don"]}</a></p>',
                          UI["bulunamadi"], "/"))
    yaz(".nojekyll", "")
    n = sum(1 for p in PUBS if p.get("genis"))
    print(f"[{DIL}] {len(PUBS)} yayın, {n} özet{' (taslaklar dahil)' if TASLAK else ''} -> {OUT}")


if __name__ == "__main__":
    main()

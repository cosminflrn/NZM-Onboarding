"""CLI.

  python -m nzm scrape https://magazin.ro [--discount COD] [--sender-email x@y.ro] [--sender-name "Brand"]
  python -m nzm regen docs/clients/magazin-ro/brand.json
  python -m nzm regen-all
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import sys
import time
from .design import logo_text_color
from urllib.parse import urlparse

from . import emails as E
from .i18n import lang_of
from . import generate as G
from .scrape import Scraper

ROOT = G.ROOT
CLIENTS = os.path.join(ROOT, "docs", "clients")


OUT_RE = re.compile(r"-(formular|automatizare|newsletter)-[a-z-]+\.json$")


def output_files(folder):
    return sorted(p for p in glob.glob(os.path.join(folder, "*.json")) if OUT_RE.search(os.path.basename(p)))


def write_report(brand, out_dir, files):
    L, ct = brand["links"], brand["contact"]
    lines = [f"# {brand['name']} ({brand['domain']})", "",
             f"Generat: {brand.get('generated_at', '')}  ·  Platformă: {brand.get('platform')}", "",
             "## Ce am găsit", "",
             f"- **Logo:** {(brand.get('logo') or {}).get('url') or '— (placeholder)'}",
             f"- **Banner:** {(brand.get('banner') or {}).get('url') or '— (doar blocul colorat)'}",
             f"- **Culori:** accent `{brand['colors']['accent']}` · închis `{brand['colors']['dark']}` · deschis `{brand['colors']['light']}`",
             f"- **Telefon:** {ct.get('phone') or '—'}",
             f"- **Email:** {ct.get('email') or '—'}",
             f"- **Social:** {', '.join(f'[{k}]({v})' for k, v in brand['socials'].items()) or '—'}",
             f"- **Meniu:** {', '.join(f'[{m['label']}]({m['url']})' for m in L.get('menu') or []) or '—'}",
             f"- **Coș:** {L.get('cart')} · **Termeni:** {L.get('terms') or '—'} · **Confidențialitate:** {L.get('privacy') or '—'}",
             f"- **Produse:** " + (", ".join(f"[{p['name']}]({p['url']})" for p in brand.get("products") or []) or "— (placeholder)"),
             f"- **Tip site:** {E.site_type(brand)} (detectat: {brand.get('site_type') or '—'}) · **Formular:** {E.form_type(brand)}",
             f"- **Descriere site:** {brand.get('description') or '—'}",
             f"- **Cod discount:** {brand['options'].get('discount_code') or '— (emailurile nu au discount)'}",
             f"- **Expeditor automatizare:** {brand['options'].get('sender_name')} <{brand['options'].get('sender_email') or 'neschimbat'}>",
             "", "## De verificat", ""]
    lines += [f"- {w}" for w in brand.get("warnings") or []] or ["- nimic special"]
    lines += ["", "## Fișiere", ""] + [f"- `{f}`" for f in files]
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def drop_local_pictures(brand, out_dir):
    """Nothing is hosted on our side: the emails load every picture from the client's site (through weserv),
    so the copies made while reading the site are deleted and brand.json points at the originals."""
    ours = lambda u: isinstance(u, str) and (".github.io/" in u or u.startswith("assets/"))
    orig = lambda d, k="source_url": d.get(k) if str(d.get(k, "")).startswith("http") else None
    logo, ban = brand.get("logo") or {}, brand.get("banner") or {}
    if ours(logo.get("url")) and orig(logo):
        logo["url"] = logo["source_url"]
    if ours(ban.get("url")) and orig(ban):
        ban["url"] = ban["source_url"]
    for p in brand.get("products") or []:
        if ours(p.get("image")) and orig(p, "source_image"):
            p["image"] = p["source_image"]
    shutil.rmtree(os.path.join(out_dir, "assets"), ignore_errors=True)


def finish(brand, out_dir):
    from .i18n import lang_of, tr
    brand["texts_default"] = tr(E.default_texts(brand, E.site_type(brand) == "ecommerce"), lang_of(brand))
    brand.setdefault("texts", {})
    files = G.generate(brand, out_dir)
    drop_local_pictures(brand, out_dir)
    with open(os.path.join(out_dir, "brand.json"), "w", encoding="utf-8") as f:
        json.dump(brand, f, ensure_ascii=False, indent=2)
    write_report(brand, out_dir, files)
    clear_failure(brand["slug"])
    update_index()
    return files


FAILED = os.path.join(CLIENTS, "failed.json")


def failed_list():
    try:
        with open(FAILED, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def record_failure(url, msg):
    """A failed attempt is a change too: the client goes to the top of the list and keeps the error until it works."""
    dom = re.sub(r"[^a-z0-9]+", "-", urlparse(url if "//" in url else "https://" + url).netloc.lower().removeprefix("www.")).strip("-")
    if not dom or not os.path.isfile(os.path.join(CLIENTS, dom, "brand.json")):
        return
    f = failed_list()
    f[dom] = {"at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "error": msg}
    with open(FAILED, "w", encoding="utf-8") as fh:
        json.dump(f, fh, ensure_ascii=False, indent=1)
    update_index()


def clear_failure(slug):
    f = failed_list()
    if f.pop(slug, None) is not None:
        with open(FAILED, "w", encoding="utf-8") as fh:
            json.dump(f, fh, ensure_ascii=False, indent=1)


def update_index():
    items = []
    failed = failed_list()
    for bj in sorted(glob.glob(os.path.join(CLIENTS, "*", "brand.json"))):
        with open(bj, encoding="utf-8") as f:
            b = json.load(f)
        folder = os.path.dirname(bj)
        items.append({
            "slug": b["slug"], "name": b["name"], "domain": b["domain"], "url": b["url"],
            "generated_at": b.get("generated_at"), "logo": b["logo_shown"] if "logo_shown" in b else (b.get("logo") or {}).get("url"),
            "logo_color": logo_text_color(b),
            "colors": {k: b["colors"][k] for k in ("accent", "dark", "light")},
            "warnings": b.get("warnings", []),
            "products": len([p for p in b.get("products") or []]),
            "site_type": E.site_type(b), "form_type": E.form_type(b),
            "lang": lang_of(b),
            "newsletter_subject": E.newsletter_subject(b),
            "brand_source": (b.get("options") or {}).get("brand_source") or "nzm",
            "files": sorted(os.path.basename(p) for p in output_files(folder)
                            if not p.endswith("brand.json")),
        })
        if b["slug"] in failed:
            items[-1]["failed"] = failed[b["slug"]]
    # last change first: a generation, or a failed attempt
    items.sort(key=lambda x: max(x.get("generated_at") or "", (x.get("failed") or {}).get("at") or ""), reverse=True)
    with open(os.path.join(CLIENTS, "index.json"), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)


def cmd_scrape(a):
    tmp = os.path.join(CLIENTS, "_tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    public_root = (a.public_base or os.environ.get("NZM_PUBLIC_BASE", "")).rstrip("/")
    # slug is only known after redirects, so scrape into _tmp then move
    fetcher = None
    if a.bundle:
        from .net import Fetcher
        with open(a.bundle, encoding="utf-8") as f:
            cap = json.load(f)
        if "data" in cap:  # encrypted in the browser; the one-time key never lands in the repo or the logs
            cap = decrypt_bundle(cap)
        fetcher = Fetcher(bundle=cap.get("items") or {})
        print(f"pagini preluate din browser: {len(fetcher.bundle)}")
    hints, bf = None, None
    if getattr(a, "brandfetch", None):
        from . import brandfetch as BF
        try:
            bf = BF.load(a.brandfetch)
            hints = BF.hints(bf)
            print(f"brand din brand fetch NewsMAN: {hints.get('name')} · logo {len(hints['logos'])} · accent {hints.get('accent')}")
        except Exception as err:   # no usable answer: the brand is read from the site alone
            bf, hints = None, None
            print("brand fetch fără rezultat, brandul se ia doar din site:", err)
    probe = Scraper(a.url, tmp, "", fetcher=fetcher, hints=hints)
    try:
        brand = probe.run()
    except RuntimeError as err:
        if not hints:
            raise
        # an earlier generation (often made with Import manual) is worth more than a brand-only one: keep it
        dom = re.sub(r"[^a-z0-9]+", "-", urlparse(probe.start_url).netloc.lower().removeprefix("www.")).strip("-")
        if os.path.isfile(os.path.join(CLIENTS, dom, "brand.json")):
            raise RuntimeError("Site-ul nu permite citirea automată, așa că am păstrat varianta existentă. "
                               "Pentru o variantă nouă folosește Import manual, de pe calculator.")
        # the site itself can't be read (firewall, anti-bot): build the client from the Brandfetch data alone
        from .net import Fetcher
        print(f"site-ul nu a putut fi citit ({err}); folosesc doar datele din Brandfetch")
        url = probe.start_url
        # a page title ("Website sitebuilder") is no brand name: then the domain stands in for it
        root = re.sub(r"[^a-z0-9]", "", urlparse(url).netloc.lower().removeprefix("www.").split(".")[0])
        if not hints.get("name") or root not in re.sub(r"[^a-z0-9]", "", hints["name"].lower()):
            hints["name"] = urlparse(url).netloc.lower().removeprefix("www.").split(".")[0].replace("-", " ").title()
        page = BF.stand_in_page(url, bf, hints)
        probe = Scraper(url, tmp, "", fetcher=Fetcher(bundle={url: {"type": "text/html", "text": page}}), hints=hints)
        brand = probe.run()
        # nothing is borrowed from an earlier generation (it may come from the other method): only this one's data
        brand["warnings"] = [w for w in brand["warnings"] if not w.startswith("Brand preluat din brand fetch")]
        brand["warnings"].append("Site-ul nu permite citirea de pe serverele GitHub: am folosit doar brandul din brand fetch "
                                 "NewsMAN (fără meniu și produse). Pentru varianta completă folosește Import manual.")
    slug = brand["slug"]
    out_dir = os.path.join(CLIENTS, slug)
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    shutil.move(tmp, out_dir)
    base = f"{public_root}/clients/{slug}" if public_root else ""
    # rewrite relative asset urls to public ones
    raw = json.dumps(brand, ensure_ascii=False)
    raw = re.sub(r'"assets/', f'"{base}/assets/' if base else '"assets/', raw)
    brand = json.loads(raw)
    brand["generated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if a.discount:
        brand["options"]["discount_code"] = a.discount.strip()
    if a.sender_email:
        brand["options"]["sender_email"] = a.sender_email.strip()
    if a.sender_name:
        brand["options"]["sender_name"] = a.sender_name.strip()
    brand["options"]["brand_source"] = "brandfetch" if hints else "nzm"
    for key, val in (("form_type", a.form_type), ("site_type", a.site_type), ("lang", a.lang)):
        if val:
            brand["options"][key] = val
    if a.name:
        brand["name"] = a.name.strip()
        brand["options"]["sender_name"] = a.sender_name or brand["name"]
    files = finish(brand, out_dir)
    print(json.dumps({"slug": slug, "name": brand["name"], "files": files, "warnings": brand["warnings"]}, ensure_ascii=False))
    if a.github_output and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"slug={slug}\nname={brand['name']}\n")
        print(f"::notice title=slug::{slug}")


def decrypt_bundle(box):
    import base64
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    key = os.environ.get("NZM_BUNDLE_KEY", "")
    if not key and os.environ.get("GITHUB_EVENT_PATH"):
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
            key = ((json.load(f).get("inputs") or {}).get("bundle_key") or "")
    if not key:
        raise RuntimeError("Pagina preluată e criptată, dar lipsește cheia.")
    raw = AESGCM(base64.b64decode(key)).decrypt(base64.b64decode(box["iv"]), base64.b64decode(box["data"]), None)
    return json.loads(raw.decode("utf-8"))


def cmd_regen(a):
    with open(a.brand, encoding="utf-8") as f:
        brand = json.load(f)
    # an edit counts as a change; rebuilding every client after an update of the generator does not
    if not getattr(a, "keep_date", False) or not brand.get("generated_at"):
        brand["generated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out_dir = os.path.dirname(os.path.abspath(a.brand))
    for old in output_files(out_dir) + glob.glob(os.path.join(out_dir, "*__*.json")) + glob.glob(os.path.join(out_dir, "*.zip")):
        os.remove(old)
    print(finish(brand, out_dir))


def cmd_regen_all(a):
    for bj in glob.glob(os.path.join(CLIENTS, "*", "brand.json")):
        cmd_regen(argparse.Namespace(brand=bj, keep_date=True))


def cmd_delete(a):
    """Remove clients from the history (their folder and their entry in index.json)."""
    for slug in [x.strip() for x in a.slugs.split(",") if x.strip()]:
        if not re.fullmatch(r"[a-z0-9-]+", slug) or slug.startswith("_"):
            raise SystemExit(f"nume invalid: {slug}")
        folder = os.path.join(CLIENTS, slug)
        if os.path.isdir(folder):
            shutil.rmtree(folder)
            print("șters:", slug)
    update_index()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="nzm")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scrape")
    s.add_argument("url")
    s.add_argument("--discount", default="")
    s.add_argument("--sender-email", default="")
    s.add_argument("--sender-name", default="")
    s.add_argument("--name", default="", help="numele brandului (suprascrie ce se găsește pe site)")
    s.add_argument("--public-base", default="", help="ex. https://user.github.io/repo")
    s.add_argument("--form-type", default="", choices=["", "popup", "embed"])
    s.add_argument("--site-type", default="", choices=["", "auto", "ecommerce", "non-ecommerce"])
    s.add_argument("--lang", default="", choices=["", "auto", "ro", "en"], help="limba emailurilor și a formularului")
    s.add_argument("--github-output", action="store_true")
    s.add_argument("--bundle", default="", help="pagini salvate din browser (JSON {items:{url:{type,text|b64}}})")
    s.add_argument("--brandfetch", default="", help="rezultat brand fetch NewsMAN (inbox/bf-<job>.json)")
    s.set_defaults(fn=cmd_scrape)
    r = sub.add_parser("regen")
    r.add_argument("brand")
    r.set_defaults(fn=cmd_regen)
    ra = sub.add_parser("regen-all")
    ra.set_defaults(fn=cmd_regen_all)
    ix = sub.add_parser("index", help="rebuild docs/clients/index.json from the client folders")
    ix.set_defaults(fn=lambda a: update_index())
    dl = sub.add_parser("delete")
    dl.add_argument("slugs", help="slug1,slug2")
    dl.set_defaults(fn=cmd_delete)
    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except Exception as e:  # surfaced in the web page through GitHub annotations
        msg = str(e).replace("\n", " ")[:600]
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title=Eroare generare::{msg}")
        if getattr(a, "cmd", "") == "scrape" and getattr(a, "url", ""):
            try:
                record_failure(a.url, msg)
            except Exception:
                pass
        raise


if __name__ == "__main__":
    sys.exit(main())

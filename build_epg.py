#!/usr/bin/env python3
"""
MyIPTV TV programa: atsisiunčia XMLTV šaltinius (sources.txt), palieka tik kanalus iš channels.txt
(pagal tvg-id, pavadinimą ir „laisvą“ pavadinimą – kaip MyIPTV programėlėje) ir įrašo epg.xml.gz.
Pirmasis šaltinis svarbiausias: vėlesni papildo tik kanalus, kurių ankstesniuose nebuvo.
"""
import gzip
import io
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape, quoteattr

PAST_DAYS = 7
FUTURE_DAYS = 7
# Aprašymai sutrumpinami – kitaip failas per didelis televizoriui (dešimtys MB)
DESC_MAX = 300
UA = "Mozilla/5.0 (MyIPTV EPG)"

PREFIX = re.compile(r"^[a-z]{2,3}\s*[:|]\s*")
BRACKETS = re.compile(r"\[.*?\]|\(.*?\)")
NON_ALNUM = re.compile(r"[^\w]+|_+")
SUFFIXES = ["fhd", "uhd", "hd", "sd", "4k"]
LOOSE_DROP = set(
    "hd fhd uhd sd 4k hevc h264 h265 1080p 1080 720p 720 50fps 60fps lt lv ee ru pl ua by lithuania lietuva "
    "baltic baltics int backup orig raw de uk gb at ch hu az eu us fr es ro cz sk nl se dk fi tr ge kz md europe hdr".split()
)


def normalize(s):
    n = s.lower().strip()
    n = PREFIX.sub("", n)
    n = BRACKETS.sub("", n)
    n = NON_ALNUM.sub("", n)
    for suf in SUFFIXES:
        if len(n) > len(suf) + 1 and n.endswith(suf):
            n = n[: -len(suf)]
            break
    return n


def loose(s):
    n = BRACKETS.sub(" ", PREFIX.sub("", s.lower().strip()))
    return "".join(t for t in NON_ALNUM.split(n) if t and t not in LOOSE_DROP)


def load_channels(path):
    ids, names, looses = set(), set(), set()
    for line in open(path, encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        tid, _, name = line.rstrip("\n").partition("\t")
        if tid.strip():
            ids.add(tid.strip().lower())
        if normalize(name):
            names.add(normalize(name))
        if loose(name):
            looses.add(loose(name))
    return ids, names, looses


def parse_time(s):
    s = s.strip()
    try:
        dt = datetime.strptime(s[:14], "%Y%m%d%H%M%S")
    except ValueError:
        return None
    tz = s[14:].strip()
    if re.fullmatch(r"[+-]\d{4}", tz):
        sign = 1 if tz[0] == "+" else -1
        off = timedelta(hours=int(tz[1:3]), minutes=int(tz[3:5])) * sign
        return (dt - off).replace(tzinfo=timezone.utc)
    return dt.replace(tzinfo=timezone.utc)


def open_source(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    data = urllib.request.urlopen(req, timeout=300).read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return io.BytesIO(data)


def main():
    ids, names, looses = load_channels("channels.txt")
    sources = [l.strip() for l in open("sources.txt", encoding="utf-8") if l.strip() and not l.startswith("#")]
    now = datetime.now(timezone.utc)
    t_from, t_to = now - timedelta(days=PAST_DAYS), now + timedelta(days=FUTURE_DAYS)

    out_channels = []   # (išvesties id, display-name sąrašas, icon)
    out_programmes = []  # xml eilutės
    used_ids = set()     # išvesties kanalų ID
    covered = set()      # mūsų kanalų raktai (vardai), jau turintys programą
    report = []

    for url in sources:
        started = time.time()
        try:
            stream = open_source(url)
        except Exception as e:  # šaltinis nepasiekiamas – tęsiame su kitais
            report.append(f"✗ {url}: {e}")
            continue
        keep = {}  # šaltinio kanalo id -> išvesties id
        n_prog = 0
        try:
            for _, el in ET.iterparse(stream, events=("end",)):
                if el.tag == "channel":
                    cid = (el.get("id") or "").strip()
                    dnames = [d.text.strip() for d in el.findall("display-name") if d.text and d.text.strip()]
                    keys = {normalize(d) for d in dnames} | {loose(d) for d in dnames}
                    match = cid.lower() in ids or bool(keys & names) or bool(keys & looses)
                    if match and cid and cid not in used_ids and not (keys and keys <= covered):
                        keep[cid] = cid
                        used_ids.add(cid)
                        covered |= keys
                        icon = el.find("icon")
                        out_channels.append((cid, dnames, icon.get("src") if icon is not None else ""))
                    el.clear()
                elif el.tag == "programme":
                    cid = (el.get("channel") or "").strip()
                    if cid in keep:
                        start, stop = parse_time(el.get("start", "")), parse_time(el.get("stop", ""))
                        if start and stop and stop > t_from and start < t_to:
                            title = el.findtext("title") or ""
                            desc = (el.findtext("desc") or "").strip()
                            if len(desc) > DESC_MAX:
                                desc = desc[: DESC_MAX - 1].rstrip() + "…"
                            out_programmes.append(
                                f'<programme start="{el.get("start")}" stop="{el.get("stop")}" channel={quoteattr(cid)}>'
                                f"<title>{escape(title)}</title>" + (f"<desc>{escape(desc)}</desc>" if desc else "") + "</programme>"
                            )
                            n_prog += 1
                    el.clear()
        except ET.ParseError as e:
            report.append(f"✗ {url}: XML klaida {e}")
            continue
        report.append(f"✓ {url}: {len(keep)} kanalų, {n_prog} laidų ({time.time() - started:.0f} s)")

    with gzip.open("epg.xml.gz", "wt", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<tv generator-info-name="MyIPTV EPG">\n')
        for cid, dnames, icon in out_channels:
            f.write(f"<channel id={quoteattr(cid)}>")
            for d in dnames:
                f.write(f"<display-name>{escape(d)}</display-name>")
            if icon:
                f.write(f"<icon src={quoteattr(icon)}/>")
            f.write("</channel>\n")
        for p in out_programmes:
            f.write(p + "\n")
        f.write("</tv>\n")

    summary = "\n".join(report) + f"\nIš viso: {len(out_channels)} kanalų, {len(out_programmes)} laidų"
    print(summary)
    open("report.txt", "w", encoding="utf-8").write(summary + "\n")
    if not out_channels:
        sys.exit("Nepavyko gauti nė vieno kanalo")


if __name__ == "__main__":
    main()

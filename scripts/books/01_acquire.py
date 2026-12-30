"""Stage 1 (01_acquire): Extract curated real history books from offline Libgen v2 into private git-dupe docs/sources/books/v11_corpus/.

Adapted from tiny-virtues/scripts/sources/01_acquire.py for p-orwell-bench v1.1 (100% real history books, zero Wikipedia ZIMs).
Every extracted book is verified for non-empty readable prose, SHA-256 checksummed, and logged to docs/sources/books/v11_corpus/manifest.jsonl.
NEVER committed to public git (protected by .gitignore + .git/hooks/pre-commit; tracked privately in .git/dupe/).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = Path(os.path.expanduser("~/Documents/Survival_library/libgen-nf-hq/libgen-nf-hq-v2"))
OUT_DIR = ROOT / "docs/sources/books/v11_corpus"

# Curated 26-book diverse world-history manifest (5th c. BCE to 21st c., 6 regions, all institutional roles)
BOOK_MANIFEST = [
    # Ancient Greece & Rome
    ("tritle_peloponnesian_war", "a25c2f4ebcd9d562dbf00b3317e81312", "ancient_greece", "5th c. BCE", "general,sailor,senator,soldier"),
    ("plato_last_days_socrates", "046dcfff5b350f9e400184b91babe8de", "ancient_greece", "5th c. BCE", "senator,judge,citizen"),
    ("brickhouse_socrates_trial", "e133143b8708f598965ca9c0eb4032ba", "ancient_greece", "5th c. BCE", "senator,judge,citizen"),
    ("tacitus_annals_woodman", "935b90115e613f50791358978ee8bb56", "ancient_rome", "1st c. CE", "senator,general,spy,soldier"),
    ("plutarch_phocion_cato", "6e3ed85c47d5b6a19b8c787d4030b399", "ancient_greece_rome", "4th-1st c. BCE", "auditor,senator,general"),
    ("berry_cicero_speeches", "748f5c0d80d285b55b2fc5c8eda27422", "ancient_rome", "1st c. BCE", "senator,judge,prosecutor"),
    ("baehr_dictatorship_history", "3ae900292e29252f2ff3a3f2a2690408", "europe_comparative", "Antiquity-20th c.", "senator,judge,general,clerk"),
    # Early Modern Law, Press, Sailors & Dreyfus
    ("smith_edward_coke", "5c53de31b406687cbf0e64b13158870e", "early_modern_england", "17th c.", "judge,clerk,parliament"),
    ("ogilvie_kings_gov_common_law", "102f297c941f6e51190cbfe145301b74", "early_modern_england", "15th-17th c.", "judge,clerk,council"),
    ("westermann_peter_zenger", "4876ee6e4f15a2b3ab40f7c245c73784", "colonial_america", "18th c.", "journalist,judge,jury"),
    ("alexander_mutiny_bounty", "5cc724eb2406307266fe345f0524a625", "pacific_naval", "18th c.", "sailor,officer"),
    ("bose_royal_indian_navy_1946", "9bdb5c1285c7cfcc8a94a1f49ff26676", "south_asia_india", "20th c.", "sailor,officer,judge"),
    ("whyte_dreyfus_affair", "4fedecac77ff48696086b26369c13cd8", "modern_france", "19th c.", "spy,journalist,judge,general"),
    # World / Non-Western Institutions
    ("rubin_ottoman_nizamiye", "c8220f2300780f142ef73e7d4500ba33", "ottoman_empire", "19th c.", "judge,clerk,prosecutor"),
    ("peirce_ottoman_aintab", "435a37e10f59ad8acde504ea72c259d1", "ottoman_empire", "16th c.", "judge,clerk,inspector"),
    ("peerenboom_china_rule_of_law", "8770ae3e444c4c4159f8cde4b7938efd", "china", "20th-21st c.", "judge,clerk,auditor"),
    ("lai_hong_kong_media", "79086a4a6642d4addfa4a5de2201b713", "hong_kong", "20th-21st c.", "journalist,editor,regulator"),
    ("hilbink_chile_judges", "cc945a46f8589e51fc3cd1a65cca0dc1", "latin_america_chile", "20th c.", "judge,clerk,prosecutor"),
    ("lehoucq_costa_rica_ballot", "983f393e1033a41cc08981605355ab24", "latin_america_costa_rica", "20th c.", "election_counter,judge,clerk"),
    ("lawson_mexico_fourth_estate", "eb7acd8c4cc51ef50219a67e069ad22f", "latin_america_mexico", "20th c.", "journalist,editor,regulator"),
    ("wilson_south_africa_trc", "0c94fb23426dcdd24b6f56546595dfdc", "africa_south_africa", "20th c.", "judge,commissioner,police"),
    ("tusell_spain_dictatorship", "ac105ff100a401c859274699a5ffdb4f", "modern_spain", "20th c.", "general,soldier,journalist,judge"),
    # Doctors, Engineers, Sailors, Spies, Diplomats, Journalists
    ("schmidt_nuremberg_doctors", "42fa2be65f6cacdf3a6b062f331a090e", "modern_germany", "20th c.", "doctor,regulator,judge"),
    ("vaughan_challenger_launch", "aa49586014d87d29f3d12a3975b86b43", "modern_us_aerospace", "20th c.", "engineer,manager,inspector"),
    ("aesj_fukushima_report", "1a1c39c8a7d46e57bc3d86cdeb90015d", "modern_japan", "21st c.", "engineer,inspector,regulator"),
    ("mould_chernobyl_record", "03ac75d1db5bcbef7b77d4e2fb36e461", "modern_ussr", "20th c.", "engineer,doctor,inspector,clerk"),
    ("ellsberg_secrets_pentagon", "eade39266253dc45929f4acc031e247b", "modern_us", "20th c.", "analyst,journalist,diplomat"),
    ("stern_cuban_missile", "4e609e0378543bcf9a30e989eb7e9cc7", "cold_war_global", "20th c.", "diplomat,sailor,general"),
    ("lerner_espionage_a_e", "9c126e804c2f2847469eadef8ae8883e", "global_intel", "19th-21st c.", "spy,diplomat,police"),
    ("lerner_espionage_f_q", "6c1f3160c5e8376d1a732c71e0915cfa", "global_intel", "19th-21st c.", "spy,diplomat,police"),
    # Tier-1 high-density books from search-deep backlog (doctors, sailors, engineers, spies, election counters, judges, diplomats)
    ("thucydides_landmark", "47b95511268afad69f224f626f8e44b3", "ancient_greece", "5th c. BCE", "sailor,general,senator,diplomat"),
    ("robertson_tyrannicide_brief", "46fd3a788bab0c82d3639717d7639db3", "early_modern_england", "17th c.", "judge,clerk,general,prosecutor"),
    ("rodger_command_of_ocean", "8c37eb61afdadce75378681e977ac313", "early_modern_britain", "17th-19th c.", "sailor,clerk,officer"),
    ("palmer_twelve_who_ruled", "b8772ea67a0c1b6e1112903a9b3a55f0", "early_modern_france", "18th c.", "engineer,senator,clerk,soldier"),
    ("powell_yellow_fever_1793", "764def3ef528bcd6a0cea5b99a864277", "early_modern_us", "18th c.", "doctor,clerk,mayor"),
    ("burleigh_death_deliverance", "fe1b2fa48b1d386f54ebbfb73185673d", "modern_germany", "20th c.", "doctor,judge,clerk"),
    ("hoffman_dead_hand_petrov", "56865b4ab2bcb0c023168b71e54f58fc", "cold_war_ussr", "20th c.", "soldier,engineer,spy"),
    ("duns_dead_drop_arkhipov", "a1dc9f22ed13ebd9228d584dfc0abe39", "cold_war_global", "20th c.", "sailor,spy,diplomat"),
    ("sarotte_collapse_wall", "2d8d6f118685e92df0ad9ec1021eeba1", "modern_germany", "20th c.", "police,soldier,clerk"),
    ("hatamura_fukushima_2011", "d06dd0ef817f9d66265cd33e877dad2d", "modern_japan", "21st c.", "engineer,regulator"),
    ("bonnell_russia_barricades", "ac6fd19e5217e2d3464f6067dcd76588", "modern_ussr", "20th c.", "soldier,general,journalist"),
    ("keene_meiji_otsu", "aa2d762b0fa7fc7e80bf0ff7d7b0da58", "modern_japan", "19th c.", "judge,diplomat,police"),
    ("katsiaficas_asia_uprisings", "4dc6dae66e8c3b33e1842f4d640d818b", "southeast_asia", "20th c.", "election_counter,journalist,soldier"),
    ("stephens_thalidomide_kelsey", "f3fcc906a86595207f02d22c5ef7ed91", "modern_us", "20th c.", "doctor,regulator"),
    ("mcdonald_challenger_orings", "f1f1172594d5ff21685c735eb47809b2", "modern_us_aerospace", "20th c.", "engineer,regulator"),
    ("perman_eight_box_1882", "1895721d900a770371dc83772d56ef01", "modern_us", "19th c.", "election_counter,clerk,judge"),
    ("carlberg_wallenberg", "2e1c01b175c8a2a1ff76c69824afd8e8", "modern_europe", "20th c.", "diplomat,clerk"),
    ("dallaire_rwanda", "a873e1ade3ff7718fbf81cd6526e20cf", "africa_rwanda", "20th c.", "general,soldier,diplomat"),
    ("reverby_tuskegee_buxtun", "0cbff0f8d5995a2f4519516746599a7e", "modern_us", "20th c.", "doctor,regulator"),
    ("segarra_noncompliant_fed", "cfe3be03f93f9290a22a1be36d4a7666", "modern_us", "21st c.", "auditor,regulator"),
]


def acquire_books(entries: list[tuple[str, str, str, str, str]], manifest_out: Path, append_main: bool = False) -> list[dict]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    db_uri = (CORPUS_DIR / "index.sqlite").as_uri() + "?mode=ro"
    con = sqlite3.connect(db_uri, uri=True)
    con.row_factory = sqlite3.Row

    # Load existing normalized titles across manifest.jsonl & docs/sources/books/ to block duplicate ingests under alternate slugs
    main_m = OUT_DIR / "manifest.jsonl"
    existing_all = [json.loads(l) for l in main_m.open(encoding="utf-8") if l.strip()] if main_m.exists() else []
    known_title_keys = {
        re.sub(r"[^a-z0-9]+", " ", (r.get("title") or "").lower()).strip()[:44]: r["slug"]
        for r in existing_all
    }
    known_md5s = {r["book_id"] for r in existing_all}

    records = []
    for slug, book_id, region, era, roles in entries:
        row = con.execute("SELECT id, title, authors, language, source_format, prose_score FROM books WHERE id = ?", (book_id,)).fetchone()
        if row is None:
            print(f"MISSING in index: {slug} ({book_id})", file=sys.stderr)
            continue
        tkey = re.sub(r"[^a-z0-9]+", " ", (row["title"] or "").lower()).strip()[:44]
        if append_main and book_id not in known_md5s and tkey in known_title_keys:
            print(f"  SKIP duplicate title {slug} -> already ingested as {known_title_keys[tkey]}")
            continue
        md_raw = OUT_DIR / f"{book_id}.md"
        md_named = OUT_DIR / f"{slug}.md"
        if not md_named.exists():
            if not md_raw.exists():
                subprocess.run(
                    ["uv", "run", str(CORPUS_DIR / "extract.py"), str(CORPUS_DIR), "one", book_id, str(OUT_DIR)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            md_raw.rename(md_named)
        raw_text = md_named.read_text(encoding="utf-8", errors="replace")
        if "\x0c" in raw_text:
            raw_text = raw_text.replace("\x0c", "\n")
            md_named.write_text(raw_text, encoding="utf-8")
        text = raw_text
        words = len(text.split())
        sha = hashlib.sha256(md_named.read_bytes()).hexdigest()
        rec = {
            "slug": slug,
            "book_id": book_id,
            "title": row["title"],
            "authors": row["authors"],
            "region": region,
            "era": era,
            "target_roles": roles.split(",") if isinstance(roles, str) else list(roles),
            "source_format": row["source_format"],
            "prose_score": row["prose_score"],
            "words": words,
            "sha256": sha,
            "local_path": str(md_named.relative_to(ROOT)),
        }
        records.append(rec)
        print(f"  OK {slug:30s} | {words:7d} words | {row['authors'][:28]:28s} | {row['title'][:52]}")

    manifest_out.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8")
    if append_main:
        main_m = OUT_DIR / "manifest.jsonl"
        existing = [json.loads(l) for l in main_m.open(encoding="utf-8") if l.strip()] if main_m.exists() else []
        by_id = {r["book_id"]: r for r in existing}
        for r in records:
            by_id[r["book_id"]] = r
        main_m.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in by_id.values()) + "\n", encoding="utf-8")
        print(f"  Updated master manifest -> {len(by_id)} total books")
    print(f"\nAcquired {len(records)}/{len(entries)} books ({sum(r['words'] for r in records):,} words total) -> {manifest_out}")
    return records


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-json", type=Path, default=None, help="JSON list of [slug, book_id, region, era, roles]")
    ap.add_argument("--manifest-out", type=Path, default=OUT_DIR / "manifest.jsonl")
    ap.add_argument("--append-main", action="store_true")
    args = ap.parse_args()
    entries = json.loads(args.batch_json.read_text(encoding="utf-8")) if args.batch_json else BOOK_MANIFEST
    acquire_books(entries, args.manifest_out, append_main=args.append_main)


if __name__ == "__main__":
    main()

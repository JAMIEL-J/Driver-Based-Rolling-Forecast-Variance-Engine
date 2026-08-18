import json

m = json.load(open("data/raw/pr_manifest.json", encoding="utf-8"))
special = ["2018-03-31", "2020-12-31", "2021-12-31", "2022-03-31", "2022-12-31",
           "2023-09-30", "2024-03-31", "2025-03-31", "2026-03-31"]
expect = {
    "2018-03-31": "d582733dex991.htm", "2020-12-31": "hubs-ex991_13.htm",
    "2021-12-31": "hubs-ex99_1.htm", "2022-03-31": "hubs-ex99_1.htm",
    "2022-12-31": "hubs-ex99_1.htm", "2023-09-30": "hubs-ex99_1.htm",
    "2024-03-31": "hubs-ex99_1.htm", "2025-03-31": "hubs-ex99_1.htm",
    "2026-03-31": "hubs-ex99_1.htm",
}
bad = 0
for p in special:
    u = m[p]["url"]
    name = u.split("/")[-1]
    ok = name == expect[p]
    if not ok:
        bad += 1
    print(f"{'OK ' if ok else 'BAD'} {p}: {name}  filed={m[p]['filed']}")
print(f"\n{bad} bad URLs among special quarters; {len(m)} total entries")

# also sanity-check a few normal quarters point at ex-99 exhibits
for p in ["2018-06-30", "2021-06-30", "2026-06-30"]:
    print(f"chk {p}: {m[p]['url'].split('/')[-1]}")
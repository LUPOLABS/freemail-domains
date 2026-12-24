#!/usr/bin/env python3
"""Rebuild the freemail domain list (Python 3 and dig, nothing to install).

    python3 build.py              # one to two minutes; writes the three files beside this script
    python3 build.py --out DIR    # writes them somewhere else
    python3 build.py --stats F    # also writes the counts to F

What it does, in order:
  1. reads four open freemail lists and two open throwaway lists at their newest commit;
  2. takes out of the four every domain that stands on a throwaway list;
  3. asks public resolvers for the MX record of each one that is left, twice when there is no answer;
  4. adds the privacy relay domains below, each asked the same way;
  5. keeps the ones that publish a mail server, gives each a kind and writes the files.

A null MX (RFC 7505) counts as refusing mail. The kinds:
  personal         a consumer or internet provider mailbox
  education        a school or university domain (.edu, .ac.xx, .edu.xx, .sch.xx, .k12.)
  business_hosted  its mail now runs on Google Workspace or Microsoft 365 business hosting:
                   it stands on an open freemail list, and may be a company today
  relay            forwards to an inbox the person keeps private

The source lists' licences are in NOTICE.md and must ship with the files.
"""

import argparse
import concurrent.futures as cf
import csv
import datetime
import io
import json
import os
import re
import subprocess
import tempfile
import urllib.request
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = "https://raw.githubusercontent.com/%s/%s/%s"
API = "https://api.github.com/repos/%s/commits/HEAD"

# name -> (repository, licence, [files])
FREEMAIL = {
    "free-email-domains": ("microlinkhq/free-email-domains", "MIT", ["domains.json"]),
    "freemail": ("willwhite/freemail", "ISC", ["data/free.txt"]),
    "email_data": ("fnando/email_data", "MIT", ["data/free_email_domains.txt"]),
    "email-open-data": ("ankaboot-source/email-open-data", "CC0-1.0",
                        ["free-email-domains.txt", "public-email-providers.txt", "ISP-domains.txt"]),
}
THROWAWAY = {
    "disposable-email-domains": ("disposable-email-domains/disposable-email-domains", "CC0-1.0",
                                 ["disposable_email_blocklist.conf"]),
    "disposable": ("disposable/disposable-email-domains", "MIT", ["domains.txt"]),
}
# Privacy relays. Apple: developer.apple.com/news/?id=1ptvdtcm (24 Aug 2026). The SimpleLogin
# and Proton Pass ones are kept only while their mail server is SimpleLogin's.
RELAYS = {
    "privaterelay.appleid.com": "Sign in with Apple", "private.icloud.com": "Sign in with Apple",
    "mozmail.com": "Firefox Relay", "duck.com": "DuckDuckGo Email Protection",
    "passmail.net": "Proton Pass", "passinbox.com": "Proton Pass",
    "simplelogin.com": "SimpleLogin", "simplelogin.fr": "SimpleLogin", "slmail.me": "SimpleLogin",
    "slmails.com": "SimpleLogin", "aleeas.com": "SimpleLogin", "8alias.com": "SimpleLogin",
    "8shield.net": "SimpleLogin", "dralias.com": "SimpleLogin", "silomails.com": "SimpleLogin",
    "anonaddy.com": "addy.io", "anonaddy.me": "addy.io",
}
# Consumer mailboxes the open lists may miss.
ALSO = ["hey.com"]

DOMAIN = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$")
EDU = re.compile(r"(\.edu$|\.edu\.[a-z]{2}$|\.ac\.[a-z]{2}$|\.k12\.|\.sch\.[a-z]{2}$)")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "freemail-domains-builder"})
    with urllib.request.urlopen(req, timeout=40) as res:
        return res.read().decode("utf-8", "replace")


def load(spec):
    repo, _, files = spec
    sha = json.loads(fetch(API % repo))["sha"]
    out = set()
    for f in files:
        text = fetch(RAW % (repo, sha, f))
        rows = json.loads(text) if f.endswith(".json") else text.splitlines()
        out |= {r.strip().lower().rstrip(".") for r in rows if r.strip() and not r.startswith("#")}
    return sha[:12], out


def ask(domains, resolvers, procs):
    """MX answers by domain: {'status', 'mx': [(pref, host)]}. A domain with no answer is absent."""
    domains = sorted(domains)
    got = {}
    with tempfile.TemporaryDirectory() as tmp:
        running = []
        for i in range(min(procs, len(domains))):
            path = os.path.join(tmp, "q%d" % i)
            with open(path, "w") as fh:
                fh.writelines(d + " MX\n" for d in domains[i::procs])
            running.append(subprocess.Popen(
                ["dig", "@" + resolvers[i % len(resolvers)], "+time=2", "+tries=1", "+noall", "+comments",
                 "+question", "+answer", "-f", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True))
        for p in running:
            status = q = None
            for line in p.communicate()[0].splitlines():
                m = re.search(r"status: ([A-Z]+)", line)
                if m:
                    status, q = m.group(1), None
                    continue
                m = re.match(r";(\S+)\.\s+IN\s+MX", line)
                if m:
                    q = m.group(1).lower()
                    if status in ("NOERROR", "NXDOMAIN"):
                        got[q] = {"status": status, "mx": []}
                    continue
                m = re.match(r"^\S+\s+\d+\s+IN\s+MX\s+(\d+)\s+(\S+)", line)
                if m and q in got:
                    got[q]["mx"].append((int(m.group(1)), m.group(2).lower().rstrip(".")))
    return got


def state(a):
    if a is None:
        return "no_answer"
    if a["status"] == "NXDOMAIN":
        return "does_not_exist"
    if not a["mx"]:
        return "no_mail_server"
    if all(h in ("", ".", "localhost") for _, h in a["mx"]):
        return "refuses_mail"
    return "accepts_mail"


def business_hosted(a):
    hosts = [h for _, h in a["mx"]]
    return any(h.endswith(".mail.protection.outlook.com") or "aspmx" in h or h == "smtp.google.com" for h in hosts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=HERE)
    ap.add_argument("--stats")
    args = ap.parse_args()
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()

    with cf.ThreadPoolExecutor(8) as pool:
        jobs = {k: pool.submit(load, v) for k, v in {**FREEMAIL, **THROWAWAY}.items()}
        got = {k: j.result() for k, j in jobs.items()}
    lists = {k: {d for d in got[k][1] if DOMAIN.match(d)} for k in FREEMAIL}
    curated = {d for d in got["disposable-email-domains"][1] if DOMAIN.match(d)}
    throwaway = curated | got["disposable"][1]

    every = set().union(*lists.values())
    pool_ = every - throwaway - set(RELAYS)
    wanted = pool_ | set(RELAYS) | set(ALSO)
    ans = ask(wanted, ["1.1.1.1", "8.8.8.8"], 100)
    ans.update(ask(wanted - set(ans), ["9.9.9.9", "8.8.4.4"], 100))

    rows = []
    for d in sorted(wanted):
        a = ans.get(d)
        if state(a) != "accepts_mail":
            continue
        kind = ("relay" if d in RELAYS else "education" if EDU.search(d)
                else "business_hosted" if business_hosted(a) and d not in ALSO else "personal")
        rows.append({"domain": d, "kind": kind, "open_lists": sum(d in v for v in lists.values()),
                     "mail_host": min(a["mx"])[1], "checked": today})

    os.makedirs(args.out, exist_ok=True)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["domain", "kind", "open_lists", "mail_host", "checked"], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    write(args.out, "freemail-domains.csv", buf.getvalue())
    write(args.out, "freemail-domains.json", json.dumps(
        {"name": "Freemail domains, typed and checked", "url": "https://lupolabs.ai/freemail-domains/",
         "checked": today, "count": len(rows), "domains": rows}, separators=(",", ":")) + "\n")
    write(args.out, "personal-domains.txt", "".join(r["domain"] + "\n" for r in rows if r["kind"] == "personal"))
    count = Counter(state(ans.get(d)) for d in pool_)
    stats = {
        "checked": today,
        "commits": {k: got[k][0] for k in got},
        "lists": {k: {"domains": len(v), "on_a_throwaway_list": len(v & throwaway),
                      "left": len(v - throwaway - set(RELAYS)),
                      "states": dict(Counter(state(ans.get(d)) for d in v - throwaway - set(RELAYS)))} for k, v in lists.items()},
        "throwaway_reference": {"curated": len(curated), "all": len(throwaway)},
        "union": len(every), "union_left": len(pool_), "states": dict(count),
        "on_all_four": len(set.intersection(*lists.values()) - throwaway),
        "on_one_only": sum(1 for d in pool_ if sum(d in v for v in lists.values()) == 1),
        "kinds": dict(Counter(r["kind"] for r in rows)), "published": len(rows),
        "relays": {d: {"service": s, "open_lists": [k for k, v in lists.items() if d in v],
                       "state": state(ans.get(d)), "mail_host": (min(ans[d]["mx"])[1] if ans.get(d) and ans[d]["mx"] else None)}
                   for d, s in RELAYS.items()},
        "mail_hosts": Counter(".".join(r["mail_host"].split(".")[-2:]) for r in rows if r["kind"] == "personal").most_common(12),
    }
    if args.stats:
        with open(args.stats, "w") as fh:
            json.dump(stats, fh, indent=1)
    print(json.dumps(stats, indent=1))


def write(out, name, text):
    with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
        fh.write(text)


if __name__ == "__main__":
    main()

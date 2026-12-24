# Freemail domains, typed and checked

4,509 domains people sign up with instead of a work address. Every one published a mail server on 24 December 2026 and carries a kind: personal, education, business-hosted or privacy relay.

Published by [LUPO](https://lupolabs.ai/). The same list, with a checker that runs in your browser: [lupolabs.ai/freemail-domains](https://lupolabs.ai/freemail-domains/).

## What is a freemail domain?

A freemail domain belongs to a mailbox provider anyone can join, such as gmail.com, hotmail.com or outlook.com. Unrelated people share it, so it tells you which provider someone uses and nothing about where they work. The main ones, country by country, are on [the list's page](https://lupolabs.ai/freemail-domains/).

## What is in the files?

| File | What it holds |
| --- | --- |
| [`freemail-domains.csv`](freemail-domains.csv) | All 4,509 rows |
| [`freemail-domains.json`](freemail-domains.json) | The same rows as JSON |
| [`personal-domains.txt`](personal-domains.txt) | The 3,897 personal domains alone, one a line |
| [`build.py`](build.py) | The script that makes the three files |
| [`NOTICE.md`](NOTICE.md) | The source lists and their licences |

One row a domain:

| Column | What it holds |
| --- | --- |
| `domain` | The domain, in lower case |
| `kind` | One of the four kinds below |
| `open_lists` | How many of four open lists carry it |
| `mail_host` | The mail server it named |
| `checked` | The day it was checked |

| Kind | Domains | What it means |
| --- | ---: | --- |
| `personal` | 3,897 | A mailbox at a consumer or internet provider |
| `education` | 351 | A school or university |
| `business_hosted` | 244 | On an open freemail list, and its mail now runs on business hosting. It may be a company today, or a provider that moved |
| `relay` | 17 | Forwards to an inbox the person keeps private |

## How do you use the list in code?

Keep a copy beside your code, take the part after the last @ in lower case, and look it up. Do not fetch the file on every signup.

```python
import csv

KIND = {row["domain"]: row["kind"] for row in csv.DictReader(open("freemail-domains.csv"))}

def kind_of(email):
    return KIND.get(email.rsplit("@", 1)[-1].strip().lower(), "work or own domain")

kind_of("alex.m4417@gmail.com")  # "personal"
```

```js
const { domains } = require("./freemail-domains.json");

const KIND = new Map(domains.map((d) => [d.domain, d.kind]));
const kindOf = (email) => KIND.get(email.split("@").pop().trim().toLowerCase()) ?? "work or own domain";

kindOf("alex.m4417@gmail.com"); // "personal"
```

```sql
-- PostgreSQL, with the CSV loaded as freemail_domains
select coalesce(f.kind, 'work or own domain') as kind, count(*) as signups
from signups s
left join freemail_domains f on f.domain = lower(split_part(s.email, '@', 2))
group by 1
order by 2 desc;
```

## Which domains are privacy relays?

An address on one of these forwards to an inbox the person keeps private. Treat it as personal: a real person is behind it, and no company comes with it. Many lists miss them, and then the signup is counted as a work address.

| Service | Domains |
| --- | --- |
| Sign in with Apple | privaterelay.appleid.com, private.icloud.com |
| Firefox Relay | mozmail.com |
| DuckDuckGo Email Protection | duck.com |
| Proton Pass | passmail.net, passinbox.com |
| SimpleLogin | simplelogin.com, simplelogin.fr, slmail.me, slmails.com, aleeas.com, 8alias.com, 8shield.net, dralias.com, silomails.com |
| addy.io | anonaddy.com, anonaddy.me |

Apple is moving new Sign in with Apple addresses from privaterelay.appleid.com to private.icloud.com, and old ones keep working ([Apple, 24 August 2026](https://developer.apple.com/news/?id=1ptvdtcm)).

## How was the list made?

From four open lists: [free-email-domains](https://github.com/microlinkhq/free-email-domains), [freemail](https://github.com/willwhite/freemail), [email_data](https://github.com/fnando/email_data) and [email-open-data](https://github.com/ankaboot-source/email-open-data). Together they hold 35,614 domains. We took out the 29,574 that also stand on either of two throwaway lists, set 3 privacy relays aside, and asked for the mail server of the 6,037 that were left. We kept the 4,492 that named one and added 17 privacy relay domains.

What we found on the way, list by list: [We checked four open freemail domain lists](https://lupolabs.ai/research/freemail-domain-lists/).

## What can it not tell you?

- It is a snapshot, and the lists behind it change daily. A second run eleven hours later kept 4,486 domains, 4,460 of them the same. Of the 49 it dropped, 38 had just been added to a throwaway list.
- It is not a blocklist for throwaway inboxes. Keep a separate one for that, and refresh it often.
- A domain that names a mail server may still turn a given mailbox away. We sent no mail.
- Kinds are set by rule: `relay` from the table above, `education` by the ending of the domain, `business_hosted` by the mail server it names. `personal` is everything else.
- A list can only say that no company comes with the address. [River-2 by LUPO](https://lupolabs.ai/river-2/) takes the whole address and returns the person behind it, and the company where public records support one, with the record linked. That is [freemail identification](https://lupolabs.ai/freemail-identification/).

## Is a domain wrong or missing?

Open an issue, or write to hello@lupolabs.ai.

## Licence

[MIT](LICENSE). Keep [NOTICE.md](NOTICE.md) with it: the open lists it builds on ask for their notices to travel along.

"""Narrow MFDS development API adapter. Never expose service keys or infer amounts."""
import json
import re
import unicodedata
from urllib.parse import unquote, urlencode
from urllib.request import HTTPRedirectHandler

from .transport import build_opener

BASE = "https://apis.data.go.kr/1471000/DrugPrdtPrmsnInfoService08/getDrugPrdtPrmsnDtlInq08"
MAX_BYTES = 2_000_000
PAGE_SIZE = 12
CODE = re.compile(r"[0-9]{9}")
NAME = re.compile(r"[가-힣a-zA-Z0-9]")
UNITS = {"밀리그램": "mg", "마이크로그램": "μg", "그램": "g", "mg": "mg", "g": "g", "μg": "μg"}
BASIS = {"정": ("정", "tablet"), "캡슐": ("캡슐", "capsule"), "밀리리터": ("mL", "mL"), "mL": ("mL", "mL")}
BASE_PATTERN = re.compile(r"(1|10|100)\s*(정|캡슐|밀리리터|mL)(?:\s*\(?\d+(?:\.\d+)?\s*(?:밀리그램|mg)\)?)?", re.I)

class MFDSUnavailable(Exception):
    """Credential-free error for a failed request."""

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())

def active_strengths(row, lang):
    """Only numeric, single-basis, explicitly active entries. Otherwise show names only."""
    roster = re.findall(r"\[[A-Za-z0-9]+\]\s*([^|]+)", row.get("MAIN_ITEM_INGR") or "")
    roster = [x.strip() for x in roster if x.strip()]
    keys = {normalized(x) for x in roster}
    if not keys or len(keys) != len(roster):
        return []
    checked = {}
    records = re.split(r";(?=\s*총량\s*[:：])", row.get("MATERIAL_NAME") or "")
    signature = set()
    for record in records:
        fields = dict((p.strip(), v.strip()) for s in record.split("|") if (sep := re.split(r"[:：]", s, maxsplit=1)) and len(sep) == 2 for p, v in [sep])
        key = normalized(fields.get("성분명", ""))
        if key not in keys:
            if key:
                # Unclassified material may be a second component; never combine bases.
                checked = {}
                break
            continue
        if key in checked:
            checked = {}
            break
        raw = fields.get("총량", "")
        sig = re.sub(r"\s+", "", raw)
        value = fields.get("분량", "")
        unit = UNITS.get(fields.get("단위", ""))
        m = BASE_PATTERN.fullmatch(raw)
        basis = ("mL" if m and m[2].lower() == "ml" else m[2]) if m else ""
        if (not m or not unit or (basis in ("정", "캡슐") and m[1] != "1")
                or not re.fullmatch(r"\d{1,9}(?:\.\d{1,9})?", value) or float(value) <= 0
                or any(fields.get(k) for k in ("성분정보", "비고"))):
            checked = {}
            break
        signature.add(sig)
        checked[key] = (value, unit, m[1], BASIS[basis][0 if lang == "ko" else 1])
    if len(signature) != 1 or set(checked) != keys:
        checked = {}
    out = []
    for name in roster:
        value, unit, denom, basis = checked.get(normalized(name), ("", "", "", ""))
        out.append({"name": name, "quantity": {"numerator":{"value":value,"unit":unit},
                     "denominator":{"value":denom,"unit":basis}}})
    return out

def search(query, key):
    query = unicodedata.normalize("NFKC", query.strip())
    if not 2 <= len(query) <= 100 or not NAME.search(query):
        return [], False
    exact = CODE.fullmatch(query) is not None
    query_field = "item_seq" if exact else "item_name"
    url = BASE + "?" + urlencode({"serviceKey":unquote(key.strip()),query_field:query,
                                  "type":"json","pageNo":1,"numOfRows":PAGE_SIZE})
    try:
        with build_opener(NoRedirect()).open(url, timeout=5) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError()
        blob = json.loads(raw)
        if str(blob["header"]["resultCode"]) not in {"0", "00"}:
            if str(blob["header"]["resultCode"]) == "03":
                return [], False
            raise ValueError()
        body = blob["body"]
        rows = body.get("items") or []
        if not isinstance(rows, list):
            raise ValueError()
        total = int(body["totalCount"])
    except Exception:
        raise MFDSUnavailable("MFDS lookup unavailable") from None
    selected = {}
    conflicting = set()
    for row in rows[:PAGE_SIZE]:
        if not isinstance(row, dict):
            continue
        code, name, maker = [str(row.get(k) or "").strip() for k in ("ITEM_SEQ", "ITEM_NAME", "ENTP_NAME")]
        if not CODE.fullmatch(code) or not name or not maker:
            continue
        if row.get("CANCEL_NAME") != "정상" or row.get("CANCEL_DATE"):
            continue
        if (exact and code != query) or (not exact and normalized(query) not in normalized(name)):
            continue
        clean = {k:row[k] for k in ("MATERIAL_NAME","MAIN_ITEM_INGR") if isinstance(row.get(k),str)}
        product = dict(clean, ITEM_SEQ=code, ITEM_NAME=name, ENTP_NAME=maker)
        if code in selected and selected[code] != product:
            conflicting.add(code)
        selected[code] = product
    return [r for c,r in selected.items() if c not in conflicting], total > PAGE_SIZE

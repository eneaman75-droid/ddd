"""Daily macro analysis. Calls Gemini once per currency and writes data/latest.json."""
import json, os, re, time, datetime, urllib.request, urllib.error

KEY = os.environ["GEMINI_API_KEY"]
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
CURRENCIES = ["USD", "EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF"]
OUT = "data/latest.json"
TODAY = datetime.date.today().strftime("%A %d %B %Y")
PROMPT = open("prompt.txt", encoding="utf-8").read()
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


def call(cur, search=True):
    body = {"contents": [{"parts": [{"text": PROMPT.replace("{CUR}", cur).replace("{DATE}", TODAY)}]}]}
    if search:
        body["tools"] = [{"google_search": {}}]
    req = urllib.request.Request(URL, json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": KEY})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.load(r)
    text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    result = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    result["score"] = max(-3, min(3, int(result["score"])))
    if not search:
        result["verified"] = False
        result["summary"] = "(No live web search was available.) " + result.get("summary", "")
    return result


def analyse(cur):
    for search in (True, False):  # fall back to no web search if the free search quota is used up
        for attempt in range(3):
            try:
                return call(cur, search)
            except Exception as e:
                print(f"{cur} search={search} attempt {attempt + 1} failed: {e}")
                time.sleep(30)
    return None


try:
    old = json.load(open(OUT, encoding="utf-8")).get("currencies", {})
except Exception:
    old = {}

result = {}
for cur in CURRENCIES:
    res = analyse(cur)
    if res:
        result[cur] = res
    elif cur in old:
        result[cur] = {**old[cur], "stale": True}  # keep yesterday's result, marked as old
    time.sleep(8)  # stay under the free per-minute limit

if len(result) < len(CURRENCIES):
    print("Warning: some currencies are missing")
json.dump({"updated": datetime.datetime.utcnow().isoformat(timespec="minutes") + "Z",
           "model": MODEL, "currencies": result},
          open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

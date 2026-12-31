/* 여러 곳에서 함께 쓰는 것 */
const $ = (s, r = document) => r.querySelector(s),
  $$ = (s, r = document) => [...r.querySelectorAll(s)];
const NS = "http://www.w3.org/2000/svg",
  root = document.documentElement.dataset.root,
  box = $("#data"),
  data = box ? JSON.parse(box.textContent) : null;
const norm = (s) => s.replace(/[^0-9A-Za-z가-힣]/g, "").toLowerCase(),
  clean = (s, n) =>
    String(s || "")
      .replace(/[<>\n\r]/g, "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, n);
const tag = (name, more = {}, ...inside) => {
  const e = Object.assign(document.createElement(name), more);
  e.append(...inside);
  return e;
};
const toast = (t) => {
  const b = $("[data-toast]");
  b.textContent = t;
  b.classList.add("on");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => b.classList.remove("on"), 3600);
};

/* 이름표를 받는다. 1초 가까이 늦으면 slow() 를 불러 화면에 알리게 하고, 12초가 넘거나 못 받으면 던진다.
   한 번 받은 표는 다시 받지 않는다. 못 받은 표는 다음에 부를 때 다시 받는다 */
const kept = {};
const load = (path, slow) => {
  kept[path] ||= (async () => {
    const stop = new AbortController(),
      late = setTimeout(() => stop.abort(), 12000);
    try {
      const r = await fetch(root + path, { signal: stop.signal });
      if (!r.ok) throw new Error(r.status);
      return await r.json();
    } finally {
      clearTimeout(late);
    }
  })().catch((e) => {
    delete kept[path];
    throw e;
  });
  const wait = slow && setTimeout(slow, 900);
  return kept[path].finally(() => clearTimeout(wait));
};
const offline = () => navigator.onLine === false;

/* 「네이버 AI탭과 챗GPT가」처럼 조사까지 붙인다. site/words.py 의 who() 와 같다. ais 는 [[주소, 이름], …] */
const who = (ids, ais) => {
  const n = ais.filter(([id]) => ids.includes(id)).map(([, name]) => name),
    open = (x) => !/^네이버/.test(x);
  if (n.length === ais.length) return `AI ${n.length}개가 모두`;
  const last = n.at(-1),
    prev = n.at(-2),
    text = n.length === 2 ? `${prev}${open(prev) ? "와" : "과"} ${last}` : n.join(", ");
  return text + (open(last) ? "가" : "이");
};
const called = (bits, ais) => ais.filter((_, i) => (bits >> i) & 1).map(([id]) => id);

/* 동네 이름표에서 가게 이름 찾기. 이름은 해시로만 들어 있어 같은 방법으로 바꿔서 맞춰 본다(pipeline/names.py) */
const keys = (n) => {
  const bare = n.replace(/\(.*?\)|\[.*?\]/g, "").trim(),
    cut = /\s\S*점$/.test(bare)
      ? bare.replace(/\s*[([]?\s*\S*?(본점|지점|직영점|점)\s*[)\]]?$/, "").trim()
      : bare;
  return [...new Set([n, bare, cut].map(norm).filter((k) => k.length > 1))];
};
const hash = async (s) =>
  [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))]
    .slice(0, 4)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
/* 그 동네에서 그 업종을 물은 기록이 없으면 null, 있으면 추천한 AI 들과 그때 나온 가게 수 */
const lookup = async (town, kind, name, ais, slow) => {
  const set = (await load(`n/${town}.json`, slow)).k[kind === "빵집" ? "카페" : kind];
  if (!set) return null;
  for (const k of keys(name)) {
    const bits = set.h[await hash(k)];
    if (bits) return { ids: called(bits, ais), n: set.n };
  }
  return { ids: [], n: set.n };
};

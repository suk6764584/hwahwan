/* 화환 왔습니다. 브라우저에서 하는 일은 모두 이 파일에 있다.

   1 찾기       가게 이름을 적으면 이번 주 추천, 지난 몇 주 추천, 백년가게에서 찾아 그 가게로 간다
   2 동네       동네를 고르면 첫 화면의 가게가 그 동네 가게로 바뀐다. 다음에 열어도 그 동네부터 보인다
   3 보낸 화환  월요일마다 이번 주 추천표와 맞춰 꽃이 그대로인지 시들었는지 보여 준다
   4 리본       문구를 고르거나 적으면 그림 속 리본 글씨가 바뀐다
   5 직접 만들기 이름, 업종, 동네를 넣으면 이번 주 추천에서 찾아 추천한 AI 의 꽃을 꽂는다
   6 보내기     공유 창이나 링크 복사. 적은 말은 주소의 # 뒤에만 있어 서버로 가지 않는다
   7 세우기     휴대폰을 똑바로 세우면 화환이 나타나고 「화환 왔습니다」 하고 말한다
   8 카메라     진짜 가게를 비추면 그 앞에 화환이 선다. 누를 때 snap.js 를 받아 온다

   받는 동안 화면에 알리는 것은 바로 아래 load() 와 teller() 가 맡는다.
   응답이 0.9초 넘게 늦으면 「불러오고 있어요」, 12초를 넘기거나 실패하면 「못 불러왔어요」와 「다시 불러오기」 단추,
   인터넷이 끊기면 그렇다고 적고 이어지면 스스로 다시 찾는다. 찾는 것이 없으면 「목록에 없는 가게」와 직접 만들기로 잇는다. */
(() => {
/* 함께 쓰는 것 */
const $ = (s, r = document) => r.querySelector(s),
  $$ = (s, r = document) => [...r.querySelectorAll(s)];
const NS = "http://www.w3.org/2000/svg",
  root = document.documentElement.dataset.root,
  data = JSON.parse($("#data")?.textContent || "null");
const tag = (name, more = {}, ...inside) => {
  const e = Object.assign(document.createElement(name), more);
  e.append(...inside);
  return e;
};

/* 표나 쪽을 받는다. 1초 가까이 늦으면 slow() 를 불러 화면에 알리게 하고, 12초가 넘거나 못 받으면 던진다.
   한 번 받은 것은 다시 받지 않는다. 못 받은 것은 다음에 부를 때 다시 받는다 */
const got = {};
const load = (path, slow, how = "json") => {
  got[path] ||= (async () => {
    const stop = new AbortController(),
      late = setTimeout(() => stop.abort(), 12000);
    try {
      const r = await fetch(root + path, { signal: stop.signal });
      if (!r.ok) throw new Error(r.status);
      return await r[how]();
    } finally {
      clearTimeout(late);
    }
  })().catch((e) => {
    delete got[path];
    throw e;
  });
  const wait = slow && setTimeout(slow, 900);
  return got[path].finally(() => clearTimeout(wait));
};
const offline = () => navigator.onLine === false;
/* 지금 어떤지 한 줄로 알린다. again 을 주면 다시 해 볼 단추를 단다 */
const teller = (spot, name) => (words, again) =>
  spot.replaceChildren(
    words,
    ...(again ? [" ", tag("button", { type: "button", className: "link", textContent: name, onclick: again })] : []),
  );
/* 못 받은 그림은 한 번 더 받는다. 그래도 안 되면 깨진 표시 대신 빈칸으로 둔다 */
const again = (t) => {
  if (!/^(image|img)$/i.test(t.tagName || "")) return;
  if (t.dataset.r) return void (t.style.visibility = "hidden");
  t.dataset.r = 1;
  const key = t.href ? "href" : "src";
  setTimeout(() => t.setAttribute(key, `${t.getAttribute(key).split("?")[0]}?r`), 900);
};

const norm = (s) => s.replace(/[^0-9A-Za-z가-힣]/g, "").toLowerCase(),
  clean = (s, n) =>
    String(s || "")
      .replace(/[<>\n\r]/g, "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, n);
const toast = (t) => {
  const b = $("[data-toast]");
  b.textContent = t;
  b.classList.add("on");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => b.classList.remove("on"), 3600);
};
/* 이 기기에 담아 두기. 저장을 막아 둔 브라우저에서는 없는 셈 친다 */
const keep = {
  read(key, none) {
    try {
      return JSON.parse(localStorage.getItem(key)) ?? none;
    } catch {
      return none;
    }
  },
  write(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch {
      return false;
    }
  },
};
/* 「네이버 AI탭과 챗GPT가」처럼 조사까지 붙인다. site/words.py 의 who() 와 같다. ais 는 [[주소, 이름], …] */
const who = (ids, ais) => {
  const n = ais.filter(([id]) => ids.includes(id)).map(([, name]) => name),
    open = (x) => !/^네이버/.test(x);
  if (n.length === ais.length) return `AI ${n.length}개가 모두`;
  const last = n[n.length - 1],
    prev = n[n.length - 2],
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

/* 공유 창이 있으면 공유 창으로, 없으면 링크를 복사한다. 무엇을 했는지 돌려주고, 그만두었으면 빈 글 */
const COPIED = "링크를 복사했어요. 카톡이나 문자에 붙여 넣어 보내세요.";
const give = async (title, text, url) => {
  try {
    if (navigator.share) {
      await navigator.share({ title, text, url });
      return "보냈어요.";
    }
  } catch (e) {
    if (e.name === "AbortError") return "";
  }
  try {
    await navigator.clipboard.writeText(`${text}\n${url}`);
  } catch {
    prompt("이 링크를 복사해서 보내 주세요.", url);
  }
  return COPIED;
};
const giveAndTell = async (...what) => {
  if ((await give(...what)) === COPIED) toast(COPIED);
};

/* 1. 찾기 */
function finder(form) {
  const input = $("input", form),
    panel = $("[data-panel]", form),
    list = $("[data-hits]", form),
    tell = teller($("[data-state]", form), "다시 불러오기"),
    mine = form.getAttribute("action");
  let rows = null; // 아직 못 받았으면 null
  const get = async () => {
    if (rows) return;
    try {
      const all = await load("n/shops.json", () => tell("가게 이름을 불러오고 있어요."));
      rows = all.map(([name, what, path]) => ({ name, what, href: root + path, key: norm(name) }));
      tell("");
    } catch {
      tell(
        offline()
          ? "인터넷이 끊겨서 가게 이름을 못 불러왔어요."
          : "가게 이름을 못 불러왔어요. 직접 만들어 보내거나 다시 불러와 보세요.",
        get,
      );
    }
    show();
  };
  /* 고른 동네의 가게를 먼저, 그다음 이름이 앞에서부터 맞는 가게를 */
  const find = (q) => {
    const here = myTown.get()?.name,
      near = (r) => !!here && r.what.startsWith(`${here} `);
    return rows
      .filter((r) => r.key.includes(q))
      .sort((a, b) => near(b) - near(a) || b.key.startsWith(q) - a.key.startsWith(q) || a.key.length - b.key.length);
  };
  const fresh = (name) => ({
    name: `「${name}」 직접 만들기`,
    what: rows ? "목록에 없는 가게" : "",
    href: `${mine}#n=${encodeURIComponent(name)}`,
  });
  function show() {
    const name = clean(input.value, 14),
      q = norm(name),
      hits = rows && q ? find(q).slice(0, 5) : [];
    panel.hidden = !name;
    list.replaceChildren(
      ...(name ? [...hits, fresh(name)] : []).map((r) =>
        tag(
          "li",
          {},
          tag("a", { href: r.href }, tag("b", { textContent: r.name }), tag("span", { textContent: r.what })),
        ),
      ),
    );
    if (rows)
      tell(q && !hits.length ? "최근 추천과 백년가게 명단에 없는 이름이에요. 직접 만들어 보낼 수 있어요." : "");
  }
  input.addEventListener("focus", get);
  input.addEventListener("input", () => {
    show();
    get();
  });
  addEventListener("online", () => input.value && get());
  addEventListener("click", (e) => {
    if (!form.contains(e.target)) panel.hidden = true;
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = clean(input.value, 14);
    if (!name) {
      input.focus();
      toast("가게 이름을 적어 주세요.");
      return;
    }
    await get();
    const same = (rows || []).filter((r) => r.key === norm(name));
    if (!rows || same.length > 1) show();
    else location.href = (same[0] || fresh(name)).href;
  });
}

/* 2. 동네. 그 동네 페이지(r/…/)를 받아 첫머리 한 줄과 가게 줄만 옮겨 온다 */
function townPicker(sheet) {
  const button = $("[data-where]"),
    lead = $("[data-lead]"),
    part = $("[data-town-street]"),
    tell = teller($("[data-town-state]"), "다시 불러오기"),
    all = [lead.innerHTML, part.innerHTML]; // 전국
  let turn = 0;
  const put = (words, shops) => {
    lead.innerHTML = words;
    part.innerHTML = shops;
    part.classList.remove("wait");
    tell("");
    $$(".turn", part).forEach(slides);
    $$(".shop", part).forEach((s) => near.observe(s)); // 그림은 눈앞에 올 때 받는다(site/templates/base.html)
  };
  const go = async (town) => {
    const mark = ++turn;
    myTown.set(town);
    button.textContent = town?.name || "전국";
    for (const a of $$("[data-town]", sheet))
      a.dataset.town === (town?.key || "") ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current");
    if (!town) return put(...all);
    part.classList.add("wait");
    try {
      const page = await load(`r/${town.key}/`, () => mark === turn && tell(`${town.name} 가게를 불러오고 있어요.`), "text"),
        doc = new DOMParser().parseFromString(page, "text/html");
      if (mark === turn) put($("[data-lead]", doc).innerHTML, $("[data-town-street]", doc).innerHTML);
    } catch {
      if (mark !== turn) return;
      part.classList.remove("wait");
      tell(offline() ? "인터넷이 끊겨서 동네 가게를 못 불러왔어요." : `${town.name} 가게를 못 불러왔어요.`, () => go(town));
    }
  };
  button.addEventListener("click", (e) => {
    if (!sheet.showModal) return; // 창을 못 띄우는 브라우저에서는 동네별 페이지로 간다
    e.preventDefault();
    sheet.showModal();
  });
  sheet.addEventListener("click", (e) => {
    const a = e.target.closest("[data-town]");
    if (a) {
      e.preventDefault();
      go(a.dataset.town ? { key: a.dataset.town, name: a.firstChild.textContent } : null);
    }
    if (a || e.target === sheet || e.target.closest("[data-shut]")) sheet.close();
  });
  const was = myTown.get();
  if (was && $(`[data-town="${was.key}"]`, sheet)) go(was); // 지난번에 고른 동네. 이번 주에 새 가게가 없는 동네면 전국
}
const myTown = {
  get: () => keep.read("hwahwan.town", null),
  set: (town) => keep.write("hwahwan.town", town),
};

/* 새 주 측정이 이틀 넘게 늦으면 지금 보이는 것이 어느 주인지 알린다. 하루 API 몫이 모자라 일부만 받은 주는 site/templates/home.html 이 첫 HTML 에 적는다 */
function lateWeek(p) {
  if (Date.now() > Date.parse(`${p.dataset.due}T00:00+09:00`) + 1728e5)
    p.textContent = `이번 주 업데이트가 늦어지고 있어요. 지금은 ${p.dataset.week}에 측정한 가게가 보여요.`;
}

/* 3. 보낸 화환. 이 기기에만 두고 서버로 보내지 않는다. 한 가게에 하나, 서른 개까지 */
const sent = {
  all: () => keep.read("hwahwan.sent", []),
  save: (list) => keep.write("hwahwan.sent", list.slice(0, 30)),
  add: (one) => sent.save([one, ...sent.all().filter((x) => x.id !== one.id)]),
  drop: (id) => sent.save(sent.all().filter((x) => x.id !== id)),
};
/* 이번 주에 그 가게를 추천한 AI 들. 알 수 없으면 null */
const calledNow = async (x, table) => {
  if (x.house) return [];
  if (x.town) return (await lookup(x.town, x.kind, x.name, table.ais))?.ids ?? null;
  return x.at in table.now ? called(table.now[x.at], table.ais) : null;
};
/* [화면에 적을 말, 사장님께 보낼 말] */
const news = (x, ids, table) => {
  const boss = `${x.name} 사장님, `;
  if (x.house) return ["우리 집에 보낸 화환이에요.", `${x.name}에 화환 왔습니다`];
  if (!ids)
    return [
      x.at ? "보낸 지 오래돼서 이제 확인하지 않아요." : "동네를 고르지 않아서 추천은 확인하지 않아요.",
      `${boss}저 또 갈게요.`,
    ];
  if (ids.length) {
    const by = `${who(ids, table.ais)} 추천했어요`;
    if (table.week === x.week) return [`${by}.`, `${boss}이번 주에 ${by}.`];
    return x.had.length
      ? [`이번 주에도 ${by}.`, `${boss}이번 주에도 ${by}.`]
      : [`드디어 ${by}!`, `${boss}드디어 ${by}!`];
  }
  return x.had.length
    ? ["이번 주 추천에서 빠져서 꽃이 시들었어요.", `${boss}이번 주 추천에서는 빠졌어요. 그래도 저는 또 갈게요.`]
    : ["아직 추천에 없는 가게예요.", `${boss}AI는 아직 몰라도 저는 알아요.`];
};
/* 그 가게의 화환이나 꽃. 이번 주에도 추천한 AI 의 꽃을 먼저 고르고, 모두 빠졌으면 시든 꽃 */
const bloom = (x, ids) => (ids?.length ? ids[0] : x.had.length ? x.had[0] + (ids ? "-dry" : "") : "wild");
const picture = (what, width, height) => tag("img", { src: `${root}static/img/${what}.webp`, alt: "", width, height });
function sentList(part) {
  const list = $("[data-list]", part),
    tell = teller($("[data-state]", part), "다시 확인하기");
  const row = (x, ids, table) => {
    const [line, words] = table ? news(x, ids, table) : ["", `${x.name} 사장님, 화환 왔습니다`];
    return tag(
      "li",
      {},
      tag(
        "a",
        { className: "row", href: x.url },
        tag("b", {}, picture(`m-${bloom(x, ids)}`, 60, 112)),
        tag("strong", { textContent: x.name }),
        tag("span", { className: "line", textContent: line }),
        tag("span", {
          textContent:
            `${x.on}에 보냄` +
            (ids && !x.house ? `. ${table.day} 측정${table.week === x.week ? `, ${table.monday} 월요일에 다시 확인` : ""}` : ""),
        }),
      ),
      tag(
        "div",
        { className: "do" },
        ...(ids && x.ask ? [tag("a", { className: "link", href: x.ask, textContent: "GenRank.com 답변" })] : []),
        tag("button", {
          type: "button",
          className: "link",
          textContent: "소식 보내기",
          onclick: () => giveAndTell(x.name, words, x.url),
        }),
        tag("button", {
          type: "button",
          className: "link quiet",
          textContent: "지우기",
          ariaLabel: `${x.name} 화환 지우기`,
          onclick: () => {
            sent.drop(x.id);
            draw();
          },
        }),
      ),
    );
  };
  async function draw() {
    const all = sent.all();
    $("[data-none]", part).hidden = all.length > 0;
    $("[data-some]", part).hidden = list.hidden = !all.length;
    if (!all.length) return tell("");
    try {
      const table = await load("n/now.json", () => tell("이번 주 추천을 확인하고 있어요.")),
        found = await Promise.all(all.map((x) => calledNow(x, table)));
      list.replaceChildren(...all.map((x, i) => row(x, found[i], table)));
      tell("");
    } catch {
      list.replaceChildren(...all.map((x) => row(x, null, null)));
      tell(
        offline() ? "인터넷이 끊겨서 이번 주 추천을 확인하지 못했어요." : "이번 주 추천을 확인하지 못했어요.",
        draw,
      );
    }
  }
  draw();
}
/* 첫 화면 맨 위 한 줄. 보낸 화환 가운데 시든 것이 있으면 그것부터 알린다 */
async function sentStrip(strip) {
  const all = sent.all();
  if (!all.length) return;
  let words = `보낸 화환 ${all.length}개`,
    pick = [all[0], null];
  try {
    const table = await load("n/now.json"),
      found = await Promise.all(all.map((x) => calledNow(x, table))),
      dry = all.findIndex((x, i) => x.had.length && found[i] && !found[i].length),
      up = all.findIndex((x, i) => !x.had.length && found[i]?.length),
      at = dry >= 0 ? dry : up >= 0 ? up : 0;
    pick = [all[at], found[at]];
    words = dry >= 0 ? `${all[at].name} 꽃이 시들었어요` : up >= 0 ? `${all[at].name}, 드디어 추천됐어요` : `${all[at].name} 꽃은 아직 그대로예요`;
  } catch {
    /* 못 받아도 보낸 화환으로 가는 길은 보여 준다 */
  }
  strip.replaceChildren(picture(`t-${bloom(...pick)}`, 32, 32), tag("span", { textContent: words }), tag("b", { textContent: "보낸 화환" }));
  strip.hidden = false;
}

/* 옆으로 넘기는 가게 줄 */
function slides(bar) {
  const row = bar.previousElementSibling,
    items = [...row.children],
    prev = $("[data-prev]", bar),
    next = $("[data-next]", bar),
    step = () => (items[1] ? items[1].offsetLeft - items[0].offsetLeft : row.clientWidth),
    seen = () => Math.max(1, Math.floor((row.clientWidth - items[0].offsetLeft + row.offsetLeft) / step())); // 온전히 보이는 가게 수
  const show = () => {
    const first = Math.min(items.length, Math.round(row.scrollLeft / step()) + 1),
      last = Math.min(items.length, first + seen() - 1);
    $("[data-count]", bar).textContent = `${first < last ? `${first}~${last}` : first} / ${items.length}`;
    prev.setAttribute("aria-disabled", row.scrollLeft < 8); // disabled 로 막으면 자판 초점이 사라진다
    next.setAttribute("aria-disabled", row.scrollLeft + row.clientWidth > row.scrollWidth - 8);
  };
  const go = (b, d) => {
    if (b.getAttribute("aria-disabled") !== "true") row.scrollBy({ left: d * seen() * step(), behavior: "smooth" });
  };
  prev.addEventListener("click", () => go(prev, -1));
  next.addEventListener("click", () => go(next, 1));
  row.addEventListener("scroll", show, { passive: true });
  addEventListener("resize", show);
  show();
}

/* 저절로 움직이는 것은 처음 눈에 들어올 때 한 번뿐이다. 눈앞에 오기 직전에 ready 를, 거의 다 보이면 go 를 부른다. 움직임을 끈 기기에서는 처음 모습 그대로 둔다 */
function once(spot, ready, go) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const watch = (options, then) => {
    const eye = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return;
      eye.disconnect();
      then();
    }, options);
    eye.observe(spot);
  };
  watch({ rootMargin: "0px 0px 300px" }, () => {
    if (spot.getBoundingClientRect().top < innerHeight) return; // 이미 보이고 있으면 바꾸지 않는다
    ready();
    watch({ threshold: 0.7 }, go);
  });
}

/* 보내기 단추. 제자리가 화면 밖이거나 위에 붙은 화환에 가리면 화면 아래에 붙인다. 화환이 위에서 차지하는 높이는 너비의 0.94배다 */
function dock(d) {
  const eye = new IntersectionObserver(([e]) => d.classList.toggle("is-up", e.intersectionRatio < 0.99), {
    threshold: [0, 0.99],
    rootMargin: `-${Math.round(innerWidth * 0.94)}px 0px 0px`,
  });
  eye.observe(d);
}

/* 계산대 사진. 휴대폰은 한자리에 있고 문구를 고르는 손님, 계산대, 사장님으로 둘레만 바뀐다. 한 번 저절로 넘어간 뒤에는 누른 장면에 머문다 */
function story(box) {
  let timer = 0;
  const steps = $$("[data-step]", box);
  const show = (at) => {
    box.dataset.at = at;
    if (at != 2) box.dataset.page = at;
    for (const b of steps) b.setAttribute("aria-pressed", b.dataset.step == at);
  };
  const play = ([at, sec], ...rest) => {
    show(at);
    if (rest.length) timer = setTimeout(() => play(...rest), sec * 1000);
  };
  for (const b of steps)
    b.addEventListener("click", () => {
      clearTimeout(timer);
      show(b.dataset.step);
    });
  show(2);
  once(
    $("figure", box),
    () => show(1),
    () => play([1, 1.8], [2, 3.4], [3, 3], [2]),
  );
}

/* 화환 열 개. 이번 주에 빠진 몫만큼 차례로 시든다 */
function wilt(row) {
  once(
    row,
    () => {
      $$('img[src*="-dry"]', row).forEach((img, i) => {
        const was = tag("img", { src: img.getAttribute("src").replace("-dry", ""), alt: "", className: "was" });
        was.style.setProperty("--i", i);
        img.after(was);
      });
      row.classList.add("fresh");
    },
    () => row.classList.remove("fresh"),
  );
}

/* 전국 백년가게에서 이름으로 찾기 */
function starFinder(form) {
  const folds = $$(".folds details").map((d) => [d, $$("li", d).map((li) => [li, norm($("strong", li).textContent)])]);
  form.hidden = false;
  $("input", form).addEventListener("input", (e) => {
    const q = norm(e.target.value);
    let hits = 0;
    for (const [fold, rows] of folds) {
      let here = 0;
      for (const [li, name] of rows) {
        li.hidden = !!q && !name.includes(q);
        here += !li.hidden;
      }
      fold.hidden = !here;
      fold.open = !!q && here > 0;
      hits += here;
    }
    $("[data-hits]", form).textContent = !q
      ? ""
      : hits
        ? `${hits}곳 찾았어요.`
        : "명단에 없는 가게예요. 「직접 만들기」에서 보낼 수 있어요.";
  });
}

/* 어느 쪽에서나 */
lost.forEach(again);
addEventListener("error", (e) => again(e.target), true);
$$(".turn").forEach(slides);
$$("[data-story]").forEach(story);
$$("[data-dock]").forEach(dock);
$$(".ten").forEach(wilt);
$$("[data-go]").forEach(finder);
$$("[data-towns]").forEach(townPicker);
$$("[data-find]").forEach(starFinder);
$$("[data-sent]").forEach(sentList);
$$("[data-strip]").forEach(sentStrip);
$$("[data-due]").forEach(lateWeek);
if (!data) return; // 여기부터는 화환이 놓인 쪽(가게, 백년가게, 직접 만들기)에서만 쓴다

/* 4. 리본. 글씨 자리 셈은 site/scene.py 의 letters() 와 같다 */
const ROOM = 536,
  cells = (w) => w.trim().match(/[A-Za-z0-9]{1,3}|\s+|[^]/gu) || [];
function letter(side, words) {
  const cs = cells(words),
    blank = (c) => !c.trim(),
    units = cs.reduce((n, c) => n + (blank(c) ? 0.45 : 1), 0) || 1,
    fs = Math.min(47, ROOM / (units * 1.06)),
    step = Math.min(fs * 1.28, ROOM / units);
  $$(`[data-ribbon=${side}]`).forEach((g) => {
    let at = Math.max(0, (ROOM - units * step) * 0.32) + fs * 0.9;
    g.replaceChildren(
      ...cs.flatMap((c) => {
        if (blank(c)) {
          at += step * 0.45;
          return [];
        }
        const t = document.createElementNS(NS, "text");
        t.setAttribute("y", at);
        t.setAttribute("font-size", fs * (c.length === 1 ? 1 : c.length === 2 ? 0.94 : 0.7));
        t.textContent = c;
        at += step;
        return [t];
      }),
    );
  });
}

/* 공직 이름을 빌리면 경범죄 처벌법에 걸린다(2017년 장난 화환 범칙금 8만 원) */
const OFFICE =
  /(대통령|국무총리|장관|차관|국회의원|도지사|구청장|군수|경찰청|경찰서|검찰|경호실|대법원|헌법재판|국세청|금융위|금감원|소방서장|교육감|주석|위원장)/;
const RUDE = /(씨발|시발|ㅅㅂ|병신|ㅂㅅ|개새|좆|지랄|꺼져|망해|뒤져|쓰레기)/;
const mine = data.page === "mine",
  received = () => document.body.classList.contains("is-got"),
  now = {
    name: data.name,
    say: data.say,
    from: "단골 일동",
    kind: "식당",
    town: "",
    had: data.had || [],
    face: $(".view .scene").dataset.store,
  };
const say = $("#say"),
  from = $("#from"),
  nameBox = $("#name"),
  townBox = $("#town"),
  warn = $("[data-warn]");
const bad = () => {
  const t = [now.from, now.say, now.name].map((x) => x.replace(/\s/g, ""));
  return t.some((x) => OFFICE.test(x))
    ? "공직자 이름으로 보내면 장난이어도 처벌받을 수 있어서 막아 뒀어요."
    : t.some((x) => RUDE.test(x))
      ? "축하 화환에는 못 쓰는 말이에요."
      : "";
};
const call = () => (now.kind === "집" ? `${now.name}에 화환 왔습니다` : `${now.name} 사장님, 화환 왔습니다`);
const draw = () => {
  letter("say", now.say);
  letter("from", now.from);
  if (warn) warn.textContent = bad();
};
const link = () => {
  const q = new URLSearchParams();
  if (mine) {
    q.set("n", now.name);
    q.set("k", now.kind);
    q.set("s", now.face);
    if (now.town && now.kind !== "집") q.set("t", now.town);
  }
  q.set("r", now.say);
  q.set("f", now.from);
  return `${data.url}#${q}`;
};

/* 받은 화환 펼치기. 쓴 말과 이름은 주소의 # 뒤에만 있어 서버로 가지 않는다 */
const h = Object.fromEntries(new URLSearchParams(location.hash.slice(1)));
if (h.r || h.f) {
  const it = { say: clean(h.r || data.say, 14), from: clean(h.f || "단골", 12) };
  if (mine)
    Object.assign(it, {
      name: clean(h.n, 14) || data.name,
      kind: Object.values(data.stores).some((s) => s.kind === h.k) || h.k === "집" ? h.k : "식당",
      town: [...(townBox?.options || [])].some((o) => o.value === h.t) ? h.t : "",
      face: data.stores[h.s] ? h.s : now.face,
    });
  if (!Object.values(it).some((t) => OFFICE.test(t) || RUDE.test(t))) {
    Object.assign(now, it);
    document.body.classList.add("is-got");
    $("[data-from]").textContent = now.from;
    document.title = call();
    if (mine) {
      townBox.value = now.town;
      $("[data-title]").textContent = call().replace(now.kind === "집" ? "에 " : ", ", (m) => `${m.trim()}\n`);
    }
  }
}
addEventListener("hashchange", () => {
  if (/[#&][rf]=/.test(location.hash)) location.reload(); // 같은 탭에서 다른 화환 링크를 열었을 때
});
$$('a[href="#said"]').forEach((a) =>
  a.addEventListener("click", (e) => {
    e.preventDefault(); // 주소가 #said 로 바뀌면 새로 고쳤을 때 받은 화환이 사라진다
    $("#said").scrollIntoView({ behavior: "smooth" });
  }),
);

/* 리본 문구와 보내는 분 */
const press = (all, b) => all.forEach((o) => o.setAttribute("aria-pressed", o === b));
$$("[data-say]").forEach((b, _, all) =>
  b.addEventListener("click", () => {
    press(all, b);
    say.value = "";
    now.say = b.dataset.say;
    draw();
  }),
);
say?.addEventListener("input", () => {
  const v = clean(say.value, 14),
    all = $$("[data-say]");
  press(all, v ? null : all.find((o) => o.dataset.say === data.say));
  now.say = v || data.say;
  draw();
});
from?.addEventListener("input", () => {
  now.from = clean(from.value, 12) || "단골 일동";
  draw();
});

/* 5. 직접 만들기: 간판, 꽃, 이번 주 추천에서 이름 찾기 */
if (mine) {
  const ais = data.ais;
  let turn = 0;
  const faces = () => Object.keys(data.stores).filter((k) => data.stores[k].kind === now.kind);

  /* 추천한 AI 들의 꽃을 자리마다 나눠 꽂는다. 아무도 추천하지 않았으면 들꽃 */
  const plant = (ids) => {
    const [x, y, w, h] = data.box,
      list = ais.map(([id]) => id).filter((a) => ids.includes(a)),
      use = list.length ? list : ["wild"],
      pic = (k) => `${root}static/img/w-${k}.webp`;
    now.had = list;
    let seed = [...now.name].reduce((n, c) => (n * 31 + c.codePointAt(0)) >>> 0, 7);
    const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296,
      order = data.cells
        .map((_, i) => [rnd(), i])
        .sort((a, b) => a[0] - b[0])
        .map((p) => p[1]);
    $$("[data-flowers]").forEach((g, n) => {
      g.innerHTML = use
        .map((a, i) => {
          const at = `href="${pic(a)}" x="${x}" y="${y}" width="${w}" height="${h}"`;
          return i
            ? `<clipPath id="k${n}-${i}"><path d="${order
                .filter((_, j) => j % use.length === i)
                .map((c) => data.cells[c])
                .join("")}"/></clipPath><image ${at} clip-path="url(#k${n}-${i})"/>`
            : `<image ${at}/>`;
        })
        .join("");
    });
  };

  const board = async () => {
    const pool = faces();
    if (!pool.includes(now.face)) now.face = pool.find((k) => !data.stores[k].until) || pool[0];
    $("[data-face]").hidden = pool.length < 2;
    const key = now.face,
      s = data.stores[key],
      svg = $(".view .scene"),
      t = $("[data-sign]", svg),
      [x, y, w, h] = s.sign,
      face = ["sign", "ribbon"].includes(s.font) ? s.font : "Pretendard";
    $("[data-front]", svg).setAttribute("href", `${root}static/img/${key}.webp`);
    try {
      await document.fonts.load(`${s.weight || 400} 40px ${face}`, now.name);
    } catch {
      /* 글꼴이 늦으면 기본 글꼴로 잰다 */
    }
    const pen = document.createElement("canvas").getContext("2d");
    pen.font = `${s.weight || 400} 100px ${face},sans-serif`;
    const fs = Math.min(
      h * (s.tall || 0.62),
      (w * 0.9) / (pen.measureText(now.name || " ").width / 100 + now.name.length * (s.gap || 0)),
    );
    for (const [k, v] of Object.entries({
      x: x + w / 2,
      y: y + h / 2 + fs * 0.355,
      "font-size": fs,
      fill: s.ink,
      "font-family": `${face},Pretendard,sans-serif`,
      "font-weight": s.weight || 400,
      "letter-spacing": `${s.gap || 0}em`,
      opacity: s.opacity || 0.93,
    }))
      t.setAttribute(k, v);
    t.style.mixBlendMode = s.blend || "multiply";
    t.textContent = now.name;
    const [a, b, k] = s.wreath || [258, 320, 0.7];
    $("[data-wreath]", svg).setAttribute("transform", `translate(${a} ${b})scale(${k})`);
  };

  /* 추천에 있는 가게에 「AI야 여기도 있다」는 맞지 않는다. 아직 고르지 않은 기본 문구와 첫 단추를 바꿔 둔다 */
  const plain = data.say;
  const suggest = (listed) => {
    const was = data.say,
      next = listed ? data.listed : plain,
      b = $("[data-say]");
    if (was === next || received()) return;
    data.say = b.dataset.say = b.textContent = next;
    if (now.say === was) {
      now.say = next;
      draw();
    }
  };

  /* 고른 동네의 이번 주 추천에서 찾는다. 찾는 중, 없음, 기록 없음, 못 받음을 저마다 알린다 */
  const look = async () => {
    const mark = ++turn,
      late = () => mark !== turn;
    const tell = (words, ids = []) => {
      if (late()) return;
      $$("[data-found],[data-found2]").forEach((p) =>
        p.replaceChildren(...[words].flat().map((w) => w.cloneNode?.(true) ?? w)),
      );
      plant(ids);
      suggest(ids.length > 0);
    };
    $("[data-townbox]").hidden = now.kind === "집";
    if (now.kind === "집") return tell("우리 집은 AI 추천에 나올 일이 없으니 들꽃으로 꽂았어요.");
    if (!now.town) return tell("동네를 고르면 AI 추천에서 찾아 드려요.");
    const town = townBox.selectedOptions[0].textContent,
      source = [
        " ",
        tag("a", { href: `${data.gen}/r/${now.town}`, textContent: `GenRank.com ${town} 지수` }),
        `, ${data.day} 측정`,
      ];
    try {
      const it = await lookup(now.town, now.kind, now.name, ais, () => tell("찾고 있어요."));
      if (!it) return tell([`${town} ${now.kind} 추천은 아직 기록이 없어요.`, ...source]);
      return it.ids.length
        ? tell([`이번 주에 ${who(it.ids, ais)} 추천한 가게예요!`, ...source], it.ids)
        : tell([`이번 주 ${town} ${now.kind} 추천 ${it.n}곳에는 없어요. 들꽃으로 꽂아 뒀어요.`, ...source]);
    } catch {
      if (late()) return;
      tell(offline() ? "인터넷이 끊겨서 찾지 못했어요. " : "추천 목록을 불러오지 못했어요. ");
      $("[data-found]").append(
        tag("button", { type: "button", className: "link", textContent: "다시 찾기", onclick: look }),
      );
    }
  };
  let wait;
  const later = (f) => {
    clearTimeout(wait);
    wait = setTimeout(f, 260);
  };

  const asked = clean(h.n || new URLSearchParams(location.search).get("n"), 14);
  if (asked && !received()) {
    nameBox.value = asked; // 첫 화면에서 적고 넘어온 이름
    now.name = asked;
  }
  $$("[data-kind]").forEach((b, _, all) =>
    b.addEventListener("click", () => {
      press(all, b);
      now.kind = b.dataset.kind;
      if (!nameBox.value) now.name = now.kind === "집" ? "엄마네 부엌" : "단골집";
      board();
      look();
    }),
  );
  $("[data-face]").addEventListener("click", () => {
    const f = faces();
    now.face = f[(f.indexOf(now.face) + 1) % f.length];
    board();
  });
  nameBox.addEventListener("input", () => {
    now.name = clean(nameBox.value, 14) || (now.kind === "집" ? "엄마네 부엌" : "단골집");
    board();
    draw();
    later(look);
  });
  townBox.addEventListener("change", () => {
    now.town = townBox.value;
    look();
  });
  board();
  look();
}
draw();

/* 6. 보내기, 감사 인사, 인쇄. 보낸 화환은 이 기기에 담아 두고 월요일에 다시 볼 수 있게 한다 */
const blocked = () => {
  if (mine && !received() && !nameBox.value.trim()) {
    nameBox.focus();
    toast("가게 이름을 먼저 적어 주세요.");
    return true;
  }
  if (bad()) {
    warn.scrollIntoView({ block: "center" });
    return true;
  }
  return false;
};
const after = $("[data-after]");
const store = (done = "") => {
  if (received()) return;
  const day = new Date(),
    house = now.kind === "집";
  after.hidden = !sent.add({
    id: mine ? `mine/${now.name}/${house ? "" : now.town}` : data.at,
    at: mine ? "" : data.at,
    name: now.name,
    kind: now.kind,
    town: house ? "" : now.town,
    house,
    ask: data.ask || (now.town && !house ? `${data.gen}/r/${now.town}` : ""), // 이 가게를 찾은 GenRank.com 쪽
    had: now.had,
    week: data.week,
    on: `${day.getMonth() + 1}월 ${day.getDate()}일`,
    url: link(),
  });
  $("[data-after-done]", after).textContent = done;
  $("[data-after-name]", after).textContent = now.name;
  $("[data-after-next]", after).hidden = house;
};
$("[data-send]")?.addEventListener("click", async () => {
  if (blocked()) return;
  const done = await give(call(), `${call()} - ${now.from}`, link());
  if (done) store(done);
  if (after.hidden && done === COPIED) toast(COPIED); // 저장을 막아 둔 브라우저에서도 복사했다는 말은 보인다
});
$("[data-after-close]")?.addEventListener("click", () => (after.hidden = true));
$("[data-thanks]")?.addEventListener("click", () =>
  giveAndTell("화환 잘 받았습니다", `${now.from} 님, 화환 잘 받았습니다! - ${now.name}`, link()),
);

/* 리본 문구가 적힌 화환을 사진 한 장으로. 화면의 SVG 에 쓰인 것(그림, 꽃 자리 오리기, 글씨, 그림자)만 캔버스에 옮겨 그린다. 서버로는 보내지 않는다 */
const loaded = (src) =>
  new Promise((ok, no) => {
    const i = new Image();
    i.onload = () => ok(i);
    i.onerror = no;
    i.src = src;
  });
async function paint(x, e, m, multiply = false) {
  const num = (k) => +(e.getAttribute(k) || 0),
    kind = e.tagName,
    moves = e.transform?.baseVal;
  for (let i = 0; i < (moves?.numberOfItems || 0); i++) m = m.multiply(moves.getItem(i).matrix);
  multiply ||= e.style?.mixBlendMode === "multiply";
  if (kind === "use") return paint(x, $(e.getAttribute("href")), m);
  if (kind === "svg" || kind === "g") {
    for (const inner of e.children) await paint(x, inner, m, multiply);
    return;
  }
  const pic = kind === "image" && (await loaded(e.getAttribute("href")));
  x.save();
  x.setTransform(m);
  if (multiply) x.globalCompositeOperation = "multiply";
  if (pic) {
    const cut = /#([^)"]+)/.exec(e.getAttribute("clip-path") || "");
    if (cut) x.clip(new Path2D($("path", document.getElementById(cut[1])).getAttribute("d")));
    x.drawImage(pic, num("x"), num("y"), num("width"), num("height"));
  } else if (kind === "text") {
    const s = getComputedStyle(e);
    x.font = `${s.fontWeight} ${num("font-size")}px ${s.fontFamily}`;
    x.fillStyle = s.fill;
    x.globalAlpha = +s.opacity;
    x.textAlign = "center";
    if ("letterSpacing" in x && s.letterSpacing !== "normal") x.letterSpacing = s.letterSpacing;
    x.fillText(e.textContent, num("x"), num("y"));
  } else if (kind === "ellipse") {
    const soft = x.createRadialGradient(0, 0, 0, 0, 0, 1); // 화환 다리 밑 그림자
    soft.addColorStop(0.2, "rgba(23, 17, 12, 0.42)");
    soft.addColorStop(1, "rgba(23, 17, 12, 0)");
    x.translate(num("cx"), num("cy"));
    x.scale(num("rx") * 1.12, num("ry") * 2.2);
    x.fillStyle = soft;
    x.fillRect(-1, -1, 2, 2);
  }
  x.restore();
}
/* 사진 아래에 붙이는 흰 띠. 누구에게 온 화환인지, 언제 어느 AI 가 추천했는지, 무엇이 그림인지 적는다 */
const STRIP = 150;
function strip(x, W, top, drawn) {
  const write = (words, y, size, face, ink) => {
      x.fillStyle = ink;
      do x.font = `${size}px ${face}`;
      while (x.measureText(words).width > W - 80 && (size -= 2) > 12);
      x.fillText(words, 40, top + y);
    },
    home = (location.host + root).replace(/\/$/, "");
  x.fillStyle = "#fff";
  x.fillRect(0, top, W, STRIP);
  write(call(), 60, 46, "ribbon, serif", "#161514");
  if (data.note) write(`${data.note} 출처: GenRank.com`, 98, 24, "body, Pretendard, sans-serif", "#66625c");
  write(`${drawn} ${home}`, data.note ? 130 : 102, 24, "body, Pretendard, sans-serif", "#66625c");
}
const fontsReady = () => Promise.all(["47px ribbon", "80px sign", "400 24px body", "700 80px body"].map((f) => document.fonts.load(f, now.name + now.say + now.from)));
const toFile = async (paper, what) => {
  const it = await new Promise((ok) => paper.toBlob(ok, "image/jpeg", 0.9));
  return new File([it], `${now.name}_${what}.jpg`, { type: "image/jpeg" });
};
async function photo() {
  const W = 1080,
    paper = tag("canvas", { width: W, height: 1290 + STRIP }),
    x = paper.getContext("2d"),
    k = W / 864; // 그림은 864×1152 이고 맨 위 120은 쓰지 않는다(site/scene.py 의 TOP)
  draw(); // 글자마다 자리가 하나씩인 꼴로 맞춘다
  await fontsReady();
  x.fillStyle = "#fff";
  x.fillRect(0, 0, W, paper.height);
  await paint(x, $(".view .scene"), new DOMMatrix([k, 0, 0, k, 0, -120 * k]));
  strip(x, W, 1290, now.kind === "집" ? "그림은 AI로 만들었어요." : "가게 그림은 AI로 만들었어요.");
  return toFile(paper, "화환");
}
const canGiveFile = () => {
  try {
    return !!navigator.canShare?.({ files: [new File([""], "a.jpg", { type: "image/jpeg" })] });
  } catch {
    return false;
  }
};
/* 만든 사진을 건넨다. 공유 창이 있으면 공유 창으로, 컴퓨터에서는 파일로, 카톡 안의 브라우저처럼 둘 다 안 되는 곳에서는 길게 눌러 저장하게 띄운다.
   무엇을 했는지 돌려준다. 공유하다 그만두면 AbortError 를 던진다 */
const hand = async (file) => {
  if (canGiveFile()) {
    await navigator.share({ files: [file] });
    return "보냈어요.";
  }
  const src = URL.createObjectURL(file);
  if (matchMedia("(pointer: fine)").matches) {
    tag("a", { href: src, download: file.name }).click();
    return "사진을 저장했어요.";
  }
  const shut = tag("button", { type: "button", className: "btn", textContent: "닫기", onclick: () => box.remove() }),
    box = tag(
      "dialog",
      { className: "sheet" },
      tag("div", { className: "bar-top" }, tag("h2", { textContent: "사진을 길게 눌러 저장하세요" }), shut),
      tag("img", { src, alt: `${call()}. 리본 문구는 ${now.say}` }),
    );
  box.dataset.photoBox = "";
  document.body.append(box);
  box.showModal();
  return "";
};
/* 건넨 화환은 보낸 화환에 담고 무엇을 했는지 알린다 */
const handed = (done) => {
  if (!done) return;
  store(done);
  if (after.hidden) toast(done);
};
$$("[data-photo]").forEach((b) => {
  if (canGiveFile()) b.textContent = "사진으로 보내기";
  b.addEventListener("click", async () => {
    if (blocked()) return;
    b.disabled = true;
    try {
      handed(await hand(await photo()));
    } catch (e) {
      if (e.name !== "AbortError") toast("사진을 만들지 못했어요. 잠시 뒤 다시 눌러 주세요.");
    }
    b.disabled = false;
  });
});
$$("[data-print]").forEach((b) =>
  b.addEventListener("click", () => {
    if (blocked()) return;
    if (mine) $("[data-paperline]").textContent = `${call()} - ${now.from}`;
    window.print();
  }),
);

/* 7. 세우기: 휴대폰을 계산대에 똑바로 세우면 화환이 나타나고 「화환 왔습니다」 하고 말한다 */
const stand = $("[data-standbox]"),
  stage = $(".stage", stand);
let steady = 0,
  lock = null,
  talked = false,
  last = null;
const speak = () => {
  if (talked || !("speechSynthesis" in window)) return;
  talked = true;
  const u = new SpeechSynthesisUtterance(
    now.kind === "집" ? "화환 왔습니다." : `화환 왔습니다. ${now.name} 사장님 계세요?`,
  );
  u.lang = "ko-KR";
  u.rate = 1.05;
  speechSynthesis.cancel();
  speechSynthesis.speak(u);
};
const up = () => {
  if (stand.classList.contains("up")) return;
  const c = $(".paper .bare").cloneNode(true);
  $$("clipPath", c).forEach((p) => {
    const id = p.id;
    p.id = `s${id}`;
    $$(`[clip-path="url(#${id})"]`, c).forEach((i) => i.setAttribute("clip-path", `url(#s${id})`));
  });
  stage.replaceChildren(c);
  $("[data-tell]", stand).textContent = call().replace(", ", ",\n");
  stand.classList.add("up");
  navigator.vibrate?.(60);
  speak();
};
const tilt = (e) => {
  const b = Math.abs(e.beta ?? 0),
    g = Math.abs(e.gamma ?? 0);
  steady = b > 58 && b < 122 && g < 40 ? steady + 1 : 0;
  if (steady > 18 && !stand.classList.contains("up")) {
    up();
    store(); // 가게에서 정말 세워 보여 준 것이니 보낸 화환으로 담는다
    after.hidden = true;
  }
};
const shut = () => {
  stand.removeAttribute("open");
  stand.classList.remove("up");
  steady = 0;
  talked = false;
  removeEventListener("deviceorientation", tilt);
  lock?.release?.();
  lock = null;
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  document.documentElement.style.overflow = "";
  stage.replaceChildren();
  last?.focus();
};
const open = async (b) => {
  if (blocked()) return;
  last = b;
  stand.setAttribute("open", "");
  document.documentElement.style.overflow = "hidden";
  $("[data-up]", stand).focus();
  if ("speechSynthesis" in window) speechSynthesis.speak(new SpeechSynthesisUtterance("")); // 아이폰은 손으로 누른 순간에 소리를 열어 두어야 한다
  try {
    if (typeof DeviceOrientationEvent !== "undefined" && DeviceOrientationEvent.requestPermission)
      await DeviceOrientationEvent.requestPermission();
  } catch {
    /* 기울기를 못 읽으면 단추로 */
  }
  addEventListener("deviceorientation", tilt);
  try {
    lock = await navigator.wakeLock?.request("screen");
  } catch {
    /* 화면 켜 두기를 못 해도 이어 간다 */
  }
};
$$("[data-stand]").forEach((b) => b.addEventListener("click", () => open(b)));
$("[data-up]", stand).addEventListener("click", up);
$("[data-close]", stand).addEventListener("click", shut);
addEventListener("keydown", (e) => {
  if (e.key === "Escape" && stand.hasAttribute("open")) shut();
});

/* 8. 카메라. 진짜 가게를 비추면 그 앞에 화환이 선다. 움직임은 모두 snap.js 에 있고 여기서는 그림을 건네고 사진을 받는다 */
const camera = $("[data-snap]");
let lens;
/* 바탕이 없는 화환. 종이로 뽑을 때 쓰는 그림(.paper .bare, 130 40 600 1090)을 그대로 옮긴다 */
const wreath = async () => {
  const k = 1.4,
    c = tag("canvas", { width: 600 * k, height: 1090 * k });
  draw();
  await fontsReady();
  await paint(c.getContext("2d"), $(".paper .bare"), new DOMMatrix([k, 0, 0, k, -130 * k, -40 * k]));
  return c;
};
/* 화환을 뺀 가게 그림. 사진이 없어도 해 볼 수 있게 한다 */
const front = async () => {
  const c = tag("canvas", { width: 864, height: 1032 });
  for (const e of $(".view .scene").children) if (!e.matches("[data-wreath]")) await paint(c.getContext("2d"), e, new DOMMatrix([1, 0, 0, 1, 0, -120]));
  return c;
};
const finish = async (shot, shut) => {
  const paper = tag("canvas", { width: shot.width, height: shot.height + STRIP }),
    x = paper.getContext("2d");
  x.drawImage(shot, 0, 0);
  strip(x, shot.width, shot.height, "화환은 사진에 얹은 그림이에요.");
  const done = await hand(await toFile(paper, "가게앞"));
  shut();
  handed(done);
};
const aim = async (start) => {
  if (blocked()) return;
  const slow = setTimeout(() => toast("카메라를 준비하고 있어요."), 900);
  try {
    lens ||= import(new URL(`${root}static/snap.js`, document.baseURI)).then((m) => m.snap(camera, { wreath, front, finish }));
    await (await lens).open(start);
  } catch {
    lens = null;
    toast("카메라 화면을 못 불러왔어요. 잠시 뒤 다시 눌러 주세요.");
  } finally {
    clearTimeout(slow);
  }
};
if (canGiveFile()) $("[data-keep]", camera).textContent = "사진 보내기";
$$("[data-camera]").forEach((b) => b.addEventListener("click", () => aim(matchMedia("(pointer: coarse)").matches)));

/* 첫 화면의 「세워 보기」(#stand)와 「가게 앞에 세우기」(#snap)로 들어왔을 때 */
const fromHome = () => {
  const go = { "#stand": () => open($("[data-stand]")), "#snap": () => aim(false) }[location.hash];
  if (!go) return;
  history.replaceState(null, "", location.pathname);
  go();
};
addEventListener("hashchange", fromHome);
fromHome();
})();

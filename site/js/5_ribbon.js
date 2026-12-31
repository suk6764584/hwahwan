if (!data) return; // 여기부터는 화환이 놓인 쪽(가게, 백년가게, 직접 만들기)에서만 쓴다

/* 리본 글씨. 자리 셈은 site/scene.py 의 letters() 와 같다 */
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
  got = () => document.body.classList.contains("is-got"),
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

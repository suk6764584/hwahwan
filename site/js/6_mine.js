/* 직접 만들기: 간판, 꽃, 이번 주 추천에서 이름 찾기 */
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
    if (was === next || got()) return;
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
  if (asked && !got()) {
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

/* 화환 왔습니다: 리본 쓰기, 보내기, 계산대에 세우기, 종이로 뽑기, 내 단골집 찾기.
   리본에 쓴 말과 이름은 주소의 # 뒤에만 담겨 서버로 가지 않는다. */
(() => {
  const $ = (s, r = document) => r.querySelector(s),
    $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const NS = "http://www.w3.org/2000/svg",
    box = $("#data"),
    data = box ? JSON.parse(box.textContent) : null;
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

  /* 옆으로 넘기는 골목 */
  $$(".turn").forEach((bar) => {
    const row = bar.previousElementSibling,
      items = [...row.children],
      step = () => (items[1] ? items[1].offsetLeft - items[0].offsetLeft : row.clientWidth);
    const show = () => {
      $("[data-count]", bar).textContent =
        `${Math.min(items.length, Math.round(row.scrollLeft / step()) + 1)} / ${items.length}`;
    };
    const go = (d) => {
      const by = Math.max(1, Math.floor(row.clientWidth / step())) * step(),
        end = row.scrollLeft + row.clientWidth > row.scrollWidth - 8;
      row.scrollTo({ left: d > 0 && end ? 0 : row.scrollLeft + d * by, behavior: "smooth" });
    };
    $("[data-prev]", bar).addEventListener("click", () => go(-1));
    $("[data-next]", bar).addEventListener("click", () => go(1));
    row.addEventListener("scroll", show, { passive: true });
    show();
  });
  /* 새 주 자료가 늦으면 지금 보이는 것이 어느 주인지 알린다 */
  $$("[data-due]").forEach((p) => {
    if (Date.now() > Date.parse(`${p.dataset.due}T00:00+09:00`) + 1728e5)
      p.textContent = `이번 주 업데이트가 늦어지고 있어요. 지금은 ${p.dataset.week}에 측정한 가게가 보여요.`;
  });
  /* 첫 화면에서 단골집 이름으로 바로 세우기. 최근 몇 주에 처음 추천된 집이나 백년가게면 그 쪽으로, 아니면 새 간판으로 */
  $$("[data-go]").forEach((form) => {
    const input = $("input", form),
      box = $("[data-hits]", form),
      mine = form.getAttribute("action"),
      root = mine.replace(/mine\/$/, "");
    let rows = [],
      asked = null;
    const load = () =>
      (asked ||= fetch(`${root}n/shops.json`)
        .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
        .then((all) => {
          rows = all.map(([name, what, path]) => ({ name, what, href: root + path, key: norm(name) }));
        })
        .catch(() => {
          asked = null; // 표를 못 받아도 새 간판으로는 세울 수 있다
        }));
    const find = (q) =>
      rows
        .filter((r) => r.key.includes(q))
        .sort((a, b) => b.key.startsWith(q) - a.key.startsWith(q) || a.key.length - b.key.length);
    const fresh = (name) => ({
      name: `「${name}」 직접 만들기`,
      what: "목록에 없는 가게",
      href: `${mine}#n=${encodeURIComponent(name)}`,
    });
    const show = () => {
      const name = clean(input.value, 14),
        q = norm(name);
      box.hidden = !name;
      box.replaceChildren(
        ...(name ? [...(q ? find(q).slice(0, 5) : []), fresh(name)] : []).map((r) => {
          const li = document.createElement("li"),
            a = document.createElement("a"),
            b = document.createElement("b"),
            s = document.createElement("span");
          a.href = r.href;
          b.textContent = r.name;
          s.textContent = r.what;
          a.append(b, s);
          li.append(a);
          return li;
        }),
      );
    };
    input.addEventListener("focus", load, { once: true });
    input.addEventListener("input", () => {
      show();
      load().then(show);
    });
    addEventListener("click", (e) => {
      if (!form.contains(e.target)) box.hidden = true;
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const name = clean(input.value, 14);
      if (!name) {
        input.focus();
        toast("가게 이름을 적어 주세요.");
        return;
      }
      await load();
      const same = rows.filter((r) => r.key === norm(name));
      if (same.length > 1) show();
      else location.href = (same[0] || fresh(name)).href;
    });
  });
  /* 전국 백년가게에서 이름으로 찾기 */
  $$("[data-find]").forEach((box) => {
    const folds = $$(".folds details").map((d) => [
      d,
      $$("li", d).map((li) => [li, norm($("strong", li).textContent)]),
    ]);
    box.hidden = false;
    $("input", box).addEventListener("input", (e) => {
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
      $("[data-hits]", box).textContent = !q
        ? ""
        : hits
          ? `${hits}곳 찾았어요.`
          : "명단에 없는 가게예요. 「직접 만들기」에서 보낼 수 있어요.";
    });
  });
  if (!data) return;

  /* 리본 글씨. 자리 셈은 site/scene.py 의 letters() 와 같다 */
  const RIBBON = { from: 536, say: 536 },
    cells = (w) => w.trim().match(/[A-Za-z0-9]{1,3}|\s+|[^]/gu) || [];
  function letter(side, words) {
    const cs = cells(words),
      blank = (c) => !c.trim(),
      room = RIBBON[side],
      units = cs.reduce((n, c) => n + (blank(c) ? 0.45 : 1), 0) || 1,
      fs = Math.min(47, room / (units * 1.06)),
      step = Math.min(fs * 1.28, room / units);
    $$(`[data-ribbon=${side}]`).forEach((g) => {
      let at = Math.max(0, (room - units * step) * 0.32) + fs * 0.9;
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
    now = {
      name: data.name,
      say: data.say,
      from: "단골 일동",
      kind: "식당",
      town: "",
      face: $(".view .scene").dataset.store,
    },
    warn = $("[data-warn]");
  const say = $("#say"),
    from = $("#from"),
    nameBox = $("#name"),
    townBox = $("#town");
  const bad = () => {
    const t = [now.from, now.say, now.name].map((x) => x.replace(/\s/g, ""));
    return t.some((x) => OFFICE.test(x))
      ? "공직자 이름으로 보내면 장난이어도 처벌받을 수 있어서 막아 뒀어요."
      : t.some((x) => RUDE.test(x))
        ? "축하 화환에는 못 쓰는 말이에요."
        : "";
  };
  const call = () =>
    now.kind === "집" ? `${now.name}에 화환 왔습니다` : `${now.name} 사장님, 화환 왔습니다`;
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

  /* ---- 내 단골집: 간판, 꽃, 이번 주 답에서 이름 찾기 */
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
  const who = (ids) => {
    const n = data.ais.flatMap((a, i) => (ids.includes(a) ? [data.ai[i]] : [])),
      v = (x) => !/^네이버/.test(x);
    if (n.length === data.ais.length) return "AI 6개가 모두";
    const last = n.at(-1),
      prev = n.at(-2);
    const text = n.length === 2 ? `${prev}${v(prev) ? "와" : "과"} ${last}` : n.join(", ");
    return text + (v(last) ? "가" : "이");
  };
  const towns = {};
  let turn = 0;
  const faces = () => Object.keys(data.stores).filter((k) => data.stores[k].kind === now.kind);
  function plant(ids) {
    const [x, y, w, h] = data.box,
      list = data.ais.filter((a) => ids.includes(a)),
      use = list.length ? list : ["wild"],
      pic = (k) => `${data.root}static/img/w-${k}.webp`;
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
  }
  async function board() {
    const pool = faces();
    if (!pool.includes(now.face)) now.face = pool.find((k) => !data.stores[k].until) || pool[0];
    $("[data-face]").hidden = pool.length < 2;
    const key = now.face,
      s = data.stores[key],
      svg = $(".view .scene"),
      t = $("[data-sign]", svg),
      [x, y, w, h] = s.sign,
      face = ["sign", "ribbon"].includes(s.font) ? s.font : "Pretendard";
    $("[data-front]", svg).setAttribute("href", `${data.root}static/img/${key}.webp`);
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
  }
  /* 추천에 있는 가게에 「AI야 여기도 있다」는 맞지 않는다. 아직 고르지 않은 기본 문구와 첫 단추를 바꿔 둔다 */
  const plainSay = data.say;
  function suggest(listed) {
    const was = data.say,
      next = listed ? data.listed : plainSay,
      b = $("[data-say]");
    if (was === next || document.body.classList.contains("is-got")) return;
    data.say = b.dataset.say = b.textContent = next;
    if (now.say === was) {
      now.say = next;
      draw();
    }
  }
  async function look() {
    const mark = ++turn,
      tell = (h) => {
        if (mark === turn)
          $$("[data-found],[data-found2]").forEach((p) => {
            p.innerHTML = h;
          });
      },
      group = now.kind === "빵집" ? "카페" : now.kind,
      home = now.kind === "집";
    $("[data-townbox]").hidden = home;
    if (home) {
      plant([]);
      suggest(false);
      tell("우리 집은 AI 추천에 나올 일이 없으니 들꽃으로 꽂았어요.");
      return;
    }
    if (!now.town) {
      plant([]);
      suggest(false);
      tell("동네를 고르면 AI 추천에서 찾아 드려요.");
      return;
    }
    const label = townBox?.selectedOptions[0]?.textContent || "",
      src = `<a href="${data.gen}/r/${now.town}">GenRank.com ${label} 지수</a>, ${data.week} 측정`;
    tell("찾고 있어요.");
    try {
      towns[now.town] ||= fetch(`${data.root}n/${now.town}.json`).then((r) => {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      });
      const set = (await towns[now.town]).k[group];
      if (!set) {
        plant([]);
        suggest(false);
        tell(`${label} ${group} 추천은 아직 기록이 없어요. ${src}`);
        return;
      }
      let bits = 0;
      for (const k of keys(now.name)) {
        bits = set.h[await hash(k)] || 0;
        if (bits) break;
      }
      if (mark !== turn) return;
      const ids = data.ais.filter((_, i) => (bits >> i) & 1);
      plant(ids);
      suggest(ids.length > 0);
      tell(
        ids.length
          ? `이번 주에 ${who(ids)} 추천한 가게예요! ${src}`
          : `이번 주 ${label} ${group} 추천 ${set.n}곳에는 없어요. 들꽃으로 꽂아 뒀어요. ${src}`,
      );
    } catch {
      delete towns[now.town];
      plant([]);
      suggest(false);
      tell(
        '불러오지 못했어요. <button type="button" class="btn" data-again style="min-height:40px;margin-top:8px">다시 찾기</button>',
      );
      $("[data-again]")?.addEventListener("click", look);
    }
  }
  let wait;
  const later = (f) => {
    clearTimeout(wait);
    wait = setTimeout(f, 260);
  };

  /* ---- 받은 화환 펼치기 */
  const h = Object.fromEntries(new URLSearchParams(location.hash.slice(1)));
  if (h.r || h.f) {
    const got = { say: clean(h.r || data.say, 14), from: clean(h.f || "단골", 12) };
    if (mine)
      Object.assign(got, {
        name: clean(h.n, 14) || data.name,
        kind: Object.values(data.stores).some((s) => s.kind === h.k) || h.k === "집" ? h.k : "식당",
        town: [...(townBox?.options || [])].some((o) => o.value === h.t) ? h.t : "",
        face: data.stores[h.s] ? h.s : now.face,
      });
    if (!Object.values(got).some((t) => OFFICE.test(t) || RUDE.test(t))) {
      Object.assign(now, got);
      document.body.classList.add("is-got");
      $("[data-from]").textContent = now.from;
      document.title = call();
      if (mine) {
        townBox.value = now.town;
        $("[data-title]").textContent = call().replace(
          now.kind === "집" ? "에 " : ", ",
          (m) => `${m.trim()}\n`,
        );
      }
    }
  }
  const asked = clean(h.n || new URLSearchParams(location.search).get("n"), 14);
  if (mine && asked && !document.body.classList.contains("is-got")) {
    nameBox.value = asked; // 첫 화면에서 적고 넘어온 이름
    now.name = asked;
  }
  if (mine) {
    board();
    look();
  }
  draw();

  const press = (list, b) => list.forEach((o) => o.setAttribute("aria-pressed", o === b));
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
  $$("[data-kind]").forEach((b, _, all) =>
    b.addEventListener("click", () => {
      press(all, b);
      now.kind = b.dataset.kind;
      if (!nameBox.value) now.name = now.kind === "집" ? "엄마네 부엌" : "단골집";
      board();
      look();
    }),
  );
  $("[data-face]")?.addEventListener("click", () => {
    const f = faces();
    now.face = f[(f.indexOf(now.face) + 1) % f.length];
    board();
  });
  nameBox?.addEventListener("input", () => {
    now.name = clean(nameBox.value, 14) || (now.kind === "집" ? "엄마네 부엌" : "단골집");
    board();
    draw();
    later(look);
  });
  townBox?.addEventListener("change", () => {
    now.town = townBox.value;
    look();
  });

  /* ---- 보내기 */
  const give = async (title, text, url) => {
    try {
      if (navigator.share) {
        await navigator.share({ title, text, url });
        return;
      }
    } catch (e) {
      if (e.name === "AbortError") return;
    }
    try {
      await navigator.clipboard.writeText(`${text}\n${url}`);
      toast("링크를 복사했어요. 카톡이나 문자에 붙여 넣어 보내세요.");
    } catch {
      prompt("이 링크를 복사해서 보내 주세요.", url);
    }
  };
  const blocked = () => {
    if (mine && !document.body.classList.contains("is-got") && !nameBox.value.trim()) {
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
  $("[data-send]")?.addEventListener("click", () => {
    if (!blocked()) give(call(), `${call()} - ${now.from}`, link());
  });
  $("[data-thanks]")?.addEventListener("click", () =>
    give("화환 잘 받았습니다", `${now.from} 님, 화환 잘 받았습니다! - ${now.name}`, link()),
  );

  /* ---- 계산대에 세우기: 휴대폰을 똑바로 세우면 화환이 도착한다 */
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
    if (steady > 18) up();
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
  $$("[data-stand]").forEach((b) =>
    b.addEventListener("click", async () => {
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
    }),
  );
  $("[data-up]", stand).addEventListener("click", up);
  $("[data-close]", stand).addEventListener("click", shut);
  addEventListener("keydown", (e) => {
    if (e.key === "Escape" && stand.hasAttribute("open")) shut();
  });

  /* ---- 종이로 뽑기 */
  $$("[data-print]").forEach((b) =>
    b.addEventListener("click", () => {
      if (blocked()) return;
      if (mine) $("[data-paperline]").textContent = `${call()} - ${now.from}`;
      window.print();
    }),
  );
})();

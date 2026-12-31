/* 보내기. 공유 창이 있으면 공유 창으로, 없으면 링크를 복사한다. 무엇을 했는지 돌려주고, 그만두었으면 빈 글 */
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

/* 내가 보낸 화환. 이 기기의 저장소에만 두고 서버로 보내지 않는다. 한 가게에 하나, 서른 개까지 */
const sent = {
  all() {
    try {
      return JSON.parse(localStorage.getItem("hwahwan.sent")) || [];
    } catch {
      return [];
    }
  },
  save(list) {
    try {
      localStorage.setItem("hwahwan.sent", JSON.stringify(list.slice(0, 30)));
      return true;
    } catch {
      return false; // 저장을 막아 둔 브라우저
    }
  },
  keep: (one) => sent.save([one, ...sent.all().filter((x) => x.id !== one.id)]),
  drop: (id) => sent.save(sent.all().filter((x) => x.id !== id)),
};

/* 첫 화면의 「내가 보낸 화환」. 월요일에 새 추천이 올라오면 꽃이 그대로인지 시들었는지 알려 주고, 사장님께 소식을 또 보낼 수 있다 */
$$("[data-sent]").forEach((part) => {
  const list = $("[data-list]", part),
    state = $("[data-state]", part);
  const tell = (text, again) =>
    state.replaceChildren(
      text,
      ...(again
        ? [" ", tag("button", { type: "button", className: "link", textContent: "다시 확인하기", onclick: again })]
        : []),
    );
  /* 이번 주에 추천한 AI 들. 알 수 없으면 null */
  const now = async (x, table) => {
    if (x.house) return [];
    if (x.town) return (await lookup(x.town, x.kind, x.name, table.ais))?.ids ?? null;
    return x.at in table.now ? called(table.now[x.at], table.ais) : null;
  };
  /* [화면에 적을 말, 사장님께 보낼 말] */
  const story = (x, ids, table) => {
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
  const row = (x, ids, table) => {
    const [line, news] = table ? story(x, ids, table) : ["", `${x.name} 사장님, 화환 왔습니다`],
      had = x.had.length || ids?.length ? [...new Set([...(ids || []), ...x.had])] : ["wild"],
      flower = (a) =>
        tag("img", {
          src: `${root}static/img/f-${a}${ids && a !== "wild" && !ids.includes(a) ? "-dry" : ""}.webp`,
          alt: "",
          width: 44,
          height: 44,
        });
    return tag(
      "li",
      {},
      tag(
        "a",
        { className: "row", href: x.url },
        tag("b", {}, ...had.map(flower)),
        tag("strong", { textContent: x.name }),
        tag("span", { className: "line", textContent: line }),
        tag("span", {
          textContent: `${x.on}에 보냄${table?.week === x.week && !x.house ? `, ${table.monday} 월요일에 다시 확인` : ""}`,
        }),
      ),
      tag(
        "div",
        { className: "do" },
        tag("button", {
          type: "button",
          className: "link",
          textContent: "소식 보내기",
          onclick: () => giveAndTell(x.name, news, x.url),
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
    if (!all.length) {
      tell("");
      return;
    }
    $(".open").after(part); // 보낸 것이 있으면 맨 위로 올린다
    let table = null;
    try {
      table = await load("n/now.json", () => tell("이번 주 추천을 확인하고 있어요."));
      const found = await Promise.all(all.map((x) => now(x, table)));
      list.replaceChildren(...all.map((x, i) => row(x, found[i], table)));
      tell("");
    } catch {
      list.replaceChildren(...all.map((x) => row(x, null, null)));
      tell(
        offline() ? "인터넷이 끊겨서 이번 주 추천을 확인하지 못했어요." : "이번 주 추천을 확인하지 못했어요.",
        draw,
      );
    }
    if (location.hash === "#sent") part.scrollIntoView();
  }
  draw();
});

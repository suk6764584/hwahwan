/* 진짜 가게 앞에 세우기. 휴대폰 카메라로 가게를 비추면 그 앞에 화환이 서고, 찍으면 사진 한 장이 된다.
   단추를 눌렀을 때 app.js 의 8번이 이 파일을 받아 온다.

   자리    끌면 옮기고, 두 손가락을 벌리거나 아래 막대를 밀면 커진다. 화살표 키로도 옮긴다
   빛      화환이 설 자리의 밝기를 재서 화환도 그만큼 어둡게 한다. 저녁 골목에서 화환만 대낮이면 붙인 티가 난다
   사진    권한을 막은 휴대폰, 카메라가 없는 컴퓨터, 카톡 안의 브라우저에서는 찍어 둔 사진을 골라 세운다
   남기지 않는 것  카메라 화면과 고른 사진은 이 기기 안에서만 쓰고 서버로 보내지 않는다 */

const canvas = (width, height) => Object.assign(document.createElement("canvas"), { width, height });
const within = (v, low, high) => Math.min(high, Math.max(low, v));

const SIDE = 0.13, // 화환 옆에 남기는 자리(화환 너비에 대한 몫). 그림자가 여기까지 번진다
  UNDER = 0.04, // 화환 아래에 남기는 자리(화환 키에 대한 몫)
  FOOT = 1074 / 1090; // 화환 그림에서 다리 끝이 바닥에 닿는 높이

/* wreath() 는 바탕이 없는 화환 그림, front() 는 화환을 뺀 가게 그림, finish(사진) 은 이름을 적어 건네는 일. 모두 app.js 가 준다 */
export function snap(box, { wreath, front, finish }) {
  const $ = (s) => box.querySelector(s),
    video = $("video"),
    still = $("[data-still]"),
    put = $("[data-put]"),
    frame = $("[data-frame]"),
    room = $("[data-room]"),
    size = $("[data-size]"),
    file = $("input[type=file]"),
    keep = $("[data-keep]");
  const at = { x: 0.5, y: 0.94, h: 0.6 }; // 다리 끝이 놓일 자리와 화환의 키. 모두 틀에 대한 몫
  const eye = canvas(8, 8).getContext("2d", { willReadFrequently: true });
  let plain = canvas(1, 1), // 빛을 입히기 전의 화환
    ready = null, // 화환이 다 그려지기를 기다리는 약속
    shade = -1,
    timer = 0,
    from = "camera"; // 지금 사진이 어디서 왔는지

  const say = (words) => {
    for (const p of box.querySelectorAll("[data-hint]")) p.textContent = words;
  };
  /* ask 무엇을 할지 묻기, live 카메라가 비추는 중, still 찍었거나 고른 사진 */
  const to = (state, words = "") => {
    box.dataset.at = state;
    say(words);
  };
  const source = () => (box.dataset.at === "live" ? video : still);
  const wide = (s) => s.videoWidth || s.width,
    tall = (s) => s.videoHeight || s.height;

  /* 틀을 꽉 채웠을 때 화면에 보이는 부분: [왼쪽, 위, 너비, 높이] */
  const seen = (s) => {
    const k = Math.max(frame.clientWidth / wide(s), frame.clientHeight / tall(s)),
      w = frame.clientWidth / k,
      h = frame.clientHeight / k;
    return [(wide(s) - w) / 2, (tall(s) - h) / 2, w, h];
  };
  /* 너비 W, 높이 H 인 그림에서 화환 캔버스가 놓일 네모: [왼쪽, 위, 너비, 높이] */
  const spot = (W, H) => {
    const h = at.h * H,
      w = (h * plain.width) / plain.height;
    return [at.x * W - w * (0.5 + SIDE), at.y * H - h * FOOT, w * (1 + SIDE * 2), h * (1 + UNDER)];
  };
  const place = () => {
    const [x, y, w, h] = spot(frame.clientWidth, frame.clientHeight);
    Object.assign(put.style, { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px` });
    size.value = at.h * 100;
  };
  const move = (dx, dy) => {
    at.x = within(at.x + dx / frame.clientWidth, 0.04, 0.96);
    at.y = within(at.y + dy / frame.clientHeight, 0.3, 1.04);
    place();
  };
  const grow = (h) => {
    at.h = within(h, 0.2, 1);
    place();
  };
  /* 카메라는 자리를 꽉 채우고, 사진은 잘리지 않게 틀을 사진 모양에 맞춘다 */
  const fit = () => {
    if (!box.open) return;
    const { clientWidth: w, clientHeight: h } = room,
      r = box.dataset.at === "still" ? still.width / still.height : w / h,
      by = Math.min(w, h * r);
    frame.style.width = `${by}px`;
    frame.style.height = `${by / r}px`;
    place();
  };

  /* 화환이 설 자리의 빛. 밝으면 그대로 두고, 어두울수록 그 자리의 색을 덮어 같이 어두워지게 한다 */
  const light = () => {
    const s = source();
    if (box.dataset.at === "ask" || !wide(s)) return;
    const [sx, sy, sw, sh] = seen(s),
      [x, y, w, h] = spot(sw, sh),
      left = within(sx + x, 0, wide(s) - 1),
      top = within(sy + y, 0, tall(s) - 1);
    eye.drawImage(s, left, top, within(w, 1, wide(s) - left), within(h, 1, tall(s) - top), 0, 0, 8, 8);
    const d = eye.getImageData(0, 0, 8, 8).data,
      rgb = [0, 0, 0];
    for (let i = 0; i < d.length; i++) if (i % 4 < 3) rgb[i % 4] += d[i] / 64;
    const bright = rgb[0] * 0.3 + rgb[1] * 0.59 + rgb[2] * 0.11,
      dark = within((120 - bright) / 120, 0, 1) * 0.62;
    if (Math.abs(dark - shade) < 0.04) return;
    shade = dark;
    dress(dark, rgb.map((v) => Math.round(v * 0.35)));
  };
  const dress = (dark, rgb) => {
    const { width: w, height: h } = plain,
      coat = canvas(w, h),
      y = coat.getContext("2d");
    y.drawImage(plain, 0, 0);
    y.globalCompositeOperation = "source-atop"; // 화환이 그려진 자리에만
    y.fillStyle = `rgba(${rgb}, ${dark})`;
    y.fillRect(0, 0, w, h);
    put.width = Math.round(w * (1 + SIDE * 2));
    put.height = Math.round(h * (1 + UNDER));
    const x = put.getContext("2d");
    x.save();
    x.translate(put.width / 2, h * FOOT);
    x.scale(w * 0.46, h * 0.028);
    const soft = x.createRadialGradient(0, 0, 0, 0, 0, 1); // 발밑 그림자
    soft.addColorStop(0.15, "rgba(18, 14, 10, 0.5)");
    soft.addColorStop(1, "rgba(18, 14, 10, 0)");
    x.fillStyle = soft;
    x.fillRect(-1, -1, 2, 2);
    x.restore();
    x.drawImage(coat, w * SIDE, 0);
  };

  /* 카메라 */
  const stop = () => {
    clearInterval(timer);
    video.srcObject?.getTracks().forEach((t) => t.stop());
    video.srcObject = null;
  };
  const camera = async () => {
    stop();
    try {
      const got = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } },
      });
      if (!box.open) return got.getTracks().forEach((t) => t.stop()); // 묻는 사이에 닫았다
      video.srcObject = got;
      await video.play();
    } catch {
      return to("ask", "카메라를 켤 수 없어요. 찍어 둔 가게 사진을 골라 주세요.");
    }
    from = "camera";
    to("live", "화환을 끌어서 문 옆에 놓아 보세요.");
    fit();
    light();
    timer = setInterval(light, 700);
  };
  const show = (s, [x, y, w, h], most) => {
    const k = Math.min(1, most / Math.max(w, h));
    still.width = Math.round(w * k);
    still.height = Math.round(h * k);
    still.getContext("2d").drawImage(s, x, y, w, h, 0, 0, still.width, still.height);
    stop();
    $("[data-again]").textContent = from === "camera" ? "다시 찍기" : "다른 사진";
    to("still", from === "camera" ? "찍은 뒤에도 화환을 옮길 수 있어요." : "화환을 끌어서 문 옆에 놓아 보세요.");
    fit();
    light();
  };
  const shoot = () => {
    if (box.dataset.at !== "live") return;
    show(video, seen(video), 1920);
    navigator.vibrate?.(30);
    frame.animate?.([{ filter: "brightness(2.4)" }, { filter: "none" }], 260);
  };
  const read = async () => {
    const [it] = file.files;
    file.value = "";
    if (!it) return;
    const pic = new Image();
    pic.src = URL.createObjectURL(it);
    try {
      await pic.decode();
    } catch {
      return to(box.dataset.at, "열 수 없는 사진이에요. 다른 사진을 골라 주세요.");
    }
    from = "file";
    show(pic, [0, 0, pic.naturalWidth, pic.naturalHeight], 1920);
    URL.revokeObjectURL(pic.src);
  };

  /* 끌기와 벌리기. 화환이 아닌 데를 잡아도 옮겨진다 */
  const fingers = new Map(),
    gap = (a, b) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
  frame.addEventListener("pointerdown", (e) => {
    fingers.set(e.pointerId, e);
    frame.setPointerCapture(e.pointerId);
  });
  frame.addEventListener("pointermove", (e) => {
    const was = fingers.get(e.pointerId);
    if (!was) return;
    const other = [...fingers.values()].find((f) => f.pointerId !== e.pointerId);
    if (other) grow((at.h * gap(e, other)) / Math.max(24, gap(was, other)));
    else move(e.clientX - was.clientX, e.clientY - was.clientY);
    fingers.set(e.pointerId, e);
    say(""); // 옮길 줄 알게 됐으니 안내 글은 치운다
  });
  for (const over of ["pointerup", "pointercancel"])
    frame.addEventListener(over, (e) => {
      fingers.delete(e.pointerId);
      light();
    });
  frame.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      grow(at.h * (e.deltaY < 0 ? 1.05 : 0.95));
    },
    { passive: false },
  );
  put.addEventListener("keydown", (e) => {
    const by = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -12], ArrowDown: [0, 12] }[e.key];
    if (!by) return;
    e.preventDefault();
    move(...by);
  });
  size.addEventListener("input", () => grow(size.value / 100));

  $("[data-cam]").addEventListener("click", camera);
  $("[data-shoot]").addEventListener("click", shoot);
  for (const b of box.querySelectorAll("[data-pick]")) b.addEventListener("click", () => file.click());
  $("[data-again]").addEventListener("click", () => (from === "camera" ? camera() : file.click()));
  $("[data-try]").addEventListener("click", async () => {
    const pic = await front();
    from = "file";
    show(pic, [0, 0, pic.width, pic.height], 1920);
  });
  file.addEventListener("change", read);
  keep.addEventListener("click", async () => {
    keep.disabled = true;
    try {
      await ready;
      const W = still.width < still.height ? 1080 : 1440,
        paper = canvas(W, Math.round((W * still.height) / still.width)),
        x = paper.getContext("2d");
      x.drawImage(still, 0, 0, W, paper.height);
      x.drawImage(put, ...spot(W, paper.height));
      await finish(paper, () => box.close());
    } catch (e) {
      if (e.name !== "AbortError") to("still", "사진을 만들지 못했어요. 잠시 뒤 다시 눌러 주세요.");
    }
    keep.disabled = false;
  });
  $("[data-snap-close]").addEventListener("click", () => {
    stop();
    box.close();
  });
  box.addEventListener("close", () => {
    stop();
    document.documentElement.style.overflow = "";
  });
  new ResizeObserver(fit).observe(room);

  return {
    /* 단추를 눌러 들어왔으면 카메라부터 켜고, 주소로 들어왔으면 먼저 묻는다. 화환은 창을 연 뒤에 그려지는 대로 세운다 */
    async open(start) {
      to("ask");
      if (!box.open) box.showModal();
      document.documentElement.style.overflow = "hidden";
      ready = wreath().then((it) => {
        plain = it;
        shade = -1;
        dress(0, [0, 0, 0]);
        fit();
        light();
      });
      try {
        await Promise.all([ready, start && camera()]);
      } catch (e) {
        box.close();
        throw e;
      }
    },
  };
}

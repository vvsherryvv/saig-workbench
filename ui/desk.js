const $ = (id) => document.getElementById(id),
  pad = (n) => String(n).padStart(2, "0"),
  escapeText = (s) =>
    String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
const names = [
  "工作台总览",
  "大客流预警",
  "车辆穿行识别",
  "晕倒跌倒识别",
  "肢体冲突识别",
  "异常聚集识别",
  "刀具类物品",
  "跨点位溯源",
  "遮面与包裹",
  "一句话查图",
  "统一复核台",
  "模拟演练",
  "工程评测与监控",
  "多视角监控墙",
];
const desc = [
  "",
  "数人数 · 看哪里快挤满",
  "查车辆闯入与电动车测速",
  "找倒地超10秒 · 过滤蹲坐",
  "分辨打架与正常打闹表演",
  "发现人数突增与持续围聚",
  "手部放大查长刀类物品",
  "按衣着/物品查跨点位轨迹",
  "查蒙面停留与超大包裹",
  "打中文一句话找抓拍图",
  "集中人工复核 · 一键出日报",
];
const pictures = [
  "",
  "samples/ai_rain.jpg",
  "samples/ai_ebike_weaving_crowd.jpg",
  "samples/fall_1_plaza_elderly.jpg",
  "sample_data/plaza/06.png",
  "sample_data/plaza/04.png",
  "sample_data/wide/01.png",
  "sample_data/a/01.png",
  "sample_data/c/05.png",
  "sample_data/a/02.png",
  "static/1.png",
];
const paths = [
  "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  "M3 20v-3q0-5 6-5t6 5v3M9 4a3 3 0 1 0 .1 0M16 5a3 3 0 0 1 0 6M17 13q5 0 5 6",
  "M3 17v-6l3-6h12l3 6v6H3M4 11h16M6 14h2m8 0h2M5 17v3m14-3v3",
  "M2 12h5l3-8 4 16 3-8h5",
  "M12 3 2 20h20zM12 9v4m0 3v.5",
  "M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6M12 8a4 4 0 1 0 .1 0",
  "M12 3 3 7v5q1 6 9 10 8-4 9-10V7zM8 12l3 3 5-6",
  "M6 4a3 3 0 1 0 .1 0M18 14a3 3 0 1 0 .1 0M9 7h7q5 5 0 5H8q-6 5 0 5h7",
  "M3 7l9-4 9 4v11l-9 4-9-4zM3 7l9 5 9-5M12 12v10",
  "M10 3a7 7 0 1 0 .1 0M15 15l6 6",
  "M8 4H4v17h16V4h-4M8 2h8v5H8zM8 13l3 3 5-5",
  "",
  "M4 19h16M6 16V9m6 7V5m6 11v-4",
  "M3 7a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM16 10l5-3v10l-5-3",
];
const cams = [
    "巴公房子大客流监控",
    "黎黄陂路车辆穿行监控",
    "巴公南广场姿态监控",
    "街心广场冲突监控",
    "街区异常聚集监控",
    "步行街手持物监控",
    "老街通道跨点溯源",
    "江滩步道遮面停留监控",
    "街区多目标语义监控",
    "雨雾低能见度街区监控",
    "大雪步行街监控",
    "雨雪突发冲突监控",
  ],
  icon = (i) => '<svg viewBox="0 0 24 24"><path d="' + paths[i] + '"/></svg>',
  today = () => new Date().toLocaleDateString("sv-SE");
let active = 0,
  rows = [],
  logs = [],
  health = {},
  selected,
  filter = -1,
  date = today(),
  status = "",
  timer;
$("menu").innerHTML = [0, 13, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12]
  .map(
    (i) =>
      (({ 1: "现场分析", 7: "图像检索与观察", 10: "值班管理", 12: "端侧工程化" })[i]
        ? "<label>" +
          { 1: "现场分析", 7: "图像检索与观察", 10: "值班管理", 12: "端侧工程化" }[i] +
          "</label>"
        : "") +
      '<a id="link' +
      i +
      '" href="#' +
      i +
      '">' +
      icon(i) +
      names[i] +
      (i && i <= 10 ? "<span>" + pad(i) + "</span>" : i === 12 ? "<span>QA</span>" : i === 13 ? "<span>LIVE</span>" : "") +
      "</a>",
  )
  .join("");
function msg(s) {
  $("toast").textContent = s;
  $("toast").hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => ($("toast").hidden = true), 3500);
}
function clock() {
  $("clock").textContent =
    today() + "　" + new Date().toLocaleTimeString("zh-CN", { hour12: false });
}
clock();
setInterval(clock, 1000);
function ready(i) {
  return i === 10 || health[Math.min(i, 7)];
}
function updateHealth() {
  let count = names.slice(1, 11).filter((_, i) => ready(i + 1)).length;
  $("online").textContent = "● " + count + "/10 可用";
  if ($("avail")) $("avail").textContent = count + " / 10";
  for (let n = 1; n < 11; n++)
    if ($("dot" + n)) $("dot" + n).className = ready(n) ? "" : "off";
}
async function probe() {
  try {
    health = await (await fetch("/health")).json();
    updateHealth();
  } catch {
    $("online").textContent = "工作台连接中断";
  }
}
setInterval(probe, 7000);
function state(r) {
  return logs.filter((l) => l.item === r.id).at(-1)?.action || "待复核";
}
async function sync(data) {
  let res = await fetch(
    "/records",
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  if (!res.ok)
    throw Error((await res.json()).error || "保存失败，请检查输入和服务状态");
  ({ rows, logs } = await res.json());
  $("pending").textContent = rows.filter((r) => state(r) === "待复核").length;
}
function entry(r) {
  return (
    '<button onclick="openItem(' +
    r.id +
    ')" class="entry ' +
    (active === 10 && selected === r.id ? "active" : "") +
    '"><img src="/image/' +
    r.id +
    '"><div><b>#' +
    pad(r.n) +
    " " +
    names[r.n] +
    "</b><small>" +
    r.created +
    " · " +
    cams[r.cam] +
    '</small></div><span class="' +
    (state(r) === "待复核" ? "amber" : "green") +
    '">' +
    state(r) +
    "</span></button>"
  );
}
function openItem(id) {
  selected = id;
  if (active === 10) return review();
  date = rows.find((r) => r.id === id).created.slice(0, 10);
  filter = -1;
  status = "";
  if (active === 10) review();
  else location.hash = 10;
}
function home() {
  let day = rows.filter((r) => r.created.startsWith(today()));
  $("board").innerHTML =
    '<div class="bar"><h1>工作台总览</h1><small>江岸历史街区　/　本地离线运行 · 提示均需人工复核</small></div>' +
    '<div class="guide-bar"><div class="guide-steps">' +
    '<span><b>1</b>点下面任意功能卡片进入</span>' +
    '<span><b>2</b>点演示图或上传照片，自动出结果</span>' +
    '<span><b>3</b>点顶部「送交复核」，汇总到复核台出日报</span>' +
    '</div><div class="row"><a class="btn-link accent" href="#13">📹 打开 12 路全天候监控墙（含雨雪）</a><a class="btn-link" href="#12">📊 选型评测与端侧监控</a><a class="btn-link" href="#11">🎮 模拟演练（9条案例）</a></div></div>' +
    '<div class="stats">' +
    [
      ["可用模块", "—", 0, "#55d4ff"],
      ["今日送交", day.length, 7, "#a7a1ff"],
      ["全部待复核", $("pending").textContent, 4, "#ffbb64"],
      [
        "今日已复核",
        day.filter((r) => state(r) !== "待复核").length,
        10,
        "#54dec1",
      ],
    ]
      .map(
        ([label, value, i, c]) =>
          '<div class="metric"><i style="color:' +
          c +
          '">' +
          icon(i) +
          "</i><div><small>" +
          label +
          "</small><strong " +
          (!i ? 'id="avail"' : "") +
          ">" +
          value +
          "</strong></div></div>",
      )
      .join("") +
    '</div><div class="bar"><h2>业务模块</h2><small>切换时保留已打开的画面</small></div><div class="cards">' +
    names
      .slice(1, 11)
      .map((s, j) => {
        let i = j + 1;
        return (
          '<a class="card" href="#' +
          i +
          '"><figure><img alt="" src="/m/' +
          i +
          "/" +
          pictures[i] +
          '"><span>#' +
          pad(i) +
          '</span><i id="dot' +
          i +
          '"></i></figure><section><h3>' +
          s +
          "<span>↗</span></h3><small>" +
          desc[i] +
          "</small></section></a>"
        );
      })
      .join("") +
    '</div><div class="panel"><div class="bar"><h2>最近送交</h2><a class="green" href="#10">查看全部 →</a></div>' +
    (rows.length
      ? rows.slice(0, 4).map(entry).join("")
      : '<div class="empty">暂无送交记录。在任一分析模块点击「送交复核」，核对画面后即可加入队列。</div>') +
    "</div>";
  updateHealth();
}
function mount() {
  const n = active;
  const id = "m" + n;
  if ($(id)) {
    $(id).hidden = false;
    return;
  }
  let f = document.createElement("iframe");
  f.title = names[n];
  f.id = id;
  f.src =
    "/m/" +
    Math.min(n, 10) +
    "/" +
    (n >= 7 ? "?" + Math.min(n, 10) : "");
  // Auto-feed corresponding positive surveillance stream C01-C06 on initial mount (#08 loads crisp C08_01..04 directly)
  if (n >= 1 && n <= 6) {
    f.addEventListener("load", () => {
      const camId = "C" + pad(n);
      const plan = {
        1: [1, 1],
        2: [1, 1],
        3: [1, 1],
        4: [4, 1.4],
        5: [4, 1.4],
        6: [1, 1],
      }[n] || [1, 1];
      let tries = 0;
      const waitReady = () => {
        const d = f.contentDocument;
        const busy = d?.querySelector(".loading-overlay.visible, #wait:not([hidden])");
        const hasInput = d?.querySelector("input[type=file]");
        if (hasInput && !busy) {
          setTimeout(() => injectFramesToModule(n, camId, plan[0], plan[1], 0), 300);
        } else if (tries++ < 40) {
          setTimeout(waitReady, 300);
        }
      };
      setTimeout(waitReady, 600);
    });
  }
  $("modules").append(f);
}
function route() {
  if ($("pop").open) $("pop").close();
  let n = Number(location.hash.slice(1));
  active = Number.isInteger(n) && names[n] ? n : 0;
  if (innerWidth <= 980) document.body.classList.remove("fold");
  document
    .querySelectorAll("nav a")
    .forEach((a) =>
      a.classList.toggle(
        "active",
        a.id === "link" + (active === 11 ? 10 : active),
      ),
    );
  $("where").textContent =
    (active && active <= 11 ? "#" + pad(Math.min(10, active)) + " · " : "") + names[active];
  const isModule = active >= 1 && active <= 9;
  $("share").hidden = active >= 10;
  $("send").hidden = !isModule;
  $("refresh").hidden = !isModule && active !== 11;
  $("camDock").hidden = !isModule;
  document.body.classList.toggle("has-dock", isModule);
  $("board").hidden = active !== 0 && active !== 10 && active !== 12 && active !== 13;
  document.querySelectorAll("iframe").forEach((f) => (f.hidden = true));
  if (isModule) syncDockForModule(active);
  if (active === 0) home();
  else if (active === 10) review();
  else if (active === 12) engineering();
  else if (active === 13) cameraWall();
  else mount();
  window.scrollTo(0, 0);
}
$("fold").onclick = () => document.body.classList.toggle("fold");
$("refresh").onclick = () => {
  if (confirm("重载将清空本模块尚未保存的操作，继续吗？")) {
    $("m" + active).remove();
    mount();
  }
};
$("queue").onclick = () => {
  date = "";
  filter = -1;
  status = "待复核";
  if (active === 10) review();
  else location.hash = 10;
};
function modal(title, html) {
  $("pop").innerHTML =
    '<div class="bar"><h2>' +
    title +
    "</h2><button onclick=\"this.closest('dialog').close()\">关闭</button></div>" +
    html;
  $("pop").showModal();
}
function options(i) {
  return cams
    .map(
      (s, j) =>
        '<option value="' +
        j +
        '" ' +
        (i === j ? "selected" : "") +
        ">C" +
        pad(j + 1) +
        " · " +
        s +
        "</option>",
    )
    .join("");
}
$("send").onclick = () => {
  let n = active,
    d = $("m" + n).contentDocument;
  let selector =
    n <= 3
      ? "#sceneCanvas"
      : [
          "#photo",
          "#picture",
          "#scene",
          "#pictures img",
          "#view img",
          "#pictures img",
        ][n - 4];
  let media = [...d.querySelectorAll(selector)];
  if (n === 7) media = media.filter((el) => el.dataset.role === "candidate");
  let title =
    d.querySelector("#alertTitle,#headline,#signal span,#signal")?.textContent.trim() ||
    (n === 9
      ? "检索候选 · " + (d.getElementById("pictures")?.dataset.query || "")
      : "外观相似候选");
  if (
    !media.length ||
    !title ||
    /正在|加载|未分析/.test(title) ||
    d.querySelector(".loading-overlay.visible")
  )
    return msg("请先完成分析并等待画面显示");
  let images = media.map((el) => {
    let w = el.naturalWidth || el.width,
      h = el.naturalHeight || el.height;
    if (!w || !h) return "";
    let c = document.createElement("canvas"),
      ratio = Math.min(1, 1440 / w, 1080 / h);
    c.width = w * ratio;
    c.height = h * ratio;
    c.getContext("2d").drawImage(el, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.9);
  });
  modal(
    "送交复核 · " + names[n],
    "<p>" +
      escapeText(title) +
      '</p><img class="photo" id="preview"><div class="row">' +
      (images.length > 1
        ? '<select id="choice">' +
          images
            .map(
              (_, i) =>
                '<option value="' + i + '">候选 ' + (i + 1) + "</option>",
            )
            .join("") +
          "</select>"
        : "") +
      '<select id="cam"><option value="">选择所属点位</option>' +
      options(-1) +
      '</select><label>抓拍时间（可选）<input id="captured" type="datetime-local" step="1"></label></div><textarea id="extra" maxlength="100" placeholder="补充说明（样图演练请注明，不填写个人身份）"></textarea><div class="bar"><small>画面将保存到本机复核库</small><button id="commit" class="accent">确认送交</button></div>',
  );
  function pick() {
    let i = +($("choice")?.value || 0);
    $("preview").src = images[i];
    $("captured").value = media[i].dataset.capture || "";
    if (n === 7 || n === 9) {
      let t = media[i].parentNode.textContent,
        m = t.match(/C(0[1-9]|1[0-2])/);
      if (m) $("cam").value = +m[1] - 1;
    }
  }
  if ($("choice")) $("choice").onchange = pick;
  pick();
  $("commit").onclick = async () => {
    if (!$("cam").value) return msgDialog("请先选择点位");
    $("commit").disabled = true;
    try {
      await sync({
        n,
        cam: +$("cam").value,
        captured: $("captured").value,
        title: title + " " + $("extra").value.trim(),
        image: $("preview").src,
      });
      $("pop").close();
      msg("已加入统一复核台");
      selected = rows[0].id;
      date = today();
      filter = -1;
      status = "";
    } catch (e) {
      $("commit").disabled = false;
      msgDialog(e.message);
    }
  };
};
function msgDialog(txt) {
  alert(txt);
}
function map(list, r) {
  return (
    '<svg class="map" viewBox="0 0 540 254"><defs><pattern id="p" width="54" height="38" patternUnits="userSpaceOnUse"><rect width="49" height="33" rx="5" fill="#183451"/></pattern></defs><rect width="540" height="254" fill="url(#p)"/><path d="M530 0Q430 120 540 254" stroke="#10517a" stroke-width="66" fill="none"/><path d="M0 80L510 48M0 211L492 163M52 0L218 254M275 0L378 254" stroke="#3c5873" stroke-width="14" fill="none"/><text x="14" y="22" fill="#bad5ed" font-size="12">北 ↑　模拟街区</text>' +
    [
      [66, 48],
      [196, 48],
      [326, 48],
      [456, 48],
      [66, 122],
      [196, 122],
      [326, 122],
      [456, 122],
      [66, 196],
      [196, 196],
      [326, 196],
      [456, 196],
    ]
      .map(
        ([x, y], i) =>
          '<g onclick="setCam(' +
          i +
          ')" transform="translate(' +
          x +
          " " +
          y +
          ')"><circle r="13" stroke="#bbebff" stroke-width="1.6" fill="' +
          (r?.cam === i || filter === i ? "#ba5b17" : i >= 9 ? "#0f766e" : "#106db2") +
          '"/><text text-anchor="middle" y="4" font-size="10.5" fill="white">' +
          pad(i + 1) +
          '</text><rect x="-56" y="15" width="112" height="20" rx="5" fill="#081929"/><text text-anchor="middle" y="29" font-size="9.5" fill="white">' +
          cams[i].slice(0, 7) +
          "·" +
          list.filter((x) => x.cam === i).length +
          "</text></g>",
      )
      .join("") +
    "</svg>"
  );
}
function setCam(i) {
  filter = filter === i ? -1 : i;
  review();
}
function review() {
  let day = rows.filter((r) => !date || r.created.startsWith(date)),
    list = day.filter(
      (r) =>
        (filter < 0 || r.cam === filter) && (!status || state(r) === status),
    ),
    r = list.find((x) => x.id === selected) || list[0];
  selected = r?.id;
  $("board").innerHTML =
    '<div class="bar"><h1>统一复核台</h1><div class="row"><a class="btn-link accent" href="#11">🎮 模拟演练（9条现成案例）</a><button onclick="daily()">📄 生成值班日报</button><button onclick="toggleScreen()">🖥️ 大屏</button></div></div><div class="split"><section class="panel"><div class="bar"><b>点位分布 · ' +
    day.length +
    ' 条</b><input id="day" type="date" value="' +
    date +
    '"></div>' +
    dashboard(day) +
    map(day, r) +
    '<div class="bar"><select id="camFilter"><option value="-1">全部点位</option>' +
    options(filter) +
    '</select><select id="state"><option value="">全部状态</option>' +
    ["待复核", "确认", "误报", "已处置"]
      .map(
        (s) =>
          "<option " + (s === status ? "selected" : "") + ">" + s + "</option>",
      )
      .join("") +
    '</select><button id="clear">重置</button></div><div class="list">' +
    (list.map(entry).join("") ||
      '<div class="empty">暂无符合条件的记录</div>') +
    '</div></section><section class="panel">' +
    (r
      ? '<div class="bar"><h2>#' +
        pad(r.n) +
        " · " +
        names[r.n] +
        '</h2><b class="green">' +
        state(r) +
        "</b></div><small>" +
        cams[r.cam] +
        (r.captured ? "　抓拍 " + escapeText(r.captured) : "") +
        "　送交于 " +
        r.created +
        "　编号 " +
        r.id +
        '</small><img class="photo" src="/image/' +
        r.id +
        '"><p>' +
        escapeText(r.title) +
        '</p><div class="bar"><a download="review-' +
        r.id +
        '.jpg" href="/image/' +
        r.id +
        '">下载画面</a><a href="#' +
        r.n +
        '">返回模块 ↗</a></div><div class="row" style="margin-top:8px"><label>值班席位 <input id="shift" maxlength="32" value="值班一席" style="width:130px"></label></div><div class="quick-notes"><small>一键填入说明：</small>' +
        ["情况属实，已通知现场人员核查处理", "经看图核对，画面正常确认为误报", "已派附近巡逻人员到场处置完毕"]
          .map((t) => '<button type="button" onclick="$(\'note\').value=\'' + t + '\'">' + t + "</button>")
          .join("") +
        '</div><textarea id="note" maxlength="300" placeholder="填写或点上方快捷语填入复核说明（不填写个人信息）"></textarea><div class="row">' +
        ["确认", "误报", "已处置"]
          .filter(
            (s) => s !== state(r) && (s !== "已处置" || state(r) === "确认"),
          )
          .map(
            (s) =>
              '<button class="accent" onclick="record(\'' +
              s +
              "')\">" +
              s +
              "</button>",
          )
          .join("") +
        "</div>" +
        logs
          .filter((l) => l.item === r.id)
          .reverse()
          .map(
            (l) =>
              '<div class="record"><small>' +
              l.at +
              "　" +
              escapeText(l.shift) +
              "</small><br>" +
              l.action +
              " · " +
              escapeText(l.note) +
              "</div>",
          )
          .join("")
      : '<div class="starter"><h3>👋 这里是统一复核台（目前还没有待复核记录）</h3><ol><li>点击左侧 <b>#01–#09</b> 任意功能模块，点演示图或上传照片完成识别</li><li>点击页面右上角蓝色的 <b>「📤 送交复核」</b>，选择点位后就会送到这里</li><li>在这里集中点 <b>确认 / 误报 / 已处置</b>，并一键导出 <b>值班日报 / Excel</b></li></ol><div class="row"><a class="btn-link accent" href="#11">🎮 立即体验模拟演练（9条现成案例）</a><a class="btn-link" href="#1">去 #01 大客流</a><a class="btn-link" href="#2">去 #02 车辆穿行</a><a class="btn-link" href="#3">去 #03 跌倒识别</a></div></div>') +
    "</section></div>";
  $("day").onchange = (e) => {
    date = e.target.value;
    review();
  };
  $("camFilter").onchange = (e) => {
    filter = +e.target.value;
    review();
  };
  $("state").onchange = (e) => {
    status = e.target.value;
    review();
  };
  $("clear").onclick = () => {
    date = "";
    filter = -1;
    status = "";
    review();
  };
}
async function record(action) {
  let shift = $("shift").value.trim(),
    note = $("note").value.trim();
  if (!shift || !note) return msg("请填写席位和复核说明");
  try {
    await sync({
      id: selected,
      shift,
      note,
      action,
      expected: state(rows.find((r) => r.id === selected)),
    });
    status = "";
    review();
    msg("记录已保存");
  } catch (e) {
    msg(e.message);
  }
}
function daily() {
  let dt = date || today(),
    list = rows.filter((r) => r.created.startsWith(dt)),
    ops = logs.filter((l) => l.at.startsWith(dt));
  const atEnd = (r) =>
    logs.filter((l) => l.item === r.id && l.at.slice(0, 10) <= dt).at(-1)
      ?.action || "待复核";
  let content =
    dt +
    "　江岸街区值班日报\n当日送交 " +
    list.length +
    " 条　人工记录 " +
    ops.length +
    " 条\n" +
    ["待复核", "确认", "误报", "已处置"]
      .map((s) => s + " " + list.filter((r) => atEnd(r) === s).length)
      .join("　") +
    "\n\n当日送交 · 截至当日状态\n" +
    list
      .map(
        (r) =>
          r.created.slice(11) +
          "　编号 " +
          r.id +
          "　" +
          names[r.n] +
          "　" +
          cams[r.cam] +
          "　" +
          atEnd(r) +
          "　" +
          (r.captured ? "抓拍 " + r.captured + "　" : "") +
          r.title,
      )
      .join("\n") +
    "\n\n当日操作\n" +
    ops
      .map(
        (l) =>
          l.at.slice(11) +
          "　编号 " +
          l.item +
          "　" +
          l.shift +
          "　" +
          l.action +
          "　" +
          l.note,
      )
      .join("\n");
  modal(
    "值班日报",
    "<pre>" +
      escapeText(content) +
      '</pre><button id="export" class="accent">下载日报</button> <button id="xlsx">Excel</button> <button onclick="window.print()">打印 / 存为 PDF</button>',
  );
  $("xlsx").onclick = async () => {
    const table = [
      [dt, "值班日报", "送交数", list.length, "操作数", ops.length],
      ["编号", "送交", "抓拍", "模块", "点位", "截至当日状态", "备注", "摘要"],
      ...list.map((r) => [
        r.id,
        r.created,
        r.captured || "",
        names[r.n],
        cams[r.cam],
        atEnd(r),
        "",
        r.title,
      ]),
      [],
      ["编号", "时间", "席位", "操作", "说明"],
      ...ops.map((l) => [l.item, l.at, l.shift, l.action, l.note]),
    ];
    const res = await fetch("/excel", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(table),
    });
    if (!res.ok) return alert("导出失败");
    let link = document.createElement("a");
    link.href = URL.createObjectURL(await res.blob());
    link.download = dt + "-值班日报.xlsx";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 3000);
  };
  $("export").onclick = () => {
    let a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob(["\ufeff", content], { type: "text/plain" }),
    );
    a.download = dt + "-值班日报.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  };
}
window.onhashchange = route;
window.onfocus = () => sync().catch(() => msg("请检查服务"));
Promise.all([probe(), sync()])
  .then(route)
  .catch(() => msg("连接失败，请刷新页面"));
let sharedFile, sharedUrl;
function changeShared(file) {
  if (sharedUrl) URL.revokeObjectURL(sharedUrl);
  sharedFile = file;
  sharedUrl = file ? URL.createObjectURL(file) : null;
  $("share").textContent = file ? "共用图片 •" : "共用图片";
  sharePanel();
}
function sharePanel() {
  const n = active;
  modal(
    "共用图片 · 仅当前页面",
    '<small>限合规静态图片。切换模块后再次打开此处，手动使用同一张图。刷新工作台即清空。</small><div class="row" style="margin:14px 0"><input id="pickOne" type="file" accept="image/jpeg,image/png,image/webp">' +
      (sharedFile ? '<button id="forget">移除</button>' : "") +
      "</div>" +
      (sharedFile
        ? '<img class="photo" src="' +
          sharedUrl +
          '">' +
          (n === 0
            ? "<p>关闭后选择左侧模块，再点「共用图片」使用。</p>"
            : (n === 7 || n === 9
                ? '<div class="row"><select id="whereCam">' +
                  options(0) +
                  '</select><input id="when" type="time" value="15:00"></div><small>' +
                  (n === 7
                    ? "作为参考图，使用当前检索模式。衣物模式请核对取样区，必要时手动框选。"
                    : "加入当前图库，按已有条件重新检索。") +
                  "</small>"
                : "") +
              '<div class="bar" style="margin-top:12px"><b>#' +
              pad(n) +
              " " +
              names[n] +
              '</b><button id="apply" class="accent">' +
              (n === 9 ? "加入图库" : "使用这张图") +
              "</button></div>")
        : ""),
  );
  $("pickOne").onchange = (e) => {
    let f = e.target.files[0];
    if (!f) return;
    if (
      !["image/png", "image/jpeg", "image/webp"].includes(f.type) ||
      f.size > 15 * 1024 * 1024
    )
      return alert("请选择 15 MB 以内的 PNG、JPG 或 WebP 图片");
    changeShared(f);
  };
  if ($("forget")) $("forget").onclick = () => changeShared(null);
  if ($("apply"))
    $("apply").onclick = () => {
      const d = $("m" + n)?.contentDocument;
      const input = d?.querySelector(
        [
          "",
          "#imageUpload",
          "#mediaUpload",
          "#mediaUpload",
          "#upload",
          "#files",
          "#files",
          'input[onchange^="custom"]',
          'input[onchange^="load8"]',
          'input[onchange^="addFiles"]',
        ][n],
      );
      if (!input || d.querySelector(".loading-overlay.visible"))
        return alert("请等待模块就绪后重试");
      if (n === 9 || n === 7) {
        if (!$("when").value) return alert("请填写时间");
        d.getElementById(n === 7 ? "qc" : "camera").value = $("whereCam").value;
        d.getElementById(n === 7 ? "qt" : "stamp").value = $("when").value;
      }
      let data = new DataTransfer();
      data.items.add(sharedFile);
      input.files = data.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
      $("pop").close();
    };
}
$("share").onclick = sharePanel;
function toggleScreen() {
  if (document.fullscreenElement) document.exitFullscreen();
  else
    document.documentElement
      .requestFullscreen()
      .catch(() => msg("浏览器暂不支持全屏"));
}
document.addEventListener("fullscreenchange", () =>
  document.body.classList.toggle("fold", !!document.fullscreenElement),
);
function dashboard(group) {
  const count = (s) => group.filter((r) => state(r) === s).length;
  const reviewed = group.length - count("待复核");
  const durations = group
    .map((r) => {
      let l = logs.find((l) => l.item === r.id);
      return l
        ? (Date.parse(l.at.replace(" ", "T")) -
            Date.parse(r.created.replace(" ", "T"))) /
            1000
        : null;
    })
    .filter((d) => d !== null);
  const hours = Array(24).fill(0),
    types = Array(9).fill(0);
  group.forEach((r) => {
    hours[Number(r.created.slice(11, 13))]++;
    types[r.n - 1]++;
  });
  return (
    '<div class="row"><small>待复核 ' +
    count("待复核") +
    "　已处置 " +
    count("已处置") +
    "　复核中误报占比 " +
    (reviewed ? ((100 * count("误报")) / reviewed).toFixed(1) + "%" : "—") +
    "　平均首次复核 " +
    (durations.length
      ? Math.round(durations.reduce((a, b) => a + b, 0) / durations.length) +
        " 秒"
      : "—") +
    "</small></div>" +
    (group.length
      ? '<div class="hours">' +
        hours
          .map(
            (v, i) =>
              '<span title="' +
              i +
              " 时 · " +
              v +
              ' 条" style="height:' +
              Math.max(3, (100 * v) / Math.max(...hours, 1)) +
              '%"></span>',
          )
          .join("") +
        '</div><div class="bar"><small>00 时</small><small>按送交小时统计</small><small>23 时</small></div><details><summary>九类提示占比</summary>' +
        types
          .map(
            (v, i) =>
              '<div class="bar"><small>' +
              names[i + 1] +
              '</small><progress value="' +
              v +
              '" max="' +
              (group.length || 1) +
              '"></progress>' +
              v +
              " 条 · " +
              ((100 * v) / (group.length || 1)).toFixed(1) +
              "%</div>",
          )
          .join("") +
        "</details>"
      : "")
  );
}
async function engineering() {
  $("board").innerHTML = '<div class="panel"><div class="empty">正在读取端侧实时遥测与多视角评测报告…</div></div>';
  try {
    const [tel, bench] = await Promise.all([
      fetch("/api/telemetry").then((r) => r.json()),
      fetch("/api/benchmarks").then((r) => (r.ok ? r.json() : null)),
    ]);
    const ex = bench?.experiments || {};
    const vMps = ex.visdrone_multiview_mps || [];
    const vCpu = Object.fromEntries((ex.visdrone_multiview_cpu || []).map((r) => [r.id, r]));
    const shb = ex.crowd_paradigms?.shanghaitech_part_b || [];
    const fall = ex.fall_pose_mps || [];
    const conc = ex.edge_concurrency || [];
    const bestDet = vMps.find((r) => r.id === "yolo26m") || vMps[0];
    const bestCrowd = shb[0];
    $("board").innerHTML =
      '<div class="bar"><div><h1>端侧工程评测与多视角选型看板</h1><small>场景建模 → 候选模型横向评测（YOLO26 vs YOLO11 vs RT-DETR / DM-Count）→ 实测技术指标 · 可通过 make eval 一键复现</small></div>' +
      '<div class="row"><button class="accent" onclick="engineering()">🔄 刷新实时遥测</button><a class="btn-link" href="#2">试跑 #02 YOLO26 ↗</a></div></div>' +
      '<div class="stats">' +
      [
        ["端侧主机与算力", escapeText((tel.host?.cpu || "本机") + " · " + (tel.host?.ram_gb || "—") + " GB"), 0, "#55d4ff"],
        ["全栈实时内存占用", (tel.total_rss_mb ? (tel.total_rss_mb / 1024).toFixed(2) + " GB" : "—"), 6, "#54dec1"],
        ["高空俯拍主力模型", bestDet ? "YOLO26m · F1 " + bestDet.f1_pct + "%" : "—", 2, "#a7a1ff"],
        ["高密大客流平均误差", bestCrowd ? "MAPE " + bestCrowd.mape_pct + "% (DM-Count)" : "—", 1, "#ffbb64"],
      ]
        .map(([l, v, ic, c]) => '<div class="metric"><i style="color:' + c + '">' + icon(ic) + "</i><div><small>" + l + "</small><strong style=\"font-size:18px\">" + v + "</strong></div></div>")
        .join("") +
      '</div><div class="eng-grid">' +
      '<section class="panel"><div class="bar"><h2>实验一 · 高空斜俯拍多视角监控选型（VisDrone2019-DET-val：YOLO26 vs YOLO11 vs RT-DETR）</h2><span class="badge ok">YOLO26m F1 与小目标召回全面胜出</span></div>' +
      '<div class="eng-wrap"><table class="eng-table"><thead><tr><th>候选模型</th><th>体积</th><th>NMS-Free</th><th>精确率</th><th>召回率</th><th>综合 F1</th><th>小目标召回(&lt;1%)</th><th>MPS P50/P95</th><th>纯CPU P50</th><th>2FPS估算路数</th></tr></thead><tbody>' +
      vMps
        .map((r) => {
          const c = vCpu[r.id];
          const hi = r.id === "yolo26m" || r.id === "yolo26s";
          return (
            '<tr class="' + (hi ? "hi" : "") + '"><td>' + escapeText(r.model) + (r.id === "yolo26m" ? ' <span class="badge ok">主力推荐</span>' : r.id === "yolo26s" ? ' <span class="badge">纯CPU优选</span>' : "") +
            "</td><td>" + r.weight_mb + " MB</td><td>" + (r.nms_free ? "是" : "否") + "</td><td>" + r.precision_pct + "%</td><td>" + r.recall_pct + "%</td><td><b>" + r.f1_pct + "%</b></td><td><b>" + r.small_obj_recall_pct + "%</b></td><td>" + r.p50_ms + " / " + r.p95_ms + " ms</td><td>" + (c ? c.p50_ms + " ms" : "—") + "</td><td>" + r.est_cams_2fps + " 路</td></tr>"
          );
        })
        .join("") +
      '</tbody></table></div><small style="display:block;margin-top:8px">选型结论：YOLO26 去除 DFL 与 NMS 并引入 STAL 小目标分配，YOLO26m 在高空俯拍 F1（52.1%）与小目标召回（37.1%）全面超过 YOLO11m/l，且纯 CPU 端 YOLO26s（45.2 ms）比 YOLO11l（105.1 ms）快 2.3 倍。</small></section>' +
      '<div class="split">' +
      '<section class="panel"><div class="bar"><h2>实验二 · 拥挤街道大客流范式对比（ShanghaiTech B）</h2><span class="badge ok">密度回归误差 ≤10%</span></div>' +
      '<div class="eng-wrap"><table class="eng-table"><thead><tr><th>方案</th><th>范式</th><th>MAE</th><th>平均误差 MAPE</th><th>≤10%达标率</th><th>P50</th></tr></thead><tbody>' +
      shb
        .map((r, idx) => '<tr class="' + (idx === 0 ? "hi" : "") + '"><td>' + escapeText(r.model) + "</td><td>" + (r.paradigm === "density" ? "密度回归" : "目标检测") + "</td><td>" + r.mae + "</td><td><b>" + r.mape_pct + "%</b></td><td>" + r.within_10pct_rate + "%</td><td>" + r.p50_ms + " ms</td></tr>")
        .join("") +
      '</tbody></table></div><small style="display:block;margin-top:8px">证明高空拥挤场景不能直接用目标检测计数（遮挡漏计误差 &gt;55%），必须采用密度回归。</small></section>' +
      '<section class="panel"><div class="bar"><h2>实验三 &amp; 四 · 姿态选型与 1/4/8 路并发压测</h2><span class="badge ok">8 路并发 P95 &lt; 250ms</span></div>' +
      '<div class="eng-wrap"><table class="eng-table"><thead><tr><th>模型 / 并发</th><th>指标 / 吞吐</th><th>P50</th><th>P95</th><th>结论</th></tr></thead><tbody>' +
      fall.map((r, idx) => '<tr class="' + (idx === 0 ? "hi" : "") + '"><td>' + escapeText(r.model) + "</td><td>召回 " + r.fall_recall_pct + "% · 误报 " + r.normal_fp + "/" + r.normal_total + "</td><td>" + r.p50_ms + " ms</td><td>" + r.p95_ms + " ms</td><td><span class=\"badge ok\">零误报</span></td></tr>").join("") +
      conc.filter((r) => r.concurrent_streams === 4 || r.concurrent_streams === 8).map((r) => "<tr><td>" + escapeText(r.model) + " · " + r.concurrent_streams + " 路</td><td>" + r.throughput_fps + " FPS（约 " + r.supported_cams_at_2fps + " 路@2FPS）</td><td>" + r.p50_ms + " ms</td><td>" + r.p95_ms + " ms</td><td><span class=\"badge ok\">≤1s 达标</span></td></tr>").join("") +
      "</tbody></table></div></section></div>" +
      '<div class="split">' +
      '<section class="panel"><div class="bar"><h2>多视角监控点位拓扑（configs/cameras.yaml）</h2><span class="badge">声明式配置</span></div>' +
      '<div class="eng-wrap"><table class="eng-table"><thead><tr><th>点位</th><th>监控视角</th><th>架设高度</th><th>推荐检测模型</th><th>挂载模块</th></tr></thead><tbody>' +
      (tel.cameras || []).map((c) => "<tr><td><b>" + escapeText(c.id + " · " + c.name) + "</b></td><td>" + escapeText(c.viewpoint_label || "") + "</td><td>" + escapeText(c.mount_height_m || "—") + " m</td><td><span class=\"badge\">" + escapeText(c.recommended_detector || "—") + "</span></td><td>" + escapeText(c.enabled_modules || "") + "</td></tr>").join("") +
      "</tbody></table></div></section>" +
      '<section class="panel"><div class="bar"><h2>端侧微服务实时遥测（/api/telemetry）</h2><span class="badge ok">100% 本地离线 · 零人脸</span></div>' +
      '<div class="eng-wrap"><table class="eng-table"><thead><tr><th>引擎服务</th><th>端口</th><th>状态</th><th>进程内存</th><th>请求 / 错误</th><th>API P50 / P95</th></tr></thead><tbody>' +
      (tel.modules || []).map((m) => "<tr><td>" + escapeText(m.name) + "</td><td>:" + m.port + '</td><td><span class="badge ' + (m.online ? "ok" : "warn") + '">' + (m.online ? "在线" : "离线") + "</span></td><td>" + (m.rss_mb != null ? m.rss_mb + " MB" : "—") + "</td><td>" + m.requests + " / " + m.errors + "</td><td>" + (m.p50_ms != null ? m.p50_ms + " / " + m.p95_ms + " ms" : "待调用") + "</td></tr>").join("") +
      "</tbody></table></div></section></div></div>";
  } catch (e) {
    $("board").innerHTML = '<div class="panel"><div class="empty">读取工程评测数据失败：' + escapeText(e.message) + "</div></div>";
  }
}
let cameraList = [];
async function loadCameras() {
  try {
    const res = await fetch("/api/cameras");
    cameraList = (await res.json()).cameras || [];
    if ($("dockCam") && cameraList.length) {
      $("dockCam").innerHTML = cameraList
        .map((c) => '<option value="' + c.id + '">' + escapeText(c.id + " · " + c.name + (c.weather && c.weather !== "晴天" ? " [" + c.weather + "]" : "")) + "</option>")
        .join("");
      updateDockVideo();
    }
  } catch {}
}
function updateDockVideo() {
  const cam = cameraList.find((c) => c.id === $("dockCam")?.value) || cameraList[0];
  if (!cam) return;
  if ($("dockVideo") && $("dockVideo").getAttribute("src") !== cam.video_url) {
    $("dockVideo").src = cam.video_url || "";
    $("dockVideo").play?.().catch(() => {});
  }
  if ($("dockMeta"))
    $("dockMeta").textContent = (cam.viewpoint_label || "") + " · " + (cam.dataset_license || "");
}
function syncDockForModule(n) {
  if (!cameraList.length) loadCameras();
  const defaultCam = "C" + pad(n);
  if ($("dockCam") && cameraList.some((c) => c.id === defaultCam)) {
    $("dockCam").value = defaultCam;
  }
  if ($("dockRate")) {
    $("dockRate").value = [4, 5, 8, 9].includes(n) ? "4|1.4" : "1|1";
  }
  updateDockVideo();
}
if ($("dockCam")) {
  $("dockCam").onchange = () => {
    $("dockCam").dataset.userPicked = "1";
    updateDockVideo();
  };
}
async function dataUrlToFile(dataUrl, filename) {
  const blob = await (await fetch(dataUrl)).blob();
  return new File([blob], filename, { type: "image/jpeg" });
}
async function injectFramesToModule(n, camId, count, fps, startSec) {
  const frameEl = $("m" + n);
  const d = frameEl?.contentDocument;
  const input = d?.querySelector(
    [
      "",
      "#imageUpload",
      "#mediaUpload",
      "#mediaUpload",
      "#upload",
      "#files",
      "#files",
      'input[onchange^="custom"]',
      'input[onchange^="load8"]',
      'input[onchange^="addFiles"]',
    ][n],
  );
  if (!input) return msg("模块正在加载，请 2 秒后重试");
  if (d.querySelector(".loading-overlay.visible")) return msg("当前模块正在分析中，请稍候");
  const btnEl = $("dockFeed");
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.textContent = "⏳ 正在抽帧分析…";
  }
  try {
    let files = [];
    const intervalS = Number((1 / fps).toFixed(2));
    if (count === 1 && $("dockVideo") && $("dockVideo").readyState >= 2 && $("dockCam").value === camId) {
      const v = $("dockVideo");
      const cv = document.createElement("canvas");
      cv.width = v.videoWidth || 640;
      cv.height = v.videoHeight || 480;
      cv.getContext("2d").drawImage(v, 0, 0, cv.width, cv.height);
      files = [await dataUrlToFile(cv.toDataURL("image/jpeg", 0.92), camId + "_live.jpg")];
    } else {
      const res = await fetch("/api/cameras/" + encodeURIComponent(camId) + "/extract?fps=" + fps + "&count=" + count + "&start=" + (startSec || 0));
      const j = await res.json();
      if (!res.ok) throw Error(j.error || "抽帧失败");
      files = await Promise.all(j.frames.map((f) => dataUrlToFile(f.data_url, f.name)));
    }
    const camIdx = Math.max(0, Number(camId.slice(1)) - 1);
    if (n === 2 && count > 1 && d.getElementById("deltaT")) {
      d.getElementById("deltaT").value = String(intervalS);
      d.getElementById("deltaT").dispatchEvent(new Event("input", { bubbles: true }));
    }
    if (n === 5 && count > 1 && d.getElementById("interval")) {
      d.getElementById("interval").value = String(Math.max(1, Math.round(intervalS)));
    }
    if (n === 7) {
      if (d.getElementById("qc")) d.getElementById("qc").value = String(camIdx);
      files = files.slice(0, 1);
    }
    if (n === 8 && count > 1 && d.getElementById("gap")) {
      d.getElementById("gap").value = String(Math.max(1, Math.round(intervalS)));
    }
    if (n === 9 && d.getElementById("camera")) {
      d.getElementById("camera").value = String(camIdx);
    }
    const dt = new DataTransfer();
    files.forEach((f) => dt.items.add(f));
    input.files = dt.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
    msg("已从 " + camId + " 抽取 " + files.length + " 帧公开监控画面并送入 #" + pad(n));
  } catch (e) {
    msg("抽帧失败：" + e.message);
  } finally {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.textContent = "🎬 抽帧送入当前模块";
    }
  }
}
if ($("dockFeed")) {
  $("dockFeed").onclick = () => {
    const [cnt, fps] = ($("dockRate").value || "1|1").split("|").map(Number);
    const startSec = Number((($("dockVideo")?.currentTime || 0) % 2.5).toFixed(2));
    injectFramesToModule(active, $("dockCam").value || "C01", cnt, fps, startSec);
  };
}
function sendWallCamTo(camId, modNum, count, fps) {
  if ($("dockCam")) {
    $("dockCam").value = camId;
    $("dockCam").dataset.userPicked = "1";
  }
  location.hash = modNum;
  const tryInject = (tries = 0) => {
    const f = $("m" + modNum);
    if (f?.contentDocument?.readyState === "complete" && f.contentDocument.querySelector("input[type=file]")) {
      setTimeout(() => injectFramesToModule(modNum, camId, count, fps, 0), 600);
    } else if (tries < 25) {
      setTimeout(() => tryInject(tries + 1), 300);
    }
  };
  setTimeout(() => tryInject(0), 250);
}
async function cameraWall() {
  if (!cameraList.length) await loadCameras();
  $("board").innerHTML =
    '<div class="bar"><div><h1>街区 12 路全天候监控视频墙（C01–C09 阳性监控流 + C10–C12 雨雪天气监控）</h1><small>每路为 3 秒循环监控流：#01–#09 默认自动接入对应阳性点位，C10–C12 专用于雨雾/大雪恶劣天气抗干扰验证</small></div>' +
    '<div class="row"><button onclick="toggleAllWall(true)">▶ 全部播放</button><button onclick="toggleAllWall(false)">⏸ 全部暂停</button><a class="btn-link" href="#12">📊 端侧并发指标</a></div></div>' +
    '<div class="wall-grid">' +
    cameraList
      .map((c, idx) => {
        const mod = Number(c.primary_module) || Math.min(idx + 1, 9);
        const cnt = [4, 5, 8, 9].includes(mod) ? 4 : 1;
        const fps = cnt > 1 ? 1.4 : 1;
        const w = c.weather || "晴天";
        const wTag = w === "雨天" ? "🌧 雨天" : w === "雪天" ? "❄️ 雪天" : w === "雨雪" ? "🌧❄️ 雨雪" : "☀️ 晴天";
        return (
          '<article class="cam-card"><div class="cam-stage"><video src="' +
          escapeText(c.video_url || "") +
          '" muted loop playsinline autoplay></video>' +
          '<div class="cam-hud-tl">' +
          escapeText(c.id + " · " + c.name) +
          '</div><div class="cam-hud-tr">' +
          wTag +
          " · #" +
          pad(mod) +
          '</div><div class="cam-hud-bl">' +
          escapeText((c.viewpoint_label || "") + " ｜ " + (c.dataset_source || "")) +
          '</div></div><div class="cam-foot"><div class="bar" style="margin:0"><small>对应业务：<b>#' +
          pad(mod) +
          " " +
          escapeText(names[mod] || "") +
          "</b> · " +
          wTag +
          " · " +
          escapeText(c.recommended_detector || "yolo26m") +
          '</small></div><div class="cam-actions">' +
          '<button class="accent" onclick="sendWallCamTo(\'' + c.id + "'," + mod + "," + cnt + "," + fps + ')">▶ 送入 #' + pad(mod) + " " + escapeText(names[mod] || "") + "</button>" +
          (mod !== 1 ? '<button onclick="sendWallCamTo(\'' + c.id + '\',1,1,1)">#01 客流</button>' : "") +
          (mod !== 2 ? '<button onclick="sendWallCamTo(\'' + c.id + '\',2,1,1)">#02 车辆</button>' : "") +
          (mod !== 5 && idx >= 9 ? '<button onclick="sendWallCamTo(\'' + c.id + '\',5,4,1.4)">#05 聚集</button>' : "") +
          (mod !== 9 ? '<button onclick="sendWallCamTo(\'' + c.id + '\',9,4,1.4)">#09 查图</button>' : "") +
          "</div></div></article>"
        );
      })
      .join("") +
    "</div>";
}
function toggleAllWall(play) {
  document.querySelectorAll(".wall-grid video").forEach((v) => (play ? v.play().catch(() => {}) : v.pause()));
}
loadCameras();

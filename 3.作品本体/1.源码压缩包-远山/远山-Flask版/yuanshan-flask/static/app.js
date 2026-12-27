
/* ===== 导航与滚动 ===== */
const nav = document.getElementById('nav');
const toTop = document.getElementById('toTop');
const heroImg = document.getElementById('heroImg');

function onScroll(){
  const y = window.scrollY;
  nav.classList.toggle('scrolled', y > 24);
  toTop.classList.toggle('show', y > window.innerHeight * 0.8);
  if (heroImg && !reduceMotion && y < window.innerHeight * 1.2){
    heroImg.style.transform = 'translate3d(0,' + (y * 0.16) + 'px,0)';
  }
}
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
let ticking = false;
window.addEventListener('scroll', function(){
  if (!ticking){
    window.requestAnimationFrame(function(){ onScroll(); ticking = false; });
    ticking = true;
  }
}, {passive:true});
onScroll();

toTop.addEventListener('click', function(){
  window.scrollTo({top:0, behavior: reduceMotion ? 'auto' : 'smooth'});
});

/* ===== 揭示动画 ===== */
const revealEls = document.querySelectorAll('.reveal');
if ('IntersectionObserver' in window && !reduceMotion){
  const io = new IntersectionObserver(function(entries){
    entries.forEach(function(e){
      if (!e.isIntersecting) return;
      const el = e.target;
      /* 同组元素按顺序错开 70ms，最多 5 个，避免整块同时弹出来 */
      const group = Array.prototype.filter.call(el.parentNode ? el.parentNode.children : [], function(n){
        return n.classList && n.classList.contains('reveal');
      });
      const idx = Math.max(0, group.indexOf(el));
      el.style.animationDelay = (Math.min(idx, 5) * 70) + 'ms';
      el.classList.add('in');
      io.unobserve(el);
    });
  }, {threshold:0, rootMargin:'0px 0px -6% 0px'});
  revealEls.forEach(function(el){
    io.observe(el);
  });
}

/* ===== 目的地筛选 ===== */
const chips = document.getElementById('chips');
const cards = Array.prototype.slice.call(document.querySelectorAll('#destGrid .card'));
chips.addEventListener('click', function(e){
  const btn = e.target.closest('.chip');
  if (!btn) return;
  chips.querySelectorAll('.chip').forEach(function(c){ c.classList.remove('active'); });
  btn.classList.add('active');
  const region = btn.dataset.region;
  cards.forEach(function(card){
    const match = region === 'all' || card.dataset.region === region;
    card.style.display = match ? '' : 'none';
  });
});

/* ===== 攻略 tabs ===== */
const tabs = document.getElementById('tabs');
tabs.addEventListener('click', function(e){
  const btn = e.target.closest('.tab');
  if (!btn) return;
  tabs.querySelectorAll('.tab').forEach(function(t){ t.classList.remove('active'); });
  btn.classList.add('active');
  document.querySelectorAll('.panel').forEach(function(p){ p.classList.remove('open'); });
  const target = document.getElementById(btn.dataset.panel);
  if (target) target.classList.add('open');
});

/* ===== 逐月推荐 ===== */
const months = [
  {m:'一月', tag:'雪', w:'北方最冷，南方的海岛刚好。',
   list:[['哈尔滨','冰雪大世界与中央大街，穿最厚的一套。'],['三亚','20℃ 以上，避开春节人潮就选月初。'],['长白山','滑雪季正盛，雪场之外的温泉也不错。']]},
  {m:'二月', tag:'寒', w:'依旧是南暖北寒，机票是全年低点。',
   list:[['昆明','四季如春，适合作为云南第一站。'],['厦门','街头巷尾都慢，海风不刺骨。'],['三亚','春节后价格回落，海水最清。']]},
  {m:'三月', tag:'春', w:'江南回暖，油菜花从南往北开。',
   list:[['婺源','油菜花期，村落与梯田最上镜。'],['杭州','苏堤春晓，早起的西湖最好。'],['扬州','早茶配瘦西湖，一天安排得刚好。']]},
  {m:'四月', tag:'花', w:'最舒服的过渡月，人还没到最多。',
   list:[['苏州','园林与平江路，雨天也好看。'],['杭州','清明前后茶山新绿。'],['桂林','雨水多但山水最润，竹筏价格低。']]},
  {m:'五月', tag:'暖', w:'南方开始热，高原进入好时节。',
   list:[['大理','雨季前，洱海环湖最舒服。'],['丽江','白天二十度左右，夜里要加衣。'],['桂林','漓江水量足，适合坐船。']]},
  {m:'六月', tag:'夏', w:'避暑是关键词，往高处和北边走。',
   list:[['喀什','日照长，晚上九点才天黑。'],['青海湖','环湖骑行季开始，昼夜温差大。'],['呼伦贝尔','草原刚绿，蚊虫还没到高峰。']]},
  {m:'七月', tag:'暑', w:'最热的一个月，去草原和高原。',
   list:[['青海湖','油菜花与湖岸同时在线。'],['甘南','草原、寺庙与凉爽的夏天。'],['贵阳','避暑之都，周边瀑布多。']]},
  {m:'八月', tag:'凉', w:'仍是旺季，选西北线更稳妥。',
   list:[['喀纳斯','湖与森林最浓的颜色。'],['呼伦贝尔','草原最盛，牧草正高。'],['青岛','海风解暑，记得避开周末。']]},
  {m:'九月', tag:'秋', w:'全国最均衡的月份，去哪都不亏。',
   list:[['敦煌','暑气退去，鸣沙山的日落最好看。'],['喀什','秋高气爽，老城光线柔和。'],['喀纳斯','初雪与金黄同时出现。']]},
  {m:'十月', tag:'金', w:'秋色巅峰，也是摄影季。',
   list:[['敦煌','胡杨与沙漠，白天温度正好。'],['婺源','晒秋与徽派村落。'],['西安','城墙与银杏，适合古城漫步。']]},
  {m:'十一月', tag:'霜', w:'南方转凉，滇西进入最舒服的时候。',
   list:[['大理','旱季开始，日照稳定。'],['厦门','二十度上下，穿一件外套就够。'],['成都','阴天多，但茶馆照样坐得满。']]},
  {m:'十二月', tag:'冬', w:'北方已入深冬，南方刚好是最舒服的季节。',
   list:[['厦门','冬季均温 15℃，老别墅区适合慢慢走。'],['西双版纳','旱季，热带雨林与夜市都舒服。'],['泉州','老城、寺庙与小吃，人少价低。']]}
];

const monthBar = document.getElementById('monthBar');
const seasonMonth = document.getElementById('seasonMonth');
const seasonWeather = document.getElementById('seasonWeather');
const seasonList = document.getElementById('seasonList');

months.forEach(function(item, i){
  const btn = document.createElement('button');
  btn.className = 'month' + (i === 11 ? ' active' : '');
  btn.dataset.index = String(i);
  btn.innerHTML = '<span class="m-num">' + (i + 1) + '</span><span class="m-tag">' + item.tag + '</span>';
  monthBar.appendChild(btn);
});

function renderSeason(i, animate){
  const item = months[i];
  seasonMonth.textContent = item.m;
  seasonWeather.textContent = item.w;
  seasonList.innerHTML = item.list.map(function(x){
    return '<div class="season-item"><span class="si-name">' + x[0] + '</span><span class="si-why">' + x[1] + '</span></div>';
  }).join('');
  monthBar.querySelectorAll('.month').forEach(function(b){
    b.classList.toggle('active', Number(b.dataset.index) === i);
  });
  if (animate && !reduceMotion){
    seasonList.classList.remove('view-in');
    void seasonList.offsetWidth;
    seasonList.classList.add('view-in');
  }
}

monthBar.addEventListener('click', function(e){
  const btn = e.target.closest('.month');
  if (!btn) return;
  renderSeason(Number(btn.dataset.index), true);
});

renderSeason(11);

/* ===== 景区数据库（18 条记录，均为真实公开数据） ===== */
/* 数据来自 SQLite，由模板注入；搜索时通过 /api/spots 覆盖 visibleSet */
const SPOTS = window.YUANSHAN_SPOTS || [];

SPOTS.forEach(function(s, i){ s.order = i + 1; });
const spotMap = {};
SPOTS.forEach(function(s){ spotMap[s.name] = s; });

/* ===== 名胜图集：分区筛选 + 视图切换 ===== */
const galChips = document.getElementById('galChips');
const tiles = Array.prototype.slice.call(document.querySelectorAll('#galGrid .tile'));
const galData = document.getElementById('galData');
const galGrid = document.getElementById('galGrid');
const galSearch = document.getElementById('galSearch');
const galSearchWrap = document.getElementById('galSearchWrap');
const galClear = document.getElementById('galClear');
const galStatus = document.getElementById('galStatus');
const galEmpty = document.getElementById('galEmpty');

let activeRegion = 'all';
let activeView = 'grid';
let query = '';

/* ===== 搜索与筛选：交给后端 SQLite ===== */
let visibleSet = null;      // null 表示全部可见
let searchToken = 0;        // 防止慢请求覆盖新结果

function spotVisible(s){
  if (!s) return false;
  return visibleSet === null || visibleSet.has(s.name);
}

let debounceTimer = null;

function applyFilters(immediate){
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(function(){ requestSpots(); }, immediate ? 0 : 140);
}

function requestSpots(){
  const token = ++searchToken;
  const params = new URLSearchParams();
  if (query) params.set('q', query);
  if (activeRegion !== 'all') params.set('region', activeRegion);

  fetch('/api/spots?' + params.toString())
    .then(function(r){ return r.json(); })
    .then(function(data){
      if (token !== searchToken) return;
      visibleSet = new Set(data.items.map(function(s){ return s.name; }));
      renderFiltered();
    })
    .catch(function(){
      if (token !== searchToken) return;
      visibleSet = null;
      renderFiltered();
    });
}

/* 用当前 visibleSet 刷新四个视图 */
let lastVisibleKey = null;

/* 筛选结果变了，才让屏幕里的图块轻轻浮现一次；首屏交给滚动揭示 */
function pulseTiles(){
  if (reduceMotion) return;
  const shown = tiles.filter(function(t){ return t.style.display !== 'none'; });
  const key = shown.map(function(t){ return t.dataset.name; }).join('|');
  const firstRun = lastVisibleKey === null;
  if (key === lastVisibleKey) return;
  lastVisibleKey = key;
  if (firstRun) return;

  const vh = window.innerHeight;
  shown.slice(0, 12).forEach(function(t, i){
    const r = t.getBoundingClientRect();
    if (r.top > vh || r.bottom < 0) return;
    t.classList.remove('tile-in');
    void t.offsetWidth;
    t.style.animationDelay = Math.min(i, 8) * 22 + 'ms';
    t.classList.add('tile-in');
  });
}

function renderFiltered(){
  tiles.forEach(function(t){
    t.style.display = spotVisible(spotMap[t.dataset.name]) ? '' : 'none';
  });
  renderTable();
  const n = currentCount();
  updateStatus(n);
  galEmpty.classList.toggle('show', n === 0 && activeView === 'grid');
  paintMap();
  pulseTiles();
}

function applyRegion(region){
  activeRegion = region;
  applyFilters();
}

if (galChips){
  galChips.addEventListener('click', function(e){
    const btn = e.target.closest('.chip');
    if (!btn) return;
    galChips.querySelectorAll('.chip').forEach(function(c){ c.classList.remove('active'); });
    btn.classList.add('active');
    applyRegion(btn.dataset.region);
  });
}

if (galSearch){
  galSearch.addEventListener('input', function(){
    query = galSearch.value.trim();
    galSearchWrap.classList.toggle('has-value', !!galSearch.value);
    applyFilters();
  });
  galSearch.addEventListener('keydown', function(e){
    if (e.key === 'Enter'){
      const first = SPOTS.filter(spotVisible)[0];
      if (first) openSheet(first.name);
    }
    if (e.key === 'Escape'){ galSearch.value = ''; query = ''; galSearchWrap.classList.remove('has-value'); applyFilters(); }
  });
}
if (galClear){
  galClear.addEventListener('click', function(){
    galSearch.value = '';
    query = '';
    galSearchWrap.classList.remove('has-value');
    applyFilters();
    galSearch.focus();
  });
}

document.querySelectorAll('.gal-view').forEach(function(btn){
  btn.addEventListener('click', function(){
    document.querySelectorAll('.gal-view').forEach(function(b){ b.classList.remove('active'); });
    btn.classList.add('active');
    setView(btn.dataset.view);
  });
});

/* ===== 数据库：表格渲染与排序 ===== */
const dataBody = document.getElementById('dataBody');
const dataCount = document.getElementById('dataCount');
let sortKey = 'order';
let sortDir = 1;

function whcText(v){
  return v ? v + ' 年' : '—';
}

function renderTable(){
  const list = SPOTS.filter(spotVisible);
  const sorted = list.slice();
  if (sortKey === 'order'){
    sorted.sort(function(a, b){ return (a.order - b.order) * sortDir; });
  } else {
    sorted.sort(function(a, b){
      let x = a[sortKey], y = b[sortKey];
      if (typeof x === 'number' && typeof y === 'number') return (x - y) * sortDir;
      return String(x).localeCompare(String(y), 'zh-Hans-CN') * sortDir;
    });
  }

  dataBody.innerHTML = sorted.map(function(s){
    return '<tr class="row" data-name="' + s.name + '">' +
      '<td><span class="td-idx">' + (s.order < 10 ? '0' : '') + s.order + '</span></td>' +
      '<td><span class="td-name">' + s.name + '</span><span class="td-loc">' + s.loc + '</span></td>' +
      '<td><span>' + s.type + '</span><span class="td-loc">' + s.level + '</span></td>' +
      '<td><span>' + s.region + '</span></td>' +
      '<td class="td-price"><span>' + s.price + '</span></td>' +
      '<td class="td-hours"><span>' + s.hours + '</span></td>' +
      '<td class="td-best"><span>' + s.best + '</span></td>' +
      '<td class="td-whc"><span>' + whcText(s.whc) + '</span></td>' +
    '</tr>';
  }).join('');

  if (dataCount) dataCount.textContent = String(list.length);

  dataBody.querySelectorAll('tr.row').forEach(function(tr){
    tr.addEventListener('click', function(){ openSheet(tr.dataset.name); });
  });

  document.querySelectorAll('#dataTable th.sortable').forEach(function(th){
    th.classList.remove('sorted-asc', 'sorted-desc');
    if (th.dataset.sort === sortKey){
      th.classList.add(sortDir === 1 ? 'sorted-asc' : 'sorted-desc');
    }
  });
}

document.querySelectorAll('#dataTable th.sortable').forEach(function(th){
  th.addEventListener('click', function(){
    const key = th.dataset.sort;
    if (sortKey === key){ sortDir = -sortDir; } else { sortKey = key; sortDir = 1; }
    renderTable();
  });
});

/* 导出 CSV */
const dataExport = document.getElementById('dataExport');
if (dataExport){
  dataExport.addEventListener('click', function(){
    const params = new URLSearchParams();
    if (query) params.set('q', query);
    if (activeRegion !== 'all') params.set('region', activeRegion);
    window.location.href = '/api/export.csv?' + params.toString();
  });
}

/* ===== 视图切换：图集 / 数据表 / 对比 / 地图 ===== */
const galCompare = document.getElementById('galCompare');
const galMap = document.getElementById('galMap');

function currentCount(){ return SPOTS.filter(spotVisible).length; }

function updateStatus(n){
  if (!galStatus) return;
  if (activeView === 'compare'){
    galStatus.innerHTML = '任选两处，逐项对比';
    return;
  }
  if (activeView === 'map'){
    galStatus.innerHTML = '圆点按大区着色 · 点击查看档案';
    return;
  }
  if (query){
    galStatus.innerHTML = '找到 <b>' + n + '</b> 处 · 「' + query.replace(/</g, '&lt;') + '」' +
      (activeRegion === 'all' ? '' : ' · ' + activeRegion);
  } else if (activeRegion !== 'all'){
    galStatus.innerHTML = activeRegion + ' · <b>' + n + '</b> 处';
  } else {
    galStatus.innerHTML = '<b>' + SPOTS.length + '</b> 处地标 · 点击任意一张查看档案';
  }
}

function setView(v){
  activeView = v;
  galGrid.style.display = v === 'grid' ? '' : 'none';
  galData.classList.toggle('open', v === 'data');
  galCompare.classList.toggle('open', v === 'compare');
  galMap.classList.toggle('open', v === 'map');
  galEmpty.classList.toggle('show', currentCount() === 0 && v === 'grid');
  if (v === 'grid' && !reduceMotion){
    galGrid.classList.remove('view-in');
    void galGrid.offsetWidth;
    galGrid.classList.add('view-in');
  }
  if (v === 'compare') renderCompare();
  updateStatus(currentCount());
}

/* ===== 地图：经纬度散点（无第三方底图） ===== */
const REGION_COLOR = {
  '华北': '#B0522C',
  '华东': '#6C7358',
  '华中': '#9A6A4A',
  '华南': '#C08A3E',
  '西南': '#7C5E52',
  '西北': '#8A7A5C'
};

/* [名称, 经度, 纬度, 标签位置 r=右侧 / l=左侧 / a=上方] */
const COORDS = [
  ['故宫', 116.39, 39.92, 'r'],
  ['慕田峪长城', 116.56, 40.43, 'a', -10, -14],
  ['平遥古城', 112.17, 37.19, 'r'],
  ['泰山', 117.13, 36.19, 'r'],
  ['黄山', 118.16, 30.13, 'r'],
  ['上海外滩', 121.49, 31.24, 'r'],
  ['福建土楼', 117.06, 24.60, 'r'],
  ['张家界', 110.47, 29.32, 'r'],
  ['桂林漓江', 110.29, 25.27, 'r'],
  ['三亚亚龙湾', 109.64, 18.23, 'r'],
  ['九寨沟', 103.92, 33.26, 'r'],
  ['稻城亚丁', 100.33, 28.45, 'l'],
  ['布达拉宫', 91.11, 29.66, 'r'],
  ['玉龙雪山', 100.18, 27.10, 'r'],
  ['莫高窟', 94.81, 40.04, 'l'],
  ['张掖丹霞', 100.12, 38.96, 'r'],
  ['青海湖', 100.20, 36.89, 'r'],
  ['喀纳斯', 87.02, 48.70, 'r']
];

function px(lon){ return 40 + (lon - 73) / 62 * 810; }
function py(lat){ return 50 + (54 - lat) / 36 * 430; }

function buildMap(){
  const svg = document.getElementById('gpSvg');
  if (!svg) return;
  let out = '<g class="gp-grid">';
  [80, 90, 100, 110, 120, 130].forEach(function(lon){
    out += '<line x1="' + px(lon).toFixed(1) + '" y1="50" x2="' + px(lon).toFixed(1) + '" y2="480"/>';
  });
  [20, 30, 40, 50].forEach(function(lat){
    out += '<line x1="40" y1="' + py(lat).toFixed(1) + '" x2="850" y2="' + py(lat).toFixed(1) + '"/>';
  });
  out += '</g><g class="gp-axis">';
  [80, 100, 120].forEach(function(lon){
    out += '<text x="' + px(lon).toFixed(1) + '" y="496" text-anchor="middle">' + lon + '°E</text>';
  });
  [20, 30, 40, 50].forEach(function(lat){
    out += '<text x="34" y="' + (py(lat) + 3).toFixed(1) + '" text-anchor="end">' + lat + '°N</text>';
  });
  out += '</g>';

  const compact = window.matchMedia('(max-width:720px)').matches;
  COORDS.forEach(function(c, i){
    const s = spotMap[c[0]];
    if (!s) return;
    const x = px(c[1]) + (c[4] || 0), y = py(c[2]) + (c[5] || 0);
    const color = REGION_COLOR[s.region] || '#B0522C';
    if (compact){
      out += '<g class="gp-dot" data-name="' + s.name + '" style="--dot-c:' + color + '">' +
        '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="6.5"/>' +
      '</g>';
    } else {
      let lx = x + 9, ly = y + 3.5, anchor = 'start';
      if (c[3] === 'l'){ lx = x - 9; anchor = 'end'; }
      if (c[3] === 'a'){ lx = x; ly = y - 9; anchor = 'middle'; }
      out += '<g class="gp-dot" data-name="' + s.name + '" style="--dot-c:' + color + '">' +
        '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="5"/>' +
        '<text x="' + lx.toFixed(1) + '" y="' + ly.toFixed(1) + '" text-anchor="' + anchor + '">' + s.name + '</text>' +
      '</g>';
    }
  });
  svg.innerHTML = out;

  svg.querySelectorAll('.gp-dot').forEach(function(g){
    g.addEventListener('click', function(){ openSheet(g.dataset.name); });
  });

  const legend = document.getElementById('mapLegend');
  if (compact){
    legend.className = 'map-legend compact';
    legend.innerHTML = COORDS.map(function(c, i){
      const s = spotMap[c[0]];
      if (!s) return '';
      const color = REGION_COLOR[s.region] || '#B0522C';
      return '<button class="lg-item" data-name="' + s.name + '"><i style="background:' + color + '"></i>' + s.name + '</button>';
    }).join('');
    legend.querySelectorAll('.lg-item').forEach(function(b){
      b.addEventListener('click', function(){ openSheet(b.dataset.name); });
    });
  } else {
    legend.className = 'map-legend';
    legend.innerHTML = Object.keys(REGION_COLOR).map(function(r){
      return '<span><i style="background:' + REGION_COLOR[r] + '"></i>' + r + '</span>';
    }).join('');
  }
}

let mapMq = null;
function watchMap(){
  const mq = window.matchMedia('(max-width:720px)');
  if (mapMq && mapMq.matches === mq.matches) return;
  mapMq = mq;
  buildMap(); paintMap();
}
window.addEventListener('resize', function(){ setTimeout(watchMap, 180); });

function paintMap(){
  document.querySelectorAll('#gpSvg .gp-dot').forEach(function(g){
    const s = spotMap[g.dataset.name];
    g.classList.toggle('dim', !s || !spotVisible(s));
  });
}

/* ===== 两处对比 ===== */
const cmpA = document.getElementById('cmpA');
const cmpB = document.getElementById('cmpB');
const cmpBody = document.getElementById('cmpBody');

if (cmpA && cmpB){
  SPOTS.forEach(function(s){
    cmpA.insertAdjacentHTML('beforeend', '<option value="' + s.name + '">' + s.name + ' · ' + s.loc + '</option>');
    cmpB.insertAdjacentHTML('beforeend', '<option value="' + s.name + '">' + s.name + ' · ' + s.loc + '</option>');
  });
  cmpA.value = '故宫';
  cmpB.value = '黄山';
}

function renderCompare(){
  if (!cmpBody) return;
  const aName = cmpA.value;
  const bName = cmpB.value;
  fetch('/api/compare?a=' + encodeURIComponent(aName) + '&b=' + encodeURIComponent(bName))
    .then(function(r){ return r.json(); })
    .then(function(d){ drawCompare(d.a, d.b); })
    .catch(function(){ drawCompare(spotMap[aName] || SPOTS[0], spotMap[bName] || SPOTS[1]); });
}

function drawCompare(a, b){
  if (!a || !b) return;

  function hero(s){
    return '<figure><img src="' + s.img + '" alt="' + s.name + '">' +
      '<figcaption><b>' + s.name + '</b><span>' + s.loc + '</span></figcaption></figure>';
  }

  function row(label, x, y){
    const diff = String(x) !== String(y);
    return '<div class="cmp-row"><span class="cr-label">' + label + '</span>' +
      '<span class="cr-val' + (diff ? ' diff' : '') + '">' + x + '</span>' +
      '<span class="cr-val' + (diff ? ' diff' : '') + '">' + y + '</span></div>';
  }

  cmpBody.innerHTML =
    '<div class="cmp-hero">' + hero(a) + hero(b) + '</div>' +
    '<div class="cmp-table">' +
      row('所在地', a.loc, b.loc) +
      row('类型', a.type, b.type) +
      row('等级', a.level, b.level) +
      row('门票', a.price, b.price) +
      row('开放时间', a.hours, b.hours) +
      row('最佳季节', a.best, b.best) +
      row('世界遗产', whcText(a.whc), whcText(b.whc)) +
      row('体量', a.scale, b.scale) +
      row('一句话', a.intro, b.intro) +
    '</div>';

  cmpBody.querySelectorAll('.cmp-hero img').forEach(function(img, i){
    img.addEventListener('click', function(){ openSheet(i === 0 ? a.name : b.name); });
  });
}

if (cmpA) cmpA.addEventListener('change', function(){ renderCompare(); });
if (cmpB) cmpB.addEventListener('change', function(){ renderCompare(); });

/* ===== 我的清单：本地保存 + 门票估算 ===== */
const LIST_KEY = 'yuanshan-spot-list-v1';
const listFab = document.getElementById('listFab');
const listCount = document.getElementById('listCount');
const drawer = document.getElementById('drawer');
const drawerVeil = document.getElementById('drawerVeil');
const drList = document.getElementById('drList');
const drCount = document.getElementById('drCount');
const drTotal = document.getElementById('drTotal');
const drPeople = document.getElementById('drPeople');
const drNote = document.getElementById('drNote');
const sheetAdd = document.getElementById('sheetAdd');

let myList = [];
try {
  const raw = JSON.parse(localStorage.getItem(LIST_KEY) || '[]');
  if (Array.isArray(raw)) myList = raw.filter(function(n){ return !!spotMap[n]; });
} catch (e){ myList = []; }
let people = 2;

function saveList(){
  try { localStorage.setItem(LIST_KEY, JSON.stringify(myList)); } catch (e){}
}

function yuan(n){ return '¥' + Number(n).toLocaleString('zh-CN'); }

function renderList(){
  listCount.textContent = String(myList.length);
  drCount.textContent = String(myList.length);

  if (!myList.length){
    drList.innerHTML = '<div class="dr-empty">还没有选景点。打开任意一张图片，在档案里点「加入我的清单」，这里会自动算出门票和人数合计。</div>';
  } else {
    drList.innerHTML = myList.map(function(n){
      const s = spotMap[n];
      return '<div class="dr-item">' +
        '<img src="' + s.img + '" alt="' + s.name + '">' +
        '<div class="dr-info"><span class="di-name">' + s.name + '</span>' +
        '<span class="di-loc">' + s.loc + '</span>' +
        '<span class="di-price">' + s.price + '</span></div>' +
        '<button class="di-x" data-remove="' + s.name + '" aria-label="移除 ' + s.name + '">×</button>' +
      '</div>';
    }).join('');
    drList.querySelectorAll('[data-remove]').forEach(function(btn){
      btn.addEventListener('click', function(){ toggleList(btn.dataset.remove); });
    });
  }

  const perPerson = myList.reduce(function(sum, n){ return sum + (spotMap[n].priceNum || 0); }, 0);
  const total = perPerson * people;
  drTotal.textContent = yuan(total);
  drNote.textContent = myList.length
    ? '每人 ' + yuan(perPerson) + ' × ' + people + ' 人。按成人全票价估算，不含索道、景区交通、演出、住宿与往返路费。'
    : '按成人全票价估算，不含索道、景区交通、演出、住宿与往返路费。';

  if (drExport){
    const empty = !myList.length;
    drExport.disabled = empty;
    drExport.style.opacity = empty ? '.4' : '';
    drExport.style.pointerEvents = empty ? 'none' : '';
  }
  if (sheetAdd){
    const inList = myList.indexOf(sheetName) !== -1;
    sheetAdd.classList.toggle('on', inList);
    sheetAdd.textContent = inList ? '✓ 已在清单 · 点此移除' : '＋ 加入我的清单';
  }
}

function toggleList(name){
  const i = myList.indexOf(name);
  if (i === -1) myList.push(name); else myList.splice(i, 1);
  saveList();
  renderList();
}

function openDrawer(){
  drawer.classList.add('open');
  drawerVeil.classList.add('open');
  document.body.style.overflow = 'hidden';
}
function closeDrawer(){
  drawer.classList.remove('open');
  drawerVeil.classList.remove('open');
  document.body.style.overflow = '';
}

if (listFab) listFab.addEventListener('click', openDrawer);
const drClose = document.getElementById('drClose');
if (drClose) drClose.addEventListener('click', closeDrawer);
if (drawerVeil) drawerVeil.addEventListener('click', closeDrawer);
if (sheetAdd) sheetAdd.addEventListener('click', function(){ toggleList(sheetName); });

const sheetCopy = document.getElementById('sheetCopy');
if (sheetCopy) sheetCopy.addEventListener('click', function(){
  const s = spotMap[sheetName];
  if (!s) return;
  const text = s.name + '｜' + s.loc + '｜门票 ' + s.price + '｜' + s.hours;
  const done = function(){
    sheetCopy.textContent = '已复制';
    sheetCopy.classList.add('on');
    setTimeout(function(){ sheetCopy.textContent = '复制要点'; sheetCopy.classList.remove('on'); }, 1500);
  };
  if (navigator.clipboard && navigator.clipboard.writeText){
    navigator.clipboard.writeText(text).then(done).catch(done);
  } else {
    const ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch (err) {}
    document.body.removeChild(ta); done();
  }
});

document.getElementById('drPlus').addEventListener('click', function(){
  people = Math.min(9, people + 1);
  drPeople.textContent = String(people);
  renderList();
});
document.getElementById('drMinus').addEventListener('click', function(){
  people = Math.max(1, people - 1);
  drPeople.textContent = String(people);
  renderList();
});

document.getElementById('drClear').addEventListener('click', function(){
  myList = [];
  saveList();
  renderList();
});

document.getElementById('drExport').addEventListener('click', function(){
  if (!myList.length){ openDrawer(); return; }
  const perPerson = myList.reduce(function(sum, n){ return sum + (spotMap[n].priceNum || 0); }, 0);
  const lines = [
    '远山 · 我的清单',
    '导出时间：' + new Date().toLocaleDateString('zh-CN'),
    '共 ' + myList.length + ' 处 · ' + people + ' 人同行',
    ''
  ];
  myList.forEach(function(n, i){
    const s = spotMap[n];
    lines.push((i + 1) + '. ' + s.name + '（' + s.loc + '）');
    lines.push('   门票：' + s.price + ' · 开放：' + s.hours + ' · 最佳季节：' + s.best);
  });
  lines.push('');
  lines.push('门票合计：' + yuan(perPerson * people) + '（每人 ' + yuan(perPerson) + ' × ' + people + ' 人）');
  lines.push('');
  lines.push('说明：按成人全票价估算，不含索道、景区交通、演出、住宿与往返路费；出行前请核对景区当日公告。');

  const blob = new Blob([lines.join('\n')], {type:'text/plain;charset=utf-8'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = '远山·我的清单.txt';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(a.href);
});

watchMap();
/* ===== 景点档案层 ===== */
const sheet = document.getElementById('sheet');
const sheetImg = document.getElementById('sheetImg');
const sheetRegion = document.getElementById('sheetRegion');
const sheetKicker = document.getElementById('sheetKicker');
const sheetTitle = document.getElementById('sheetTitle');
const sheetLoc = document.getElementById('sheetLoc');
const sheetTags = document.getElementById('sheetTags');
const sheetIntro = document.getElementById('sheetIntro');
const sheetFacts = document.getElementById('sheetFacts');
const sheetLive = document.getElementById('sheetLive');
let liveSeq = 0;

function renderWeather(ok, data){
  if (!sheetLive) return;
  if (!ok || !data){
    sheetLive.className = 'sheet-live idle';
    sheetLive.innerHTML = '<span class="dot"></span><span>实时天气暂时取不到（联网后自动显示，档案内容不受影响）。</span>';
    return;
  }
  const note = data.source === 'live' ? '' : '<em>（缓存）</em>';
  sheetLive.className = 'sheet-live';
  sheetLive.innerHTML = '<span class="dot live"></span><span>' + data.summary + note + '</span>';
}

function loadWeather(name){
  if (!sheetLive) return;
  const seq = ++liveSeq;
  sheetLive.className = 'sheet-live idle';
  sheetLive.innerHTML = '<span class="dot"></span><span>正在按坐标获取实时天气……</span>';
  const timer = setTimeout(function(){
    if (seq !== liveSeq) return;
    liveSeq++;
    renderWeather(false, null);
  }, 9000);
  fetch('/api/weather/' + encodeURIComponent(name), {headers: {'Accept': 'application/json'}})
    .then(function(r){ return r.ok ? r.json() : {ok: false}; })
    .then(function(d){
      clearTimeout(timer);
      if (seq !== liveSeq) return;
      renderWeather(d && d.ok, d && d.data);
    })
    .catch(function(){
      clearTimeout(timer);
      if (seq !== liveSeq) return;
      renderWeather(false, null);
    });
}
const sheetTips = document.getElementById('sheetTips');
const sheetSrc = document.getElementById('sheetSrc');
const sheetBody = document.getElementById('sheetBody');
let sheetName = '故宫';

function visibleNames(){
  const names = SPOTS.filter(spotVisible).map(function(s){ return s.name; });
  return names.length ? names : SPOTS.map(function(s){ return s.name; });
}

function coordOf(name){
  for (var i = 0; i < COORDS.length; i++){ if (COORDS[i][0] === name) return COORDS[i]; }
  return null;
}

function openSheet(name){
  const s = spotMap[name];
  if (!s) return;
  sheetName = name;
  sheetImg.src = s.img;
  sheetImg.alt = name;
  sheetRegion.textContent = s.region;
  sheetKicker.textContent = s.loc.replace(' · ', ' / ') + ' · Landmark File';
  sheetTitle.textContent = s.name;
  sheetLoc.textContent = s.type;
  const tagList = [s.level];
  if (s.whc) tagList.push('世界遗产 ' + s.whc + ' 年');
  if (!s.priceNum) tagList.push('免费开放');
  sheetTags.innerHTML = tagList.map(function(t){
    return '<span class="sheet-tag">' + t + '</span>';
  }).join('');
  sheetIntro.textContent = s.intro;
  const c = coordOf(name);
  const coordText = c ? c[1].toFixed(2) + '°E · ' + c[2].toFixed(2) + '°N' : '—';
  sheetFacts.innerHTML = [
    ['门票', s.price],
    ['开放时间', s.hours],
    ['最佳季节', s.best],
    ['世界遗产', whcText(s.whc)],
    ['体量', s.scale],
    ['所在地', s.loc],
    ['坐标', coordText],
    ['分区', s.region + ' · ' + s.type]
  ].map(function(f){
    return '<div class="fact-item"><span>' + f[0] + '</span><b>' + f[1] + '</b></div>';
  }).join('');
  sheetTips.innerHTML = s.tips.map(function(t){ return '<li>' + t + '</li>'; }).join('');
  sheetSrc.innerHTML = '数据核对：' + s.src + ' · <a href="' + s.url + '" target="_blank" rel="noopener">查看官方页面</a> ｜ 价格与时间为 2025—2026 年公开资料整理，出行前以景区当日公告为准。';
  loadWeather(name);
  sheetBody.scrollTop = 0;
  sheet.classList.add('open');
  document.body.style.overflow = 'hidden';
  renderList();
}

function closeSheet(){
  sheet.classList.remove('open');
  document.body.style.overflow = '';
}

function stepSheet(dir){
  const names = visibleNames();
  if (!names.length) return;
  const i = names.indexOf(sheetName);
  const next = names[(i + dir + names.length) % names.length];
  if (reduceMotion){ openSheet(next); return; }
  sheet.classList.add('swapping');
  setTimeout(function(){
    openSheet(next);
    requestAnimationFrame(function(){ sheet.classList.remove('swapping'); });
  }, 150);
}

tiles.forEach(function(t){
  t.addEventListener('click', function(){ openSheet(t.dataset.name); });
});

document.getElementById('sheetClose').addEventListener('click', closeSheet);
document.getElementById('sheetPrev').addEventListener('click', function(){ stepSheet(-1); });
document.getElementById('sheetNext').addEventListener('click', function(){ stepSheet(1); });
sheet.addEventListener('click', function(e){
  if (e.target === sheet) closeSheet();
});
document.addEventListener('keydown', function(e){
  if (!sheet.classList.contains('open')) return;
  if (e.key === 'Escape') closeSheet();
  if (e.key === 'ArrowLeft') stepSheet(-1);
  if (e.key === 'ArrowRight') stepSheet(1);
});

/* 全局快捷键：/ 搜景点 · L 开关清单 · Esc 关浮层 */
document.addEventListener('keydown', function(e){
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const el = e.target || {};
  const tag = (el.tagName || '').toLowerCase();
  const typing = tag === 'input' || tag === 'textarea' || tag === 'select' || el.isContentEditable;

  if (e.key === '/' && !typing && galSearch){
    e.preventDefault();
    document.getElementById('gallery').scrollIntoView({behavior: reduceMotion ? 'auto' : 'smooth', block: 'start'});
    setTimeout(function(){ galSearch.focus(); }, reduceMotion ? 0 : 420);
    return;
  }
  if (e.key === 'Escape'){
    if (drawer.classList.contains('open')) closeDrawer();
    return;
  }
  if ((e.key === 'l' || e.key === 'L') && !typing){
    if (drawer.classList.contains('open')) closeDrawer(); else openDrawer();
  }
});

renderFiltered();
applyFilters(true);
renderList();

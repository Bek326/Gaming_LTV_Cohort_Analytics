'use strict';
const D = JSON.parse(byId('data').textContent);
const CH = { Organic: 'Органика', UGC: 'Блогеры (UGC)' }, name = (c) => CH[c] || c, DAYS = [1, 3, 7, 14, 30, 60, 90];
const BLUE = 'var(--c1)', ORANGE = 'var(--c2)', p0 = fmt.pct(0), p1 = fmt.pct(1), x2 = fmt.dec(2), usd = fmt.usd(2);

function render() {
  const v = D.views[`${byId('f-period').value}|${byId('f-os').value}`], k = v.kpi, paid = v.economics.filter((x) => x.cac > 0);
  kpis([
    { label: 'Установки', value: fmt.int(k.installs), hint: 'за выбранные месяцы' },
    { label: 'Удержание, день 1', value: p1(k.d1), hint: `через неделю ${p1(k.d7)}, через месяц ${p1(k.d30)}` },
    { label: 'LTV', value: usd(k.ltv), hint: 'доход на одну установку' },
    { label: 'LTV : CAC', value: x2(k.ltv_cac), hint: 'с учётом бесплатной органики' },
    { label: 'Платящих игроков', value: p1(k.payer_rate), hint: `в среднем ${usd(k.arppu)} на каждого` },
    { label: 'Доход от покупок', value: '$' + fmt.short(k.revenue), hint: 'за всё время наблюдения' },
  ]);

  const sure = paid.filter((x) => x.low > 1), unsure = paid.filter((x) => x.low <= 1);
  card('c-ratio', { title: 'Какая реклама окупается', sub: 'LTV : CAC по каналам. Тонкая линия: 95 % интервал', note: (unsure.length ? `Окупаемость не доказана: ${unsure.map((x) => name(x.channel)).join(', ')}. Интервал включает 1.` : 'Все платные каналы окупаются даже по нижней границе интервала.') + ' Органика бесплатна, поэтому её здесь нет.',
    draw: (el_, w) => barChart(el_, w, { label: 'LTV к CAC по каналам', format: x2, bar: 24, refs: [{ value: 1, label: 'окупаемость' }], rows: paid.map((x) => ({ label: name(x.channel), values: [x.ratio], lo: x.low, hi: x.high,
      tip: [['LTV : CAC', x2(x.ratio)], ['95 % интервал', `${x2(x.low)}–${x2(x.high)}`], ['LTV', usd(x.ltv)], ['CAC', usd(x.cac)], ['Установок', fmt.int(x.installs)]] })) }),
    table: () => ({ head: ['Канал', 'Установок', 'LTV', 'CAC', 'LTV : CAC', '95 % интервал', 'Платящих'], rows: v.economics.map((x) => [name(x.channel), fmt.int(x.installs), usd(x.ltv), usd(x.cac), x.ratio == null ? '–' : x2(x.ratio), x.ratio == null ? '–' : `${x2(x.low)}–${x2(x.high)}`, p1(x.payer_rate)]) }) });
  card('c-curve', { title: 'Сколько игроков остаётся', sub: 'Доля активных на N-й день после установки', note: `Большая часть потерь приходится на первые сутки: на следующий день возвращаются ${p0(k.d1)} игроков. Небольшие всплески позже заложены в синтетических данных.`,
    draw: (el_, w) => lineChart(el_, w, { label: 'Кривая удержания', labels: v.curve.slice(1).map((_, i) => i + 1), xTicks: [1, 7, 14, 30, 45, 60, 75, 90], xLong: (d) => `День ${d}`, y: p1, axis: p0, height: 262, series: [{ name: 'Активны', color: BLUE, values: v.curve.slice(1) }] }),
    table: () => ({ head: ['День', 'Активны'], rows: DAYS.map((d) => [d, p1(v.curve[d])]) }) });

  const top = Math.max(...paid.flatMap((x) => [v.cumulative[x.channel][90], x.cac]));
  card('c-payback', { title: 'Через сколько дней возвращаются деньги за рекламу', sub: 'Покупки на одну установку нарастающим итогом, $. Игроки, которых мы наблюдали хотя бы 90 дней', legend: [['Покупки на установку', BLUE, 'line'], ['CAC, цена установки', 'var(--ink-2)', 'line dash']],
    draw: (el_, w) => { const grid = el('div', { class: 'multiples' }); el_.append(grid); paid.forEach((x) => { const box = el('div'), day = v.payback[x.channel]; grid.append(el('div', {}, el('h4', {}, name(x.channel)), el('p', {}, day == null ? 'Не окупился за 90 дней' : `Окупился на ${day}-й день`), box));
      lineChart(box, box.clientWidth, { label: `Окупаемость: ${name(x.channel)}`, labels: [...Array(91).keys()], xTicks: [0, 30, 60, 90], xLong: (d) => `День ${d}`, y: usd, axis: (a) => '$' + nf(a, a % 1 ? 1 : 0), height: 170, max: top, tickCount: 3, refs: [{ value: x.cac }], series: [{ name: 'Покупки на установку', color: BLUE, values: v.cumulative[x.channel] }] }); }); },
    table: () => ({ head: ['Канал', 'CAC', 'День 7', 'День 30', 'День 90', 'Окупился'], rows: paid.map((x) => { const c = v.cumulative[x.channel], d = v.payback[x.channel]; return [name(x.channel), usd(x.cac), usd(c[7]), usd(c[30]), usd(c[90]), d == null ? 'нет' : `день ${d}`]; }) }) });
  const chans = [...new Set(v.heat.map((x) => x.channel))].sort((a, c) => v.heat.find((x) => x.channel === c && x.day === 1).rate - v.heat.find((x) => x.channel === a && x.day === 1).rate), first = v.heat.find((x) => x.channel === chans[0] && x.day === 1), lastC = v.heat.find((x) => x.channel === chans[chans.length - 1] && x.day === 1);
  card('c-heat', { title: 'Удержание по каналам', sub: 'Доля активных на N-й день', note: `Лучший канал по первому дню: ${name(chans[0])}, ${p1(first.rate)}. Худший: ${name(chans[chans.length - 1])}, ${p1(lastC.rate)}.`,
    draw: (el_, w) => heatmap(el_, w, { label: 'Удержание по каналам и дням', rows: chans.map(name), cols: DAYS.map((d) => (w > 560 ? `День ${d}` : `D${d}`)), cellH: 36, scale: p0, cells: chans.map((c) => DAYS.map((d) => { const x = v.heat.find((h) => h.channel === c && h.day === d); return x.users ? { value: x.rate, text: p1(x.rate), tip: [['Активны', p1(x.rate)], ['Игроков в расчёте', fmt.int(x.users)]] } : null; })) }),
    table: () => ({ head: ['Канал', ...DAYS.map((d) => `День ${d}`)], rows: chans.map((c) => [name(c), ...DAYS.map((d) => p1(v.heat.find((h) => h.channel === c && h.day === d).rate))]) }) });

  const s = v.concentration.share;
  card('c-whales', { title: 'Доход держится на небольшой группе', sub: 'Доля покупок, которую дают самые крупные плательщики', note: `10${NB}% плательщиков дают ${p0(s[9])} дохода от покупок, 1${NB}% дают ${p0(s[0])}. Всего платили ${fmt.int(v.concentration.payers)} игроков.`,
    draw: (el_, w) => lineChart(el_, w, { label: 'Концентрация покупок', labels: s.map((_, i) => i + 1), height: 350, xTicks: [1, 10, 25, 50, 75, 100], xShort: (x) => `${x}${NB}%`, xLong: (x) => `Топ ${x}${NB}% плательщиков`, y: p0, max: 1, series: [{ name: 'Доля дохода', color: BLUE, values: s }] }),
    table: () => ({ head: ['Топ плательщиков', 'Доля дохода'], rows: [1, 5, 10, 20, 50, 100].map((x) => [`${x} %`, p1(s[x - 1])]) }) });
  const lead = v.items[0];
  card('c-items', { title: 'Что покупают', sub: 'Доля товара в доходе и в числе покупок', legend: [['Доход', BLUE], ['Число покупок', ORANGE]], note: `${lead.item} покупают редко (${p0(lead.purchase_share)} покупок), но он даёт ${p0(lead.revenue_share)} дохода.`,
    draw: (el_, w) => barChart(el_, w, { label: 'Товары в доходе и покупках', colors: [BLUE, ORANGE], format: p0, rows: v.items.map((x) => ({ label: x.item, values: [x.revenue_share, x.purchase_share], tip: [['Доля дохода', p1(x.revenue_share), BLUE], ['Доля покупок', p1(x.purchase_share), ORANGE], ['Средняя покупка', usd(x.avg)]] })) }),
    table: () => ({ head: ['Товар', 'Доля дохода', 'Доля покупок', 'Средняя покупка'], rows: v.items.map((x) => [x.item, p1(x.revenue_share), p1(x.purchase_share), usd(x.avg)]) }) });
}

function renderModel() {
  const c = D.results.churn_model, d = D.deciles;
  card('c-deciles', { title: 'Модель отличает группы, но не отдельных игроков', sub: 'Доля не вернувшихся на 8–30-й день по группам риска', note: `ROC AUC ${x2(c.roc_auc)}, а правило «меньше активных дней, выше риск» даёт ${x2(c.auc_rule)}. Первая неделя почти не предсказывает возвращение, поэтому модель годится только для очерёдности рассылок.`,
    draw: (el_, w) => columnChart(el_, w, { label: 'Фактический уход по группам риска', labels: d.map((x) => x.decile), xLong: (x) => `Группа риска ${x} из 10`, y: p0, values: true, extra: (i) => [['Прогноз', p0(d[i].predicted)], ['Игроков', fmt.int(d[i].users)]], series: [{ name: 'Не вернулись', color: BLUE, values: d.map((x) => x.actual) }] }),
    table: () => ({ head: ['Группа риска', 'Игроков', 'Не вернулись', 'Прогноз'], rows: d.map((x) => [x.decile, fmt.int(x.users), p1(x.actual), p1(x.predicted)]) }) });
  const F = { active_days: 'Активные дни в первую неделю', 'channel_TikTok Ads': 'Пришёл из TikTok Ads', channel_Organic: 'Пришёл сам', channel_UGC: 'Пришёл от блогера', spend: 'Траты в первую неделю', rewarded_videos: 'Просмотры рекламы за награду', 'channel_Apple ASA': 'Пришёл из Apple ASA', country_BR: 'Бразилия' };
  card('c-drivers', { title: 'Что связано с уходом', sub: 'Вес признака в логистической регрессии', legend: [['Повышает риск', ORANGE], ['Снижает риск', BLUE]], note: 'Самый сильный признак: сколько дней из первой недели игрок заходил в игру.',
    draw: (el_, w) => barChart(el_, w, { label: 'Факторы ухода', signed: true, colors: [BLUE, ORANGE], format: x2, bar: 18, rows: D.drivers.map((x) => ({ label: F[x.feature] || x.feature, values: [x.weight] })), names: ['Вес'] }),
    table: () => ({ head: ['Признак', 'Вес'], rows: D.drivers.map((x) => [F[x.feature] || x.feature, nf(x.weight, 3)]) }) });
}
startPage(render); renderModel();

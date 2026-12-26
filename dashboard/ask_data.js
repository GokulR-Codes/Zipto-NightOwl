(() => {
  'use strict';

  const metricRules = [
    {key: 'netGmv', name: 'Net GMV', test: /\bnet gmv\b|gmv (?:after|minus) refunds/, get: x => (x.gmv - x.refunded) / 100, format: money},
    {key: 'gmv', name: 'Gross GMV', test: /\bgmv\b|gross merchandise value/, get: x => x.gmv / 100, format: money},
    {key: 'aov', name: 'AOV', test: /\baov\b|average (?:gross )?order (?:value|size)/, get: x => avg(x.gmv / 100, x.orders), format: money},
    {key: 'margin', name: 'Margin per order', test: /\bmargin\b|\bcontribution\b/, get: x => avg(x.margin, x.orders), format: money},
    {key: 'repeat', name: 'Repeat rate', test: /\brepeat\b|\breturning customers\b/, get: x => avg(x.repeated, x.buyerCount), format: percent},
    {key: 'onTime', name: 'On-time %', test: /\bon[ -]time\b|\bsla\b|within (?:the )?promis/, get: x => avg(x.onTime, x.orders), format: percent},
    {key: 'refund', name: 'Refund rate', test: /\brefunds?\b|\brefunded\b/, get: x => avg(x.refunded, x.gmv), format: percent},
    {key: 'orders', name: 'Delivered orders', test: /\border count\b|\bnumber of orders\b|\bhow many\b[^?]*\borders\b|^orders\b/, get: x => x.orders, format: value => number.format(value)},
  ];
  const metric = Object.fromEntries(metricRules.map(rule => [rule.key, rule]));
  const aliases = {
    Bengaluru: /\b(?:bengaluru|bangalore|blr)\b/,
    Mumbai: /\b(?:mumbai|bombay)\b/,
    Gurugram: /\b(?:gurugram|gurgaon)\b/,
    Hyderabad: /\b(?:hyderabad|hyd)\b/,
  };
  const examples = [
    'Is night margin positive in Bengaluru?',
    'Compare night and day on-time %.',
    'How much lift did free delivery produce?',
    'Do night users order more during the day?',
    'Forecast the next four weeks.',
  ];
  const datasetScope = `${shortDate(0)}–${shortDate(data.days.length - 1)} 2026 IST`;
  const forecastDate = iso => dateFormat.format(new Date(`${iso}T00:00:00Z`));
  const signed = value => `${value > 0 ? '+' : ''}${value.toFixed(3)}`;
  let context = null;

  function help(message) {
    return {lines: [message, 'Try a metric such as net GMV, AOV, margin per order, repeat rate, on-time delivery, refunds, or delivered orders. You can add a city, night or day, a week from 1 to 16, or an experiment group.']};
  }

  function periodFrom(text) {
    const range = text.match(/\b(?:weeks?|w)\s*(\d{1,2})\s*(?:to|-|through)\s*(?:w(?:eek)?\s*)?(\d{1,2})\b/);
    const week = text.match(/\b(?:week|w)\s*(\d{1,2})\b/);
    const weekCount = data.days.length / 7;
    if (range) {
      const first = Number(range[1]);
      const last = Number(range[2]);
      if (first < 1 || last > weekCount || first > last) return {error: `Use weeks 1 to ${weekCount} in ascending order.`};
      return {week: all, customWindow: {first: (first - 1) * 7, after: last * 7}};
    }
    if (week) {
      const selected = Number(week[1]);
      if (selected < 1 || selected > weekCount) return {error: `Observed orders cover weeks 1 to ${weekCount}. Ask for the forecast to see the next four weeks.`};
      return {week: selected - 1, customWindow: null};
    }
    if (/\b(?:before|pre)\s*launch\b/.test(text)) return {week: all, customWindow: {first: 0, after: data.launchDay}};
    if (/\blast (?:4|four) weeks\b/.test(text)) return {week: all, customWindow: {first: data.days.length - 28, after: data.days.length}};
    if (/\b(?:latest|last) week\b/.test(text)) return {week: weekCount - 1, customWindow: null};
    if (/\b(?:since launch|post launch|after launch)\b/.test(text)) return {week: sinceLaunch, customWindow: null};
    if (/\b(?:all (?:16 )?weeks|full (?:period|dataset)|after cleaning|all time)\b/.test(text)) return {week: all, customWindow: null};
    return null;
  }

  function parse(text) {
    const words = text.toLowerCase().replace(/[–—-]/g, ' ').replace(/\bnight owl\b/g, '').replace(/\s+/g, ' ').trim();
    // Keep a dash in a week range after normalizing dashes in words like on-time.
    const periods = text.toLowerCase().replace(/[–—]/g, '-').replace(/\b(?:pre|post)-launch\b/g, match => match.replace('-', ' '));
    const cityKeys = data.cities.flatMap((city, key) => aliases[city]?.test(words) ? [key] : []);
    const allCities = /\b(?:by city|which city|cities|city ranking)\b/.test(words);
    const day = /\b(?:day|daytime)\b/.test(words);
    const nightWindow = /\b00:00\s*(?:to|-)\s*04:00\b/.test(periods);
    const night = /\b(?:night|nighttime)\b/.test(words) || nightWindow;
    const allBands = /\b(?:all hours|both bands|both hour bands)\b/.test(words);
    const free = /\b(?:free delivery|treatment)\b/.test(words);
    const control = /\bcontrol\b/.test(words);
    const allGroups = /\b(?:all groups|both experiment groups)\b/.test(words);
    const hourMatch = nightWindow ? null : words.match(/\b([01]?\d|2[0-3]):00\b/);
    const city = cityKeys.length ? cityKeys : allCities ? data.cities.map((_, key) => key) : null;
    const band = night && day ? [0, 1] : allBands ? [all] : night ? [0] : day ? [1] : null;
    const group = free && control ? [0, 1] : allGroups ? [all] : free ? [0] : control ? [1] : null;
    const period = periodFrom(periods);
    let metrics = metricRules.filter(rule => rule.test.test(words)).map(rule => rule.key);
    if (metrics.includes('netGmv') && !/\bgross (?:and net )?gmv\b|\bgross and net\b/.test(words)) metrics = metrics.filter(key => key !== 'gmv');
    if (metrics.includes('netGmv')) metrics = metrics.filter(key => key !== 'refund');
    if (!metrics.length && /\borders?\b/.test(words)) metrics = ['orders'];
    if (!metrics.length && /\b(?:performance|summary)\b/.test(words)) metrics = ['orders', 'gmv', 'margin'];
    return {words, metrics, city, band, group, period, hour: hourMatch ? Number(hourMatch[1]) : null,
      rank: /\b(?:worst|lowest|least|most negative)\b/.test(words) ? 1 : /\b(?:best|highest|largest|rank|ranking)\b/.test(words) ? -1 : 0};
  }

  function summaryScope(view) {
    const window = view.customWindow ?? windowDays(view.week);
    const parts = [`${shortDate(window.first)}–${shortDate(window.after - 1)} 2026 IST`,
      view.city === all ? 'All cities' : data.cities[view.city],
      view.hour !== all ? `${hourLabel(view.hour)} IST` : view.band === all ? 'All hours' : bandLabels[view.band],
      view.group === all ? 'All groups' : groupLabels[view.group]];
    if (view.store !== all) parts.splice(2, 0, data.stores[view.store].name);
    return parts.join(' · ');
  }

  function forecastAnswer(parsed) {
    const result = data.bonus.forecast;
    const nextWeek = /\bnext week\b/.test(parsed.words);
    const weeks = nextWeek ? result.weeks.slice(0, 1) : result.weeks;
    const cities = (parsed.city ?? []).map(key => data.cities[key]);
    const formatWeek = row => `${forecastDate(row.start)}–${forecastDate(row.end)}`;
    const selectedOrders = row => cities.length ? cities.reduce((sum, city) => sum + row.cities[city], 0) : row.orders;
    const total = weeks.reduce((sum, row) => sum + selectedOrders(row), 0);
    const lines = [`${number.format(total)} delivered night orders forecast ${nextWeek ? 'for the first week' : 'across four weeks'} after 22 November 2026${cities.length ? ` for ${cities.join(', ')}` : ''}.`,
      `${result.method} had the lowest rolling-backtest error. The forecast assumes the observed hours, footprint and pricing continue.`];
    if (cities.length) {
      lines.push('The city estimate uses each city’s share of orders in the last four observed weeks.');
      return {lines, header: ['Week (IST)', ...cities],
        rows: weeks.map(row => [formatWeek(row), ...cities.map(city => number.format(row.cities[city]))]),
        scope: 'Forecast made at the end of the supplied observation window.'};
    }
    lines.push(`Ranges use the selected model’s largest observed backtest miss (±${number.format(result.radius)} orders).`);
    return {lines, header: ['Week (IST)', 'Forecast', 'Planning range'],
      rows: weeks.map(row => [formatWeek(row), number.format(row.orders), `${number.format(row.low)}–${number.format(row.high)}`]),
      scope: 'Forecast made at the end of the supplied observation window.'};
  }

  function analysisScope(parsed) {
    const cities = parsed.city ?? data.cities.map((_, key) => key);
    const view = {...initial, ...parsed.period};
    return {cities, window: view.customWindow ?? windowDays(view.week)};
  }

  function scopedLabel(cities, window) {
    return `${shortDate(window.first)}–${shortDate(window.after - 1)} 2026 IST · ${cities.map(city => data.cities[city]).join(', ')}`;
  }

  function daytimeAnswer(parsed) {
    const {cities, window} = analysisScope(parsed);
    // Keep adoption fixed over the observed launch, including non-buyers in the roster.
    const adoption = new Uint8Array(data.customerCount);
    const daytime = new Uint32Array(data.customerCount);
    for (let i = 0; i < details.length; i++) {
      const day = details[i] & 127;
      const hour = (details[i] >>> 7) & 31;
      const buyer = customers[i];
      if (hour < 4 && day >= data.launchDay) adoption[buyer] = 1;
      if (hour >= 4 && day >= window.first && day < window.after) daytime[buyer]++;
    }
    const stats = Array.from({length: 2}, () => ({users: 0, sum: 0, squares: 0}));
    for (let i = 0; i < daytime.length; i++) {
      if (!cities.includes(buyerCities[i])) continue;
      const row = stats[adoption[i]];
      row.users++;
      row.sum += daytime[i];
      row.squares += daytime[i] ** 2;
    }
    for (const row of stats) {
      row.rate = row.sum / row.users;
      row.variance = (row.squares / row.users - row.rate ** 2) / (row.users - 1);
    }
    const gap = stats[1].rate - stats[0].rate;
    const half = 1.96 * Math.sqrt(stats[1].variance + stats[0].variance);
    return {lines: [`The daytime gap was ${signed(gap)} orders per customer (95% CI ${signed(gap - half)} to ${signed(gap + half)}).`,
      'The comparison describes association. Night adopters had at least one delivered night order in W9–W16.'],
      header: ['Customer cohort', 'Customers', 'Day orders per user'],
      rows: [1, 0].map(key => [key ? 'Night adopters' : 'No night orders', number.format(stats[key].users), stats[key].rate.toFixed(3)]),
      scope: scopedLabel(cities, window)};
  }

  function experimentAnswer(parsed) {
    const {cities, window} = analysisScope(parsed);
    const customWindow = {...window, first: Math.max(window.first, data.launchDay)};
    if (customWindow.after <= customWindow.first) {
      return help('The experiment began on 28 September 2026 (W9). Select W9–W16 for a treatment comparison.');
    }
    const rows = [0, 1].map(group => {
      const users = cities.reduce((total, city) => total + data.assignedByCity[city][group], 0);
      const orders = cities.reduce((total, city) => total + summarize({...initial, city, group, band: 0, customWindow}).total.orders, 0);
      return {users, orders, rate: orders / users};
    });
    const lift = rows[1].rate ? rows[0].rate / rows[1].rate - 1 : null;
    const headline = lift == null ? 'Relative lift is undefined because the control has zero night orders.'
      : `Free delivery changed delivered night orders per assigned user by ${percent(lift)} versus control.`;
    return {lines: [headline],
      header: ['Assignment', 'Night orders', 'Users', 'Orders / user'],
      rows: rows.map((row, key) => [groupLabels[key], number.format(row.orders), number.format(row.users), row.rate.toFixed(6)]),
      scope: `${scopedLabel(cities, customWindow)} · Assignment roster includes zero-order users`};
  }

  function scopes(parsed, followUp) {
    const previous = followUp ? context : null;
    const base = {...(previous?.base ?? state)};
    if (parsed.period) Object.assign(base, parsed.period);
    if (parsed.city) Object.assign(base, {store: all, hour: all});
    if (parsed.band) base.hour = all;
    if (parsed.hour != null) Object.assign(base, {hour: parsed.hour, band: all});
    return {base, cities: parsed.city ?? previous?.cities ?? [base.city],
      bands: parsed.hour != null ? [all] : parsed.band ?? previous?.bands ?? [base.band],
      groups: parsed.group ?? previous?.groups ?? [base.group],
      metrics: parsed.metrics.length ? parsed.metrics : previous?.metrics ?? [], rank: parsed.rank || previous?.rank || 0};
  }

  function summarizeScopes(selection, nightShare) {
    const {base, cities, bands, groups, metrics, rank} = selection;
    const views = [];
    for (const city of cities) {
      for (const band of nightShare ? [all] : bands) {
        for (const group of groups) {
          const view = {...base, city, band, group};
          if (nightShare) view.hour = all;
          const total = summarize(view).total;
          const row = {view, total};
          if (nightShare) row.night = summarize({...view, band: 0}).total.orders;
          views.push(row);
        }
      }
    }

    if (nightShare) {
      return {header: ['Scope', 'Night orders', 'Delivered orders', 'Night share'], rows: views.map(row => [
        summaryScope(row.view), number.format(row.night), number.format(row.total.orders), percent(avg(row.night, row.total.orders)),
      ])};
    }
    const rules = metrics.map(key => metric[key]);
    if (rank) {
      const get = rules[0].get;
      views.sort((a, b) => {
        const left = get(a.total);
        const right = get(b.total);
        return left == null ? Number(right != null) : right == null ? -1 : rank * (left - right);
      });
    }

    if (views.length === 1) {
      const [{view, total}] = views;
      const lines = rules.map(rule => `${rule.name} · ${rule.format(rule.get(total))}`);
      lines.push(`${number.format(total.orders)} delivered orders and ${number.format(total.buyerCount)} customers in this view.`);
      if (metrics.includes('repeat')) lines.push(`${number.format(total.repeated)} customers placed at least two orders.`);
      if (metrics.includes('refund')) lines.push(`${money(total.refunded / 100)} refunded on ${money(total.gmv / 100)} gross GMV.`);
      return {lines, scope: summaryScope(view)};
    }

    const first = views[0];
    const answer = rank && first && rules[0].get(first.total) != null
      ? [`${rank === 1 ? 'Lowest' : 'Highest'} ${rules[0].name.toLowerCase()} · ${rules[0].format(rules[0].get(first.total))}${first.view.city !== all ? ` in ${data.cities[first.view.city]}` : ''}.`]
      : [];
    return {lines: answer,
      header: ['Scope', ...rules.map(rule => rule.name)],
      rows: views.map(({view, total}) => [summaryScope(view), ...rules.map(rule => rule.format(rule.get(total)))])};
  }

  function answer(question) {
    const parsed = parse(question);
    const {words, metrics, city, period, band, group, hour} = parsed;
    if (/\b(?:cancell?ed|sessions|couriers|pune|delhi|chennai|kolkata|noida|ahmedabad|jaipur|yesterday|today|this month|last month)\b/.test(words)) {
      return help('That dimension or period is outside the delivered-order dashboard. The available cities are Bengaluru, Gurugram, Hyderabad and Mumbai.');
    }
    if (period?.error) return help(period.error);
    if (/\b(?:forecast|predict|projection)\b/.test(words)) return forecastAnswer(parsed);
    if (/\b(?:night (?:users|customers|adopters)|customers who order(?:ed)? at night)\b/.test(words) && /\b(?:day|daytime)\b/.test(words)) return daytimeAnswer(parsed);

    const rawUtc = /\butc\b/.test(words);
    const duplicates = /\bduplicates?\b|\bduplicate rows\b/.test(words);
    if (rawUtc || duplicates) {
      const lines = [];
      if (duplicates) lines.push(`${number.format(data.cleanup.duplicates)} duplicate rows were removed after normalizing city spellings and timestamps.`);
      if (rawUtc) lines.push(`${number.format(data.cleanup.utc)} raw rows have UTC-stamped timestamps.`);
      return {lines, scope: `All source statuses · ${datasetScope}`};
    }

    if (/\b(?:experiment|lift|assigned user|assigned users)\b/.test(words) && /\b(?:lift|frequency|orders per assigned)\b/.test(words)) {
      return experimentAnswer(parsed);
    }

    const nightShare = /\b(?:share|percentage|percent|proportion)\b/.test(words) && /\bnight\b/.test(words) && /\borders\b/.test(words);
    const changedScope = city || period || band || group || hour != null;
    const followUp = Boolean(context && (/^(?:what about|how about|and\b|same\b|now\b)/.test(words) || !metrics.length && changedScope));
    const selection = scopes(parsed, followUp);
    if (!selection.metrics.length && !nightShare) return help('I could not identify a supported metric in that question.');
    if (metrics.length || nightShare) {
      if (nightShare) selection.metrics = ['orders'];
      selection.nightShare = nightShare;
    } else selection.nightShare = context?.nightShare ?? false;
    context = selection;
    return summarizeScopes(selection, selection.nightShare);
  }

  function renderReply(question, response) {
    const log = byId('ask-log');
    const user = element('div', 'ask-message user', question);
    const reply = element('div', 'ask-message reply');
    for (const line of response.lines ?? []) reply.append(element('p', '', line));
    if (response.header) {
      const wrapper = element('div', 'table-wrap');
      const table = element('table', 'ask-table');
      const head = element('thead');
      const headRow = element('tr');
      for (const name of response.header) {
        const cell = element('th', '', name);
        cell.scope = 'col';
        headRow.append(cell);
      }
      head.append(headRow);
      const body = element('tbody');
      for (const row of response.rows) {
        const tr = element('tr');
        for (const value of row) tr.append(element('td', '', value));
        body.append(tr);
      }
      table.append(head, body);
      wrapper.append(table);
      reply.append(wrapper);
    }
    if (response.scope) reply.append(element('p', 'ask-scope', response.scope));
    log.append(user, reply);
    log.scrollTop = log.scrollHeight;
  }

  const input = byId('ask-input');
  function ask(question) {
    const trimmed = question.trim();
    if (!trimmed) return;
    renderReply(trimmed, answer(trimmed));
    input.value = '';
    input.focus({preventScroll: true});
  }

  for (const question of examples) {
    const button = element('button', '', question);
    button.type = 'button';
    button.addEventListener('click', () => ask(question));
    byId('ask-suggestions').append(button);
  }
  byId('ask-form').addEventListener('submit', event => {
    event.preventDefault();
    ask(input.value);
  });
})();

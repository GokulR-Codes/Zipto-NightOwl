(() => {
  'use strict';

  const metricRules = [
    {key: 'netGmv', name: 'Net GMV', test: /\bnet gmv\b|gmv (?:after|minus) refunds/, get: x => (x.gmv - x.refunded) / 100, format: money},
    {key: 'gmv', name: 'Gross GMV', test: /\bgmv\b|gross merchandise value/, get: x => x.gmv / 100, format: money},
    {key: 'aov', name: 'AOV', test: /\baov\b|average (?:gross )?order (?:value|size)/, get: x => avg(x.gmv / 100, x.orders), format: money},
    {key: 'margin', name: 'Margin per order', test: /\bmargin\b|\bcontribution\b|\bcm\b/, get: x => avg(x.margin, x.orders), format: value => value == null ? '—' : signedMoney(value)},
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
  const unsupportedCities = /\b(?:pune|delhi|new delhi|chennai|madras|kolkata|calcutta|noida|ahmedabad|jaipur|kochi|cochin|lucknow|indore|chandigarh|surat|nagpur|vadodara|bhopal|patna|mysuru|mysore|coimbatore|visakhapatnam|vizag|thane|ghaziabad|faridabad|trivandrum|thiruvananthapuram|guwahati|dehradun|goa|mangalore|nashik|rajkot|agra|varanasi|amritsar|kanpur|ludhiana|ranchi|raipur|jodhpur|udaipur|bhubaneswar|new york|nyc|london|singapore|dubai|tokyo|paris|sydney)\b/i;
  const unsupportedDimensions = /\b(?:cancell?ed|sessions|couriers|weather|rain|festival|surge|subscription|coupons?|marketing|ad spend|cac|ltv|yesterday|today|tomorrow|this month|last month|weekend|weekdays?|2024|2025|2027)\b/i;
  const storeRecords = data.stores.map((store, index) => ({
    index,
    name: store.name,
    upper: store.name.toUpperCase(),
    lower: store.name.toLowerCase(),
    city: store.city,
    cityName: data.cities[store.city],
    nightEnabled: store.nightEnabled ?? null,
  }));
  const storeByLower = new Map(storeRecords.map(store => [store.lower, store]));
  const pilotData = data.pilot ?? {};
  const supportedLeakages = [0, 0.22, 1];
  const supportedPilotDemands = [...new Set(
    Object.values(pilotData).flatMap(city => city.scenarios.map(row => Math.round(row.demand * 100))),
  )].sort((a, b) => a - b);
  const examples = [
    'Is night margin positive in Bengaluru?',
    'SBEN01 night margin',
    'Night margin at 22% refund leakage',
    'Paid pilot Bengaluru 90% demand',
    'Compare night and day on-time %.',
    'How much lift did free delivery produce?',
    'Do night users order more during the day?',
    'Forecast the next four weeks.',
  ];
  const datasetScope = `${shortDate(0)}–${shortDate(data.days.length - 1)} 2026 IST`;
  const forecastDate = iso => dateFormat.format(new Date(`${iso}T00:00:00Z`));
  const signed = value => `${value > 0 ? '+' : ''}${value.toFixed(3)}`;
  const wholeRupee = new Intl.NumberFormat('en-IN', {maximumFractionDigits: 0});
  const fracRupee = new Intl.NumberFormat('en-IN', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const signedWhole = value => {
    const rounded = Math.round(value);
    if (rounded === 0) return '₹0';
    return `${rounded > 0 ? '+' : '−'}₹${wholeRupee.format(Math.abs(rounded))}`;
  };
  const signedMoney = value => {
    if (Math.abs(value) < 0.005) return '₹0.00';
    return `${value > 0 ? '+' : '−'}₹${fracRupee.format(Math.abs(value))}`;
  };
  const safePlaceWords = new Set([
    'bengaluru', 'bangalore', 'blr', 'mumbai', 'bombay', 'gurugram', 'gurgaon', 'hyderabad', 'hyd',
    'night', 'day', 'daytime', 'nighttime', 'all', 'both', 'each', 'this', 'that', 'total', 'order', 'orders',
    'week', 'weeks', 'launch', 'pre', 'post', 'control', 'free', 'delivery', 'treatment', 'group', 'groups',
    'pilot', 'paid', 'ist', 'utc', 'gmv', 'aov', 'sla', 'cm', 'inr', 'rs', 'rupees', 'cost', 'sheet',
    'margin', 'reversal', 'full', 'write', 'off', 'refund', 'refunds', 'leakage', 'deduction',
    'august', 'aug', 'september', 'sep', 'sept', 'october', 'oct', 'november', 'nov', 'december', 'dec',
    'nightowl', 'owl', 'zippto', 'india', 'city', 'cities', 'store', 'stores', 'hours', 'hour', 'demand',
    'comparison', 'summary', 'detail', 'percentage', 'percent', 'share', 'terms', 'fact', 'general',
    'since', 'has', 'had', 'with', 'actual', 'observed', 'blended', 'pricing', 'net', 'gross', 'variable', 'fixed', 'view', 'period',
    'dataset', 'extract', 'window', 'history', 'baseline', 'score', 'rank', 'ranking',
  ]);
  const pilotAllowedWords = new Set([
    'paid', 'pilot', 'scenario', 'scenarios', 'counterfactual', 'demand', 'volume', 'refund', 'refunds',
    'leakage', 'leak', 'deduction', 'reversal', 'margin', 'cost', 'sheet', 'full', 'write', 'off',
    'writeoff', 'zero', 'no', 'before', 'without', 'with', 'at', 'of', 'for', 'in', 'on', 'to', 'by',
    'and', 'or', 'is', 'are', 'was', 'what', 'about', 'how', 'much', 'would', 'be', 'show', 'me', 'the',
    'a', 'an', 'give', 'estimate', 'projected', 'projection', 'contribution', 'cm', 'profit', 'break',
    'even', 'breakeven', 'threshold', 'floor', 'interval', 'ci', 'confidence', 'range', 'four', 'week',
    'weeks', 'rs', 'inr', 'rupee', 'rupees', 'fee', 'control', 'night', 'ist', 'all', 'cities', 'city',
    'compare', 'vs', 'versus', 'default', 'bengaluru', 'bangalore', 'blr', 'mumbai', 'bombay',
    'gurugram', 'gurgaon', 'hyderabad', 'hyd', 'same', 'now', 'under', 'assuming', 'orders',
    'free', 'delivery', 'treatment', 'day', 'daytime', 'hour', 'hours', 'both', 'group', 'groups',
    'since', 'launch', 'before', 'after', 'pre', 'post', 'last', 'latest', 'period', 'all',
  ]);
  let context = null;

  function help(message) {
    return {lines: [message, 'Supported scopes: cities (Bengaluru, Gurugram, Hyderabad, Mumbai), store IDs from stores.csv (e.g. SBEN01, SBEN04), Night or Day, W1–W16, Free delivery or Control, refund leakage (0%, 22%, 100%), and four-week paid-pilot scenarios at 90% or 100% demand.']};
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

  function leakageFrom(words) {
    const percentMatches = [];
    const patterns = [
      /(-?\d+(?:\.\d+)?)\s*%\s*(?:refund(?:ed)?\s*)?(?:leakage|leak|margin\s+reversal|reversal|deduction|write\s*off|writeoff|haircut)\b/g,
      /\b(?:leakage|leak|margin\s+reversal|reversal|deduction|write\s*off|writeoff|haircut)\s*(?:of|at|is|to|=|:)?\s*(-?\d+(?:\.\d+)?)\s*%/g,
    ];
    for (const pattern of patterns) {
      let match;
      while ((match = pattern.exec(words)) !== null) {
        percentMatches.push({raw: match[1], pct: Number(match[1]), index: match.index, end: match.index + match[0].length});
      }
    }
    if (percentMatches.length) {
      const invalid = percentMatches.find(item => !supportedLeakages.includes(item.pct / 100));
      if (invalid) {
        return {error: `Unsupported refund leakage setting (${invalid.raw}%). Use 0% Cost sheet, 22% Margin reversal, or 100% Full write-off.`, matches: percentMatches};
      }
      const unique = [...new Set(percentMatches.map(item => item.pct / 100))];
      if (unique.length > 1) {
        return {error: 'Specify a single refund leakage setting (0%, 22%, or 100%) per question.', matches: percentMatches};
      }
      return {value: unique[0], matches: percentMatches};
    }
    if (/\b(?:cost sheet|no refund deduction|no leakage|zero leakage|before refunds?|without refund(?:s| deduction)?)\b/.test(words)) {
      return {value: 0, matches: []};
    }
    if (/\b(?:margin reversal|refund reversal)\b/.test(words)) return {value: 0.22, matches: []};
    if (/\b(?:full (?:refund )?write\s*off|full writeoff|write\s*off|writeoff)\b/.test(words)) return {value: 1, matches: []};
    return {value: null, matches: []};
  }

  function demandFrom(words, isPilot, leakageMatches) {
    const overlapsLeakage = (start, end) => leakageMatches.some(hit => start < hit.end && end > hit.index);
    const found = [];
    const patterns = [
      /(-?\d+(?:\.\d+)?)\s*%\s*(?:of\s+)?(?:paid\s+)?(?:demand|volume)\b/g,
      /\b(?:paid\s+)?(?:demand|volume)\s*(?:of|at|is|to|=|:)?\s*(-?\d+(?:\.\d+)?)\s*%/g,
    ];
    for (const pattern of patterns) {
      let match;
      while ((match = pattern.exec(words)) !== null) {
        const pctStart = match[0].indexOf(match[1]);
        const start = match.index + pctStart;
        const end = start + match[1].length + 1;
        if (overlapsLeakage(start, end)) continue;
        found.push({raw: `${match[1]}%`, pct: Number(match[1])});
      }
    }
    const mult = words.match(/\b(\d+(?:\.\d+)?)\s*x\s*(?:paid\s+)?demand\b/);
    if (mult) found.push({raw: `${mult[1]}x`, pct: Number(mult[1]) * 100});
    if (isPilot && !found.length) {
      // Catch bare percentages in pilot questions (e.g. "Paid pilot Bengaluru 80%") after excluding leakage hits.
      const barePattern = /(-?\d+(?:\.\d+)?)\s*%/g;
      let match;
      while ((match = barePattern.exec(words)) !== null) {
        if (!overlapsLeakage(match.index, match.index + match[0].length)) {
          found.push({raw: `${match[1]}%`, pct: Number(match[1])});
        }
      }
    }
    if (!found.length) return {value: null};
    const invalid = found.find(item => !supportedPilotDemands.includes(item.pct));
    if (invalid) {
      return {error: `Unsupported demand level (${invalid.raw}). Four-week paid-pilot scenarios support ${supportedPilotDemands.map(v => `${v}%`).join(' or ')} of paid-control demand.`};
    }
    const unique = [...new Set(found.map(item => item.pct / 100))];
    if (unique.length > 1) {
      return {error: `Specify a single paid-pilot demand level (${supportedPilotDemands.map(v => `${v}%`).join(' or ')}) per question.`};
    }
    return {value: unique[0]};
  }

  function storesFrom(rawText, words) {
    const matched = [];
    const unknown = [];
    const seen = new Set();
    const recordUnknown = token => {
      const upper = token.toUpperCase();
      if (!seen.has(upper)) {
        seen.add(upper);
        unknown.push(upper);
      }
    };
    const codePattern = /\bs[a-z]{2,4}\d+\b/gi;
    let match;
    while ((match = codePattern.exec(rawText)) !== null) {
      const lower = match[0].toLowerCase();
      if (/^(?:sep|sept|sun|sat|sec|step|site|size|sku|sql)\d+$/i.test(lower)) continue;
      if (storeByLower.has(lower)) {
        const store = storeByLower.get(lower);
        if (!matched.includes(store)) matched.push(store);
      } else {
        recordUnknown(match[0]);
      }
    }
    const labeledStore = /\bstore\s*(?:id|code|#)?\s*[:=]?\s*([a-z0-9_-]*\d[a-z0-9_-]*)\b/gi;
    while ((match = labeledStore.exec(words)) !== null) {
      const lower = match[1].toLowerCase();
      if (storeByLower.has(lower)) {
        const store = storeByLower.get(lower);
        if (!matched.includes(store)) matched.push(store);
      } else {
        recordUnknown(match[1]);
      }
    }
    return {stores: matched, unknownStores: unknown};
  }

  function unknownPlaceFrom(rawText, isPilot, words) {
    const badCity = rawText.match(unsupportedCities);
    if (badCity) return badCity[0];
    const cityLabel = rawText.match(/\bcity\s+(?:of\s+)?([A-Za-z][A-Za-z-]{2,})\b/i);
    if (cityLabel) {
      const candidate = cityLabel[1].toLowerCase();
      if (!safePlaceWords.has(candidate) && !storeByLower.has(candidate) && !/^w\d{1,2}$/.test(candidate)) {
        return cityLabel[1];
      }
    }
    const location = words.match(/\b(?:in|from)\s+([a-z]{3,})\b/);
    if (location && !safePlaceWords.has(location[1]) && !['the','each','every','which','one','any','our','that','these','between'].includes(location[1])) return location[1];
    const prepPattern = /\b(?:in|for|at|from)\s+([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\b/g;
    let match;
    while ((match = prepPattern.exec(rawText)) !== null) {
      const parts = match[1].split(/\s+/);
      const unknownPart = parts.find(part => {
        const low = part.toLowerCase();
        return !safePlaceWords.has(low) && !storeByLower.has(low) && !/^w\d{1,2}$/.test(low) && !/^s[a-z]{3}\d{2}$/.test(low);
      });
      if (unknownPart) return match[1];
    }
    if (isPilot) {
      const cleaned = words
        .replace(/\b\d+(?:\.\d+)?\s*%?/g, ' ')
        .replace(/\b(?:₹|rs\.?)\s*\d+(?:\.\d+)?/g, ' ')
        .replace(/\bw\d{1,2}\b/g, ' ')
        .replace(/\b(?:0?\d|1\d|2[0-3]):00\b/g, ' ')
        .replace(/[?!.,;:()[\]{}'"+=/*]/g, ' ');
      for (const token of cleaned.split(/\s+/).filter(Boolean)) {
        if (storeByLower.has(token)) continue;
        if (!pilotAllowedWords.has(token)) return token;
      }
    }
    return null;
  }

  function checkScenarioModifiers(rawText, words, isPilot) {
    const feeMatch = rawText.match(/(?:₹|\brs\.?\s*|\binr\s+)(\d+(?:\.\d+)?)\s*(?:delivery\s+)?(?:fee|charge|price|pricing)?/i)
      || words.match(/\b(\d+(?:\.\d+)?)\s*(?:rupees?|inr)\s*(?:delivery\s+)?(?:fee|charge|price|pricing)\b/i)
      || words.match(/\bdelivery\s+fee\s*(?:of|at|=)?\s*(\d+(?:\.\d+)?)\b/i);
    if (feeMatch) {
      const amount = Number(feeMatch[1]);
      if (!(isPilot && amount === 25)) {
        return `Unsupported fee modifier (${feeMatch[0].trim()}). Historical data uses observed fees; paid-pilot scenarios assume the ₹25 control fee.`;
      }
    }
    const horizonMatch = words.match(/\b(\d+|one|two|three|four|five|six|seven|eight|ten|twelve)\s+week\b(?:\s+pilot)?/);
    if (isPilot && horizonMatch && !['4', 'four'].includes(horizonMatch[1])) {
      return `Unsupported pilot duration (${horizonMatch[0]}). Paid-pilot scenarios are calibrated strictly for a four-week horizon.`;
    }
    const discountMod = words.match(/\b(\d+(?:\.\d+)?)\s*%\s*(?:discount|commission|goods\s+margin)\b/)
      || words.match(/\b(?:discount|commission|goods\s+margin)\s*(?:of|at|=)?\s*(\d+(?:\.\d+)?)\s*%/);
    if (discountMod) {
      return `Unsupported pricing modifier (${discountMod[0]}). Margins use the fixed cost sheet (22% goods margin on net sales).`;
    }
    const storeCostMod = words.match(/\bstore\s+cost\s*(?:of|at|=)?\s*(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\b/);
    if (storeCostMod && Number(storeCostMod[1]) !== 2300) {
      return `Unsupported store-cost modifier (${storeCostMod[0]}). Store cost is fixed at ₹2,300 per enabled store-night.`;
    }
    const badHour = rawText.match(/\b(2[4-9]|[3-9]\d):00\b/);
    if (badHour) return `Unsupported hour (${badHour[0]}). Valid IST hours are 00:00 through 23:00.`;
    const badDimension = rawText.match(unsupportedDimensions);
    if (badDimension) {
      return `Unsupported filter or dimension (${badDimension[0]}). That dimension or period is outside the delivered-order dashboard.`;
    }
    return null;
  }

  function parse(text) {
    const rawText = text.trim();
    const words = rawText.toLowerCase().replace(/[–—-]/g, ' ').replace(/\bnight owl\b/g, '').replace(/\s+/g, ' ').trim();
    // Keep a dash in a week range after normalizing dashes in words like on-time.
    const periods = rawText.toLowerCase().replace(/[–—]/g, '-').replace(/\b(?:pre|post)-launch\b/g, match => match.replace('-', ' '));
    const isForecast = /\b(?:forecast|predict|projection)\b/.test(words) && !/\b(?:paid\s+)?pilot\b/.test(words);
    const isPilot = /\b(?:paid\s+pilot|pilot|counterfactual|paid scenario)\b/.test(words)
      || (!isForecast && /\bdemand\b/.test(words) && /\d+(?:\.\d+)?\s*%|\d+(?:\.\d+)?\s*x/.test(words))
      || (Boolean(context?.mode === 'pilot') && /^(?:what about|how about|and\b|same\b|now\b)/.test(words) && !metricRules.some(rule => rule.key !== 'margin' && rule.test.test(words)));
    const {stores, unknownStores} = storesFrom(rawText, words);
    const cityKeys = data.cities.flatMap((city, key) => aliases[city]?.test(words) ? [key] : []);
    const allCities = /\b(?:by city|which city|cities|city ranking)\b/.test(words);
    const day = /\b(?:day|daytime)\b/.test(words);
    const nightWindow = /\b00:00\s*(?:to|-)\s*04:00\b/.test(periods);
    const night = /\b(?:night|nighttime)\b/.test(words) || nightWindow;
    const allBands = /\b(?:all hours|both bands|both hour bands)\b/.test(words);
    const free = /\b(?:free delivery|treatment)\b/.test(words);
    const control = /\bcontrol\b/.test(words);
    const allGroups = /\b(?:all groups|both experiment groups|both groups)\b/.test(words);
    const hourMatch = nightWindow ? null : words.match(/\b([01]?\d|2[0-3]):00\b/);
    const leakage = leakageFrom(words);
    const demand = demandFrom(words, isPilot, leakage.matches);
    const city = cityKeys.length ? cityKeys : allCities ? data.cities.map((_, key) => key) : null;
    const band = night && day ? [0, 1] : allBands ? [all] : night ? [0] : day ? [1] : null;
    const group = free && control ? [0, 1] : allGroups ? [all] : free ? [0] : control ? [1] : null;
    const period = periodFrom(periods);
    let metrics = metricRules.filter(rule => rule.test.test(words)).map(rule => rule.key);
    if (metrics.includes('netGmv') && !/\bgross (?:and net )?gmv\b|\bgross and net\b/.test(words)) metrics = metrics.filter(key => key !== 'gmv');
    if (metrics.includes('netGmv')) metrics = metrics.filter(key => key !== 'refund');
    if (!metrics.length && /\borders?\b/.test(words)) metrics = ['orders'];
    if (!metrics.length && /\b(?:performance|summary)\b/.test(words)) metrics = ['orders', 'gmv', 'margin'];
    return {
      rawText, words, metrics, city, stores, unknownStores, band, group, period,
      hour: hourMatch ? Number(hourMatch[1]) : null,
      leakage, demand, isPilot, isForecast,
      paidOnlyWord: /\bpaid\b/.test(words) && !free,
      wantsTotal: /\btotal\b/.test(words),
      rank: /\b(?:worst|lowest|least|most negative)\b/.test(words) ? 1 : /\b(?:best|highest|largest|rank|ranking)\b/.test(words) ? -1 : 0,
    };
  }

  function summaryScope(view) {
    const window = view.customWindow ?? windowDays(view.week);
    const parts = [`${shortDate(window.first)}–${shortDate(window.after - 1)} 2026 IST`,
      view.city === all ? 'All cities' : data.cities[view.city],
      view.hour !== all ? `${hourLabel(view.hour)} IST` : view.band === all ? 'All hours' : bandLabels[view.band],
      view.group === all ? 'All groups' : groupLabels[view.group],
      leakageLabel(view.leakage ?? 0)];
    if (view.store !== all) parts.splice(2, 0, data.stores[view.store].name);
    return parts.join(' · ');
  }

  function pilotAnswer(parsed, followUp) {
    if (!Object.keys(pilotData).length) {
      return help('Paid-pilot scenario data is not embedded in this dashboard build.');
    }
    if (parsed.stores.length) {
      return help(`Paid-pilot scenarios apply at the city level and cannot filter to store ${parsed.stores.map(s => s.name).join(', ')}.`);
    }
    if (parsed.hour != null) {
      return help(`Unsupported paid-pilot modifier (${hourLabel(parsed.hour)} IST). Paid-pilot scenarios cover the full night window (00:00–04:00 IST).`);
    }
    if (parsed.band && parsed.band.some(value => value !== 0)) {
      return help('Unsupported paid-pilot modifier (Day or all-hours band). Paid-pilot scenarios apply only to Night (00:00–04:00 IST).');
    }
    if (parsed.group && parsed.group.some(value => value !== 1)) {
      return help('Unsupported paid-pilot modifier (Free delivery or all-groups arm). Paid-pilot scenarios always use the ₹25 paid-control reference.');
    }
    if (parsed.period) {
      return help('Unsupported paid-pilot period modifier. Paid-pilot scenarios project a four-week horizon from W9–W16 paid-control data.');
    }
    const previous = followUp && context?.mode === 'pilot' ? context : null;
    const cities = parsed.city
      ? parsed.city.map(key => data.cities[key])
      : previous?.cities ?? data.cities;
    const demand = parsed.demand.value ?? previous?.demand ?? 1;
    const leakage = parsed.leakage.value ?? previous?.leakage ?? state.leakage ?? 0;
    const missingCity = cities.find(name => !pilotData[name]);
    if (missingCity) return help(`Unsupported city for paid-pilot scenario: ${missingCity}.`);

    const calcFloor = (cityName, leak) => {
      const info = pilotData[cityName];
      const base = info.scenarios.find(row => row.demand === 1 && Math.abs(row.leakage - leak) < 1e-9);
      return base && base.margin + info.cost > 0 ? info.cost / (base.margin + info.cost) : null;
    };
    const lookup = cityName => {
      const info = pilotData[cityName];
      const scenario = info.scenarios.find(row => Math.abs(row.demand - demand) < 1e-9 && Math.abs(row.leakage - leakage) < 1e-9);
      return {info, scenario, floor: calcFloor(cityName, leakage)};
    };
    context = {mode: 'pilot', cities, demand, leakage};
    const scope = `Four-week paid-control projection (₹25 fee, 00:00–04:00 IST) · ${cities.length === 1 ? cities[0] : 'All cities'} · ${Math.round(demand * 100)}% demand · ${leakageLabel(leakage)}`;

    if (cities.length === 1) {
      const cityName = cities[0];
      const {info, scenario, floor} = lookup(cityName);
      if (!scenario) {
        return help(`No embedded paid-pilot scenario matches ${cityName} at ${Math.round(demand * 100)}% demand and ${leakageLabel(leakage)}.`);
      }
      const projectedOrders = Math.round(info.orders * demand);
      const lines = [
        `Paid pilot (${cityName}, ${Math.round(demand * 100)}% demand, ${leakageLabel(leakage)}) · ${signedWhole(scenario.margin)} four-week contribution (95% CI ${signedWhole(scenario.low)} to ${signedWhole(scenario.high)}).`,
        `${number.format(projectedOrders)} projected night orders · Fixed store cost ${money(info.cost).replace(/\.00$/, '')} · Break-even demand ${percent(floor)}.`,
      ];
      return {lines, scope};
    }

    const rows = cities.map(cityName => {
      const {info, scenario, floor} = lookup(cityName);
      return [
        cityName,
        `${Math.round(demand * 100)}%`,
        number.format(Math.round(info.orders * demand)),
        signedWhole(scenario.margin),
        `${signedWhole(scenario.low)} to ${signedWhole(scenario.high)}`,
        percent(floor),
      ];
    });
    return {
      lines: [`Four-week paid-pilot contribution at ${Math.round(demand * 100)}% demand (${leakageLabel(leakage)}).`],
      header: ['City', 'Demand', 'Projected orders', 'Contribution', '95% CI', 'Break-even'],
      rows,
      scope,
    };
  }

  function forecastAnswer(parsed) {
    if (parsed.period || /\b(?:two|three|five|six|seven|eight|[0235-9]|\d{2,}) weeks?\b/.test(parsed.words)) return help('Forecasts cover the next week or the next four weeks from 23 November 2026.');
    if (parsed.stores.length) return help(`The four-week demand forecast is city-level only and cannot filter to store ${parsed.stores.map(s => s.name).join(', ')}.`);
    if (parsed.group) return help('The demand forecast assumes the observed pricing mix continues and cannot filter by experiment group.');
    if (parsed.band && parsed.band.some(value => value !== 0)) return help('The demand forecast covers Night (00:00–04:00 IST) orders only.');
    if (parsed.hour != null) return help(`The demand forecast covers 00:00–04:00 IST as a whole and cannot filter to ${hourLabel(parsed.hour)} IST.`);
    if (parsed.leakage.value != null) return help('The demand forecast predicts order volume only and does not apply refund leakage.');
    const result = data.bonus.forecast;
    const nextWeek = /\b(?:next week|(?:next )?(?:one|1) week)\b/.test(parsed.words);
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
    if (parsed.stores.length) return help(`The daytime cohort comparison uses the city customer roster and cannot filter to store ${parsed.stores.map(s => s.name).join(', ')}.`);
    if (parsed.group) return help('The daytime cohort comparison splits customers by post-launch night adoption, not experiment group.');
    if (parsed.leakage.value != null) return help('The daytime cohort comparison counts delivered orders and does not apply refund leakage.');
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
    if (parsed.stores.length) return help(`The experiment assignment roster is available by city only, so lift per assigned user cannot filter to store ${parsed.stores.map(s => s.name).join(', ')}.`);
    if (parsed.hour != null) return help(`Experiment lift covers 00:00–04:00 IST as a whole and cannot filter to ${hourLabel(parsed.hour)} IST.`);
    if (parsed.band && parsed.band.some(value => value !== 0)) return help('Experiment lift is defined for Night (00:00–04:00 IST) orders per assigned user.');
    if (parsed.leakage.value != null) return help('Experiment order lift counts delivered night orders and does not apply refund leakage.');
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
    const previous = followUp && context?.mode === 'query' ? context : null;
    const base = {...(previous?.base ?? state)};
    if (parsed.period) Object.assign(base, parsed.period);
    if (parsed.leakage.value != null) base.leakage = parsed.leakage.value;
    if (parsed.city && !parsed.stores.length) Object.assign(base, {store: all, hour: all});
    if (parsed.band) base.hour = all;
    if (parsed.hour != null) Object.assign(base, {hour: parsed.hour, band: all});
    const stores = parsed.stores.length
      ? parsed.stores.map(store => store.index)
      : parsed.city ? [all] : previous?.stores ?? [base.store];
    const cities = parsed.stores.length
      ? [...new Set(parsed.stores.map(store => store.city))]
      : parsed.city ?? previous?.cities ?? [base.city];
    return {
      mode: 'query',
      base,
      cities,
      stores,
      bands: parsed.hour != null ? [all] : parsed.band ?? previous?.bands ?? [base.band],
      groups: parsed.group ?? previous?.groups ?? [base.group],
      metrics: parsed.metrics.length ? parsed.metrics : previous?.metrics ?? [],
      rank: parsed.rank || previous?.rank || 0,
    };
  }

  function summarizeScopes(selection, nightShare) {
    const {base, cities, stores, bands, groups, metrics, rank} = selection;
    const views = [];
    const places = stores.some(store => store !== all)
      ? stores.map(store => ({city: data.stores[store].city, store}))
      : cities.map(city => ({city, store: all}));
    for (const place of places) {
      for (const band of nightShare ? [all] : bands) {
        for (const group of groups) {
          const view = {...base, city: place.city, store: place.store, band, group};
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
      const storeMeta = view.store !== all ? data.stores[view.store] : null;
      const lines = [];
      if (total.orders === 0) {
        lines.push('No delivered orders match this view (0 delivered orders).');
        if (storeMeta && storeMeta.nightEnabled === false && view.band === 0) {
          lines.push(`${storeMeta.name} is not night-enabled (00:00–04:00 IST).`);
        }
        return {lines, scope: summaryScope(view)};
      }
      for (const rule of rules) {
        lines.push(`${rule.name} · ${rule.format(rule.get(total))}`);
        if (rule.key === 'margin') lines.push(`Total contribution · ${signedMoney(total.margin)}`);
      }
      lines.push(`${number.format(total.orders)} delivered orders and ${number.format(total.buyerCount)} customers in this view.`);
      if (metrics.includes('repeat')) lines.push(`${number.format(total.repeated)} customers placed at least two orders.`);
      if (metrics.includes('refund')) lines.push(`${money(total.refunded / 100)} refunded on ${money(total.gmv / 100)} gross GMV.`);
      return {lines, scope: summaryScope(view)};
    }

    const first = views[0];
    const answer = rank && first && rules[0].get(first.total) != null
      ? [`${rank === 1 ? 'Lowest' : 'Highest'} ${rules[0].name.toLowerCase()} · ${rules[0].format(rules[0].get(first.total))}${first.view.store !== all ? ` at ${data.stores[first.view.store].name}` : first.view.city !== all ? ` in ${data.cities[first.view.city]}` : ''}.`]
      : [];
    const header = ['Scope', ...rules.map(rule => rule.name)];
    if (metrics.includes('margin')) header.push('Total contribution');
    return {
      lines: answer,
      header,
      rows: views.map(({view, total}) => {
        const row = [summaryScope(view), ...rules.map(rule => rule.format(rule.get(total)))];
        if (metrics.includes('margin')) row.push(total.orders ? signedMoney(total.margin) : '—');
        return row;
      }),
    };
  }

  function answer(question) {
    const parsed = parse(question);
    const {rawText, words, metrics, city, stores, unknownStores, period, band, group, hour, leakage, demand, isPilot, isForecast} = parsed;

    if (unknownStores.length) {
      return help(`Unknown store code${unknownStores.length > 1 ? 's' : ''}: ${unknownStores.join(', ')}.`);
    }
    const modifierError = checkScenarioModifiers(rawText, words, isPilot);
    if (modifierError) return help(modifierError);
    if (leakage.error) return help(leakage.error);
    if (demand.error) return help(demand.error);
    if (period?.error) return help(period.error);

    const unknownPlace = unknownPlaceFrom(rawText, isPilot, words);
    if (unknownPlace) {
      return help(`Unsupported city or filter: ${unknownPlace}. The available cities are Bengaluru, Gurugram, Hyderabad and Mumbai.`);
    }
    if (stores.length && city) {
      const mismatch = stores.find(store => !city.includes(store.city));
      if (mismatch) {
        return help(`Conflicting filters: store ${mismatch.name} is in ${mismatch.cityName}, not ${city.map(key => data.cities[key]).join(', ')}.`);
      }
    }
    if (hour != null && band && band.length === 1 && Number(hour >= 4) !== band[0]) {
      return help(`Conflicting filters: ${hourLabel(hour)} IST is not inside ${bandLabels[band[0]]}.`);
    }
    if (isPilot) return pilotAnswer(parsed, Boolean(context?.mode === 'pilot'));
    if (demand.value != null) {
      return help('Demand scaling applies only to four-week paid-pilot scenarios. Ask e.g. "Paid pilot Bengaluru 90% demand".');
    }
    if (isForecast) return forecastAnswer(parsed);
    if (/\b(?:night (?:users|customers|adopters)|customers who order(?:ed)? at night)\b/.test(words) && /\b(?:day|daytime)\b/.test(words)) return daytimeAnswer(parsed);

    const rawUtc = /\butc\b/.test(words);
    const duplicates = /\bduplicates?\b|\bduplicate rows\b/.test(words);
    if (rawUtc || duplicates) {
      if (stores.length || city || group || hour != null || period || band || leakage.value != null) return help('Cleanup counts cover the full raw dataset. Remove location, date, time and scenario filters.');
      const lines = [];
      if (duplicates) lines.push(`${number.format(data.cleanup.duplicates)} duplicate rows were removed after normalizing city spellings and timestamps.`);
      if (rawUtc) lines.push(`${number.format(data.cleanup.utc)} raw rows have UTC-stamped timestamps.`);
      return {lines, scope: `All source statuses · ${datasetScope}`};
    }

    if (/\b(?:experiment|lift|assigned user|assigned users)\b/.test(words) && /\b(?:lift|frequency|orders per assigned)\b/.test(words)) {
      return experimentAnswer(parsed);
    }

    const nightShare = /\b(?:share|percentage|percent|proportion)\b/.test(words) && /\bnight\b/.test(words) && /\borders\b/.test(words);
    const changedScope = city || stores.length || period || band || group || hour != null || leakage.value != null;
    const followUp = Boolean(context?.mode === 'query' && (/^(?:what about|how about|and\b|same\b|now\b)/.test(words) || !metrics.length && changedScope));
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

// Evaluate the embedded dashboard calculations without a browser or network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const [, , file] = process.argv;
const documentText = fs.readFileSync(file, 'utf8');
const scripts = [...documentText.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(match => match[1]);
assert.equal(scripts.length, 3);
assert.match(documentText, /id="leakage-filter"/, 'Refund leakage selector is missing');
assert.match(documentText, /0% Cost sheet/);
assert.match(documentText, /22% Margin reversal/);
assert.match(documentText, /100% Full write-off/);
assert.match(documentText, /leakage:\s*0\b/, 'Default refund leakage must be 0%');

const context = vm.createContext({atob, document: {getElementById: () => ({textContent: scripts[0]})}});
const core = scripts[1].replace(/\s+initFilters\(\);\s+render\(\);\s*$/, '');
const questions = scripts[2].split("  const input = byId('ask-input');")[0] + '\n  globalThis.askData = answer;\n})();';
vm.runInContext(
  core + '\n' + questions + '\n globalThis.metrics = view => summarize({...initial, ...view}).total;\n globalThis.storeList = data.stores;',
  context,
);
const near = (actual, expected, tol = 0.005) => assert.ok(Math.abs(actual - expected) < tol, [actual, expected]);
const isHelp = response => Array.isArray(response.lines) && response.lines.some(line => /Supported scopes:/i.test(line));
const joined = response => (response.lines ?? []).join(' ');

// Baseline SQL reconciliations (0% Cost sheet).
const night = context.metrics({band: 0});
const day = context.metrics({band: 1});
assert.equal(night.orders, 29343);
assert.equal(day.orders, 144383);
assert.equal(night.repeated, 7687);
assert.equal(night.buyerCount, 8968);
assert.equal(night.onTime, 23566);
assert.equal(day.onTime, 96136);
near(night.margin, -631513.43);
near(day.margin, 14030313.76);
assert.equal(context.metrics({week: -1}).orders, 316981);
assert.equal(context.metrics({week: 0, band: 0}).orders, 0);

// Refund leakage reconciliations (matches Power BI Page 3).
const night22 = context.metrics({band: 0, leakage: 0.22});
const night100 = context.metrics({band: 0, leakage: 1});
const day22 = context.metrics({band: 1, leakage: 0.22});
const day100 = context.metrics({band: 1, leakage: 1});
near(night22.margin / night22.orders, -24.36, 0.005);
near(night100.margin / night100.orders, -34.44, 0.005);
near(day22.margin / day22.orders, 94.88, 0.005);
near(day100.margin / day100.orders, 86.76, 0.005);
const askNight22 = context.askData('Night margin at 22% refund leakage');
assert.ok(!isHelp(askNight22), joined(askNight22));
assert.match(joined(askNight22), /[−-]₹24\.36/, joined(askNight22));
assert.match(askNight22.scope, /22% Margin reversal/);
const askNight0 = context.askData('Night margin at 0% leakage');
assert.match(joined(askNight0), /[−-]₹21\.52/, joined(askNight0));
const askNight100 = context.askData('Night margin at 100% full write-off');
assert.match(joined(askNight100), /[−-]₹34\.44/, joined(askNight100));

// Store-level recognition: SBEN01 (night-enabled) and SBEN04 (non-night).
const sben01Index = context.storeList.findIndex(store => store.name === 'SBEN01');
const sben04Index = context.storeList.findIndex(store => store.name === 'SBEN04');
assert.ok(sben01Index >= 0 && sben04Index >= 0);
const sben01Night = context.metrics({city: 0, store: sben01Index, band: 0});
assert.equal(sben01Night.orders, 2588);
near(sben01Night.margin, 636.62);
near(sben01Night.margin / sben01Night.orders, 0.25, 0.005);
const askSben01 = context.askData('SBEN01 night margin');
assert.ok(!isHelp(askSben01), joined(askSben01));
assert.match(askSben01.scope, /SBEN01/);
assert.match(joined(askSben01), /\+₹0\.25/, joined(askSben01));
assert.match(joined(askSben01), /\+₹636\.62/, joined(askSben01));
assert.match(joined(askSben01), /2,588 delivered orders/);

const sben04Night = context.metrics({city: 0, store: sben04Index, band: 0});
assert.equal(sben04Night.orders, 0);
assert.equal(sben04Night.margin, 0);
const askSben04 = context.askData('SBEN04 night margin');
assert.ok(!isHelp(askSben04), joined(askSben04));
assert.match(askSben04.scope, /SBEN04/);
assert.match(joined(askSben04), /0 delivered orders|No delivered orders/i, joined(askSben04));
assert.match(joined(askSben04), /not night-enabled/i, joined(askSben04));

// Paid-pilot scenario questions (embedded canonical data.pilot).
const pilotBen90 = context.askData('Paid pilot Bengaluru 90% demand');
assert.ok(!isHelp(pilotBen90), joined(pilotBen90));
assert.match(pilotBen90.scope, /Bengaluru/);
assert.match(pilotBen90.scope, /90% demand/);
assert.match(pilotBen90.scope, /0% Cost sheet/);
assert.match(joined(pilotBen90), /\+₹8,184/, joined(pilotBen90));
assert.match(joined(pilotBen90), /87\.23%/, joined(pilotBen90));
const pilotBen90Leak22 = context.askData('Paid pilot Bengaluru 90% demand 22% leakage');
assert.match(joined(pilotBen90Leak22), /[−-]₹4,772/, joined(pilotBen90Leak22));
assert.match(joined(pilotBen90Leak22), /91\.70%/, joined(pilotBen90Leak22));
const pilotBen100Leak100 = context.askData('Paid pilot Bengaluru 100% demand 100% leakage');
assert.match(joined(pilotBen100Leak100), /[−-]₹27,716/, joined(pilotBen100Leak100));
const pilotMum100 = context.askData('Paid pilot Mumbai 100% demand 0% leakage');
assert.match(joined(pilotMum100), /[−-]₹3,043/, joined(pilotMum100));
const pilotFollowUp = context.askData('What about Mumbai?');
assert.match(pilotFollowUp.scope, /Mumbai/);
assert.match(pilotFollowUp.scope, /Paid-control|paid-control/i);

// Experiment lift and daytime cohort checks.
const allCity = context.askData('How much lift did free delivery produce?');
assert.equal(allCity.rows[0][3], '0.746706');
assert.equal(allCity.rows[1][3], '0.650129');
const filtered = context.askData('Free delivery lift in Bengaluru W9');
assert.match(filtered.scope, /Bengaluru/);
assert.match(filtered.scope, /28 Sept?–4 Oct/);
assert.ok(+filtered.rows[0][3] < +allCity.rows[0][3]);
assert.match(context.askData('Free delivery lift in Bengaluru W1').lines[0], /experiment began/);
const cohort = context.askData('Do Bengaluru night users order more during the day in W12?');
assert.match(cohort.scope, /Bengaluru/);
assert.match(cohort.scope, /19 Oct–25 Oct/);
assert.notEqual(cohort.rows[0][2], context.askData('Do night users order more during the day?').rows[0][2]);

// Strict rejection of unsupported stores, cities, leakage, demand, and scenario modifiers.
for (const query of [
  'SBEN99 night margin',
  'SDEL01 night orders',
  'Orders at store 99',
  'Is night margin positive in Pune?',
  'Night orders in Surat',
  'Night margin in Atlantis',
  'Paid pilot Kochi 90% demand',
  'Paid pilot FooCity 90% demand',
  'Paid pilot Bengaluru 80% demand',
  'Paid pilot Bengaluru 120% demand',
  'Paid pilot Bengaluru 90% demand 50% leakage',
  'Night margin at 50% refund leakage',
  'Paid pilot SBEN01 90% demand',
  'Paid pilot Bengaluru 90% demand free delivery',
  'Paid pilot Bengaluru 90% demand with ₹20 fee',
  'Paid pilot Bengaluru 90% demand 8-week pilot',
  'Mumbai SBEN01 night margin',
  'Orders in Night at 14:00',
  'Orders at 25:00',
  'Free delivery lift for SBEN01',
  'Do SBEN01 night users order more during the day?',
  'Forecast for SBEN01',
  'Cancelled orders in Bengaluru',
]) {
  const response = context.askData(query);
  assert.ok(isHelp(response), `Expected rejection help response for "${query}", got: ${JSON.stringify(response)}`);
  assert.equal(response.header, undefined, `Unexpected data table for rejected query "${query}"`);
}

// Free + Control margin conservation across leakages and all cities.
for (const leakage of [0, 0.22, 1]) {
  for (const city of [-1, 0, 1, 2, 3]) {
    const combined = context.metrics({city, band: 0, leakage});
    const freeArm = context.metrics({city, band: 0, group: 0, leakage});
    const ctrlArm = context.metrics({city, band: 0, group: 1, leakage});
    near(freeArm.margin + ctrlArm.margin, combined.margin);
    assert.equal(freeArm.orders + ctrlArm.orders, combined.orders);
  }
}

const path = require('node:path');
const original = fs.readFileSync(path.join(__dirname,'../analysis/questions.md'),'utf8')
  .split(/\r?\n/).filter(q => /^\d+\./.test(q)).map(q => q.replace(/^\d+\. /,'').replaceAll('**',''));
assert.equal(original.length,12);
const tokens=[['3,16,981'],['3,21,23,771.74','2,91,64,027.49','1,70,17,372.66','1,68,15,852.52'],
 ['16.89%'],['475.08','575.30'],['80.31%','66.58%'],['−₹21.52','97.17'],['Hyderabad','−₹52.14'],
 ['85.72%'],['2.72%','1.81%'],['3,702'],['1,02,224'],['0.746706','0.650129','14.85%']];
original.forEach((question,i)=>{
  const result = context.askData(question);
  for(const value of tokens[i]) assert.ok(JSON.stringify(result).includes(value),question+' '+value);
});
assert.match(joined(context.askData('Forecast the next four weeks.')),/14,152/);
assert.match(joined(context.askData('Forecast for Bengaluru')),/4,800/);
assert.match(joined(context.askData('Do night users order more during the day?')),/\+0.002/);
for(const s of ['Forecast W10','Night orders in atlantis','Forecast for 8 weeks','UTC rows in Mumbai','SBEN12345 night margin']) assert.ok(isHelp(context.askData(s)),s);
if (process.argv[3]) {
  const model=vm.runInContext('({cities:data.cities,roster:data.assignedByCity,cleanup:data.cleanup})',context);
  model.all=context.metrics({week:-1});
  model.post=context.metrics({});
  model.band=[night,day];
  model.byCity=model.cities.map((_,city)=>[0,1].map(band=>context.metrics({city,band})));
  model.byArm=[0,1].map(group=>context.metrics({group,band:0}));
  fs.writeFileSync(process.argv[3],JSON.stringify(model,null,2));
}
console.log('HTML dashboard matched Q1-Q12, bonus, leakage, stores, paid pilot, filter rejections and arm totals.');

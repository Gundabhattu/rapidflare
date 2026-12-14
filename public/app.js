'use strict';

const $ = id => document.getElementById(id);
const E = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
};
const RAM = 'Memory [GB]';
const TOPS = 'Max AI Performance (TOPS) [TOPS]';
const SUPER = 'Max AI Performance, Super mode (TOPS) [TOPS]';
const LIFE = 'Lifecycle Status';
const DEVICE = 'Device Type';
const PLATFORM = 'Compute Platforms';
const POWER = 'Power Envelope max (W)';
const SP_MAX = 'Power Envelope, Super mode max (W)';
const TMIN = 'Min Operating Temp (device) [°C]';
const TMAX = 'Max Operating Temp (device) [°C]';
const overview = [
    DEVICE, RAM, 'Memory Type', TOPS, SUPER,
    'Max FP4 AI Performance (TFLOPS) [TFLOPS]', 'AI Performance Basis',
    'Power Envelope min (W)', POWER, 'Power Envelope, Super mode min (W)',
    SP_MAX, 'Max Power Consumption [W]', 'Memory Bandwidth (GB/s)',
    TMIN, TMAX, 'Operating Temp Condition', LIFE
];
const QUESTIONS = [
    'What memory and AI performance does the Jetson Orin NX 16GB offer in Base and Super modes?',
    'Compare Jetson AGX Orin 32GB and Jetson AGX Orin 64GB in terms of AI performance, memory capacity, memory bandwidth and power consumption.',
    'Which Jetson modules offer at least 100 TOPS of AI performance and at least 16GB of RAM?',
    'I am building an industrial edge AI vision system that requires fanless operation, at least 16GB of RAM and reliable operation in an industrial environment. Which products would you recommend and why?',
    'What is the current purchase price and delivery lead time of the Jetson AGX Thor T5000 in India?'
];
let data;
const productsByName = new Map();
const lookup = new Map();
let serial = 0;
let busy = false;

function source(product, field) {
    return lookup.get(JSON.stringify([product, field]));
}

function known(value) {
    return value !== null && value !== undefined && value !== '';
}

function fmt(value) {
    return known(value) ? String(value) : 'Not listed';
}

function appendSource(host, evidence, refs, prefix) {
    if (!evidence) return;
    refs.set(evidence.id, evidence);
    const link = E('a', 'source', `PDF · p. ${evidence.Page}`);
    link.href = `#${prefix}-${evidence.id}`;
    link.addEventListener('click', event => {
        event.preventDefault();
        const target = $(`${prefix}-${evidence.id}`);
        if (target) {
            target.closest('details').open = true;
            target.scrollIntoView({block: 'nearest'});
            target.focus();
        }
    });
    host.append(link);
}

function cell(value, evidence, refs, prefix) {
    const td = E('td');
    td.append(E('div', known(value) ? '' : 'unknown', fmt(value)));
    appendSource(td, evidence, refs, prefix);
    return td;
}

function renderEvidence(refs, prefix) {
    if (!refs.size) return E('div');
    const details = E('details', 'evidence');
    details.append(E('summary', '', `View ${refs.size} field-level evidence record${refs.size === 1 ? '' : 's'}`));
    for (const evidence of refs.values()) {
        const article = E('article');
        article.id = `${prefix}-${evidence.id}`;
        article.tabIndex = -1;
        article.append(
            E('b', '', `${evidence.Product} — ${evidence.Field}`),
            E('div', '', `${evidence.PDF} · page ${evidence.Page}`),
            E('div', 'muted', `Raw evidence: ${evidence['Raw evidence']}`)
        );
        details.append(article);
    }
    return details;
}

function renderResult(result, host) {
    const prefix = `r${++serial}`;
    const refs = new Map();
    host.append(E('div', 'answerlabel', `${result.mode || 'Python catalog assistant'} · Source-backed results`));
    host.append(E('p', '', result.message));
    if (result.notes && result.notes.length) {
        const notes = E('ul', 'notes');
        for (const note of result.notes) notes.append(E('li', '', note));
        host.append(notes);
    }
    const descriptionIndex = result.fields.indexOf('Description');
    const specifications = result.fields.map((field, index) => ({field, index}))
        .filter(({index}) => index !== descriptionIndex);
    if (result.rows.length && specifications.length) {
        const table = E('table');
        const head = E('thead');
        const header = E('tr');
        const body = E('tbody');
        if (result.rows.length <= 2) {
            header.append(E('th', '', 'Specification'));
            for (const row of result.rows) {
                header.append(E('th', '', row.product));
                if (row.identity) refs.set(row.identity.id, row.identity);
            }
            for (const {field, index} of specifications) {
                const tr = E('tr');
                tr.append(E('td', '', field));
                for (const row of result.rows) {
                    tr.append(cell(row.cells[index].value, row.cells[index].source, refs, prefix));
                }
                body.append(tr);
            }
        } else {
            header.append(E('th', '', 'Product'));
            for (const {field} of specifications) header.append(E('th', '', field));
            for (const row of result.rows) {
                const tr = E('tr');
                tr.append(cell(row.product, row.identity, refs, prefix));
                for (const {index} of specifications) {
                    const item = row.cells[index];
                    tr.append(cell(item.value, item.source, refs, prefix));
                }
                body.append(tr);
            }
        }
        head.append(header);
        table.append(head, body);
        const wrap = E('div', 'tablewrap');
        wrap.append(table);
        host.append(wrap);
    }
    if (descriptionIndex !== -1) {
        for (const row of result.rows) {
            const item = row.cells[descriptionIndex];
            const description = E('div', 'product-description');
            description.append(E('strong', '', row.product), E('p', known(item.value) ? '' : 'unknown', fmt(item.value)));
            appendSource(description, item.source, refs, prefix);
            host.append(description);
        }
    }
    host.append(renderEvidence(refs, prefix));
}

async function ask(question) {
    if (!data || busy || !question.trim()) return;
    busy = true;
    $('send').disabled = true;
    $('clear').disabled = true;
    $('welcome').classList.add('hidden');
    const questionMessage = E('div', 'message user', question);
    $('messages').append(questionMessage);
    $('question').value = '';
    const answer = E('div', 'message answer');
    $('messages').append(answer);
    answer.scrollIntoView({block: 'end'});
    try {
        const response = await fetch('/api/ask', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({question})
        });
        if (!response.ok) {
            const error = await response.json().catch(() => ({error: 'Unable to query the catalog assistant.'}));
            throw new Error(error.error || 'Unable to query the catalog assistant.');
        }
        renderResult(await response.json(), answer);
    } catch (error) {
        answer.replaceChildren(E('p', 'error', error.message || 'Unable to query the catalog assistant.'));
    } finally {
        busy = false;
        $('send').disabled = false;
        $('clear').disabled = false;
        questionMessage.scrollIntoView({block: 'start'});
    }
}

function initPrompts() {
    const labels = ['Specification lookup', 'Product comparison', 'Numeric filtering', 'Engineering recommendation', 'Commercial limits'];
    QUESTIONS.forEach((question, index) => {
        const button = E('button', 'prompt');
        button.append(E('b', '', labels[index]), E('span', '', question));
        button.onclick = () => ask(question);
        $('prompts').append(button);
    });
}

function explore() {
    const search = $('search').value.toLowerCase();
    const platform = $('platform').value;
    const ram = $('ram').value;
    const minimumRam = Number(ram);
    const life = $('life').value;
    const products = data.products.filter(product =>
        [product.Product, product.Manufacturer, product['Compute Module Families'], product['Compute Modules']]
            .join(' ').toLowerCase().includes(search) &&
        (!platform || product[PLATFORM] === platform) &&
        (!ram || (typeof product[RAM] === 'number' && product[RAM] >= minimumRam)) &&
        (!life || (life === 'unknown' ? !known(product[LIFE]) : product[LIFE] === life))
    );
    $('exploreCount').textContent = `${products.length} of ${data.products.length} products · unknown RAM excluded when minimum is set`;
    const grid = $('productGrid');
    const detailHost = $('detail');
    grid.replaceChildren();
    detailHost.replaceChildren();
    for (const product of products) {
        const card = E('article', 'product');
        card.append(
            E('small', '', product[PLATFORM] || 'Platform not listed'),
            E('h3', '', product.Product),
            E('small', '', product.Manufacturer || product[DEVICE] || 'Type not listed')
        );
        const mini = E('div', 'mini');
        mini.append(
            E('span', '', known(product[RAM]) ? `${product[RAM]} GB RAM` : 'RAM not listed'),
            E('span', '', known(product[TOPS]) ? `${product[TOPS]} TOPS` : 'TOPS not listed'),
            E('span', '', product[LIFE] || 'Lifecycle not listed')
        );
        card.append(mini);
        const button = E('button', 'secondary', 'View specifications ↗');
        button.onclick = () => {
            const detail = E('div', 'detail');
            detailHost.replaceChildren(detail);
            const fields = data.fields.filter(field => field !== 'Product' && known(product[field]));
            renderVertical([product.Product], fields, detail);
            detail.scrollIntoView({block: 'start', behavior: 'smooth'});
        };
        card.append(button);
        grid.append(card);
    }
    if (!products.length) grid.append(E('div', 'empty', 'No documented matches. Try removing a filter.'));
}

function renderVertical(names, fields, host) {
    const prefix = `r${++serial}`;
    const refs = new Map();
    const table = E('table');
    const head = E('thead');
    const header = E('tr');
    header.append(E('th', '', 'Specification'));
    for (const name of names) header.append(E('th', '', name));
    head.append(header);
    table.append(head);
    const body = E('tbody');
    const products = names.map(name => productsByName.get(name));
    for (const field of fields) {
        const row = E('tr');
        row.append(E('td', '', field));
        for (const product of products) {
            row.append(cell(product[field], source(product.Product, field), refs, prefix));
        }
        body.append(row);
    }
    table.append(body);
    const wrap = E('div', 'tablewrap');
    wrap.append(table);
    host.append(wrap, renderEvidence(refs, prefix));
}

function compare() {
    const first = $('compareA').value;
    const second = $('compareB').value;
    const host = $('compareResult');
    host.replaceChildren();
    if (first === second) {
        host.append(E('p', 'empty', 'Choose two different products.'));
        return;
    }
    const names = [first, second];
    const products = names.map(name => productsByName.get(name));
    const fields = ($('allFields').checked ? data.fields.filter(field => field !== 'Product') : overview)
        .filter(field => products.some(product => known(product[field])));
    const detail = E('div', 'detail');
    detail.append(E('p', 'muted', 'Base and Super modes, TOPS and FP4, and different power/temperature measures must be evaluated separately. Not listed ≠ zero.'));
    renderVertical(names, fields, detail);
    host.append(detail);
}

function tab(id) {
    for (const panel of document.querySelectorAll('.panel')) panel.classList.toggle('hidden', panel.id !== id);
    for (const button of document.querySelectorAll('.nav')) button.classList.toggle('active', button.dataset.tab === id);
}

async function start() {
    try {
        const response = await fetch('/catalog.json');
        if (!response.ok) throw new Error('Catalog unavailable');
        data = await response.json();
        for (const product of data.products) productsByName.set(product.Product, product);
        for (const item of data.sources) lookup.set(JSON.stringify([item.Product, item.Field]), item);
        $('status').textContent = '● Catalog connected';
        $('sideCount').textContent = `${data.stats.products} products · ${data.stats.sources} sources`;
        for (const [label, value] of [
            ['Products', data.stats.products],
            ['Sourced values', data.stats.sources],
            ['Specification rows', data.stats.rows],
            ['Catalog fields', data.stats.fields]
        ]) {
            const metric = E('div', 'metric');
            metric.append(E('span', '', label), E('strong', '', value));
            $('stats').append(metric);
        }
        initPrompts();
        for (const platform of new Set(data.products.map(product => product[PLATFORM]).filter(Boolean))) {
            $('platform').append(new Option(platform, platform));
        }
        for (const id of ['compareA', 'compareB']) {
            for (const product of data.products) $(id).append(new Option(product.Product, product.Product));
        }
        $('compareA').value = productsByName.get('Jetson AGX Orin 32GB')?.Product || data.products[0].Product;
        $('compareB').value = productsByName.get('Jetson AGX Orin 64GB')?.Product || (data.products[1] || data.products[0]).Product;
        explore();
        compare();
    } catch (error) {
        $('status').textContent = 'Catalog connection failed';
        $('status').classList.add('error');
        $('messages').append(E('p', 'error', error.message));
    }
}

for (const button of document.querySelectorAll('.nav')) button.onclick = () => tab(button.dataset.tab);
$('askForm').onsubmit = event => {
    event.preventDefault();
    ask($('question').value);
};
$('question').onkeydown = event => {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        ask($('question').value);
    }
};
$('clear').onclick = () => {
    for (const message of document.querySelectorAll('.message')) message.remove();
    $('welcome').classList.remove('hidden');
};
for (const id of ['search', 'platform', 'ram', 'life']) $(id).addEventListener('input', () => data && explore());
for (const id of ['compareA', 'compareB', 'allFields']) $(id).addEventListener('change', () => data && compare());
start();

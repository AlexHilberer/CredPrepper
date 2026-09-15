import { marked } from './vendor/marked.esm.js';
import DOMPurify from './vendor/purify.es.mjs';

const chooser = document.querySelector('#chooser');
const examInput = document.querySelector('#exam-code');
const numberInput = document.querySelector('#question-number');
const message = document.querySelector('#message');
const article = document.querySelector('#question');
const nav = document.querySelector('#question-nav');
const PROVIDERS = ['microsoft', 'google', 'databricks', 'amazon'];
let bank = null;
let bankUrl = null;
let currentIndex = 0;

function element(tag, className = '', text = '') {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function content(html, baseUrl) {
  const node = element('div', 'formatted');
  node.innerHTML = DOMPurify.sanitize(html);
  for (const item of node.querySelectorAll('[src], [href]')) {
    const attribute = item.hasAttribute('src') ? 'src' : 'href';
    const value = item.getAttribute(attribute);
    if (value && !value.startsWith('#')) item.setAttribute(attribute, new URL(value, baseUrl).href);
  }
  for (const link of node.querySelectorAll('a[href]')) {
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
  }
  return node;
}

function markdown(value, baseUrl = bankUrl) {
  return content(marked.parse(value || ''), baseUrl);
}

function selectFor(blank, className = '') {
  const select = element('select', className);
  select.dataset.answer = blank.answer;
  const prompt = element('option', '', 'Choose an answer');
  prompt.value = '';
  select.append(prompt);
  for (const option of blank.options) {
    const item = element('option', '', option);
    item.value = option;
    select.append(item);
  }
  return select;
}

function renderMultipleChoice(question, controls) {
  const isMultiple = question.answers.length > 1;
  const list = element('div', 'choice-list');
  for (const choice of question.choices) {
    const label = element('label', 'choice');
    const input = element('input');
    input.type = isMultiple ? 'checkbox' : 'radio';
    input.name = 'choice';
    input.value = choice.label;
    label.append(input, element('strong', '', choice.label + '.'), markdown(choice.text));
    list.append(label);
  }
  controls.append(list);
  return () => {
    const selected = [...list.querySelectorAll('input:checked')].map(input => input.value);
    return { correct: Number(selected.length === question.answers.length && selected.every(value => question.answers.includes(value))), total: 1 };
  };
}

function renderDropdown(question, controls) {
  const blanks = new Map(question.blanks.map(blank => [blank.id, blank]));
  const selects = [];
  if (question.template) {
    const template = element(question.templateMode === 'code' ? 'pre' : 'div', 'template');
    const parts = question.template.split(/(\{\{[^}]+\}\})/g);
    for (const part of parts) {
      const match = /^\{\{([^}]+)\}\}$/.exec(part);
      const blank = match ? blanks.get(match[1]) : null;
      if (blank) {
        const select = selectFor(blank, 'inline-select');
        template.append(select);
        selects.push(select);
      } else {
        template.append(document.createTextNode(part));
      }
    }
    controls.append(template);
  } else {
    for (const blank of question.blanks) {
      const row = element('label', 'answer-row');
      row.append(element('span', '', blank.label || blank.id));
      const select = selectFor(blank);
      row.append(select);
      controls.append(row);
      selects.push(select);
    }
  }
  if (selects.length !== question.blanks.length) throw new Error('Dropdown template does not use every blank');
  return () => ({ correct: selects.filter(select => select.value === select.dataset.answer).length, total: selects.length });
}

function renderDragDrop(question, controls) {
  const pool = element('div', 'drag-pool');
  for (const item of question.items) {
    const chip = element('span', 'drag-item', item);
    chip.draggable = true;
    chip.addEventListener('dragstart', event => event.dataTransfer.setData('text/plain', item));
    pool.append(chip);
  }
  controls.append(pool);
  const selects = new Map();
  function slotControl(slot) {
    const select = selectFor({ options: question.items, answer: slot.answer });
    select.setAttribute('aria-label', slot.label || `Target ${slot.index + 1}`);
    select.addEventListener('dragover', event => event.preventDefault());
    select.addEventListener('drop', event => {
      event.preventDefault();
      const item = event.dataTransfer.getData('text/plain');
      if (!question.items.includes(item)) return;
      if (!question.reuse) {
        for (const other of selects.values()) if (other !== select && other.value === item) other.value = '';
      }
      select.value = item;
    });
    if (!question.reuse) select.addEventListener('change', () => {
      for (const other of selects.values()) if (other !== select && other.value === select.value) other.value = '';
    });
    selects.set(slot.id, select);
    return select;
  }
  if (question.template) {
    const template = element('pre', 'template');
    const slots = new Map(question.slots.map(slot => [slot.id, slot]));
    for (const part of question.template.split(/(\{\{[^}]+\}\})/g)) {
      const match = /^\{\{([^}]+)\}\}$/.exec(part);
      const slot = match ? slots.get(match[1]) : null;
      template.append(slot ? slotControl(slot) : document.createTextNode(part));
    }
    controls.append(template);
  }
  for (const slot of [...question.slots].sort((a, b) => a.index - b.index)) {
    if (selects.has(slot.id)) continue;
    const row = element('label', 'answer-row drop-target');
    row.append(element('span', '', slot.label || `Target ${slot.index + 1}`), slotControl(slot));
    controls.append(row);
  }
  return () => ({ correct: [...selects.values()].filter(select => select.value === select.dataset.answer).length, total: selects.size });
}

function renderStatements(question, controls) {
  const table = element('table');
  const head = element('tr');
  head.append(element('th', '', 'Statement'));
  for (const column of question.columns) head.append(element('th', '', column));
  table.append(head);
  const rows = [];
  question.statements.forEach((statement, index) => {
    const row = element('tr');
    const prompt = element('td');
    prompt.append(markdown(statement.text));
    row.append(prompt);
    const inputs = [];
    for (const column of question.columns) {
      const cell = element('td');
      const input = element('input');
      input.type = 'radio';
      input.name = `statement-${index}`;
      input.value = column;
      input.setAttribute('aria-label', `${statement.text}: ${column}`);
      cell.append(input);
      row.append(cell);
      inputs.push(input);
    }
    table.append(row);
    rows.push({ statement, inputs });
  });
  controls.append(table);
  return () => ({
    correct: rows.filter(row => row.inputs.some(input => input.checked && input.value === row.statement.answer)).length,
    total: rows.length,
  });
}

async function showQuestion(index) {
  currentIndex = index;
  const question = bank.questions[index];
  numberInput.value = question.number;
  article.replaceChildren();
  article.append(element('h2', '', `${bank.exam_code} · Question ${question.number}`));
  article.append(element('p', 'type-label', question.type.replaceAll('_', ' ')));
  if (question.source_choice_repair) {
    const repair = question.source_choice_repair;
    article.append(element('p', 'source-note', `The source combined choices ${repair.merged_label} and ${repair.restored_label}; they are shown separately here.`));
  }
  const reference = question.scenario_ref || question.case_study_ref;
  if (reference) {
    const panelUrl = new URL(reference, bankUrl);
    const response = await fetch(panelUrl);
    if (!response.ok) throw new Error(`Could not load ${reference}`);
    const panel = await response.json();
    const details = element('details', 'context-panel');
    details.open = true;
    details.append(element('summary', '', panel.title), content(panel.html, panelUrl));
    article.append(details);
  }
  if (question.stemRaw) article.append(markdown(question.stemRaw));
  const controls = element('section', 'controls');
  const renderers = {
    multiple_choice: renderMultipleChoice,
    dropdown: renderDropdown,
    drag_drop: renderDragDrop,
    statements: renderStatements,
    answer_reveal: () => null,
  };
  const render = renderers[question.type];
  if (!render) throw new Error(`Unsupported question type: ${question.type}`);
  const grade = render(question, controls);
  article.append(controls);
  const actions = element('div', 'actions');
  const check = element('button', '', 'Check');
  check.type = 'button';
  check.disabled = !grade;
  const reveal = element('button', '', 'Reveal');
  reveal.type = 'button';
  actions.append(check, reveal);
  article.append(actions);
  const feedback = element('div', 'feedback');
  feedback.setAttribute('role', 'status');
  article.append(feedback);
  check.addEventListener('click', () => {
    const result = grade();
    feedback.textContent = `${result.correct} of ${result.total} correct`;
  });
  reveal.addEventListener('click', () => {
    feedback.replaceChildren();
    if (question.type === 'answer_reveal') {
      feedback.append(element('h3', '', 'Answer'), markdown(question.answerText));
    } else {
      const answers = question.type === 'multiple_choice' ? question.answers.join(', ')
        : question.type === 'dropdown' ? question.blanks.map(blank => `${blank.label || blank.id}: ${blank.answer}`).join('\n')
        : question.type === 'drag_drop' ? question.slots.map(slot => `${slot.label || `Target ${slot.index + 1}`}: ${slot.answer}`).join('\n')
        : question.statements.map(statement => `${statement.text}: ${statement.answer}`).join('\n');
      feedback.append(element('h3', '', 'Correct answers'), element('pre', 'answer-list', answers));
    }
    feedback.append(element('h3', '', 'Explanation'));
    feedback.append(question.source_explanation_missing
      ? element('p', '', 'No explanation was provided for this question.')
      : markdown(question.explanation));
  });
  nav.hidden = false;
  document.querySelector('#previous').disabled = index === 0;
  document.querySelector('#next').disabled = index === bank.questions.length - 1;
  message.textContent = `${index + 1} of ${bank.questions.length} questions`;
}

async function loadQuestion() {
  try {
    const code = examInput.value.trim().toLowerCase();
    if (!/^[a-z0-9-]+$/.test(code)) throw new Error('Enter an exam code such as ai-103');
    if (!bank || bank.exam_code.toLowerCase() !== code) {
      let response = null;
      for (const provider of PROVIDERS) {
        const url = new URL(`../${provider}/${code}/${code}.json`, import.meta.url);
        response = await fetch(url);
        if (response.ok) {
          bankUrl = url;
          break;
        }
      }
      if (!response.ok) throw new Error(`Could not find ${code} in ${PROVIDERS.join(', ')}`);
      bank = await response.json();
    }
    const number = Number(numberInput.value);
    const index = bank.questions.findIndex(question => question.number === number);
    if (index < 0) throw new Error(`Question ${number} is not in ${code}`);
    await showQuestion(index);
  } catch (error) {
    message.textContent = error.message;
    article.replaceChildren();
    nav.hidden = true;
  }
}

chooser.addEventListener('submit', event => {
  event.preventDefault();
  loadQuestion();
});
document.querySelector('#previous').addEventListener('click', () => showQuestion(currentIndex - 1).catch(error => message.textContent = error.message));
document.querySelector('#next').addEventListener('click', () => showQuestion(currentIndex + 1).catch(error => message.textContent = error.message));
loadQuestion();

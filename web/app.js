import {get, send} from './api.js';
import {createForm, readForm} from './form.js';
import {showPreview} from './preview.js';
import {renderMetrics} from './metrics.js';
import {renderTable} from './table.js';
import {renderArtifacts} from './exports.js';
import {showStatus} from './status.js';
import {bindImport} from './file-input.js';
import {applyMedia, readMedia} from './media-import.js';

let resetImport;
const element = id => document.getElementById(id);
const runButton = element('evaluate');
const resetButton = element('reset');
const fields = element('fields');
const status = element('status');
let sample;
let running = false;

async function boot() {
  try {
    const info = await get('/api/info');
    element('title').textContent = info.name;
    element('description').textContent = info.description;
    sample = await get('/api/demo');
    createForm(fields, sample, info.fields);
    resetButton.addEventListener('click', () => {
      if (running) return;
      createForm(fields, sample, info.fields);
      resetImport();
      evaluate();
    });
    element('form').addEventListener('submit', event => {
      event.preventDefault();
      evaluate();
    });
    resetImport = bindImport(
      element('media-file'), readMedia, data => applyMedia(fields, data),
      (message, error) => showStatus(status, message, error),
    );
    await evaluate();
  } catch (error) {
    showStatus(status, error.message, true);
  }
}

async function evaluate() {
  if (running) return;
  running = true;
  runButton.disabled = true;
  resetButton.disabled = true;
  try {
    showStatus(status, '计算中…');
    const result = await send('/api/run', readForm(fields, sample));
    showPreview(element('preview'), result.preview);
    renderMetrics(element('metrics'), result.metrics);
    renderTable(element('evidence'), result.columns, result.rows);
    renderArtifacts(element('exports'), result.artifacts);
    showStatus(status, '校样已完成');
  } catch (error) {
    showStatus(status, error.message, true);
  } finally {
    runButton.disabled = false;
    resetButton.disabled = false;
    running = false;
  }
}

boot();

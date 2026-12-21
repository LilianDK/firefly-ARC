// KI-Verbindung: welches Sprachmodell liest beim Import den Lebenslauf?
// Gilt für alle Nutzer der Installation. Der API-Schlüssel bleibt auf dem Server.
import { t } from './i18n.js';

const $ = (s) => document.querySelector(s);

// Vorlagen: füllen Adresse und Schnittstelle vor
const PRESETS = {
  ollama: { provider: 'ollama', baseUrl: 'http://localhost:11434' },
  lmstudio: { provider: 'openai', baseUrl: 'http://localhost:1234/v1' },
  custom: { provider: 'openai' },
};

let api;
let state = null;   // letzter Stand vom Server

function presetFor(s) {
  if (s.provider === 'ollama') return 'ollama';
  if (/:1234\/v1\/?$/.test(s.baseUrl)) return 'lmstudio';
  return 'custom';
}

function fill(s) {
  $('#llm-preset').value = presetFor(s);
  $('#llm-url').value = s.baseUrl || '';
  $('#llm-model').value = s.model || '';
  $('#llm-key').value = '';
  $('#llm-key').placeholder = s.apiKeySet ? t('gespeichert (leer lassen = behalten)') : t('nicht nötig bei lokalen Servern');
  $('#llm-clear-key').hidden = !s.apiKeySet;
  $('#llm-json').checked = !!s.jsonMode;
  $('#llm-tls').checked = !!s.verifyTls;
  $('#llm-badge').textContent = s.model || '';
  $('#llm-reset').hidden = s.source !== 'saved';
  setResult('');
  dirty(false);
}

function values(extra = {}) {
  const preset = PRESETS[$('#llm-preset').value] || PRESETS.custom;
  return {
    provider: preset.provider,
    baseUrl: $('#llm-url').value.trim(),
    model: $('#llm-model').value.trim(),
    apiKey: $('#llm-key').value,
    jsonMode: $('#llm-json').checked,
    verifyTls: $('#llm-tls').checked,
    ...extra,
  };
}

function setResult(text, kind = '') {
  const el = $('#llm-result');
  el.textContent = text;
  el.className = `llm-result ${kind}`;
}

function dirty(on) {
  $('#llm-save').disabled = !on;
  $('#llm-cancel').disabled = !on;
}

function setReady(text, kind) {
  const el = $('#ready');
  el.textContent = text;
  el.className = `ready ${kind}`;
  el.hidden = false;
}

export async function refreshStatus() {
  setReady(t('Prüfe Verbindung …'), '');
  try {
    const s = await api('/status');
    const parts = [
      `${t('Extractor')} ${s.extractor ? 'ok' : t('nicht erreichbar')}`,
      s.llm.ok ? `LLM ${s.llm.model} ${t('erreichbar')}` : `LLM: ${t(s.llm.message)}`,
    ];
    setReady(`${s.ok ? t('Bereit') : t('Nicht bereit')}: ${parts.join(' · ')}`, s.ok ? 'ok' : 'warn');
  } catch (err) {
    setReady(`${t('Status unbekannt')}: ${err.message}`, 'warn');
  }
}

async function load() {
  try {
    state = await api('/settings/llm');
    fill(state);
  } catch (err) {
    setResult(err.message, 'error');
  }
}

async function test() {
  setResult(t('Teste …'));
  $('#llm-test').disabled = true;
  try {
    const r = await api('/settings/llm/test', { method: 'POST', body: JSON.stringify(values()) });
    let text = r.message;
    if (!r.ok && r.models?.length) text += ` ${t('Verfügbar')}: ${r.models.slice(0, 8).join(', ')}`;
    setResult(text, r.ok ? 'ok' : 'error');
    const list = $('#llm-models');
    list.replaceChildren(...(r.models || []).map((m) => Object.assign(document.createElement('option'), { value: m })));
  } catch (err) {
    setResult(err.message, 'error');
  } finally {
    $('#llm-test').disabled = false;
  }
}

async function save(extra = {}) {
  setResult(t('Speichere …'));
  try {
    state = await api('/settings/llm', { method: 'PUT', body: JSON.stringify(values(extra)) });
    fill(state);
    setResult(t('Gespeichert ✓'), 'ok');
    refreshStatus();
  } catch (err) {
    setResult(err.message, 'error');
  }
}

async function reset() {
  if (!confirm(t('Gespeicherte KI-Verbindung verwerfen und wieder die Werte aus der .env verwenden?'))) return;
  try {
    state = await api('/settings/llm', { method: 'DELETE' });
    fill(state);
    setResult(t('Werte aus .env werden verwendet.'), 'ok');
    refreshStatus();
  } catch (err) {
    setResult(err.message, 'error');
  }
}

export function initLlm(apiFn) {
  api = apiFn;
  const panel = $('#llm-panel');
  panel.addEventListener('input', () => dirty(true));
  panel.addEventListener('change', () => dirty(true));
  $('#llm-preset').addEventListener('change', (e) => {
    const p = PRESETS[e.target.value];
    if (p.baseUrl) {
      // vorhandene Standard-Adresse aus der Installation bevorzugen (z. B. mitgeliefertes Ollama)
      $('#llm-url').value = (e.target.value === 'ollama' && state?.ollamaUrl) || p.baseUrl;
    }
    $('#llm-json').checked = true;
  });
  $('#llm-test').addEventListener('click', test);
  $('#llm-save').addEventListener('click', () => save());
  $('#llm-cancel').addEventListener('click', () => state && fill(state));
  $('#llm-reset').addEventListener('click', reset);
  $('#llm-clear-key').addEventListener('click', () => {
    if (confirm(t('Gespeicherten API-Schlüssel löschen?'))) save({ apiKey: '', clearApiKey: true });
  });
  load();
  refreshStatus();
}

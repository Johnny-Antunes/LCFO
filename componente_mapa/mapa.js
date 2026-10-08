/*
 * Mapa territorial do LCFO — Canvas 2D puro, sem dependências externas.
 *
 * Modos (payload.modo):
 *   "radar": Centro de Comando. Linha do tempo mensal, métricas Alerta/Volume/Desvio/Taxa,
 *            unidades Estados/Municípios/Bolhas, drill Brasil -> UF -> município.
 *   "caso":  mesa de um caso. Volume do caso por município, câmera enquadrando o caso.
 *
 * Ponte com o Python (mesmo protocolo do componente do grafo):
 *   iframe -> pai: streamlit:componentReady; streamlit:setComponentValue {tipo: "mapa_estado"|"mapa_pronto", ...}
 *   pai -> iframe: streamlit:render_url {url} (payload por arquivo); lcfo:mapa_estado {uf, municipio, mes}
 * Mudanças vindas do Python não geram mensagem de volta (sem eco).
 *
 * Interação de câmera/desenho adaptada de open-apuracao-brazil (src/map/ElectionMap.js)
 * Copyright (c) 2026 Bruno Pinheiro — Licença MIT.
 */

import { criarGeografia, cameraPara } from './geografia.js';
import * as C from './cores.js';

const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
const NOME_UF = {
  AC: 'Acre', AL: 'Alagoas', AP: 'Amapá', AM: 'Amazonas', BA: 'Bahia', CE: 'Ceará', DF: 'Distrito Federal',
  ES: 'Espírito Santo', GO: 'Goiás', MA: 'Maranhão', MT: 'Mato Grosso', MS: 'Mato Grosso do Sul', MG: 'Minas Gerais',
  PA: 'Pará', PB: 'Paraíba', PR: 'Paraná', PE: 'Pernambuco', PI: 'Piauí', RJ: 'Rio de Janeiro', RN: 'Rio Grande do Norte',
  RS: 'Rio Grande do Sul', RO: 'Rondônia', RR: 'Roraima', SC: 'Santa Catarina', SP: 'São Paulo', SE: 'Sergipe', TO: 'Tocantins',
};
const UNIDADES = { estados: 'Estados', municipios: 'Municípios', bolhas: 'Bolhas' };
const METRICAS = { alerta: 'Alerta', volume: 'Volume', desvio: 'Desvio', taxa: 'Taxa /10 mil' };
const CAMERA_MS = 480, ARRASTE_MIN = 5, PASSO_ZOOM = 1.55, PLAY_MS = 1100;
const BOLHA_MAIOR = .045;  // maior bolha = 4,5% da largura do Brasil

const fmtMes = m => (!m || m === 'caso') ? 'Caso' : `${MESES[+m.slice(5, 7) - 1]}/${m.slice(0, 4)}`;
const fmtInt = n => n == null ? '—' : Math.round(n).toLocaleString('pt-BR');
const fmtPct = n => `${(n * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`;
const fmtX = n => n == null ? '—' : `${n.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}×`;
const fmtDesvio = (r, media) => !media ? 'sem histórico' : fmtX(r);
const semAcento = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase();
const $ = id => document.getElementById(id);

const S = {
  geo: null, payload: null, urlPendente: null,
  mes: 0, uf: null, municipio: null, unidade: 'municipios', metrica: 'alerta',
  camera: null, alvo: null, quadro: 0, hover: null, tam: { w: 600, h: 600 },
  toques: new Map(), inter: {}, play: null, serieUF: {}, cache: null,
};

/* ------------------------------------------------------------------ ponte */
const enviar = valor => parent.postMessage({ isStreamlitMessage: true, type: 'streamlit:setComponentValue', value: valor, dataType: 'json' }, '*');
const emitirEstado = () => enviar({ tipo: 'mapa_estado', uf: S.uf, municipio: S.municipio?.id || null, mes: S.mes, metrica: S.metrica, unidade: S.unidade });

window.addEventListener('message', ev => {
  const d = ev.data || {};
  if (d.type === 'streamlit:render_url') carregarPayload(d.url);
  else if (d.type === 'lcfo:mapa_estado') aplicarEstado(d, false);
});

async function carregarPayload(url) {
  if (!S.geo) { S.urlPendente = url; return; }
  const r = await fetch(url);
  if (!r.ok) { mostrarErro(`Não foi possível carregar os dados do mapa (HTTP ${r.status}).`); return; }
  definirPayload(await r.json());
}

function definirPayload(p) {
  const mantemMes = S.payload && S.payload.meses.length === p.meses.length && S.payload.modo === p.modo;
  S.payload = p;
  if (!mantemMes) S.mes = p.meses.length - 1;
  if (p.modo === 'caso') { S.unidade = 'municipios'; if (!['volume', 'taxa'].includes(S.metrica)) S.metrica = 'volume'; }
  // Série mensal por UF (para o desvio do estado e os totais).
  S.serieUF = {};
  for (const [cod, d] of Object.entries(p.municipios)) {
    const m = S.geo.porId.get(cod); if (!m) continue;
    const s = S.serieUF[m.uf] ||= Array(p.meses.length).fill(0);
    d.v.forEach((v, i) => { s[i] += v || 0; });
  }
  S.cache = null;
  montarControles();
  irPara(true);
  desenhar();
  atualizarUI();
  enviar({ tipo: 'mapa_pronto' });
}

/** Estado vindo do Python ou de um clique. */
function aplicarEstado({ uf = S.uf, municipio = S.municipio?.id || null, mes = S.mes, metrica, unidade }, emitir) {
  const novoMun = municipio ? S.geo.porId.get(String(municipio)) || null : null;
  const novaUf = novoMun ? novoMun.uf : (uf || null);
  const mudouLugar = novaUf !== S.uf || (novoMun?.id || null) !== (S.municipio?.id || null);
  const mudouMes = mes != null && S.payload && mes !== S.mes && mes >= 0 && mes < S.payload.meses.length;
  S.uf = novaUf; S.municipio = novoMun;
  if (mudouMes) { S.mes = mes; S.cache = null; }
  if (metrica && METRICAS[metrica] && metrica !== S.metrica) { S.metrica = metrica; S.cache = null; }
  if (unidade && UNIDADES[unidade] && unidade !== S.unidade) { S.unidade = unidade; S.cache = null; }
  if (mudouLugar) { irPara(false); S.cache = null; }
  desenhar(); atualizarUI();
  if (emitir) emitirEstado();
}

/* ------------------------------------------------------------------ dados do mês */
function dadosDoMes() {
  if (S.cache) return S.cache;
  const p = S.payload, i = S.mes, geo = S.geo;
  const mun = new Map(), uf = {};
  for (const [cod, d] of Object.entries(p.municipios)) {
    const g = geo.porId.get(cod); if (!g) continue;
    const reg = { id: cod, nome: g.nome, uf: g.uf, pop: g.populacao, v: d.v[i] || 0, bits: d.a[i] || 0, media: d.m[i], razao: d.r[i] };
    reg.taxa = reg.pop ? reg.v / reg.pop * 1e4 : 0;
    mun.set(cod, reg);
    const e = uf[g.uf] ||= { id: g.uf, nome: NOME_UF[g.uf] || g.uf, uf: g.uf, v: 0, nAlerta: 0, bits: 0, pop: geo.ufs[g.uf]?.populacao || 0 };
    e.v += reg.v;
    if (reg.bits) { e.nAlerta++; e.bits |= reg.bits; }
  }
  for (const e of Object.values(uf)) {
    const s = S.serieUF[e.uf] || [];
    const hist = s.slice(0, i).filter(v => v > 0);
    e.media = hist.length ? hist.reduce((a, b) => a + b, 0) / hist.length : null;
    e.razao = e.media ? e.v / e.media : null;
    e.taxa = e.pop ? e.v / e.pop * 1e4 : 0;
  }
  const porMun = S.uf || S.unidade !== 'estados';
  const lista = porMun ? [...mun.values()].filter(m => !S.uf || m.uf === S.uf) : Object.values(uf);
  const cortes = S.metrica === 'volume' ? C.quantis(lista.map(x => x.v)) : S.metrica === 'taxa' ? C.quantis(lista.map(x => x.taxa)) : null;
  S.cache = { mun, uf, porMun, lista, cortes };
  return S.cache;
}

/** Cor e índice de faixa (para a legenda) de um município ou UF no mês. */
function faixa(reg, ehUf) {
  if (!reg || (!reg.v && !reg.bits)) return { cor: C.VAZIO, f: -1 };
  const { cortes } = dadosDoMes();
  switch (S.metrica) {
    case 'alerta': {
      if (ehUf) { const f = C.passo(reg.nAlerta, [1, 3, 6]); return { cor: C.SEVERIDADE[f], f }; }
      const f = C.severidade(reg.bits); return { cor: C.SEVERIDADE[f], f };
    }
    // Sem cortes (um único valor, ex.: caso num município só): cor plena, faixa única.
    case 'volume': { if (!cortes.length) return { cor: C.RAMPA_VOLUME.at(-1), f: 0 }; const f = C.passoAte(reg.v, cortes); return { cor: C.RAMPA_VOLUME[f], f }; }
    case 'taxa': { if (!cortes.length) return { cor: C.RAMPA_TAXA.at(-1), f: 0 }; const f = C.passoAte(reg.taxa, cortes); return { cor: C.RAMPA_TAXA[f], f }; }
    case 'desvio': {
      if (reg.razao == null || !reg.media) return { cor: C.BASE, f: -2 };
      const f = C.passo(reg.razao, C.LIMITES_DESVIO); return { cor: C.RAMPA_DESVIO[f], f };
    }
  }
  return { cor: C.BASE, f: 0 };
}

function faixasDaLegenda() {
  const { lista, cortes, porMun } = dadosDoMes();
  const fmt = S.metrica === 'taxa' ? (v => v.toLocaleString('pt-BR', { maximumFractionDigits: 1 })) : fmtInt;
  let def;
  if (S.metrica === 'alerta') def = porMun
    ? [['sem alerta', C.BASE], ['1 alerta', C.COR.ambar], ['explosão ou 2 alertas', C.COR.laranja], ['explosão + outro', C.COR.carmim]]
    : [['nenhum município em alerta', C.BASE], ['1–2 em alerta', C.COR.ambar], ['3–5 em alerta', C.COR.laranja], ['6+ em alerta', C.COR.carmim]];
  else if (S.metrica === 'desvio') def = [['< 1,5× a média', C.RAMPA_DESVIO[0]], ['1,5–3×', C.RAMPA_DESVIO[1]], ['3–6×', C.RAMPA_DESVIO[2]], ['6× ou mais', C.RAMPA_DESVIO[3]]];
  else {
    const rampa = S.metrica === 'volume' ? C.RAMPA_VOLUME : C.RAMPA_TAXA;
    const cs = cortes || [];
    def = cs.length
      ? [...cs.map(c => `até ${fmt(c)}`), `mais de ${fmt(cs[cs.length - 1])}`].map((rotulo, i) => [rotulo, rampa[i]])
      : [['com acionamentos', rampa.at(-1)]];
  }
  const tot = lista.reduce((a, x) => a + x.v, 0) || 1;
  const out = def.map(([rotulo, cor]) => ({ rotulo, cor, n: 0, v: 0 }));
  for (const x of lista) {
    const { f } = faixa(x, !porMun);
    if (f >= 0 && out[f]) { out[f].n++; out[f].v += x.v; }
  }
  return out.map(b => ({ ...b, parcela: b.v / tot }));
}

/* ------------------------------------------------------------------ câmera */
function irPara(instantaneo) {
  const caixa = S.payload?.modo === 'caso' && !S.uf && !S.municipio ? caixaDoCaso() : null;
  S.alvo = cameraPara(S.geo, { uf: S.uf, municipio: S.municipio, caixa }, S.tam.w, S.tam.h);
  if (instantaneo || !S.camera) { S.camera = { ...S.alvo }; return; }
  animar();
}

function caixaDoCaso() {
  const box = [Infinity, Infinity, -Infinity, -Infinity];
  for (const cod of Object.keys(S.payload.municipios)) {
    const m = S.geo.porId.get(cod); if (!m) continue;
    box[0] = Math.min(box[0], m.box[0]); box[1] = Math.min(box[1], m.box[1]);
    box[2] = Math.max(box[2], m.box[2]); box[3] = Math.max(box[3], m.box[3]);
  }
  return isFinite(box[0]) ? box : null;
}

function animar() {
  cancelAnimationFrame(S.quadro);
  const de = { ...S.camera }, para = { ...S.alvo }, t0 = performance.now();
  const reduzido = matchMedia('(prefers-reduced-motion: reduce)').matches;
  // Interpola o centro (coordenadas do mapa) e o zoom em escala geométrica: num voo
  // Brasil -> município (zoom ×100) a interpolação linear de k/x/y "despenca" no fim.
  const { w, h } = S.tam;
  const c0 = [(w / 2 - de.x) / de.k, (h / 2 - de.y) / de.k], c1 = [(w / 2 - para.x) / para.k, (h / 2 - para.y) / para.k];
  const tick = agora => {
    // max(0, ...): o 1º quadro pode chegar com carimbo de tempo anterior a t0; t < 0
    // fazia a curva "voltar" e o zoom ficar negativo (arc() com raio negativo).
    const t = reduzido ? 1 : Math.max(0, Math.min(1, (agora - t0) / CAMERA_MS)), e = 1 - (1 - t) ** 4;
    const k = de.k * (para.k / de.k) ** e, cx = c0[0] + (c1[0] - c0[0]) * e, cy = c0[1] + (c1[1] - c0[1]) * e;
    S.camera = t >= 1 ? { ...para } : { k, x: w / 2 - cx * k, y: h / 2 - cy * k };
    desenhar(); posicionarRotulos();
    if (t < 1) S.quadro = requestAnimationFrame(tick);
  };
  S.quadro = requestAnimationFrame(tick);
}

function zoom(fator, ancora = [S.tam.w / 2, S.tam.h / 2], suave = true) {
  const v = S.camera, base = cameraPara(S.geo, { uf: S.uf, municipio: S.municipio }, S.tam.w, S.tam.h);
  const k = Math.max(base.k * .5, Math.min(base.k * 40, v.k * fator));
  S.alvo = { k, x: ancora[0] - (ancora[0] - v.x) * (k / v.k), y: ancora[1] - (ancora[1] - v.y) * (k / v.k) };
  if (suave) animar(); else { S.camera = { ...S.alvo }; desenhar(); posicionarRotulos(); }
}

/* ------------------------------------------------------------------ desenho */
const canvas = $('mapa');
const ctxTeste = document.createElement('canvas').getContext('2d');

/** Ponto para o marcador: o centroide, ou — em municípios côncavos, onde ele cai
 *  fora — o ponto de uma grade interna mais próximo dele. */
function ancora(m) {
  if (m.ancora) return m.ancora;
  if (ctxTeste.isPointInPath(m.path, m.centro[0], m.centro[1])) return (m.ancora = m.centro);
  let melhor = m.centro, dist = Infinity;
  const [x0, y0, x1, y1] = m.box, N = 14;
  for (let i = 1; i < N; i++) for (let j = 1; j < N; j++) {
    const x = x0 + (x1 - x0) * i / N, y = y0 + (y1 - y0) * j / N;
    const d = Math.hypot(x - m.centro[0], y - m.centro[1]);
    if (d < dist && ctxTeste.isPointInPath(m.path, x, y)) { dist = d; melhor = [x, y]; }
  }
  return (m.ancora = melhor);
}

function desenhar() {
  if (!S.geo || !S.camera || !S.payload) return;
  const ctx = canvas.getContext('2d'), dpr = Math.min(devicePixelRatio || 1, 2), { w, h } = S.tam;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  }
  const { k, x, y } = S.camera, geo = S.geo, dm = dadosDoMes();
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.translate(x, y); ctx.scale(k, k);
  ctx.lineJoin = 'round';
  const visivel = m => !(m.box[2] * k + x < 0 || m.box[0] * k + x > w || m.box[3] * k + y < 0 || m.box[1] * k + y > h);
  const enfase = m => S.uf && m.uf !== S.uf ? .16 : S.municipio && m.id !== S.municipio.id ? .55 : 1;

  if (!dm.porMun) {
    for (const e of Object.values(geo.ufs)) { ctx.fillStyle = faixa(dm.uf[e.uf], true).cor; ctx.fill(e.fill); }
  } else if (S.unidade === 'bolhas' && S.payload.modo !== 'caso') {
    ctx.fillStyle = C.VAZIO;
    for (const e of Object.values(geo.ufs)) { ctx.globalAlpha = S.uf && e.uf !== S.uf ? .4 : 1; ctx.fill(e.fill); }
    const maxV = Math.max(1, ...[...dm.mun.values()].map(r => r.v));
    const escala = BOLHA_MAIOR * (geo.box[2] - geo.box[0]) / Math.sqrt(maxV);
    const amortecer = Math.sqrt(k / cameraPara(geo, {}, w, h).k);
    ctx.strokeStyle = C.FUNDO; ctx.lineWidth = .6 / k;
    for (const r of [...dm.mun.values()].sort((a, b) => b.v - a.v)) {
      const m = geo.porId.get(r.id);
      if (!r.v || !visivel(m)) continue;
      ctx.globalAlpha = enfase(m) * .9;
      ctx.fillStyle = faixa(r).cor;
      ctx.beginPath();
      ctx.arc(...ancora(m), Math.max(1.5 / k, Math.sqrt(r.v) * escala / amortecer), 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
    }
  } else {
    for (const m of geo.municipios) {
      if (!visivel(m)) continue;
      ctx.globalAlpha = enfase(m);
      ctx.fillStyle = faixa(dm.mun.get(m.id)).cor;
      ctx.fill(m.path);
    }
    if (S.uf || S.payload.modo === 'caso') {
      ctx.globalAlpha = 1; ctx.strokeStyle = 'rgba(18,18,20,.55)'; ctx.lineWidth = .5 / k;
      ctx.stroke(geo.bordas.municipio);
    }
  }

  ctx.globalAlpha = 1;
  ctx.strokeStyle = C.FUNDO; ctx.lineWidth = 1.3 / k; ctx.stroke(geo.bordas.uf);
  ctx.strokeStyle = 'rgba(255,255,255,.10)'; ctx.lineWidth = 1 / k; ctx.stroke(geo.bordas.costa);

  // Watchlist: contorno âmbar nos municípios em watchlist com alerta no mês.
  if (dm.porMun && S.payload.modo === 'radar') {
    ctx.strokeStyle = C.COR.ambar; ctx.lineWidth = 1.2 / k;
    for (const r of dm.mun.values()) if (r.bits & 8) { const m = geo.porId.get(r.id); if (visivel(m)) ctx.stroke(m.path); }
  }
  // Área engana: um município pequeno em alerta some no mapa nacional. Todo município
  // em alerta ganha um marcador no centroide, do mesmo tamanho na tela.
  if (dm.porMun && S.metrica === 'alerta' && S.unidade !== 'bolhas' && S.payload.modo === 'radar') {
    const raio = (S.uf ? 4 : 5) / k;
    const emAlerta = [...dm.mun.values()].filter(r => r.bits).sort((a, b) => C.severidade(a.bits) - C.severidade(b.bits));
    for (const r of emAlerta) {
      const m = geo.porId.get(r.id);
      if (!visivel(m)) continue;
      ctx.globalAlpha = enfase(m);
      const [ax, ay] = ancora(m); ctx.beginPath(); ctx.arc(ax, ay, raio, 0, Math.PI * 2);
      ctx.fillStyle = C.SEVERIDADE[C.severidade(r.bits)]; ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,.85)'; ctx.lineWidth = 1.2 / k; ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
  if (S.uf) { ctx.strokeStyle = 'rgba(255,255,255,.6)'; ctx.lineWidth = 1.4 / k; ctx.stroke(geo.ufs[S.uf].contorno); }
  if (S.municipio) {
    ctx.save();
    ctx.shadowColor = 'rgba(255,255,255,.45)'; ctx.shadowBlur = 8 * dpr;
    ctx.strokeStyle = C.COR.foco; ctx.lineWidth = 2.2 / k; ctx.stroke(S.municipio.path);
    ctx.restore();
  }
  if (S.hover && !S.inter.arrastando) {
    ctx.strokeStyle = 'rgba(255,115,0,.95)'; ctx.lineWidth = 1.5 / k;
    if (S.hover.mun && (S.uf || dm.porMun)) ctx.stroke(S.hover.mun.path);
    else if (S.hover.uf) ctx.stroke(geo.ufs[S.hover.uf].contorno);
  }
}

/* ------------------------------------------------------------------ teste de clique */
function posicao(ev) { const b = canvas.getBoundingClientRect(); return [ev.clientX - b.left, ev.clientY - b.top]; }

function acertar(ev) {
  const [sx, sy] = posicao(ev), c = S.camera, x = (sx - c.x) / c.k, y = (sy - c.y) / c.k;
  const ctx = canvas.getContext('2d');
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
  try {
    const candidatos = S.uf ? S.geo.ufs[S.uf].municipios : S.geo.municipios;
    for (const m of candidatos) {
      if (x >= m.box[0] && x <= m.box[2] && y >= m.box[1] && y <= m.box[3] && ctx.isPointInPath(m.path, x, y)) return { uf: m.uf, mun: m, sx, sy };
    }
    if (S.uf) for (const m of S.geo.municipios) {     // clique fora da UF aberta: troca de UF
      if (m.uf !== S.uf && x >= m.box[0] && x <= m.box[2] && y >= m.box[1] && y <= m.box[3] && ctx.isPointInPath(m.path, x, y)) return { uf: m.uf, mun: m, sx, sy, outraUf: true };
    }
    return null;
  } finally { ctx.restore(); }
}

canvas.addEventListener('pointerdown', ev => {
  if (ev.button !== 0) return;
  const p = posicao(ev);
  S.toques.set(ev.pointerId, p);
  S.inter = { inicio: p, anterior: p, arrastando: false };
  if (S.toques.size === 2) S.inter.pinca = Math.hypot(...(() => { const [a, b] = [...S.toques.values()]; return [a[0] - b[0], a[1] - b[1]]; })());
  canvas.setPointerCapture(ev.pointerId);
});
canvas.addEventListener('pointermove', ev => {
  const p = posicao(ev), it = S.inter;
  if (S.toques.has(ev.pointerId)) {
    S.toques.set(ev.pointerId, p);
    if (S.toques.size === 2) {
      const [a, b] = [...S.toques.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (it.pinca) zoom(d / it.pinca, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], false);
      it.pinca = d; it.arrastando = true; return;
    }
    if (it.inicio && Math.hypot(p[0] - it.inicio[0], p[1] - it.inicio[1]) > ARRASTE_MIN) it.arrastando = true;
    if (it.arrastando) {
      cancelAnimationFrame(S.quadro);
      S.camera = { ...S.camera, x: S.camera.x + p[0] - it.anterior[0], y: S.camera.y + p[1] - it.anterior[1] };
      it.anterior = p; canvas.classList.add('arrastando');
      desenhar(); posicionarRotulos(); return;
    }
  }
  if (ev.pointerType === 'mouse') { S.hover = acertar(ev); desenhar(); mostrarDica(); }
});
canvas.addEventListener('pointerup', ev => {
  const arrastou = S.inter.arrastando;
  S.toques.delete(ev.pointerId);
  canvas.classList.remove('arrastando');
  if (!arrastou) {
    const a = acertar(ev);
    if (a) {
      if (!S.uf || a.outraUf) aplicarEstado({ uf: a.uf, municipio: null }, true);
      else aplicarEstado({ uf: a.uf, municipio: a.mun.id }, true);
    }
  }
  S.inter = S.toques.size ? { ...S.inter, arrastando: true, anterior: [...S.toques.values()][0] } : {};
});
canvas.addEventListener('pointercancel', () => { S.toques.clear(); S.inter = {}; });
canvas.addEventListener('pointerleave', () => { S.hover = null; desenhar(); mostrarDica(); });
canvas.addEventListener('wheel', ev => { ev.preventDefault(); zoom(Math.exp(-ev.deltaY * .0015), posicao(ev), false); }, { passive: false });

function subir() {
  if (S.municipio) aplicarEstado({ uf: S.uf, municipio: null }, true);
  else if (S.uf) aplicarEstado({ uf: null, municipio: null }, true);
}

/* ------------------------------------------------------------------ HTML: controles, legenda, dica, rótulos */
function segmentado(id, opcoes, valor, aoMudar) {
  const caixa = $(id); caixa.innerHTML = '';
  for (const [chave, rotulo] of Object.entries(opcoes)) {
    const b = document.createElement('button');
    b.textContent = rotulo; b.setAttribute('aria-pressed', String(chave === valor));
    b.onclick = () => aoMudar(chave);
    caixa.appendChild(b);
  }
}

function montarControles() {
  const caso = S.payload.modo === 'caso';
  $('unidades').hidden = caso;
  segmentado('unidades', UNIDADES, S.unidade, u => aplicarEstado({ unidade: u }, true));
  const metricas = caso ? { volume: METRICAS.volume, taxa: METRICAS.taxa } : METRICAS;
  segmentado('metricas', metricas, S.metrica, m => aplicarEstado({ metrica: m }, true));
  const linha = $('linha-tempo'), p = S.payload;
  linha.hidden = caso || p.meses.length < 2;
  const r = $('mes');
  r.min = Math.min(p.mes_inicial ?? 0, p.meses.length - 1); r.max = p.meses.length - 1; r.value = S.mes;
  const marcas = $('marcas'); marcas.innerHTML = '';
  for (let i = +r.min; i <= +r.max; i++) {
    const s = document.createElement('span'); s.textContent = MESES[+p.meses[i].slice(5, 7) - 1] || ''; marcas.appendChild(s);
  }
}

function atualizarUI() {
  if (!S.payload) return;
  const caso = S.payload.modo === 'caso';
  segmentado('unidades', UNIDADES, S.unidade, u => aplicarEstado({ unidade: u }, true));
  segmentado('metricas', caso ? { volume: METRICAS.volume, taxa: METRICAS.taxa } : METRICAS, S.metrica, m => aplicarEstado({ metrica: m }, true));
  $('mes').value = S.mes;
  $('mes-rotulo').textContent = fmtMes(S.payload.meses[S.mes]);

  const migalhas = $('migalhas'); migalhas.innerHTML = '';
  const passos = [['Brasil', () => aplicarEstado({ uf: null, municipio: null }, true)]];
  if (S.uf) passos.push([NOME_UF[S.uf] || S.uf, () => aplicarEstado({ uf: S.uf, municipio: null }, true)]);
  if (S.municipio) passos.push([S.municipio.nome, null]);
  passos.forEach(([rot, acao], i) => {
    if (i) { const sep = document.createElement('i'); sep.textContent = '›'; migalhas.appendChild(sep); }
    const b = document.createElement(acao && i < passos.length - 1 ? 'button' : 'b');
    b.textContent = rot; if (acao && i < passos.length - 1) b.onclick = acao;
    migalhas.appendChild(b);
  });
  $('voltar').hidden = !S.uf;

  const leg = $('legenda'); leg.innerHTML = '';
  const titulo = document.createElement('div'); titulo.className = 'legenda-titulo';
  const dm = dadosDoMes();
  titulo.textContent = `${METRICAS[S.metrica]} · ${dm.porMun ? 'municípios' : 'estados'}${caso ? '' : ' · ' + fmtMes(S.payload.meses[S.mes])}`;
  leg.appendChild(titulo);
  for (const f of faixasDaLegenda()) {
    const l = document.createElement('div'); l.className = 'legenda-linha';
    l.innerHTML = `<i style="background:${f.cor}"></i><span>${f.rotulo}</span><b>${fmtInt(f.n)}</b><em>${fmtPct(f.parcela)}</em>`;
    leg.appendChild(l);
  }
  const rod = document.createElement('div'); rod.className = 'legenda-rodape';
  rod.textContent = `${fmtPct(S.payload.pct_mapeado ?? 1)} dos acionamentos mapeados · ${S.payload.fonte || 'IBGE'}`;
  leg.appendChild(rod);
  posicionarRotulos();
}

function posicionarRotulos() {
  const caixa = $('rotulos');
  if (S.uf || !S.camera || !S.geo) { caixa.innerHTML = ''; return; }
  if (!caixa.childElementCount) {
    for (const e of Object.values(S.geo.ufs)) {
      const s = document.createElement('span'); s.dataset.uf = e.uf; s.textContent = e.uf; caixa.appendChild(s);
    }
  }
  const c = S.camera;
  for (const s of caixa.children) {
    const e = S.geo.ufs[s.dataset.uf];
    s.style.left = e.centro[0] * c.k + c.x + 'px'; s.style.top = e.centro[1] * c.k + c.y + 'px';
  }
}

function mostrarDica() {
  const dica = $('dica'), hv = S.hover;
  if (!hv || S.inter.arrastando) { dica.hidden = true; return; }
  const dm = dadosDoMes(), caso = S.payload.modo === 'caso';
  let html;
  if (dm.porMun || S.uf) {
    const r = dm.mun.get(hv.mun.id);
    const alertas = r && r.bits ? S.payload.alertas.filter(a => r.bits & a.bit).map(a => `<li>${a.rotulo}</li>`).join('') : '';
    html = `<strong>${hv.mun.nome} / ${hv.mun.uf}</strong><small>IBGE ${hv.mun.id} · ${fmtInt(hv.mun.populacao)} hab.</small>`
      + `<span>${caso ? 'Acionamentos do caso' : 'Acionamentos no mês'}: <b>${fmtInt(r?.v || 0)}</b></span>`
      + (!caso && r?.media ? `<span>Média histórica: ${fmtInt(r.media)} · desvio ${fmtDesvio(r.razao, r.media)}</span>` : '')
      + (S.metrica === 'taxa' && r ? `<span>Taxa: ${r.taxa.toLocaleString('pt-BR', { maximumFractionDigits: 2 })} /10 mil hab.</span>` : '')
      + (alertas ? `<ul>${alertas}</ul>` : '');
  } else {
    const e = dm.uf[hv.uf];
    html = `<strong>${NOME_UF[hv.uf] || hv.uf}</strong>`
      + `<span>Acionamentos no mês: <b>${fmtInt(e?.v || 0)}</b></span>`
      + (e?.media ? `<span>Média histórica: ${fmtInt(e.media)} · desvio ${fmtX(e.razao)}</span>` : '')
      + `<span>Municípios em alerta: <b>${fmtInt(e?.nAlerta || 0)}</b></span>`;
  }
  dica.innerHTML = html; dica.hidden = false;
  dica.style.left = Math.max(8, Math.min(S.tam.w - 250, hv.sx + 14)) + 'px';
  dica.style.top = Math.max(8, Math.min(S.tam.h - dica.offsetHeight - 8, hv.sy - 20)) + 'px';
}

/* ------------------------------------------------------------------ linha do tempo */
$('mes').addEventListener('input', ev => { S.mes = +ev.target.value; S.cache = null; desenhar(); atualizarUI(); mostrarDica(); });
$('mes').addEventListener('change', () => emitirEstado());
$('play').addEventListener('click', () => {
  if (S.play) { pararPlay(); return; }
  const r = $('mes');
  if (S.mes >= +r.max) { S.mes = +r.min; }
  $('play').setAttribute('aria-pressed', 'true'); $('play').textContent = '❚❚';
  S.play = setInterval(() => {
    if (S.mes >= +r.max) { pararPlay(); return; }
    S.mes++; S.cache = null; desenhar(); atualizarUI();
  }, PLAY_MS);
  S.cache = null; desenhar(); atualizarUI();
});
function pararPlay() {
  clearInterval(S.play); S.play = null;
  $('play').setAttribute('aria-pressed', 'false'); $('play').textContent = '▶';
  emitirEstado();
}

/* ------------------------------------------------------------------ busca "/" */
function abrirBusca() {
  $('busca').hidden = false; $('busca-campo').value = ''; preencherBusca(''); $('busca-campo').focus();
}
function fecharBusca() { $('busca').hidden = true; }
function preencherBusca(termo) {
  const lista = $('busca-lista'); lista.innerHTML = '';
  const t = semAcento(termo.trim());
  if (!t) return;
  const res = [];
  for (const [uf, nome] of Object.entries(NOME_UF)) if (uf === t || semAcento(nome).includes(t)) res.push({ uf, nome, tipo: 'Estado' });
  for (const m of S.geo.municipios) {
    if (semAcento(m.nome).includes(t)) res.push({ uf: m.uf, mun: m.id, nome: `${m.nome} / ${m.uf}`, tipo: 'Município', v: S.payload?.municipios[m.id]?.v[S.mes] || 0 });
    if (res.length > 60) break;
  }
  res.sort((a, b) => (a.tipo === 'Estado' ? -1 : 0) - (b.tipo === 'Estado' ? -1 : 0) || (b.v || 0) - (a.v || 0));
  for (const r of res.slice(0, 10)) {
    const b = document.createElement('button');
    b.innerHTML = `<span>${r.nome}</span><small>${r.tipo}${r.v ? ' · ' + fmtInt(r.v) + ' no mês' : ''}</small>`;
    b.onclick = () => { fecharBusca(); aplicarEstado({ uf: r.uf, municipio: r.mun || null }, true); };
    lista.appendChild(b);
  }
}
$('busca-campo').addEventListener('input', ev => preencherBusca(ev.target.value));
$('busca-campo').addEventListener('keydown', ev => {
  if (ev.key === 'Enter') $('busca-lista').querySelector('button')?.click();
  if (ev.key === 'Escape') { ev.stopPropagation(); fecharBusca(); }
});
$('busca').addEventListener('click', ev => { if (ev.target.id === 'busca') fecharBusca(); });

document.addEventListener('keydown', ev => {
  if (ev.target.tagName === 'INPUT' && ev.target.type !== 'range') return;
  if (ev.key === '/') { ev.preventDefault(); abrirBusca(); }
  else if (ev.key === 'Escape') { if (!$('busca').hidden) fecharBusca(); else subir(); }
  else if (ev.key === '+' || ev.key === '=') zoom(PASSO_ZOOM);
  else if (ev.key === '-') zoom(1 / PASSO_ZOOM);
});

/* ------------------------------------------------------------------ botões */
$('zoom-mais').onclick = () => zoom(PASSO_ZOOM);
$('zoom-menos').onclick = () => zoom(1 / PASSO_ZOOM);
$('centralizar').onclick = () => { irPara(false); };
$('voltar').onclick = subir;
$('abrir-busca').onclick = abrirBusca;
$('exportar').onclick = exportarPNG;

/** PNG com o mapa, título e legenda (tudo desenhado num canvas novo). */
function exportarPNG() {
  const dpr = canvas.width / S.tam.w, faixas = faixasDaLegenda();
  const out = document.createElement('canvas');
  out.width = canvas.width; out.height = canvas.height;
  const ctx = out.getContext('2d');
  ctx.fillStyle = C.FUNDO; ctx.fillRect(0, 0, out.width, out.height);
  ctx.drawImage(canvas, 0, 0);
  ctx.scale(dpr, dpr);
  const lugar = [S.municipio?.nome, S.uf && (NOME_UF[S.uf] || S.uf), 'Brasil'].filter(Boolean)[0];
  ctx.fillStyle = '#EDEDED'; ctx.font = '600 15px Segoe UI, sans-serif';
  ctx.fillText(`LCFO · Radar territorial — ${lugar}`, 16, 26);
  ctx.fillStyle = '#A1A1AA'; ctx.font = '12px Segoe UI, sans-serif';
  ctx.fillText(`${METRICAS[S.metrica]} · ${fmtMes(S.payload.meses[S.mes])}`, 16, 44);
  let y = S.tam.h - 18 - faixas.length * 18;
  for (const f of faixas) {
    ctx.fillStyle = f.cor; ctx.fillRect(16, y - 10, 12, 12);
    ctx.fillStyle = '#D4D4D8'; ctx.fillText(`${f.rotulo} — ${fmtInt(f.n)} (${fmtPct(f.parcela)})`, 34, y);
    y += 18;
  }
  ctx.fillStyle = '#71717A'; ctx.textAlign = 'right';
  ctx.fillText(S.payload.fonte || 'Fonte: IBGE', S.tam.w - 16, S.tam.h - 14);
  out.toBlob(blob => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `radar-${S.municipio?.id || S.uf || 'brasil'}-${S.payload.meses[S.mes]}.png`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
}

function mostrarErro(msg) { $('aviso').textContent = msg; $('aviso').hidden = false; }
window.addEventListener('error', ev => mostrarErro(`Erro no mapa: ${ev.message}`));
window.addEventListener('unhandledrejection', ev => mostrarErro(`Erro no mapa: ${ev.reason?.message || ev.reason}`));

/* ------------------------------------------------------------------ início */
new ResizeObserver(entradas => {
  const { width, height } = entradas[0].contentRect;
  if (!width || !height) return;
  S.tam = { w: width, h: height };
  if (S.geo && S.payload) { irPara(true); desenhar(); posicionarRotulos(); }
}).observe($('quadro'));

(async () => {
  try {
    const r = await fetch('data/brasil.topo.json');
    if (!r.ok) throw new Error(`malha não encontrada (HTTP ${r.status})`);
    S.geo = criarGeografia(await r.json());
  } catch (e) {
    mostrarErro(`O mapa não carregou: ${e.message}. Rode tools/gerar_malha.py.`);
    return;
  }
  parent.postMessage({ isStreamlitMessage: true, type: 'streamlit:componentReady', apiVersion: 1 }, '*');
  if (S.urlPendente) carregarPayload(S.urlPendente);
  // Página aberta direto (sem o app): ?payload=URL para testar o componente isolado.
  // Também aceita ?uf=SP&mun=3547809&metrica=volume&unidade=bolhas para abrir num estado específico.
  const q = new URLSearchParams(location.search);
  if (q.get('payload')) {
    await carregarPayload(q.get('payload'));
    aplicarEstado({ uf: q.get('uf'), municipio: q.get('mun'), metrica: q.get('metrica'), unidade: q.get('unidade') }, false);
    if (S.camera && S.alvo) { cancelAnimationFrame(S.quadro); S.camera = { ...S.alvo }; desenhar(); posicionarRotulos(); }
  }
})();

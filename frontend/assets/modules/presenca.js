// /assets/modules/presenca.js
// Página "Check-in Vistoriadores": acompanha check-in/check-out das vistorias,
// libera (ou recusa) check-in atrasado e abona presença. Regras em backend/presenca.py.

import { api } from '../api.js';
import { renderPageContent, showAlert, sanitizeHTML, showModal, hideModal } from '../ui.js';

const SITUACOES = {
    LIBERACAO_PENDENTE: { label: 'Aguardando liberação', cls: 'bg-yellow-900/50 text-yellow-300 border-yellow-700/50' },
    SEM_CHECKIN: { label: 'Sem check-in', cls: 'bg-red-900/50 text-red-300 border-red-700/50' },
    RECUSADA: { label: 'Atraso recusado', cls: 'bg-red-900/50 text-red-300 border-red-700/50' },
    AGUARDANDO_CHECKIN: { label: 'Aguardando check-in', cls: 'bg-blue-900/50 text-blue-300 border-blue-700/50' },
    EM_ANDAMENTO: { label: 'No local (sem check-out)', cls: 'bg-cyan-900/50 text-cyan-300 border-cyan-700/50' },
    CONCLUIDA: { label: 'Concluída', cls: 'bg-green-900/50 text-green-300 border-green-700/50' },
    ABONADA: { label: 'Abonada', cls: 'bg-purple-900/50 text-purple-300 border-purple-700/50' },
    NAO_EXIGIDA: { label: 'Não exigido', cls: 'bg-gray-700 text-gray-300 border-gray-600' },
};

const TZ = 'America/Sao_Paulo';
const hojeISO = () => new Date().toLocaleDateString('en-CA', { timeZone: TZ });

let estado = { inicio: null, fim: null, vistoriador: '', situacao: '', itens: [], pendentes: [] };

const fmtHora = (iso) => iso ? new Date(iso).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', timeZone: TZ }) : '—';
const fmtDataHora = (iso) => iso ? new Date(iso).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', timeZone: TZ }) : '—';
const fmtData = (d) => d ? new Date(`${d}T00:00:00`).toLocaleDateString('pt-BR') : '—';
const fmtBRL = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

function badge(situacao) {
    const s = SITUACOES[situacao] || { label: situacao, cls: 'bg-gray-700 text-gray-300 border-gray-600' };
    return `<span class="inline-block px-2 py-0.5 text-xs font-bold rounded border whitespace-nowrap ${s.cls}">${sanitizeHTML(s.label)}</span>`;
}

function linkMapa(lat, lng, precisao) {
    if (lat === null || lat === undefined || lng === null || lng === undefined) {
        return '<span class="text-xs text-orange-400" title="O celular não informou a localização">sem localização</span>';
    }
    const prec = precisao ? ` (±${Math.round(precisao)} m)` : '';
    return `<a href="https://www.google.com/maps?q=${lat},${lng}" target="_blank" rel="noopener" class="text-xs text-cyan-400 hover:underline">ver no mapa${prec}</a>`;
}

export async function initPresenca(container, AppState) {
    estado.inicio = estado.inicio || hojeISO();
    estado.fim = estado.fim || estado.inicio;

    renderPageContent(`
        <div id="presenca-pagina">
        <div class="flex flex-wrap justify-between items-center gap-4 mb-6">
            <div>
                <h1 class="text-3xl font-bold text-cyan-300">Check-in dos Vistoriadores</h1>
                <p class="text-sm text-gray-400 mt-1">Chegada e saída nas vistorias. A comissão só é paga com check-in e check-out válidos, exceto nas vistorias de entrada, em que são opcionais.</p>
            </div>
        </div>

        <div id="presenca-pendentes" class="mb-8"></div>

        <div class="bg-gray-800/50 rounded-xl neon-border p-5">
            <form id="presenca-filtros" class="flex flex-wrap items-end gap-3 mb-5">
                <div>
                    <label class="block text-xs text-gray-400 mb-1">De</label>
                    <input type="date" name="inicio" value="${estado.inicio}" class="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-gray-200">
                </div>
                <div>
                    <label class="block text-xs text-gray-400 mb-1">Até</label>
                    <input type="date" name="fim" value="${estado.fim}" class="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-gray-200">
                </div>
                <div>
                    <label class="block text-xs text-gray-400 mb-1">Vistoriador</label>
                    <select name="vistoriador" class="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-gray-200 min-w-[180px]">
                        <option value="">Todos</option>
                    </select>
                </div>
                <div>
                    <label class="block text-xs text-gray-400 mb-1">Situação</label>
                    <select name="situacao" class="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-gray-200">
                        <option value="">Todas</option>
                        ${Object.entries(SITUACOES).map(([id, s]) => `<option value="${id}" ${id === estado.situacao ? 'selected' : ''}>${s.label}</option>`).join('')}
                    </select>
                </div>
                <button type="submit" class="px-4 py-2 bg-cyan-600 hover:bg-cyan-500 rounded-lg font-bold">Filtrar</button>
            </form>
            <div id="presenca-resumo" class="flex flex-wrap gap-2 mb-4"></div>
            <div id="presenca-lista"><p class="text-center text-gray-400 p-8">Carregando...</p></div>
        </div>
        </div>
    `);

    carregarVistoriadores(AppState);
    document.getElementById('presenca-filtros').addEventListener('submit', (e) => {
        e.preventDefault();
        const f = new FormData(e.target);
        estado.inicio = f.get('inicio') || hojeISO();
        estado.fim = f.get('fim') || estado.inicio;
        estado.vistoriador = f.get('vistoriador');
        estado.situacao = f.get('situacao');
        carregarLista();
    });
    document.getElementById('presenca-pagina').addEventListener('click', handleClick);

    await Promise.all([carregarPendentes(), carregarLista()]);
}

async function carregarVistoriadores(AppState) {
    const select = document.querySelector('#presenca-filtros select[name="vistoriador"]');
    try {
        const lista = AppState?.vistoriadores || await api.getVistoriadores();
        if (AppState && !AppState.vistoriadores) AppState.vistoriadores = lista;
        select.insertAdjacentHTML('beforeend', lista
            .filter(v => !v.is_deleted)
            .map(v => `<option value="${v.id}" ${v.id === estado.vistoriador ? 'selected' : ''}>${sanitizeHTML(v.nome)}</option>`)
            .join(''));
    } catch (e) { /* filtro opcional */ }
}

async function carregarPendentes() {
    const box = document.getElementById('presenca-pendentes');
    if (!box) return;
    try {
        estado.pendentes = await api.getPresencas({ situacao: 'LIBERACAO_PENDENTE' });
    } catch (e) {
        box.innerHTML = `<p class="text-red-400 text-sm">Erro ao carregar liberações pendentes: ${sanitizeHTML(e.message)}</p>`;
        return;
    }
    if (!estado.pendentes.length) {
        box.innerHTML = '';
        return;
    }
    box.innerHTML = `
        <div class="bg-yellow-900/10 border border-yellow-700/40 rounded-xl p-5">
            <h2 class="text-lg font-bold text-yellow-300 mb-1">Check-in atrasado aguardando sua liberação (${estado.pendentes.length})</h2>
            <p class="text-xs text-gray-400 mb-4">Enquanto não for liberado, o vistoriador não consegue fazer o check-out e não recebe a vistoria.</p>
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
                ${estado.pendentes.map(cardPendente).join('')}
            </div>
        </div>`;
}

function cardPendente(i) {
    const p = i.presenca;
    return `
        <div class="bg-gray-800/70 rounded-lg p-4 border border-gray-700/60">
            <div class="flex justify-between gap-2 mb-2">
                <div>
                    <p class="font-bold text-white">${sanitizeHTML(i.vistoriador_nome)}</p>
                    <p class="text-xs text-gray-400">CT ${sanitizeHTML(i.cod_imovel || '—')} · ${sanitizeHTML(i.endereco || '')}</p>
                </div>
                <span class="text-xs text-gray-400 whitespace-nowrap">${fmtData(i.data)} · ${sanitizeHTML(i.horario)}</span>
            </div>
            <p class="text-sm text-gray-300">Check-in às <b>${fmtHora(p.checkin_em)}</b>
                <span class="text-yellow-300 font-bold">(${p.checkin_minutos_atraso} min de atraso)</span> · ${linkMapa(p.checkin_lat, p.checkin_lng, p.checkin_precisao)}</p>
            <p class="text-sm text-gray-400 mt-2 italic">“${sanitizeHTML(p.liberacao_justificativa || 'sem justificativa')}”</p>
            <div class="flex gap-2 mt-3 justify-end">
                <button data-acao="recusar" data-id="${i.agenda_id}" class="px-3 py-1.5 text-sm bg-red-700/70 hover:bg-red-600 rounded-lg font-bold">Recusar</button>
                <button data-acao="aprovar" data-id="${i.agenda_id}" class="px-3 py-1.5 text-sm bg-green-700 hover:bg-green-600 rounded-lg font-bold">Liberar</button>
            </div>
        </div>`;
}

async function carregarLista() {
    const lista = document.getElementById('presenca-lista');
    if (!lista) return;
    lista.style.opacity = '0.5';
    try {
        estado.itens = await api.getPresencas({
            data_inicio: estado.inicio,
            data_fim: estado.fim,
            vistoriador_id: estado.vistoriador,
            situacao: estado.situacao,
        });
        desenharLista();
    } catch (e) {
        lista.innerHTML = `<p class="text-center text-red-400 p-8">Erro ao carregar: ${sanitizeHTML(e.message)}</p>`;
    } finally {
        lista.style.opacity = '';
    }
}

function desenharLista() {
    const lista = document.getElementById('presenca-lista');
    const resumo = document.getElementById('presenca-resumo');
    const contagem = {};
    estado.itens.forEach(i => { contagem[i.presenca.situacao] = (contagem[i.presenca.situacao] || 0) + 1; });
    resumo.innerHTML = Object.keys(SITUACOES).filter(s => contagem[s])
        .map(s => `<span class="flex items-center gap-1">${badge(s)}<span class="text-sm text-gray-300 font-bold">${contagem[s]}</span></span>`)
        .join('');

    if (!estado.itens.length) {
        lista.innerHTML = '<p class="text-sm text-gray-400 p-4 text-center">Nenhuma vistoria no período.</p>';
        return;
    }
    const varioDias = estado.inicio !== estado.fim;
    lista.innerHTML = `
        <div class="overflow-x-auto">
            <table class="w-full text-sm text-left">
                <thead class="text-xs uppercase text-gray-400 border-b border-gray-700">
                    <tr>
                        <th class="py-2 pr-4">Horário</th>
                        <th class="py-2 pr-4">Vistoriador</th>
                        <th class="py-2 pr-4">Imóvel</th>
                        <th class="py-2 pr-4">Check-in</th>
                        <th class="py-2 pr-4">Check-out</th>
                        <th class="py-2 pr-4">Situação</th>
                        <th class="py-2 pr-4 text-right">Comissão</th>
                        <th class="py-2"></th>
                    </tr>
                </thead>
                <tbody>${estado.itens.map(i => linha(i, varioDias)).join('')}</tbody>
            </table>
        </div>`;
}

function linha(i, varioDias) {
    const p = i.presenca;
    const checkin = p.checkin_em
        ? `<p class="text-white">${fmtHora(p.checkin_em)}${p.checkin_atrasado ? ` <span class="text-yellow-300 text-xs">(+${p.checkin_minutos_atraso} min)</span>` : ''}</p>${linkMapa(p.checkin_lat, p.checkin_lng, p.checkin_precisao)}`
        : `<span class="text-gray-500 text-xs">até ${fmtHora(p.checkin_limite)}</span>`;
    const checkout = p.checkout_em
        ? `<p class="text-white">${fmtHora(p.checkout_em)}</p>${linkMapa(p.checkout_lat, p.checkout_lng, p.checkout_precisao)}`
        : '<span class="text-gray-500">—</span>';
    const obs = [
        p.liberacao_justificativa ? `Vistoriador: “${sanitizeHTML(p.liberacao_justificativa)}”` : '',
        p.liberacao_obs_adm ? `Gestão: “${sanitizeHTML(p.liberacao_obs_adm)}”` : '',
    ].filter(Boolean).join('<br>');

    let acao = '';
    if (p.situacao === 'LIBERACAO_PENDENTE') {
        acao = `<button data-acao="recusar" data-id="${i.agenda_id}" class="px-2 py-1 text-xs bg-red-700/70 hover:bg-red-600 rounded font-bold">Recusar</button>
                <button data-acao="aprovar" data-id="${i.agenda_id}" class="px-2 py-1 text-xs bg-green-700 hover:bg-green-600 rounded font-bold">Liberar</button>`;
    } else if (!p.comissao_liberada && p.situacao !== 'AGUARDANDO_CHECKIN') {
        acao = `<button data-acao="abonar" data-id="${i.agenda_id}" class="px-2 py-1 text-xs bg-purple-700/70 hover:bg-purple-600 rounded font-bold" title="Validar a presença manualmente e liberar a comissão">Abonar</button>`;
    }

    return `
        <tr class="border-b border-gray-700/50 align-top">
            <td class="py-2 pr-4 whitespace-nowrap">
                ${varioDias ? `<p class="text-xs text-gray-400">${fmtData(i.data)}</p>` : ''}
                <p class="font-mono text-white">${sanitizeHTML(i.horario)}</p>
                <p class="text-xs text-gray-500">${sanitizeHTML(i.tipo || '')}</p>
            </td>
            <td class="py-2 pr-4 text-white">${sanitizeHTML(i.vistoriador_nome)}</td>
            <td class="py-2 pr-4">
                <p class="text-white">CT ${sanitizeHTML(i.cod_imovel || '—')}</p>
                <p class="text-xs text-gray-400 max-w-[260px]">${sanitizeHTML(i.endereco || '')}</p>
                ${obs ? `<p class="text-xs text-gray-400 italic mt-1 max-w-[260px]">${obs}</p>` : ''}
            </td>
            <td class="py-2 pr-4 whitespace-nowrap">${checkin}</td>
            <td class="py-2 pr-4 whitespace-nowrap">${checkout}</td>
            <td class="py-2 pr-4">${badge(p.situacao)}${!p.exige_presenca && p.situacao !== 'NAO_EXIGIDA' ? `<p class="text-[10px] text-gray-500 mt-0.5">opcional ${p.obrigatoria_desde ? '(antes da exigência)' : '(vistoria de entrada)'}</p>` : ''}</td>
            <td class="py-2 pr-4 text-right whitespace-nowrap ${p.comissao_liberada ? 'text-green-300' : 'text-gray-500 line-through'}"
                title="${p.comissao_liberada ? 'Comissão liberada' : 'Retida até a presença ser válida'}">${fmtBRL(i.valor_vistoriador)}</td>
            <td class="py-2 text-right whitespace-nowrap space-x-1">${acao}</td>
        </tr>`;
}

function handleClick(e) {
    const btn = e.target.closest('button[data-acao]');
    if (!btn) return;
    const id = btn.dataset.id;
    const item = [...estado.pendentes, ...estado.itens].find(i => i.agenda_id === id);
    if (!item) return;
    if (btn.dataset.acao === 'aprovar') abrirModal(item, 'aprovar');
    if (btn.dataset.acao === 'recusar') abrirModal(item, 'recusar');
    if (btn.dataset.acao === 'abonar') abrirModal(item, 'abonar');
}

const TEXTOS_MODAL = {
    aprovar: {
        titulo: 'Liberar check-in atrasado',
        texto: 'O vistoriador poderá fazer o check-out e receberá a comissão desta vistoria.',
        campo: 'Observação (opcional)', obrigatorio: false, botao: 'Liberar', cor: 'bg-green-700 hover:bg-green-600',
    },
    recusar: {
        titulo: 'Recusar check-in atrasado',
        texto: 'O vistoriador não poderá fazer o check-out e a comissão desta vistoria fica retida, a não ser que o check-in seja opcional nela. Se ficar retida, você ainda pode abonar depois.',
        campo: 'Motivo da recusa', obrigatorio: true, botao: 'Recusar', cor: 'bg-red-700 hover:bg-red-600',
    },
    abonar: {
        titulo: 'Abonar presença',
        texto: 'Use quando o vistoriador esteve na vistoria mas não conseguiu fazer o check-in ou o check-out (celular sem bateria, sem sinal...). A comissão é liberada.',
        campo: 'Motivo do abono', obrigatorio: true, botao: 'Abonar', cor: 'bg-purple-700 hover:bg-purple-600',
    },
};

function abrirModal(item, acao) {
    const t = TEXTOS_MODAL[acao];
    showModal(`
        <h2 class="text-xl font-bold text-white mb-1">${t.titulo}</h2>
        <p class="text-sm text-gray-400 mb-4">${sanitizeHTML(item.vistoriador_nome)} · CT ${sanitizeHTML(item.cod_imovel || '—')} · ${fmtData(item.data)} às ${sanitizeHTML(item.horario)}</p>
        <p class="text-sm text-gray-300 mb-4">${t.texto}</p>
        <form id="form-presenca-acao">
            <label class="block text-sm text-gray-400 mb-1">${t.campo}</label>
            <textarea name="observacao" rows="3" maxlength="1000" ${t.obrigatorio ? 'required minlength="3"' : ''}
                class="w-full bg-gray-700 rounded p-2 border border-gray-600 focus:ring-2 focus:ring-cyan-500 text-gray-100"></textarea>
            <div class="flex justify-end gap-2 mt-4">
                <button type="button" id="btn-cancelar-presenca" class="px-4 py-2 bg-gray-600 hover:bg-gray-500 rounded-lg font-bold">Cancelar</button>
                <button type="submit" class="px-4 py-2 ${t.cor} rounded-lg font-bold">${t.botao}</button>
            </div>
        </form>
    `, 'max-w-lg');
    document.getElementById('btn-cancelar-presenca').onclick = hideModal;
    document.getElementById('form-presenca-acao').addEventListener('submit', async (e) => {
        e.preventDefault();
        const btn = e.target.querySelector('button[type="submit"]');
        btn.disabled = true;
        const observacao = new FormData(e.target).get('observacao').trim();
        try {
            if (acao === 'abonar') await api.abonarPresenca(item.agenda_id, observacao);
            else await api.decidirLiberacaoPresenca(item.agenda_id, acao === 'aprovar', observacao || null);
            hideModal();
            showAlert(acao === 'recusar' ? 'Check-in recusado.' : (acao === 'abonar' ? 'Presença abonada.' : 'Check-in liberado.'));
            window.dispatchEvent(new Event('presenca-atualizada'));
            await Promise.all([carregarPendentes(), carregarLista()]);
        } catch (err) {
            showAlert(err.message || 'Erro ao salvar.', 'error');
            btn.disabled = false;
        }
    });
}

const INVALID_LITERALS = new Set(['null', 'undefined']);

export const isValidWizardId = (value) => {
    if (value === null || value === undefined) return false;
    const str = String(value).trim();
    if (str === '') return false;
    if (INVALID_LITERALS.has(str.toLowerCase())) return false;
    return true;
};

export const normalizeWizardId = (value) => (isValidWizardId(value) ? String(value).trim() : null);

export const resolveWizardId = (hiddenValue, stateValue) => {
    const fromHidden = normalizeWizardId(hiddenValue);
    if (fromHidden !== null) return fromHidden;
    return normalizeWizardId(stateValue);
};

// Cliente devolvido pelo cadastro quando o e-mail já existe (409). Null se não for esse o caso.
export const extrairClienteExistente = (status, body) => {
    const cliente = body?.cliente_existente;
    if (status !== 409 || !isValidWizardId(cliente?.id)) return null;
    return { id: String(cliente.id), nome: cliente.nome || '' };
};

export const resolveWizardIds = ({ hiddenClienteId, hiddenImovelId, stateClienteId, stateImovelId }) => ({
    clienteId: resolveWizardId(hiddenClienteId, stateClienteId),
    imovelId: resolveWizardId(hiddenImovelId, stateImovelId)
});

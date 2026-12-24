# backend/schemas.py

from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import date, datetime
from enum import Enum

# =================================================================
# --- Enums para Validação de Dados ---
# =================================================================

class TipoVistoriaEnum(str, Enum):
    ENTRADA = "ENTRADA"
    SAIDA = "SAIDA"
    CONFERENCIA = "CONFERENCIA"
    AVERIGUACAO = "AVERIGUACAO"
    COMPLEMENTO_VISITA = "COMPLEMENTO_VISITA"

class MobiliadoEnum(str, Enum):
    sem_mobilia = "sem_mobilia"
    semi_mobiliado = "semi_mobiliado"
    mobiliado = "mobiliado"

# =================================================================
# --- Schemas Base e de Autenticação ---
# =================================================================

class Token(BaseModel):
    access_token: str
    token_type: str
    user_info: Dict[str, Any]

class TokenData(BaseModel):
    email: Optional[str] = None

class PasswordRecoveryRequest(BaseModel):
    email: EmailStr

class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6)

class UsuarioBase(BaseModel):
    nome: str
    email: EmailStr
    telefone1: Optional[str] = None
    telefone2: Optional[str] = None

class UsuarioCreate(UsuarioBase):
    tipo: str # 'vistoriador' ou 'admin'
    senha: str = Field(..., min_length=6)

class UsuarioDisplay(UsuarioBase):
    id: UUID
    tipo: str
    
    class Config:
        from_attributes = True

# =================================================================
# --- Schemas de Cliente ---
# =================================================================

class ClienteBase(BaseModel):
    nome: str
    email: EmailStr
    telefone1: Optional[str] = None
    telefone2: Optional[str] = None
    cpf: Optional[str] = None

class ClienteCreate(ClienteBase):
    saldo_devedor_total: float = 0.0

class ClienteDisplay(ClienteBase):
    # Na leitura não revalida o e-mail: um cadastro antigo com e-mail fora do
    # padrão derrubava a listagem inteira da imobiliária (erro 500).
    email: str
    id: UUID
    saldo_devedor_total: float = 0.0

    @field_validator("saldo_devedor_total", mode="before")
    @classmethod
    def _saldo_nulo_vira_zero(cls, v):
        return 0.0 if v is None else v

    class Config:
        from_attributes = True

# Edição de cliente pela imobiliária: somente dados de contato.
# cpf e saldo_devedor_total ficam de fora propositalmente (financeiro/sensível).
class ClienteUpdate(BaseModel):
    nome: str = Field(..., min_length=1)
    email: EmailStr
    telefone1: Optional[str] = None
    telefone2: Optional[str] = None

# =================================================================
# --- Schemas de Imobiliária e Grupos ---
# =================================================================

class ImobiliariaBase(BaseModel):
    nome: str
    valor_sem_mobilia: float = Field(..., ge=0)
    valor_semi_mobiliado: float = Field(..., ge=0)
    valor_mobiliado: float = Field(..., ge=0)

class ImobiliariaCreate(ImobiliariaBase):
    pass

class ImobiliariaUpdate(ImobiliariaBase):
    pass

class ImobiliariaDisplay(ImobiliariaBase):
    id: UUID
    class Config:
        from_attributes = True

class GrupoImobiliariaBase(BaseModel):
    nome: str
    email: EmailStr

class GrupoImobiliariaCreate(GrupoImobiliariaBase):
    senha: str = Field(..., min_length=6)

class GrupoImobiliariaUpdate(GrupoImobiliariaBase):
    senha: Optional[str] = Field(None, min_length=6)
    # None mantém a permissão atual do login principal
    acesso_financeiro: Optional[bool] = None
    acesso_vistorias: Optional[bool] = None

# Usuários adicionais de um grupo (cada um com seu login e permissões)
class UsuarioImobiliariaBase(BaseModel):
    nome: str = Field(..., min_length=1)
    email: EmailStr
    acesso_financeiro: bool = True
    acesso_vistorias: bool = True

class UsuarioImobiliariaCreate(UsuarioImobiliariaBase):
    senha: str = Field(..., min_length=6)

class UsuarioImobiliariaUpdate(UsuarioImobiliariaBase):
    senha: Optional[str] = Field(None, min_length=6)

class UsuarioImobiliariaDisplay(UsuarioImobiliariaBase):
    id: UUID
    class Config:
        from_attributes = True

class GrupoImobiliariaDisplay(GrupoImobiliariaBase):
    id: UUID
    acesso_financeiro: bool = True
    acesso_vistorias: bool = True
    imobiliarias: List[ImobiliariaDisplay] = []
    usuarios: List[UsuarioImobiliariaDisplay] = []
    class Config:
        from_attributes = True
        
class ImobiliariaDetail(ImobiliariaCreate):
    id: UUID
    grupo: Optional[GrupoImobiliariaBase] = None
    class Config:
        from_attributes = True

class ImobiliariaGrupoLink(BaseModel):
    grupo_id: Optional[UUID] = None

# =================================================================
# --- Schemas de Imóvel ---
# =================================================================

class ImovelBase(BaseModel):
    cod_imovel: str
    endereco: str
    cep: Optional[str] = None
    referencia: Optional[str] = None
    tamanho: float = Field(..., gt=0)
    mobiliado: MobiliadoEnum # Validação com Enum

class ImovelCreate(ImovelBase):
    cliente_id: UUID
    imobiliaria_id: UUID

class ImovelDisplay(ImovelBase):
    # Na leitura aceita o que está gravado: imóvel com tamanho 0 ou sem
    # mobília definida derrubava a listagem inteira da imobiliária (erro 500).
    tamanho: float
    mobiliado: Optional[str] = None
    id: UUID
    valor: float
    cliente: ClienteDisplay
    imobiliaria: ImobiliariaDisplay

    class Config:
        from_attributes = True

# =================================================================
# --- Schemas de Agenda e Horários ---
# =================================================================

class HorarioFixoCreate(BaseModel):
    vistoriador_id: UUID
    # O dia da semana deve ser uma string de "0" (Segunda) a "6" (Domingo).
    dia_semana: str
    horario: str

class HorarioFixoDisplay(BaseModel):
    id: UUID
    dia_semana: str
    horario: str
    vistoriador: UsuarioDisplay

    class Config:
        from_attributes = True

class HorarioAvulsoCreate(BaseModel):
    vistoriador_id: UUID
    data: date
    horario: str

class AgendaBase(BaseModel):
    data: date
    horario: str

class AgendaCreate(BaseModel):
    horario_id: UUID  # ID do horário selecionado na agenda
    imovel_id: UUID
    imobiliaria_id: UUID
    tipo: TipoVistoriaEnum # Validação com Enum
    observacao_vistoriador: Optional[str] = None
    force_single_slot: Optional[bool] = False
    solicitacao_id: Optional[UUID] = None
    nome_proprietario: Optional[str] = None

class AgendaUpdate(BaseModel):
    cod_imovel: Optional[str] = None
    endereco: Optional[str] = None
    cep: Optional[str] = None
    referencia: Optional[str] = None
    tamanho: Optional[float] = None
    mobiliado: Optional[MobiliadoEnum] = None
    tipo_vistoria: Optional[TipoVistoriaEnum] = None
    valor_final_vistoria: Optional[float] = None
    valor_vistoriador: Optional[float] = None
    observacao_privada: Optional[str] = None
    observacao_vistoriador: Optional[str] = None
    nome_proprietario: Optional[str] = None

class AgendaObservacaoUpdate(BaseModel):
    observacao_privada: str

class AgendaImprodutiva(BaseModel):
    motivo: str
    valor_cobranca: float = Field(..., ge=0)

class AgendaReagendar(BaseModel):
    target_agenda_id: UUID

class AgendaFecharHorario(BaseModel):
    fechar: bool # se for true, fecha o horário, se for false, reabre
    motivo: str

# Schema de exibição para Administradores (contém todos os campos)
class AgendaDisplay(AgendaBase):
    id: UUID
    disponivel: bool
    tipo: Optional[str] = None
    observacao_privada: Optional[str] = None
    observacao_vistoriador: Optional[str] = None
    valor_final_vistoria: Optional[float] = 0
    valor_vistoriador: Optional[float] = 0
    nome_proprietario: Optional[str] = None
    vistoriador: UsuarioDisplay | None
    imovel: Optional[ImovelDisplay] = None

    class Config:
        from_attributes = True

# NOVO: Schema específico para a visão do Vistoriador (sem o campo privado)
class PresencaInfo(BaseModel):
    """Situação do check-in/check-out de uma vistoria (ver backend/presenca.py)."""
    situacao: str
    exige_presenca: bool  # False: check-in opcional (vistoria de entrada ou anterior à exigência)
    obrigatoria_desde: Optional[str] = None  # None em vistoria de entrada: nunca é obrigatória
    comissao_liberada: bool
    tolerancia_minutos: int
    checkin_liberado_em: Optional[str] = None
    checkin_limite: Optional[str] = None
    checkin_em: Optional[str] = None
    checkin_lat: Optional[float] = None
    checkin_lng: Optional[float] = None
    checkin_precisao: Optional[float] = None
    checkin_atrasado: bool = False
    checkin_minutos_atraso: int = 0
    checkout_em: Optional[str] = None
    checkout_lat: Optional[float] = None
    checkout_lng: Optional[float] = None
    checkout_precisao: Optional[float] = None
    liberacao_status: Optional[str] = None
    liberacao_justificativa: Optional[str] = None
    liberacao_obs_adm: Optional[str] = None
    liberacao_decidida_em: Optional[str] = None

class LocalizacaoPresenca(BaseModel):
    """Localização enviada pelo navegador; todos opcionais (GPS pode falhar)."""
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lng: Optional[float] = Field(None, ge=-180, le=180)
    precisao: Optional[float] = Field(None, ge=0)

class CheckinRequest(LocalizacaoPresenca):
    justificativa: Optional[str] = Field(None, max_length=1000)

class CheckoutRequest(LocalizacaoPresenca):
    pass

class LiberacaoPresencaDecisao(BaseModel):
    aprovar: bool
    observacao: Optional[str] = Field(None, max_length=1000)

class AbonoPresencaRequest(BaseModel):
    observacao: str = Field(..., min_length=3, max_length=1000)

class PresencaAdminItem(BaseModel):
    agenda_id: UUID
    data: date
    horario: str
    tipo: Optional[str] = None
    vistoriador_id: UUID
    vistoriador_nome: str
    cod_imovel: Optional[str] = None
    endereco: Optional[str] = None
    imobiliaria_nome: Optional[str] = None
    valor_vistoriador: float = 0
    presenca: PresencaInfo

class PresencaImobiliariaDisplay(BaseModel):
    """O que a imobiliária vê do check-in/check-out: só horários e localizações.
    Motivo de atraso, decisão da gestão e comissão são internos."""
    checkin_em: Optional[datetime] = None
    checkin_lat: Optional[float] = None
    checkin_lng: Optional[float] = None
    checkin_precisao: Optional[float] = None
    checkout_em: Optional[datetime] = None
    checkout_lat: Optional[float] = None
    checkout_lng: Optional[float] = None
    checkout_precisao: Optional[float] = None

    class Config:
        from_attributes = True

class AgendaImobiliariaDisplay(AgendaBase):
    """Agenda vista pela imobiliária. Não herda de AgendaDisplay de propósito:
    observacao_privada (nota interna da gestão) e valor_vistoriador (quanto o
    vistoriador recebe) não podem sair para a imobiliária."""
    id: UUID
    disponivel: bool
    tipo: Optional[str] = None
    observacao_vistoriador: Optional[str] = None
    valor_final_vistoria: Optional[float] = 0
    nome_proprietario: Optional[str] = None
    vistoriador: UsuarioDisplay | None
    imovel: Optional[ImovelDisplay] = None
    presenca: Optional[PresencaImobiliariaDisplay] = None  # relação Agenda.presenca

    class Config:
        from_attributes = True

class AgendaVistoriadorDisplay(AgendaBase):
    id: UUID
    disponivel: bool
    tipo: Optional[str] = None
    observacao_vistoriador: Optional[str] = None
    valor_final_vistoria: Optional[float] = 0
    valor_vistoriador: Optional[float] = 0
    nome_proprietario: Optional[str] = None
    vistoriador: UsuarioDisplay | None
    imovel: Optional[ImovelDisplay] = None
    presenca_info: Optional[PresencaInfo] = None  # preenchido pela rota (não é coluna)

    class Config:
        from_attributes = True

class VistoriaImprodutivaCreate(BaseModel):
    agenda_id_original: UUID
    cliente_id: UUID
    imovel_id: Optional[UUID] = None
    imobiliaria_id: Optional[UUID] = None
    data_vistoria_original: date
    horario_vistoria_original: str
    motivo_improdutividade: str
    valor_cobranca: float

# =================================================================
# --- Schemas de Link de Agendamento (Self-Service) ---
# =================================================================

class SlotPublico(BaseModel):
    agenda_id: UUID
    data: date
    horario: str
    vistoriador_nome: str # Apenas primeiro nome para não expor muito
    
class SlotsResponse(BaseModel):
    slots_por_dia: Dict[str, List[SlotPublico]]
    necessita_horario_duplo: bool

class DocumentoSolicitacaoDisplay(BaseModel):
    id: UUID
    file_path: str
    link: Optional[str] = None # Usado para retornar a URL assinada do Supabase

    class Config:
        from_attributes = True

# Payload para gerar a solicitação via JSON (Usado se for criar sem arquivos, como fallback)
class SolicitacaoLinkCreate(BaseModel):
    imovel_id: UUID
    cliente_id: UUID
    tipo_vistoria: TipoVistoriaEnum
    # Lista de IDs permitidos. Se vazio ou None, todos os vistoriadores são considerados.
    vistoriadores_ids: Optional[List[UUID]] = None
    origem: str = "LINK_CLIENTE"
    observacao: Optional[str] = None
    nome_proprietario: Optional[str] = None
    
# Payload para editar uma solicitação existente (status PENDENTE)
class SolicitacaoUpdate(BaseModel):
    tipo_vistoria: Optional[TipoVistoriaEnum] = None
    observacao: Optional[str] = None
    vistoriadores_ids: Optional[List[UUID]] = None

# Resposta ao gerar o link/solicitação
class SolicitacaoLinkResponse(BaseModel):
    solicitacao_id: UUID
    token: Optional[str] = None
    link_completo: Optional[str] = None # URL montada para facilitar
    expires_at: Optional[datetime] = None
    status: str
    nome_proprietario: Optional[str] = None

# Schema de Listagem para o Admin (com dados populados)
class SolicitacaoAgendamentoDisplay(BaseModel):
    id: UUID
    token: Optional[str] = None
    origem: str
    status: str
    tipo_vistoria: str
    observacao: Optional[str] = None
    nome_proprietario: Optional[str] = None
    created_at: datetime
    expires_at: Optional[datetime] = None

    cliente: ClienteDisplay
    imovel: ImovelDisplay
    imobiliaria: ImobiliariaDisplay
    anexos: List[DocumentoSolicitacaoDisplay] = []

    class Config:
        from_attributes = True

# O que o cliente vê ao abrir o link (Header da página bonita)
class PublicAgendamentoInfo(BaseModel):
    cliente_nome: str
    imovel_cod: str

    # Payload para o cliente confirmar o agendamento
class ConfirmacaoAgendamento(BaseModel):
    # O cliente escolhe um slot (Agenda ID) que estava livre
    agenda_id: UUID

# =================================================================
# --- Schemas de Relatórios e Dashboards ---
# =================================================================

class AdminDashboardStats(BaseModel):
    total_vistoriadores: int
    total_imobiliarias: int
    total_clientes: int
    vistorias_mes_atual: int
    improdutivas_mes_atual: int

class AdminDashboardFinancialStats(BaseModel):
    faturamento_mes_atual: float
    faturamento_mes_anterior_comparativo: float
    comissoes_a_pagar_mes_atual: float
    lucro_mes_atual: float
    crescimento_percentual: float

class VistoriasChartItem(BaseModel):
    mes_ano: str
    total: int

class VistoriadorDetalhesItem(BaseModel):
    mes_ano: str
    total_vistorias: int
    total_comissao: float

class VistoriadorDetalhes(BaseModel):
    media_vistorias_mensal: float
    media_comissao_mensal: float
    historico_mensal: List[VistoriadorDetalhesItem]

class VistoriaAgendadaRelatorio(BaseModel):
    id: UUID
    data: date
    horario: str
    tipo: str
    cod_imovel: str
    endereco: str
    tamanho: float
    mobiliado: str
    valor: float
    class Config: from_attributes = True

class VistoriaImprodutivaRelatorio(BaseModel):
    id: UUID
    data_vistoria_original: date
    cod_imovel: str
    motivo_improdutividade: str
    valor_cobranca: float
    class Config: from_attributes = True

class RelatorioMensal(BaseModel):
    mes_ano: str
    imobiliaria_nome: str
    total_vistorias: int
    total_improdutivas: int
    valor_vistorias: float
    valor_improdutivas: float
    valor_total: float
    vistorias_agendadas: List[VistoriaAgendadaRelatorio]
    vistorias_improdutivas: List[VistoriaImprodutivaRelatorio]

class StatsItem(BaseModel):
    total: int
    change: float

class DashboardStatsImobiliaria(BaseModel):
    vistorias_30d: StatsItem
    improdutivas_30d: StatsItem
    vistorias_mes_atual: int
    improdutivas_mes_atual: int
    projecao_proximo_mes: int
    monthly_breakdown: Dict[str, int]

class RelatorioVistoriaItem(BaseModel):
    data: date
    cod_imovel: str
    endereco: str
    tamanho: float
    tipo_mobilia: str
    tipo_vistoria: str
    valor: float
    comissao_vistoriador: float
    observacao_privada: Optional[str] = None
    observacao_vistoriador: Optional[str] = None
    # Check-in/check-out: comissao_vistoriador fica 0 enquanto a presença não for válida
    presenca_situacao: Optional[str] = None
    comissao_retida: float = 0

class RelatorioImprodutivaItem(BaseModel):
    data_vistoria_original: date
    cod_imovel: str
    motivo_improdutividade: str
    valor_cobrado: float
    comissao_vistoriador: float

class RelatorioImobiliaria(BaseModel):
    imobiliaria_nome: str
    periodo: str
    vistorias: List[RelatorioVistoriaItem]
    improdutivas: List[RelatorioImprodutivaItem]
    total_vistorias: float
    total_improdutivas: float
    total_geral: float

class RelatorioVistoriador(BaseModel):
    vistoriador_nome: str
    periodo: str
    vistorias_por_imobiliaria: Dict[str, List[RelatorioVistoriaItem]]
    improdutivas: List[RelatorioImprodutivaItem]
    total_comissao_vistorias: float
    total_comissao_improdutivas: float
    total_geral_comissao: float
    total_comissao_retida: float = 0  # vistorias sem check-in/check-out válido
    
class RelatorioGeralItem(BaseModel):
    imobiliaria_nome: str
    total_vistorias: int
    total_improdutivas: int
    valor_total_vistorias: float
    valor_total_improdutivas: float

class RelatorioGeral(BaseModel):
    periodo: str
    data: List[RelatorioGeralItem]
    total_geral_vistorias: int
    total_geral_improdutivas: int
    valor_final_vistorias: float
    valor_final_improdutivas: float
    faturamento_total: float

# =================================================================
# --- Schemas de Suporte e TI ---
# =================================================================

class ChamadoCreate(BaseModel):
    titulo: str = Field(..., min_length=5, max_length=100)
    descricao: str = Field(..., min_length=10)
    categoria: str
    prioridade: str

class FeedbackCreate(BaseModel):
    app_version: str
    nota: int = Field(..., ge=1, le=5)
    comentario: Optional[str] = None

class LoginAjudaCreate(BaseModel):
    email: EmailStr
    descricao: str = Field(..., min_length=10)

class AppVersionInfo(BaseModel):
    version_tag: str

class FeedbackCheck(BaseModel):
    has_submitted: bool

class DashboardStats(BaseModel):
    total_users: int
    total_clients: int
    total_imobiliarias: int
    total_imoveis: int
    open_tickets: int

class FeedbackChartItem(BaseModel):
    version: str
    avg_rating: float

class AdminUserDisplay(BaseModel):
    id: UUID
    nome: str
    email: EmailStr
    tipo: str
    table: str
    class Config: 
        from_attributes = True

class AdminUserCreate(BaseModel):
    nome: str
    email: EmailStr
    tipo: str
    senha: Optional[str] = None

class AdminUserUpdate(BaseModel):
    nome: str
    email: EmailStr
    tipo: str
    senha: Optional[str] = None

class ChamadoAdminDisplay(BaseModel):
    id: UUID
    titulo: str
    status: str
    prioridade: str
    categoria: str
    nome_usuario: str
    data_abertura: datetime
    descricao: Optional[str] = None
    comentario_conclusao: Optional[str] = None
    class Config: 
        from_attributes = True


class ChamadoResolve(BaseModel):
    comentario_conclusao: str = Field(..., min_length=5)

class FeedbackAdminDisplay(BaseModel):
    app_version: str
    nota: int
    comentario: Optional[str]
    data_envio: datetime
    nome_usuario: str

    class Config:
        from_attributes = True

class ImprodutivaDisplay(BaseModel):
    id: UUID
    data_vistoria: str
    horario: str
    cod_imovel: str
    cliente: str
    motivo: Optional[str]

    class Config:
        from_attributes = True

class AppVersionUpdate(BaseModel):
    new_version: str

class DeletedRecordInfo(BaseModel):
    id: UUID
    nome_info: str
    data_delecao: str
    tabela: str

    class Config:
        from_attributes = True
    
class CleanupPreviewResponse(BaseModel):
    counts: Dict[str, int]
    total: int

# =================================================================
# --- Schemas de Configurações ---
# =================================================================

class ConfiguracaoUpdate(BaseModel):
    percentual_comissao_improdutiva: Optional[float] = Field(None, ge=0)
    tolerancia_checkin_minutos: Optional[int] = Field(None, ge=0, le=240)
    presenca_obrigatoria_desde: Optional[date] = None

class ConfiguracaoDisplay(BaseModel):
    percentual_comissao_improdutiva: float
    tolerancia_checkin_minutos: Optional[int] = 15
    presenca_obrigatoria_desde: Optional[date] = None

    class Config:
        from_attributes = True


class LaudoStatus(BaseModel):
    laudo_id: str
    aprovado: bool
    obs: Optional[str] = None

    class Config:
        from_attributes = True



class VistoriaImprodutivaUpdate(BaseModel):
    valor_cobranca: Optional[float] = None
    motivo_improdutividade: Optional[str] = None
    valor_para_vistoriador: Optional[float] = None

class VistoriaImprodutivaDetalhes(BaseModel):
    id: UUID
    data_vistoria_original: date
    cod_imovel: Optional[str]
    endereco: Optional[str]
    imobiliaria_nome: Optional[str]
    motivo_improdutividade: Optional[str]
    valor_cobranca: float
    valor_para_vistoriador: float
    
    class Config:
        from_attributes = True

class ReverterImprodutiva(BaseModel):
    tipo_vistoria: TipoVistoriaEnum
    observacao: Optional[str] = None

class SolicitacaoAgendamentoDisplay(BaseModel):
    id: UUID
    token: Optional[str] = None
    origem: str
    status: str
    tipo_vistoria: str
    observacao: Optional[str] = None
    nome_proprietario: Optional[str] = None
    created_at: datetime
    expires_at: Optional[datetime] = None
    agenda_id: Optional[UUID] = None

    cliente: ClienteDisplay
    imovel: ImovelDisplay
    imobiliaria: ImobiliariaDisplay
    anexos: List[DocumentoSolicitacaoDisplay] = []

    class Config:
        from_attributes = True

class PaginatedSolicitacoesResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: List[SolicitacaoAgendamentoDisplay]

# =================================================================
# --- Inteligência Artificial / Laudo de Não Conformidades ---
# =================================================================

class ProviderIAEnum(str, Enum):
    OLLAMA_CLOUD = "ollama_cloud"
    OPENROUTER = "openrouter"

class CategoriaNCEnum(str, Enum):
    HIDRAULICA = "HIDRAULICA"
    ELETRICA = "ELETRICA"
    ESQUADRIAS = "ESQUADRIAS"
    GAS = "GAS"
    SEGURANCA_ESTRUTURA = "SEGURANCA_ESTRUTURA"
    EQUIPAMENTOS = "EQUIPAMENTOS"
    OUTROS = "OUTROS"

class GravidadeNCEnum(str, Enum):
    CRITICA = "CRITICA"
    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAIXA = "BAIXA"

class TipoItemNCEnum(str, Enum):
    NAO_CONFORMIDADE = "NAO_CONFORMIDADE"
    NAO_VERIFICADO = "NAO_VERIFICADO"

class ConfiguracaoIAUpdate(BaseModel):
    provider: ProviderIAEnum
    modelo: str = Field(..., min_length=1, max_length=200)
    habilitado: bool = True

class TesteIARequest(BaseModel):
    provider: Optional[ProviderIAEnum] = None
    modelo: Optional[str] = Field(None, max_length=200)

class ItemNaoConformidadeCreate(BaseModel):
    tipo: TipoItemNCEnum = TipoItemNCEnum.NAO_CONFORMIDADE
    ambiente: str = Field(..., min_length=1, max_length=200)
    item: str = Field(..., min_length=1, max_length=200)
    descricao: str = Field(..., min_length=1, max_length=1000)
    categoria: CategoriaNCEnum = CategoriaNCEnum.OUTROS
    gravidade: GravidadeNCEnum = GravidadeNCEnum.MEDIA

class ItemNaoConformidadeUpdate(BaseModel):
    tipo: Optional[TipoItemNCEnum] = None
    ambiente: Optional[str] = Field(None, min_length=1, max_length=200)
    item: Optional[str] = Field(None, min_length=1, max_length=200)
    descricao: Optional[str] = Field(None, min_length=1, max_length=1000)
    categoria: Optional[CategoriaNCEnum] = None
    gravidade: Optional[GravidadeNCEnum] = None

# backend/models.py

from sqlalchemy import (Boolean, Column, ForeignKey, String, DateTime,
                        Date, Numeric, Text, Integer, Float)
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP, TEXT, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func, true
import uuid
from datetime import date

# Importo a Base que declarei no config.py
from .config import Base

# --- Modelo para a tabela de Grupos de Imobiliárias ---
class GrupoImobiliaria(Base):
    __tablename__ = "grupos_imobiliarias"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nome = Column(String, unique=True, nullable=False, index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    senha = Column(String, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False)
    # Permissões do login principal do grupo (migrations/0002_usuarios_imobiliaria.sql)
    acesso_financeiro = Column(Boolean, default=True, server_default=true(), nullable=False)
    acesso_vistorias = Column(Boolean, default=True, server_default=true(), nullable=False)

    imobiliarias = relationship("Imobiliaria", back_populates="grupo")
    usuarios = relationship("UsuarioImobiliaria", back_populates="grupo", cascade="all, delete-orphan", order_by="UsuarioImobiliaria.nome")

    # Usuário adicional logado na requisição atual (None = login principal do grupo).
    # Atributo transitório, preenchido por auth.get_current_user; não é coluna.
    usuario_logado = None

    @property
    def permissoes(self):
        """Permissões de quem está logado: o próprio grupo ou o usuário adicional."""
        origem = self.usuario_logado or self
        return {
            "financeiro": bool(origem.acesso_financeiro),
            "vistorias": bool(origem.acesso_vistorias),
        }

# --- Usuários adicionais de um grupo de imobiliárias ---
class UsuarioImobiliaria(Base):
    __tablename__ = "usuarios_imobiliaria"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    grupo_id = Column(UUID(as_uuid=True), ForeignKey("grupos_imobiliarias.id", ondelete="CASCADE"), nullable=False, index=True)
    nome = Column(TEXT, nullable=False)
    email = Column(TEXT, unique=True, nullable=False, index=True)
    senha = Column(TEXT, nullable=False)
    acesso_financeiro = Column(Boolean, default=True, server_default=true(), nullable=False)
    acesso_vistorias = Column(Boolean, default=True, server_default=true(), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())

    grupo = relationship("GrupoImobiliaria", back_populates="usuarios")

# --- Modelo para a tabela de Usuários de TI (Gestores) ---
class UsuarioTI(Base):
    __tablename__ = "usuarios_ti"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nome = Column(TEXT, nullable=False)
    email = Column(TEXT, unique=True, nullable=False, index=True)
    senha = Column(TEXT, nullable=False)
    nivel_acesso = Column(TEXT, nullable=False, default='gestor')
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())

# --- Modelo para a tabela de Usuários (Vistoriadores/ADM do App) ---
class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nome = Column(TEXT, nullable=False)
    email = Column(TEXT, unique=True, nullable=False, index=True)
    telefone1 = Column(TEXT, nullable=True)
    telefone2 = Column(TEXT, nullable=True)
    tipo = Column(TEXT, nullable=False, index=True) # 'vistoriador' ou 'admin'
    senha = Column(TEXT, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)
    preco_unico = Column(Boolean, default= False)

    # Relacionamentos
    vistorias = relationship("Agenda", back_populates="vistoriador")
    chamados = relationship("Chamado", back_populates="usuario")
    feedbacks = relationship("Feedback", back_populates="usuario")
    horarios_fixos = relationship("HorarioFixo", back_populates="vistoriador", cascade="all, delete-orphan")
    laudos = relationship("Laudo", back_populates="vistoriador", cascade="all, delete-orphan")

# --- Modelo para a tabela de Clientes ---
class Cliente(Base):
    __tablename__ = "clientes"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nome = Column(TEXT, nullable=False, index=True)
    email = Column(TEXT, nullable=False, index=True)
    telefone1 = Column(TEXT, nullable=True)
    telefone2 = Column(TEXT, nullable=True)
    cpf = Column(TEXT, nullable=True)
    saldo_devedor_total = Column(Numeric(10, 2), default=0.0)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)

    # Relacionamentos
    imoveis = relationship("Imovel", back_populates="cliente")
    vistorias_improdutivas = relationship("VistoriaImprodutiva", back_populates="cliente")
    # Novo relacionamento com solicitações
    solicitacoes_agendamento = relationship("SolicitacaoAgendamento", back_populates="cliente")

# --- Modelo para a tabela de Imobiliárias ---
class Imobiliaria(Base):
    __tablename__ = "imobiliarias"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    grupo_id = Column(UUID(as_uuid=True), ForeignKey("grupos_imobiliarias.id"), nullable=True)
    nome = Column(TEXT, unique=True, nullable=False, index=True)
    valor_sem_mobilia = Column(Numeric(10, 2), nullable=False, default=0.0)
    valor_semi_mobiliado = Column(Numeric(10, 2), nullable=False, default=0.0)
    valor_mobiliado = Column(Numeric(10, 2), nullable=False, default=0.0)
    valor_minimo = Column(Numeric(10, 2))
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)
    
    # Relacionamentos
    imoveis = relationship("Imovel", back_populates="imobiliaria")
    grupo = relationship("GrupoImobiliaria", back_populates="imobiliarias")
    laudos = relationship("Laudo", back_populates="imobiliaria", cascade="all, delete-orphan")

# --- Modelo para a tabela de Imóveis ---
class Imovel(Base):
    __tablename__ = "imoveis"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cod_imovel = Column(TEXT, nullable=False, index=True)
    cliente_id = Column(UUID(as_uuid=True), ForeignKey("clientes.id"), nullable=False)
    imobiliaria_id = Column(UUID(as_uuid=True), ForeignKey("imobiliarias.id", ondelete="RESTRICT"), nullable=False)
    endereco = Column(Text, nullable=False)
    cep = Column(TEXT, nullable=True)
    referencia = Column(Text, nullable=True)
    tamanho = Column(Numeric(10, 2), nullable=False, default=0.0)
    mobiliado = Column(TEXT, nullable=True) 
    valor = Column(Numeric(10, 2), nullable=False, default=0.0)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)
    
    # Relacionamentos
    cliente = relationship("Cliente", back_populates="imoveis")
    imobiliaria = relationship("Imobiliaria", back_populates="imoveis")
    agendamentos = relationship("Agenda", back_populates="imovel")
    laudos = relationship("Laudo", back_populates="imovel", cascade="all, delete-orphan")

# --- Modelo para a tabela da Agenda ---
class Agenda(Base):
    __tablename__ = "agenda"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    imovel_id = Column(UUID(as_uuid=True), ForeignKey("imoveis.id", ondelete="SET NULL"), nullable=True)
    vistoriador_id = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True)
    data = Column(Date, nullable=False, index=True)
    horario = Column(TEXT, nullable=False)
    disponivel = Column(Boolean, default=True)
    tipo = Column(TEXT, nullable=True, index=True)
    observacao_privada = Column(Text, nullable=True)
    observacao_vistoriador = Column(Text, nullable=True)
    valor_final_vistoria = Column(Numeric(10, 2), nullable=True)
    valor_vistoriador = Column(Numeric(10, 2), nullable=True)
    nome_proprietario = Column(TEXT, nullable=True) # Preenchido automaticamente a partir da solicitação
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False, index=True)

    # Relacionamentos
    imovel = relationship("Imovel", back_populates="agendamentos")
    vistoriador = relationship("Usuario", back_populates="vistorias")
    horario_fechado = relationship("HorarioFechado", back_populates="agenda_entry", uselist=False, cascade="all, delete-orphan")
    documentos = relationship("DocumentoAgenda", back_populates="agenda", cascade="all, delete-orphan")
    comentarios = relationship("ComentarioVistoria", back_populates="agenda", cascade="all, delete-orphan")
    laudos = relationship("Laudo", back_populates="agenda", cascade="all, delete-orphan")
    presenca = relationship("PresencaVistoria", back_populates="agenda", uselist=False, cascade="all, delete-orphan")
    
    # Novo relacionamento reverso para saber de onde veio o agendamento
    solicitacao_origem = relationship("SolicitacaoAgendamento", back_populates="agenda_resultante", uselist=False)

class SolicitacaoAgendamento(Base):
    __tablename__ = "solicitacoes_agendamento"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    token = Column(String, unique=True, index=True, nullable=True) # Alterado para nullable=True
    
    # Dados vinculados
    imovel_id = Column(UUID(as_uuid=True), ForeignKey("imoveis.id"), nullable=False)
    cliente_id = Column(UUID(as_uuid=True), ForeignKey("clientes.id"), nullable=False)
    imobiliaria_id = Column(UUID(as_uuid=True), ForeignKey("imobiliarias.id"), nullable=False)
    
    # Configuração do Agendamento
    tipo_vistoria = Column(String, nullable=False) # ENTRADA, SAIDA, etc.
    vistoriadores_permitidos = Column(JSON, nullable=True) # Lista de IDs [uuid1, uuid2] ou NULL para todos
    origem = Column(String, nullable=False, default="LINK_CLIENTE") # Novo campo (LINK_CLIENTE ou DIRETO_IMOBILIARIA)
    observacao = Column(Text, nullable=True) # Novo campo
    nome_proprietario = Column(TEXT, nullable=True) # Nome do proprietário (para vistoria de entrada)
    
    # Controle de Estado
    status = Column(String, default="PENDENTE_CLIENTE", nullable=False) # PENDENTE_CLIENTE, PENDENTE_ADMIN, AGENDADO, EXPIRADO, CANCELADO
    expires_at = Column(DateTime, nullable=True) # Data limite para usar o link
    
    # Resultado (quando o cliente agendar, preenchemos aqui)
    agenda_id = Column(UUID(as_uuid=True), ForeignKey("agenda.id"), nullable=True)
    
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    
    # Relacionamentos
    imovel = relationship("Imovel")
    cliente = relationship("Cliente", back_populates="solicitacoes_agendamento")
    imobiliaria = relationship("Imobiliaria")
    agenda_resultante = relationship("Agenda", back_populates="solicitacao_origem")
    anexos = relationship("DocumentoSolicitacao", back_populates="solicitacao", cascade="all, delete-orphan") # Novo Relacionamento

class DocumentoSolicitacao(Base):
    __tablename__ = "documentos_solicitacao"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    solicitacao_id = Column(UUID(as_uuid=True), ForeignKey("solicitacoes_agendamento.id", ondelete="CASCADE"), nullable=False)
    file_path = Column(String, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    solicitacao = relationship("SolicitacaoAgendamento", back_populates="anexos")


# --- Modelo para a tabela de Horários Fixos ---
class HorarioFixo(Base):
    __tablename__ = "horarios_fixos"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vistoriador_id = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    dia_semana = Column(TEXT, nullable=False)
    horario = Column(TEXT, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False)

    # Relacionamento
    vistoriador = relationship("Usuario", back_populates="horarios_fixos")

# --- Modelo para a tabela de Horários Fechados ---
class HorarioFechado(Base):
    __tablename__ = "horarios_fechados"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agenda_id = Column(UUID(as_uuid=True), ForeignKey("agenda.id", ondelete="CASCADE"), unique=True, nullable=False)
    motivo = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False)
    
    # Relacionamento
    agenda_entry = relationship("Agenda", back_populates="horario_fechado")

# --- Modelo para a tabela de Vistorias Improdutivas ---
class VistoriaImprodutiva(Base):
    __tablename__ = "vistorias_improdutivas"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agenda_id_original = Column(UUID(as_uuid=True), ForeignKey("agenda.id", ondelete="RESTRICT"), nullable=False)
    cliente_id = Column(UUID(as_uuid=True), ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False)
    imovel_id = Column(UUID(as_uuid=True), ForeignKey("imoveis.id", ondelete="SET NULL"), nullable=True)
    imobiliaria_id = Column(UUID(as_uuid=True), ForeignKey("imobiliarias.id", ondelete="SET NULL"), nullable=True)
    data_marcacao = Column(Date, nullable=False, server_default=func.now())
    data_vistoria_original = Column(Date, nullable=False)
    horario_vistoria_original = Column(TEXT, nullable=False)
    motivo_improdutividade = Column(Text, nullable=False)
    valor_cobranca = Column(Numeric(10, 2), nullable=False)
    valor_para_vistoriador = Column(Numeric(10, 2), nullable=True)
    pago = Column(Boolean, default=False)
    data_pagamento = Column(Date, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False)

    # Relacionamentos
    agenda_original = relationship("Agenda")
    cliente = relationship("Cliente", back_populates="vistorias_improdutivas")
    imovel = relationship("Imovel")
    imobiliaria = relationship("Imobiliaria")

# --- Modelo para a tabela de Feedbacks ---
class Feedback(Base):
    __tablename__ = "feedbacks"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    usuario_id = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    app_version = Column(TEXT, nullable=False)
    nota = Column(Integer, nullable=False)
    comentario = Column(Text, nullable=True)
    data_envio = Column(TIMESTAMP(timezone=True), server_default=func.now())
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False)
    
    # Relacionamento
    usuario = relationship("Usuario", back_populates="feedbacks")

# --- Modelo para a tabela de Chamados (Suporte) ---
class Chamado(Base):
    __tablename__ = "chamados"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    usuario_id = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    titulo = Column(TEXT, nullable=False)
    descricao = Column(Text, nullable=True)
    categoria = Column(TEXT, nullable=False)
    prioridade = Column(TEXT, nullable=False)
    status = Column(TEXT, nullable=False, default="Aberto", index=True)
    data_abertura = Column(TIMESTAMP(timezone=True), server_default=func.now())
    data_conclusao = Column(TIMESTAMP(timezone=True), nullable=True)
    comentario_conclusao = Column(Text, nullable=True)
    notificacao_vista = Column(Boolean, default=False, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())
    is_deleted = Column(Boolean, default=False, nullable=False)
    
    # Relacionamento
    usuario = relationship("Usuario", back_populates="chamados")

# --- Modelo para a tabela de Versão do App ---
class AppVersion(Base):
    __tablename__ = "app_version"
    id = Column(Integer, primary_key=True, default=1)
    version_tag = Column(TEXT, nullable=False)
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())

# --- Tabela de Configurações do Sistema ---
class Configuracao(Base):
    __tablename__ = "configuracoes"
    id = Column(Integer, primary_key=True, default=1)
    max_arquivos = Column(Integer, nullable=False, default=10)
    percentual_comissao_improdutiva = Column(Numeric(10, 2), nullable=False, default=30.0)
    # Check-in/check-out do vistoriador (migrations/0003_presenca_vistoria.sql)
    tolerancia_checkin_minutos = Column(Integer, nullable=False, default=15, server_default="15")
    # Vistorias a partir desta data só pagam comissão com check-in e check-out válidos
    presenca_obrigatoria_desde = Column(Date, nullable=True, default=date.today)
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())

# --- Tabela para Tokens de Recuperação de Senha ---
class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, index=True, nullable=False)
    token = Column(String, unique=True, index=True, nullable=False)
    expires_at = Column(TIMESTAMP(timezone=True), nullable=False)
    used = Column(Boolean, default=False, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


class DocumentoAgenda(Base):
    __tablename__ = "documentos_agenda"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    grupo_id = Column(UUID(as_uuid=True), ForeignKey("grupos_imobiliarias.id"), nullable=True)
    usuario_id = Column(UUID(as_uuid=True), ForeignKey("usuarios.id"), nullable=True)
    agenda_id = Column(UUID(as_uuid=True), ForeignKey("agenda.id"), nullable=False)
    file_path = Column(String, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    agenda = relationship("Agenda", back_populates="documentos")

    def __init__(self, file_path, agenda_id, grupo_id = None, usuario_id = None):
        self.file_path = file_path
        self.agenda_id = agenda_id
        self.grupo_id = grupo_id
        self.usuario_id = usuario_id


class InfoMensal(Base):
    __tablename__ = "info_mensal"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    grupo_id = Column(UUID(as_uuid=True), ForeignKey("grupos_imobiliarias.id", ondelete="CASCADE"), nullable=False)
    total = Column(Numeric, nullable=True)
    month = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)
    accepted = Column(Boolean, nullable=False, default=False)
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())

    messages = relationship("MensagemInfoMensal", back_populates="info_mensal", cascade="all, delete-orphan")
    documentos = relationship("DocumentosInfoMensal", back_populates="info_mensal", cascade="all, delete-orphan")

    def __init__(self, grupo_id, month, year):
        self.grupo_id = grupo_id
        self.month = month
        self.year = year


class MensagemInfoMensal(Base):
    __tablename__ = "mensagens_info_mensal"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    info_id = Column(UUID(as_uuid=True), ForeignKey("info_mensal.id", ondelete="CASCADE"), nullable=False)
    conteudo = Column(String, nullable=False)
    remetente = Column(String(15), nullable=False) # "imobiliaria, adm"
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    info_mensal = relationship("InfoMensal", back_populates="messages")
    def __init__(self, info_id, conteudo, remetente):
        self.info_id = info_id
        self.conteudo = conteudo
        self.remetente = remetente


class DocumentosInfoMensal(Base):
    __tablename__ = "documentos_info_mensal"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    info_id = Column(UUID(as_uuid=True), ForeignKey("info_mensal.id", ondelete="CASCADE"), nullable=False)
    file_path = Column(String, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    info_mensal = relationship("InfoMensal", back_populates="documentos")

    def __init__(self, info_id, file_path):
        self.info_id = info_id
        self.file_path = file_path

class ComentarioVistoria(Base):
    __tablename__ = "comentarios_vistoria"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agenda_id = Column(UUID(as_uuid=True), ForeignKey("agenda.id", ondelete="CASCADE"), nullable=False)
    conteudo = Column(String, nullable=False)
    remetente = Column(String(15), nullable=False) # "imobiliaria, adm, vistoriador"
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    agenda = relationship("Agenda", back_populates="comentarios")

    def __init__(self, agenda_id, conteudo, remetente):
        self.agenda_id = agenda_id
        self.conteudo = conteudo
        self.remetente = remetente


class Laudo(Base):
    __tablename__ = "laudos"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agenda_id= Column(UUID(as_uuid=True), ForeignKey("agenda.id", ondelete="CASCADE"), nullable=False)
    imovel_id= Column(UUID(as_uuid=True), ForeignKey("imoveis.id", ondelete="CASCADE"), nullable=False)
    imobiliaria_id = Column(UUID(as_uuid=True), ForeignKey("imobiliarias.id", ondelete="CASCADE"), nullable=False)
    vistoriador_id = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    finalizado = Column(Boolean, nullable=False, default=False)
    aprovado = Column(Boolean, nullable=False, default=False)
    obs_adm = Column(Text, nullable=True)
    file_path = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    agenda = relationship("Agenda", back_populates="laudos")
    imovel = relationship("Imovel", back_populates="laudos")
    imobiliaria = relationship("Imobiliaria", back_populates="laudos")
    categorias = relationship("CategoriaLaudo", back_populates="laudo", cascade="all, delete-orphan")
    vistoriador = relationship("Usuario", back_populates="laudos")
    analise_nc = relationship("AnaliseNaoConformidade", back_populates="laudo", uselist=False, cascade="all, delete-orphan")

    def __init__(self, agenda_id, imovel_id, imobiliaria_id, user_id):
        self.agenda_id = agenda_id
        self.imovel_id = imovel_id
        self.imobiliaria_id = imobiliaria_id
        self.vistoriador_id = user_id

class CategoriaLaudo(Base):
    __tablename__ = "categorias_laudo"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    laudo_id = Column(UUID(as_uuid=True), ForeignKey("laudos.id", ondelete="CASCADE"), nullable=False)
    titulo = Column(String, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    laudo = relationship("Laudo", back_populates="categorias")
    itens = relationship("ItemCategoria", back_populates="categoria", cascade="all, delete-orphan")
    imagens = relationship("ImagemCategoria", back_populates="categoria", cascade="all, delete-orphan")

    def __init__(self, laudo_id, titulo):
        self.laudo_id = laudo_id
        self.titulo = titulo

class ItemCategoria(Base):
    __tablename__ = "itens_categoria"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    categoria_id = Column(UUID(as_uuid=True), ForeignKey("categorias_laudo.id", ondelete="CASCADE"), nullable=False)
    descricao = Column(String, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    categoria = relationship("CategoriaLaudo", back_populates="itens")

    def __init__(self, categoria_id, descricao):
        self.categoria_id = categoria_id
        self.descricao = descricao

class ImagemCategoria(Base):
    __tablename__ = "imagens_categoria"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    categoria_id = Column(UUID(as_uuid=True), ForeignKey("categorias_laudo.id", ondelete="CASCADE"), nullable=False)
    file_path = Column(String, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    categoria = relationship("CategoriaLaudo", back_populates="imagens")

    def __init__(self, categoria_id, file_path):
        self.categoria_id = categoria_id
        self.file_path = file_path

# --- Configuração de Inteligência Artificial (linha única, id=1) ---
# Provider e modelo são editáveis pelo admin; as chaves de API ficam somente
# em variáveis de ambiente (OLLAMA_API_KEY / OPENROUTER_API_KEY).
class ConfiguracaoIA(Base):
    __tablename__ = "configuracoes_ia"
    id = Column(Integer, primary_key=True, default=1)
    provider = Column(TEXT, nullable=False, default="ollama_cloud")  # 'ollama_cloud' | 'openrouter'
    modelo = Column(TEXT, nullable=False, default="gemma4:31b")
    habilitado = Column(Boolean, nullable=False, default=True)
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())


# --- Laudo de Não Conformidades (gerado por IA a partir do laudo de ENTRADA) ---
class AnaliseNaoConformidade(Base):
    __tablename__ = "analises_nao_conformidade"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    laudo_id = Column(UUID(as_uuid=True), ForeignKey("laudos.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    status = Column(TEXT, nullable=False, default="PENDENTE", index=True)  # PENDENTE | PROCESSANDO | CONCLUIDA | ERRO
    execucao_id = Column(UUID(as_uuid=True), nullable=True)  # identifica a execução dona do resultado
    fontes = Column(JSON, nullable=True)  # ex.: ["LAUDO_DIGITAL", "ARQUIVO_ANEXO"]
    provider = Column(TEXT, nullable=True)
    modelo = Column(TEXT, nullable=True)
    prompt_versao = Column(TEXT, nullable=True)
    tentativas = Column(Integer, nullable=False, default=0)
    erro = Column(Text, nullable=True)
    aviso = Column(Text, nullable=True)  # observação não fatal (ex.: anexo ilegível, laudo truncado)
    tokens_entrada = Column(Integer, nullable=True)
    tokens_saida = Column(Integer, nullable=True)
    iniciado_em = Column(TIMESTAMP(timezone=True), nullable=True)
    concluido_em = Column(TIMESTAMP(timezone=True), nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())

    laudo = relationship("Laudo", back_populates="analise_nc")
    itens = relationship("ItemNaoConformidade", back_populates="analise", cascade="all, delete-orphan",
                         order_by="ItemNaoConformidade.ordem")


class ItemNaoConformidade(Base):
    __tablename__ = "itens_nao_conformidade"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analise_id = Column(UUID(as_uuid=True), ForeignKey("analises_nao_conformidade.id", ondelete="CASCADE"), nullable=False, index=True)
    tipo = Column(TEXT, nullable=False, default="NAO_CONFORMIDADE")  # NAO_CONFORMIDADE | NAO_VERIFICADO
    ambiente = Column(TEXT, nullable=False)
    item = Column(TEXT, nullable=False)
    descricao = Column(Text, nullable=False)
    categoria = Column(TEXT, nullable=False, default="OUTROS")
    gravidade = Column(TEXT, nullable=False, default="MEDIA")  # CRITICA | ALTA | MEDIA | BAIXA
    trecho_origem = Column(Text, nullable=True)
    evidencia_validada = Column(Boolean, nullable=False, default=False)
    origem = Column(TEXT, nullable=False, default="IA")  # IA | MANUAL
    ordem = Column(Integer, nullable=False, default=0)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())

    analise = relationship("AnaliseNaoConformidade", back_populates="itens")


# --- Check-in / check-out do vistoriador na vistoria (1 por agenda) ---
# Regras em backend/presenca.py. A comissão da vistoria só é paga com presença válida
# (exceto ENTRADA, em que é opcional):
# check-in até horário + tolerância e check-out; check-in atrasado precisa de liberação
# do admin antes do check-out. O admin também pode abonar a presença.
class PresencaVistoria(Base):
    __tablename__ = "presencas_vistoria"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agenda_id = Column(UUID(as_uuid=True), ForeignKey("agenda.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    vistoriador_id = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True)

    checkin_em = Column(TIMESTAMP(timezone=True), nullable=True)
    checkin_lat = Column(Float, nullable=True)
    checkin_lng = Column(Float, nullable=True)
    checkin_precisao = Column(Float, nullable=True)  # metros, informado pelo navegador
    checkin_atrasado = Column(Boolean, nullable=False, default=False)
    checkin_minutos_atraso = Column(Integer, nullable=False, default=0)

    checkout_em = Column(TIMESTAMP(timezone=True), nullable=True)
    checkout_lat = Column(Float, nullable=True)
    checkout_lng = Column(Float, nullable=True)
    checkout_precisao = Column(Float, nullable=True)

    # None | PENDENTE | APROVADA | RECUSADA | ABONADA
    liberacao_status = Column(TEXT, nullable=True, index=True)
    liberacao_justificativa = Column(Text, nullable=True)  # motivo do atraso, escrito pelo vistoriador
    liberacao_obs_adm = Column(Text, nullable=True)
    liberacao_decidida_em = Column(TIMESTAMP(timezone=True), nullable=True)
    liberacao_decidida_por = Column(UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)

    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), default=func.now(), onupdate=func.now())

    agenda = relationship("Agenda", back_populates="presenca")

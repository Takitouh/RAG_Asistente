import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { ChatContainer } from '../components/chat/ChatContainer';
import { ChatInput } from '../components/chat/ChatInput';
import { CitationCard } from '../components/citations/CitationCard';
import { ChatMessage } from '../components/chat/ChatMessage';
import { AbstentionAlert } from '../components/chat/AbstentionAlert';
import { ChatMessageItem, Citation, PublicVersion } from '../types';

const mockActiveVersion: PublicVersion = {
  nombre: 'Reglamento de Trabajo de Grado 2019', codigo: 'RTG', tipo: 'Reglamento',
  version_institucional: '2019', acuerdo: '01-002',
};

const mockCitation: Citation = {
  codigo: 'RTG', tipo: 'Reglamento', version_institucional: '2019', acuerdo: '01-002',
  pdf_url: `/api/documents/${'a'.repeat(64)}#page=12`,
  document_name: 'reglamento_trabajo_grado.pdf',
  capitulo_numero: 2,
  capitulo_romano: 'II',
  capitulo_titulo: 'De las Modalidades',
  articulo_numero: 14,
  articulo_ordinal: '14°',
  paragrafo_numero: '1',
  inciso_marker: null,
  page_start: 12,
  page_end: 12,
  location_hint: 'Capítulo II, Artículo 14, Parágrafo 1',
  texto_fragmento: 'Las modalidades aprobadas de trabajo de grado en las UTS son: Proyecto de investigación, Práctica empresarial y Monografía.',
};

describe('Chat Components & RAG Flow Tests', () => {
  it('1. ChatInput: usuario puede escribir y enviar preguntas con Enter o botón', async () => {
    const handleSend = vi.fn();
    render(
      <ChatInput
        onSendMessage={handleSend}
        isLoading={false}
        hasActiveVersion={true}
        activeVersionName={mockActiveVersion.nombre}
      />
    );

    const textarea = screen.getByLabelText(/campo de pregunta sobre el reglamento/i);
    const sendButton = screen.getByLabelText(/enviar pregunta/i);

    expect(sendButton).toBeDisabled();

    // Escribir pregunta
    fireEvent.change(textarea, { target: { value: '¿Cuáles son las modalidades de grado?' } });
    expect(sendButton).not.toBeDisabled();

    // Enviar haciendo clic
    fireEvent.click(sendButton);
    expect(handleSend).toHaveBeenCalledWith('¿Cuáles son las modalidades de grado?');
  });

  it('2. ChatInput: no permite envíos duplicados o mientras está cargando', () => {
    const handleSend = vi.fn();
    render(
      <ChatInput
        onSendMessage={handleSend}
        isLoading={true}
        hasActiveVersion={true}
      />
    );

    const textarea = screen.getByLabelText(/campo de pregunta sobre el reglamento/i);
    const sendButton = screen.getByLabelText(/enviar pregunta/i);

    expect(textarea).toHaveAttribute("readonly");
    expect(sendButton).toBeDisabled();
  });

  it('3. ChatMessage: renderiza respuestas del asistente y del usuario correctamente', () => {
    const userMsg: ChatMessageItem = {
      id: '1',
      sender: 'user',
      text: 'Pregunta del estudiante',
      timestamp: new Date().toISOString(),
    };

    const { rerender } = render(<ChatMessage message={userMsg} />);
    expect(screen.getByText('Pregunta del estudiante')).toBeInTheDocument();

    const asstMsg: ChatMessageItem = {
      id: '2',
      sender: 'assistant',
      text: 'Respuesta sustentada con la normativa UTS.',
      timestamp: new Date().toISOString(),
      document_name: 'Reglamento 2019',
      latency_ms: 1200,
    };

    rerender(<ChatMessage message={asstMsg} />);
    expect(screen.getByText('Respuesta sustentada con la normativa UTS.')).toBeInTheDocument();
    expect(screen.getByText(/Reglamento 2019/i)).toBeInTheDocument();
    expect(screen.getByText('1.20s')).toBeInTheDocument();
  });

  it('muestra los datos pendientes expresados dentro de una respuesta parcial', () => {
    render(<ChatMessage message={{
      id: 'partial',
      sender: 'assistant',
      text: 'Consta el lugar de la entrega.\n\nLa evidencia no especifica el horario.',
      timestamp: '2026-01-01T00:00:00Z',
      response_type: 'partial',
      unanswered_parts: ['La evidencia no especifica el horario.'],
    }} />);

    expect(screen.getAllByText(/La evidencia no especifica el horario/i)).toHaveLength(1);
    expect(screen.queryByText('Información pendiente')).not.toBeInTheDocument();
  });

  it('4. CitationCard: muestra metadatos normativos y expande fragmento de evidencia', async () => {
    render(<CitationCard citation={mockCitation} index={0} />);

    // Verifica que se muestre el resumen de ubicación
    expect(screen.getByText(/Capítulo II, Artículo 14, Parágrafo 1/i)).toBeInTheDocument();
    expect(screen.getByText(/p\. 12/i)).toBeInTheDocument();

    // El fragmento no está visible antes de expandir
    expect(document.querySelector("details")).not.toHaveAttribute("open");

    // Clic en la tarjeta para expandir
    fireEvent.click(screen.getByText(/Ver el fragmento que respalda la respuesta/i));
    expect(document.querySelector("details")).toHaveAttribute("open");

    // Ahora el texto normativo exacto debe estar presente
    expect(screen.getByText(/Las modalidades aprobadas de trabajo de grado/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /abrir PDF oficial/i })).toHaveAttribute("href", mockCitation.pdf_url);
  });

  it('representa Markdown básico y deja las etiquetas y enlaces del modelo como texto', () => {
    render(<ChatMessage message={{
      id: 'markdown', sender: 'assistant', status: 'complete', timestamp: '2026-01-01T00:00:00Z',
      text: '**Orientación académica**\n\n- Regla\n- Excepción\n\n<em>texto literal</em> [documento](https://example.invalid)',
    }} />);
    expect(screen.getByText('Orientación académica').tagName).toBe('STRONG');
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    expect(screen.getByText(/<em>texto literal<\/em>/)).toBeVisible();
    expect(screen.queryByRole('link', { name: 'documento' })).not.toBeInTheDocument();
    expect(screen.getByText('Respuesta completa')).toBeVisible();
  });

  it('5. AbstentionAlert: muestra claramente la abstención por falta de evidencia', () => {
    render(
      <AbstentionAlert
        reason="No se encontraron artículos normativos aplicables en el reglamento 2019."
        messageText="El asistente no dispone de evidencia suficiente para esta consulta."
      />
    );

    expect(screen.getByText(/Abstención Normativa/i)).toBeInTheDocument();
    expect(screen.getByText(/Evidencia Insuficiente/i)).toBeInTheDocument();
    expect(screen.getByText(/El asistente no dispone de evidencia suficiente/i)).toBeInTheDocument();
    expect(screen.getByText(/No se encontraron artículos normativos aplicables/i)).toBeInTheDocument();
  });

  it('6. ChatMessage con Error Técnico: distingue visualmente error de abstención', () => {
    const errorMsg: ChatMessageItem = {
      id: 'err_1',
      sender: 'assistant',
      text: 'Error al conectar con el servidor backend FastAPI.',
      timestamp: new Date().toISOString(),
      error: true,
    };

    render(<ChatMessage message={errorMsg} />);
    expect(screen.getByText(/Error técnico/i)).toBeInTheDocument();
    expect(screen.getByText(/Error al conectar con el servidor backend/i)).toBeInTheDocument();
  });

  it('7. ChatContainer: muestra banner de cambio de versión normativa si ocurre durante la sesión', () => {
    const handleDismiss = vi.fn();
    render(
      <ChatContainer
        messages={[]}
        isLoading={false}
        activeVersion={mockActiveVersion}
        onSelectPrompt={vi.fn()}
        versionChangedWarning="El administrador activó una nueva normativa: Reglamento 2021."
        onDismissVersionWarning={handleDismiss}
      />
    );

    expect(screen.getByText(/El administrador activó una nueva normativa: Reglamento 2021/i)).toBeInTheDocument();
    const btn = screen.getByText(/Entendido/i);
    fireEvent.click(btn);
    expect(handleDismiss).toHaveBeenCalled();
  });
});

it('VF16 conserva texto y citas con advertencia independiente de completitud', () => {
  render(<ChatMessage message={{
    id: 'unverified', sender: 'assistant', status: 'complete', verification_status: 'unavailable',
    timestamp: '2026-01-01T00:00:00Z', text: 'Respuesta con respaldo documental.', citations: [mockCitation],
  }} />);
  expect(screen.getByText('Completitud no verificada')).toBeVisible();
  expect(screen.getByText('Respuesta con respaldo documental.')).toBeVisible();
  expect(screen.queryByText('Respuesta completa')).not.toBeInTheDocument();
  expect(screen.getByText(/no fue posible verificar si aborda todos los puntos/i)).toBeVisible();
  expect(screen.getByText(/Ver el fragmento que respalda la respuesta/i)).toBeVisible();
});


it('PP07–PP09 conserva pendientes distintos y comparte el aviso de PDF', () => {
  render(<ChatMessage message={{
    id: 'polish', sender: 'assistant', status: 'partial', timestamp: '2026-01-01T00:00:00Z',
    text: 'El acta se archiva.\n\nFalta precisar quién firma.',
    unanswered_parts: ['Falta precisar quién firma.', 'Falta precisar el plazo.'],
    citations: [mockCitation, { ...mockCitation, page_start: 22, page_end: 23,
      pdf_url: mockCitation.pdf_url?.replace('page=12', 'page=22') ?? null }],
  }} />);
  expect(screen.getAllByText('Falta precisar quién firma.')).toHaveLength(1);
  expect(screen.getByText('Falta precisar el plazo.')).toBeVisible();
  expect(screen.getAllByText(/Los PDF se abren en otra pestaña/)).toHaveLength(1);
  expect(screen.getByText('pp. 22–23')).toBeVisible();
  const links = screen.getAllByRole('link', { name: /Abrir PDF oficial/i });
  expect(links[0]).toHaveAttribute('href', mockCitation.pdf_url);
  expect(links[1]).toHaveAttribute('href', mockCitation.pdf_url?.replace('page=12', 'page=22'));
  expect(links[1]).toHaveAttribute('rel', 'noopener noreferrer');
});

it('PP03 distingue versiones del mismo documento', () => {
  render(<>
    <CitationCard citation={{ ...mockCitation, version_institucional: '2024' }} index={0} />
    <CitationCard citation={{ ...mockCitation, version_institucional: '2026' }} index={1} />
  </>);
  expect(screen.getByText(/Versión 2024/)).toBeVisible();
  expect(screen.getByText(/Versión 2026/)).toBeVisible();
});

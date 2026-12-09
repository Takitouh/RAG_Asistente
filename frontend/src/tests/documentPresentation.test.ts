import { expect, it } from 'vitest';
import { authorizedPdf, documentTitle, pageLabel } from '../utils/documentPresentation';

it('PP01, PP02 y PP15 presentan títulos y metadatos de documentos nuevos', () => {
  expect(documentTitle('Guía oficial de evaluación.pdf', 'Guía', 'G-42')).toBe('Guía oficial de evaluación');
  expect(documentTitle('pdc28', 'Procedimiento', 'PDC28')).toBe('Procedimiento P-DC-28');
  expect(documentTitle('fdc124')).toBe('Formato F-DC-124');
  expect(documentTitle('reglamento2021')).toBe('Reglamento de Trabajo de Grado 2021');
  expect(documentTitle('manual_nuevo.pdf')).toBe('manual nuevo');
  expect(documentTitle(undefined, 'Circular', 'X-10')).toBe('Circular X-10');
});

it('PP04–PP06 representan páginas físicas disponibles', () => {
  expect(pageLabel(15, 15)).toBe('p. 15');
  expect(pageLabel(22, 23)).toBe('pp. 22–23');
  expect(pageLabel(undefined, 22)).toBe('p. 22');
  expect(pageLabel(0, null)).toBeNull();
});

it('PP09 conserva la ruta autorizada y rechaza enlaces externos', () => {
  const address = `/api/documents/${'a'.repeat(64)}#page=22`;
  expect(authorizedPdf(address)).toBe(address);
  expect(authorizedPdf('https://example.invalid/file.pdf')).toBeNull();
});
